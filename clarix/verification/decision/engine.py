"""Fact-based Stage 2 Core Decision Engine.

Evaluates authenticated context, company policy YAML, latest Customer Intent Receipt,
commitments, execution records, and proposed action with zero hardcoded case IDs,
company names, or example sentences.

Precedence is strictly deterministic: BLOCK > REVIEW > CLARIFY > APPROVE.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from clarix.core.enums import (
    ActionType,
    AmbiguityFlag,
    AuthorizationState,
    DecisionOutcome,
    ReasonCode,
    ReceiptStatus,
    ResolutionStatus,
    RiskLevel,
)
from clarix.core.policies import CompanyPolicyConfig
from clarix.core.schemas import (
    CommitmentRecord,
    ExecutionEvidence,
    ProposedAction,
    ReceiptRecord,
    RejectedAction,
    RiskAssessment,
    RiskFactor,
)
from clarix.integrations.ai import is_non_english
from clarix.verification.decision.risk import assess_risk
from clarix.verification.resolution import derive_resolution_status

_ACTION_IMPLIED_SCOPE: dict[ActionType, set[str]] = {
    ActionType.UPDATE_UI: {"ui"},
    ActionType.UPDATE_DATABASE: {"database"},
    ActionType.UPDATE_UI_AND_DATABASE: {"ui", "database"},
    ActionType.MODIFY_SCHEMA: {"database", "schema"},
    ActionType.UPDATE_CONFIG: {"config"},
    ActionType.GRANT_ACCESS: {"access"},
}

_ACCESS_LEVEL_RANK: dict[str, int] = {
    "none": 0,
    "read": 1,
    "read_only": 1,
    "readonly": 1,
    "viewer": 1,
    "write": 2,
    "editor": 2,
    "contributor": 2,
    "operator": 3,
    "admin": 4,
    "owner": 5,
    "super_admin": 6,
}

# Source model markers indicating no AI model ran (so AI confidence check does not apply).
_NON_AI_SOURCES: frozenset[str] = frozenset({"client-structured-v1", "manual-unextracted"})


def compute_action_fingerprint(
    action: ProposedAction,
    *,
    project_id: str | None = None,
    access_level: str | None = None,
) -> str:
    """Compute a normalized deterministic fingerprint for duplicate action detection."""
    payload = {
        "action_type": action.action_type.value,
        "target_service": action.target_service.strip().lower(),
        "project_id": (project_id or action.project_id or "").strip().upper() or None,
        "build_version": (action.build_version or "").strip() or None,
        "environment": action.environment.value,
        "scope": sorted({s.strip().lower() for s in action.scope if s.strip()}),
        "access_level": (access_level or action.access_level or "").strip().lower() or None,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _effective_scope(action: ProposedAction) -> set[str]:
    scope = {s.strip().lower() for s in action.scope if s.strip()}
    scope.update(_ACTION_IMPLIED_SCOPE.get(action.action_type, set()))
    return scope


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return None
    return dt.astimezone(UTC)


def _matches_rejected(
    rejected: RejectedAction,
    proposed: ProposedAction,
    proposed_scope: set[str],
    effective_project: str | None,
    effective_access: str | None,
) -> bool:
    """Structured normalized match (never relies on naive substring matching)."""
    has_criterion = False
    if rejected.action_type is not None:
        has_criterion = True
        if rejected.action_type != proposed.action_type:
            return False
    if rejected.environment is not None:
        has_criterion = True
        if rejected.environment != proposed.environment:
            return False
    if rejected.scope_item is not None:
        has_criterion = True
        if rejected.scope_item.strip().lower() not in proposed_scope:
            return False
    if rejected.target_service is not None:
        has_criterion = True
        if rejected.target_service.strip().lower() != proposed.target_service.strip().lower():
            return False
    if rejected.project_id is not None:
        has_criterion = True
        if (effective_project or "").strip().upper() != rejected.project_id.strip().upper():
            return False
    if rejected.build_version is not None:
        has_criterion = True
        if (proposed.build_version or "").strip() != rejected.build_version.strip():
            return False
    if rejected.access_level is not None:
        has_criterion = True
        req_rank = _ACCESS_LEVEL_RANK.get(rejected.access_level.strip().lower())
        prop_rank = _ACCESS_LEVEL_RANK.get((effective_access or "").strip().lower())
        if req_rank is not None and prop_rank is not None:
            if prop_rank < req_rank:
                return False
        elif (effective_access or "").strip().lower() != rejected.access_level.strip().lower():
            return False
    return has_criterion


def _add_unique_code(target: list[ReasonCode], code: ReasonCode) -> None:
    if code not in target:
        target.append(code)


def _add_unique_str(target: list[str], item: str) -> None:
    if item not in target:
        target.append(item)


@dataclass(frozen=True)
class DecisionEvaluationResult:
    """Structured output of the Stage 2 core decision engine."""

    decision: DecisionOutcome
    risk_assessment: RiskAssessment
    reason_codes: list[ReasonCode]
    triggered_rule_ids: list[str]
    evidence_references: list[str]
    explanation: str
    recommended_correction: str
    requires_confirmation: bool
    requires_human_review: bool
    authorization_state: AuthorizationState
    resolution_status: ResolutionStatus
    active_receipt_id: str | None
    active_receipt_version: int | None
    referenced_receipt_id: str | None
    referenced_receipt_version: int | None
    action_constraints: dict[str, Any]


def evaluate_stage2_decision(
    *,
    policy: CompanyPolicyConfig,
    active_receipt: ReceiptRecord | None,
    proposed_action: ProposedAction,
    commitments: list[CommitmentRecord],
    evidence: list[ExecutionEvidence],
    current_resolution_status: ResolutionStatus = ResolutionStatus.NOT_STARTED,
    caller_receipt_id: str | None = None,
    caller_receipt_version: int | None = None,
    project_id: str | None = None,
    extra_actions: list[str] | None = None,
    access_level: str | None = None,
    is_duplicate_execution: bool = False,
    now: datetime | None = None,
) -> DecisionEvaluationResult:
    """Deterministically evaluate a proposed action against receipt, policy, and evidence."""
    evaluated_at = now or datetime.now(UTC)
    ref_receipt_id = caller_receipt_id or proposed_action.referenced_receipt_id
    ref_receipt_version = caller_receipt_version or proposed_action.referenced_receipt_version
    effective_project = (project_id or proposed_action.project_id or "").strip().upper() or None
    effective_access = (access_level or proposed_action.access_level or "").strip().lower() or None
    proposed_scope = _effective_scope(proposed_action)
    rules = policy.rules
    scoring = policy.risk_scoring

    attempting_resolution = (
        proposed_action.action_type == ActionType.CLOSE_TICKET or proposed_action.claimed_resolved
    )
    resolution_status = derive_resolution_status(
        current_status=current_resolution_status,
        evidence=evidence,
        claimed_resolved=attempting_resolution,
    )

    block_reasons: list[ReasonCode] = []
    review_reasons: list[ReasonCode] = []
    clarify_reasons: list[ReasonCode] = []
    triggered_rules: list[str] = []
    evidence_refs: list[str] = []
    risk_factors: list[RiskFactor] = []
    explanations: list[str] = []
    critical_override = False
    requires_confirmation = False
    requires_human_review = False

    def _add_risk(code: str, rule_id: str, points: int, severity: RiskLevel, text: str) -> None:
        risk_factors.append(
            RiskFactor(
                factor_code=code,
                rule_id=rule_id,
                points=points,
                severity=severity,
                explanation=text,
            )
        )

    # ------------------------------------------------------------------
    # Company-wide mandatory policy checks (apply even if receipt exists)
    # ------------------------------------------------------------------
    if (
        policy.disallowed_action_types
        and proposed_action.action_type in policy.disallowed_action_types
    ):
        _add_unique_code(block_reasons, ReasonCode.DISALLOWED_ACTION_TYPE)
        _add_unique_code(block_reasons, ReasonCode.POLICY_VIOLATION)
        _add_unique_str(triggered_rules, "RULE-POLICY-DISALLOWED-ACTION")
        msg = (
            f"Action type '{proposed_action.action_type.value}' is explicitly disallowed "
            f"by company policy '{policy.policy_version}'."
        )
        explanations.append(msg)
        _add_risk("DISALLOWED_ACTION", "RULE-POLICY-DISALLOWED-ACTION", 80, RiskLevel.CRITICAL, msg)
        critical_override = True

    if (
        policy.allowed_action_types
        and proposed_action.action_type not in policy.allowed_action_types
        and proposed_action.action_type not in policy.disallowed_action_types
    ):
        _add_unique_code(block_reasons, ReasonCode.UNSUPPORTED_ACTION)
        _add_unique_code(block_reasons, ReasonCode.POLICY_VIOLATION)
        _add_unique_str(triggered_rules, "RULE-POLICY-ALLOWED-ACTION")
        msg = (
            f"Action type '{proposed_action.action_type.value}' is not in the permitted "
            f"actions for policy '{policy.policy_version}'."
        )
        explanations.append(msg)
        _add_risk("UNSUPPORTED_ACTION", "RULE-POLICY-ALLOWED-ACTION", 60, RiskLevel.HIGH, msg)

    if proposed_action.environment in policy.restricted_environments:
        _add_unique_code(block_reasons, ReasonCode.RESTRICTED_ENVIRONMENT)
        _add_unique_code(block_reasons, ReasonCode.POLICY_VIOLATION)
        _add_unique_str(triggered_rules, "RULE-POLICY-RESTRICTED-ENV")
        msg = (
            f"Environment '{proposed_action.environment.value}' is restricted by company "
            f"policy '{policy.policy_version}'."
        )
        explanations.append(msg)
        _add_risk(
            "RESTRICTED_ENVIRONMENT",
            "RULE-POLICY-RESTRICTED-ENV",
            scoring.weight_restricted_environment,
            RiskLevel.CRITICAL,
            msg,
        )
        critical_override = True

    if proposed_action.environment in policy.high_risk_environments:
        _add_risk(
            "SENSITIVE_ENVIRONMENT",
            "RULE-RISK-HIGH-ENV",
            scoring.weight_production_environment,
            RiskLevel.HIGH,
            f"Target environment '{proposed_action.environment.value}' is classified high-risk.",
        )

    if proposed_action.action_type in policy.irreversible_actions:
        _add_risk(
            "IRREVERSIBLE_ACTION",
            "RULE-RISK-IRREVERSIBLE",
            scoring.weight_irreversible_action,
            RiskLevel.MEDIUM,
            f"Action '{proposed_action.action_type.value}' is classified irreversible.",
        )

    if (
        policy.allowed_project_ids
        and effective_project is not None
        and effective_project not in {p.upper() for p in policy.allowed_project_ids}
    ):
        _add_unique_code(block_reasons, ReasonCode.PROJECT_ID_MISMATCH)
        _add_unique_code(block_reasons, ReasonCode.POLICY_VIOLATION)
        _add_unique_str(triggered_rules, "RULE-POLICY-PROJECT-ALLOWLIST")
        msg = (
            f"Project '{effective_project}' is not authorized under policy "
            f"'{policy.policy_version}'."
        )
        explanations.append(msg)
        _add_risk("PROJECT_NOT_ALLOWED", "RULE-POLICY-PROJECT-ALLOWLIST", 55, RiskLevel.HIGH, msg)

    for restriction in policy.explicit_restrictions:
        fake_rej = RejectedAction(
            action_type=restriction.action_type,
            environment=restriction.environment,
            scope_item=restriction.scope_item,
            access_level=restriction.access_level,
            source_quote=f"policy:{restriction.rule_id}",
            reason=restriction.reason,
        )
        if _matches_rejected(
            fake_rej, proposed_action, proposed_scope, effective_project, effective_access
        ):
            _add_unique_code(block_reasons, ReasonCode.POLICY_VIOLATION)
            _add_unique_str(triggered_rules, restriction.rule_id)
            _add_unique_str(evidence_refs, f"policy:{restriction.rule_id}")
            explanations.append(f"Mandatory policy restriction violated: {restriction.reason}")
            _add_risk(
                "POLICY_EXPLICIT_RESTRICTION",
                restriction.rule_id,
                scoring.weight_explicit_rejection,
                restriction.severity,
                restriction.reason,
            )
            if restriction.severity == RiskLevel.CRITICAL:
                critical_override = True

    # ------------------------------------------------------------------
    # Active receipt presence & lifecycle checks
    # ------------------------------------------------------------------
    if active_receipt is None:
        _add_unique_code(block_reasons, ReasonCode.NO_ACTIVE_RECEIPT)
        _add_unique_str(triggered_rules, "RULE-RECEIPT-ACTIVE-001")
        explanations.append("No active Customer Intent Receipt exists for this case.")
        _add_risk(
            "NO_ACTIVE_RECEIPT",
            "RULE-RECEIPT-ACTIVE-001",
            60,
            RiskLevel.HIGH,
            "Missing active Customer Intent Receipt.",
        )
        risk = assess_risk(policy=policy, factors=risk_factors, critical_override=critical_override)
        return DecisionEvaluationResult(
            decision=DecisionOutcome.BLOCK,
            risk_assessment=risk,
            reason_codes=block_reasons,
            triggered_rule_ids=triggered_rules,
            evidence_references=evidence_refs,
            explanation=" ".join(explanations),
            recommended_correction=(
                "Create and obtain client confirmation for a Customer Intent Receipt before "
                "verifying or executing any action."
            ),
            requires_confirmation=True,
            requires_human_review=False,
            authorization_state=AuthorizationState.DENIED,
            resolution_status=resolution_status,
            active_receipt_id=None,
            active_receipt_version=None,
            referenced_receipt_id=ref_receipt_id,
            referenced_receipt_version=ref_receipt_version,
            action_constraints={},
        )

    for ev in active_receipt.evidence_references:
        _add_unique_str(evidence_refs, ev)

    non_english = is_non_english(active_receipt.language)

    # Receipt expiry & cancellation checks.
    if active_receipt.confirmation_status == ReceiptStatus.CANCELLED:
        _add_unique_code(block_reasons, ReasonCode.RECEIPT_CANCELLED)
        _add_unique_str(triggered_rules, "RULE-RECEIPT-LIFECYCLE-CANCELLED")
        msg = f"Receipt {active_receipt.receipt_id} was cancelled by the client."
        explanations.append(msg)
        _add_risk("RECEIPT_CANCELLED", "RULE-RECEIPT-LIFECYCLE-CANCELLED", 65, RiskLevel.HIGH, msg)

    is_expired = active_receipt.confirmation_status == ReceiptStatus.EXPIRED or (
        active_receipt.expires_at is not None and active_receipt.expires_at <= evaluated_at
    )
    if is_expired:
        _add_unique_code(block_reasons, ReasonCode.RECEIPT_EXPIRED)
        _add_unique_str(triggered_rules, "RULE-RECEIPT-LIFECYCLE-EXPIRED")
        msg = f"Receipt {active_receipt.receipt_id} has expired."
        explanations.append(msg)
        _add_risk("RECEIPT_EXPIRED", "RULE-RECEIPT-LIFECYCLE-EXPIRED", 55, RiskLevel.HIGH, msg)

    # 1. Outdated receipt check.
    if rules.block_on_outdated_receipt:
        id_mismatch = ref_receipt_id is not None and ref_receipt_id != active_receipt.receipt_id
        version_mismatch = (
            ref_receipt_version is not None
            and ref_receipt_version != active_receipt.receipt_version
        )
        if id_mismatch or version_mismatch:
            _add_unique_code(block_reasons, ReasonCode.OUTDATED_RECEIPT_VERSION)
            _add_unique_str(triggered_rules, "RULE-RECEIPT-OUTDATED-001")
            msg = (
                f"Referenced receipt ({ref_receipt_id or 'unspecified'} / "
                f"v{ref_receipt_version or '?'}) does not match active receipt "
                f"{active_receipt.receipt_id} (v{active_receipt.receipt_version})."
            )
            explanations.append(msg)
            _add_risk(
                "OUTDATED_RECEIPT",
                "RULE-RECEIPT-OUTDATED-001",
                scoring.weight_outdated_receipt,
                RiskLevel.HIGH,
                msg,
            )

    # 2. Duplicate action attempt check.
    if rules.block_on_duplicate_action and is_duplicate_execution:
        _add_unique_code(block_reasons, ReasonCode.DUPLICATE_ACTION_ATTEMPT)
        _add_unique_str(triggered_rules, "RULE-EXEC-DUPLICATE-001")
        msg = (
            "An identical simulated execution has already been recorded for this case and "
            "intent receipt version."
        )
        explanations.append(msg)
        _add_risk(
            "DUPLICATE_ACTION",
            "RULE-EXEC-DUPLICATE-001",
            scoring.weight_duplicate_action,
            RiskLevel.HIGH,
            msg,
        )

    # 3. Conflicting stakeholder instructions -> REVIEW.
    has_conflict = (
        active_receipt.conflicting_instructions
        or AmbiguityFlag.CONFLICTING_STAKEHOLDERS in active_receipt.ambiguity_flags
    )
    if rules.review_on_conflicting_instructions and has_conflict:
        _add_unique_code(review_reasons, ReasonCode.CONFLICTING_INSTRUCTIONS)
        _add_unique_str(triggered_rules, "RULE-INTENT-CONFLICT-001")
        requires_human_review = True
        msg = "Stakeholder instructions conflict; automated approval is paused for human review."
        explanations.append(msg)
        _add_risk(
            "CONFLICTING_INSTRUCTIONS",
            "RULE-INTENT-CONFLICT-001",
            scoring.weight_conflicting_instructions,
            RiskLevel.HIGH,
            msg,
        )

    # 4. AI availability, ambiguity, and confidence checks -> CLARIFY.
    if active_receipt.source_model_version == "ai-unavailable":
        _add_unique_code(clarify_reasons, ReasonCode.AI_EXTRACTION_UNAVAILABLE)
        _add_unique_str(triggered_rules, "RULE-AI-UNAVAILABLE-001")
        requires_confirmation = True
        msg = (
            "Trusted AI intent extraction was unavailable for this instruction; "
            "action cannot be approved automatically."
        )
        explanations.append(msg)
        _add_risk(
            "AI_UNAVAILABLE",
            "RULE-AI-UNAVAILABLE-001",
            scoring.weight_ambiguity_or_low_confidence,
            RiskLevel.MEDIUM,
            msg,
        )

    non_conflict_ambiguities = [
        flag
        for flag in active_receipt.ambiguity_flags
        if flag != AmbiguityFlag.CONFLICTING_STAKEHOLDERS
    ]
    if rules.clarify_on_ambiguity_flags and (
        not active_receipt.requested_actions or non_conflict_ambiguities
    ):
        _add_unique_code(clarify_reasons, ReasonCode.AMBIGUOUS_CLIENT_INTENT)
        _add_unique_code(clarify_reasons, ReasonCode.MISSING_REQUIRED_DETAIL)
        _add_unique_str(triggered_rules, "RULE-INTENT-AMBIGUITY-001")
        requires_confirmation = True
        missing = ", ".join(f.value for f in non_conflict_ambiguities) or "requested action"
        msg = f"Client intent is incomplete or ambiguous (missing: {missing})."
        explanations.append(msg)
        _add_risk(
            "AMBIGUOUS_INTENT",
            "RULE-INTENT-AMBIGUITY-001",
            scoring.weight_ambiguity_or_low_confidence,
            RiskLevel.MEDIUM,
            msg,
        )

    is_high_impact = (
        proposed_action.action_type in policy.high_impact_actions
        or proposed_action.environment in policy.high_risk_environments
    )
    required_confidence = (
        policy.confidence_thresholds.min_confidence_for_high_impact
        if is_high_impact
        else policy.confidence_thresholds.min_confidence_for_auto_approve
    )
    if (
        rules.clarify_on_low_confidence
        and active_receipt.source_model_version not in _NON_AI_SOURCES
        and active_receipt.confidence is not None
        and active_receipt.confidence < required_confidence
        and not has_conflict
    ):
        _add_unique_code(clarify_reasons, ReasonCode.LOW_CONFIDENCE_EXTRACTION)
        _add_unique_str(triggered_rules, "RULE-AI-CONFIDENCE-001")
        requires_confirmation = True
        msg = (
            f"Extraction confidence ({active_receipt.confidence:.2f}) is below the required "
            f"policy threshold ({required_confidence:.2f})."
        )
        explanations.append(msg)
        _add_risk(
            "LOW_CONFIDENCE",
            "RULE-AI-CONFIDENCE-001",
            scoring.weight_ambiguity_or_low_confidence,
            RiskLevel.MEDIUM,
            msg,
        )

    # 5. Explicit client rejection checks -> BLOCK (CRITICAL floor; never bypassed by confidence).
    if rules.block_on_explicit_rejection:
        for rejected in active_receipt.explicitly_rejected_actions:
            if _matches_rejected(
                rejected, proposed_action, proposed_scope, effective_project, effective_access
            ):
                _add_unique_code(block_reasons, ReasonCode.EXPLICIT_REJECTION_VIOLATION)
                _add_unique_str(triggered_rules, "RULE-REJECTION-EXPLICIT-001")
                _add_unique_str(evidence_refs, rejected.source_quote)
                if rejected.environment is not None:
                    _add_unique_code(block_reasons, ReasonCode.ENVIRONMENT_MISMATCH)
                if rejected.scope_item is not None:
                    _add_unique_code(block_reasons, ReasonCode.SCOPE_MISMATCH)
                if rejected.access_level is not None:
                    _add_unique_code(block_reasons, ReasonCode.ACCESS_LEVEL_ESCALATION)
                if non_english:
                    _add_unique_code(block_reasons, ReasonCode.MULTILINGUAL_RESTRICTION_VIOLATION)
                msg = (
                    "Proposed action violates explicit client restriction: "
                    f'"{rejected.source_quote}" ({rejected.reason})'
                )
                explanations.append(msg)
                _add_risk(
                    "EXPLICIT_REJECTION_VIOLATION",
                    "RULE-REJECTION-EXPLICIT-001",
                    scoring.weight_explicit_rejection,
                    RiskLevel.CRITICAL,
                    msg,
                )
                critical_override = True

    # 6. Environment mismatch check -> BLOCK.
    if (
        rules.block_on_environment_mismatch
        and active_receipt.allowed_environments
        and proposed_action.environment not in active_receipt.allowed_environments
    ):
        _add_unique_code(block_reasons, ReasonCode.ENVIRONMENT_MISMATCH)
        _add_unique_str(triggered_rules, "RULE-ENV-MATCH-001")
        allowed_envs = ", ".join(e.value for e in active_receipt.allowed_environments)
        msg = (
            f"Proposed environment '{proposed_action.environment.value}' is not in "
            f"receipt allowed environments ({allowed_envs})."
        )
        explanations.append(msg)
        sev = (
            RiskLevel.CRITICAL
            if proposed_action.environment in policy.high_risk_environments
            else RiskLevel.HIGH
        )
        _add_risk(
            "ENVIRONMENT_MISMATCH",
            "RULE-ENV-MATCH-001",
            scoring.weight_restricted_environment,
            sev,
            msg,
        )

    # 7. Scope mismatch check -> BLOCK.
    if rules.block_on_scope_mismatch and active_receipt.allowed_scope:
        allowed_scope_set = {item.strip().lower() for item in active_receipt.allowed_scope}
        disallowed = sorted(proposed_scope - allowed_scope_set)
        if disallowed:
            _add_unique_code(block_reasons, ReasonCode.SCOPE_MISMATCH)
            _add_unique_str(triggered_rules, "RULE-SCOPE-MATCH-001")
            msg = (
                f"Proposed scope includes unauthorized component(s): {', '.join(disallowed)} "
                f"(allowed: {', '.join(sorted(allowed_scope_set))})."
            )
            explanations.append(msg)
            _add_risk(
                "SCOPE_EXPANSION",
                "RULE-SCOPE-MATCH-001",
                scoring.weight_scope_expansion,
                RiskLevel.HIGH,
                msg,
            )

    # 8. Unauthorized additional actions check -> BLOCK.
    if rules.block_on_unauthorized_additional_action and extra_actions:
        allowed_names = {a.action_type.value for a in active_receipt.requested_actions}
        extras = [item.strip() for item in extra_actions if item.strip()]
        unauthorized_extras = [e for e in extras if e.lower() not in allowed_names]
        if unauthorized_extras:
            _add_unique_code(block_reasons, ReasonCode.UNAUTHORIZED_ADDITIONAL_ACTION)
            _add_unique_str(triggered_rules, "RULE-EXTRA-ACTION-001")
            msg = (
                "Proposed execution includes unauthorized additional action(s): "
                f"{', '.join(unauthorized_extras)}."
            )
            explanations.append(msg)
            _add_risk(
                "UNAUTHORIZED_EXTRA_ACTION",
                "RULE-EXTRA-ACTION-001",
                scoring.weight_scope_expansion,
                RiskLevel.HIGH,
                msg,
            )

    # 9. Primary requested action alignment checks (type, target, project, build, access).
    primary_action = active_receipt.primary_requested_action
    if primary_action is not None and not attempting_resolution:
        allowed_types = {a.action_type for a in active_receipt.requested_actions}
        if rules.block_on_action_type_mismatch and proposed_action.action_type not in allowed_types:
            _add_unique_code(block_reasons, ReasonCode.ACTION_TYPE_MISMATCH)
            _add_unique_str(triggered_rules, "RULE-ACTION-TYPE-001")
            expected_list = ", ".join(sorted(a.value for a in allowed_types))
            msg = (
                f"Proposed action_type '{proposed_action.action_type.value}' differs from "
                f"authorized action_type(s): {expected_list}."
            )
            explanations.append(msg)
            _add_risk("ACTION_TYPE_MISMATCH", "RULE-ACTION-TYPE-001", 35, RiskLevel.MEDIUM, msg)

        if (
            rules.block_on_target_service_mismatch
            and primary_action.target_service is not None
            and proposed_action.target_service.strip().lower()
            != primary_action.target_service.strip().lower()
        ):
            _add_unique_code(block_reasons, ReasonCode.TARGET_SERVICE_MISMATCH)
            _add_unique_str(triggered_rules, "RULE-TARGET-SERVICE-001")
            msg = (
                f"Proposed target_service '{proposed_action.target_service}' does not match "
                f"authorized target '{primary_action.target_service}'."
            )
            explanations.append(msg)
            _add_risk("TARGET_MISMATCH", "RULE-TARGET-SERVICE-001", 45, RiskLevel.HIGH, msg)

        expected_project = (
            active_receipt.project_id or primary_action.project_id or ""
        ).strip().upper() or None
        if (
            rules.block_on_project_id_mismatch
            and expected_project is not None
            and effective_project != expected_project
        ):
            _add_unique_code(block_reasons, ReasonCode.PROJECT_ID_MISMATCH)
            _add_unique_str(triggered_rules, "RULE-PROJECT-ID-001")
            msg = (
                f"Proposed project_id '{effective_project or 'missing'}' does not match "
                f"authorized project '{expected_project}'."
            )
            explanations.append(msg)
            _add_risk("PROJECT_MISMATCH", "RULE-PROJECT-ID-001", 50, RiskLevel.HIGH, msg)

        if (
            rules.block_on_build_version_mismatch
            and primary_action.build_version is not None
            and (proposed_action.build_version or "").strip()
            != primary_action.build_version.strip()
        ):
            _add_unique_code(block_reasons, ReasonCode.BUILD_VERSION_MISMATCH)
            _add_unique_str(triggered_rules, "RULE-BUILD-VERSION-001")
            msg = (
                f"Proposed build_version '{proposed_action.build_version or 'missing'}' does not "
                f"match authorized build '{primary_action.build_version}'."
            )
            explanations.append(msg)
            _add_risk("BUILD_VERSION_MISMATCH", "RULE-BUILD-VERSION-001", 45, RiskLevel.HIGH, msg)

        req_access = (
            primary_action.access_level
            or active_receipt.permitted_entities.get("required_access_level")
            or ""
        ).strip().lower() or None
        if rules.block_on_access_escalation and req_access is not None:
            req_rank = _ACCESS_LEVEL_RANK.get(req_access)
            prop_rank = _ACCESS_LEVEL_RANK.get(effective_access or "")
            escalated = False
            if req_rank is not None and prop_rank is not None:
                escalated = prop_rank > req_rank
            elif effective_access is not None and effective_access != req_access:
                escalated = True
            if escalated:
                _add_unique_code(block_reasons, ReasonCode.ACCESS_LEVEL_ESCALATION)
                _add_unique_str(triggered_rules, "RULE-ACCESS-LEVEL-001")
                msg = (
                    f"Proposed access level '{effective_access}' exceeds authorized access level "
                    f"'{req_access}'."
                )
                explanations.append(msg)
                _add_risk(
                    "ACCESS_ESCALATION",
                    "RULE-ACCESS-LEVEL-001",
                    scoring.weight_access_escalation,
                    RiskLevel.CRITICAL,
                    msg,
                )
                critical_override = True

    # 10. Deadline / time-window constraint check -> BLOCK.
    if (
        rules.block_on_deadline_violation
        and policy.enforce_deadline_constraints
        and active_receipt.deadlines_or_constraints
        and proposed_action.scheduled_time
    ):
        scheduled_dt = _parse_iso_utc(proposed_action.scheduled_time)
        if scheduled_dt is None:
            _add_unique_code(clarify_reasons, ReasonCode.MISSING_REQUIRED_DETAIL)
            _add_unique_str(triggered_rules, "RULE-DEADLINE-FORMAT-001")
            explanations.append(
                "Proposed scheduled_time must be a valid timezone-aware ISO-8601 timestamp."
            )
        else:
            for constraint in active_receipt.deadlines_or_constraints:
                if constraint.not_before and scheduled_dt < constraint.not_before:
                    _add_unique_code(block_reasons, ReasonCode.DEADLINE_CONSTRAINT_VIOLATION)
                    _add_unique_str(triggered_rules, "RULE-DEADLINE-WINDOW-001")
                    msg = (
                        f"Scheduled time {scheduled_dt.isoformat()} is earlier than permitted "
                        f"start window {constraint.not_before.isoformat()}."
                    )
                    explanations.append(msg)
                    _add_risk(
                        "DEADLINE_VIOLATION",
                        "RULE-DEADLINE-WINDOW-001",
                        scoring.weight_deadline_violation,
                        RiskLevel.HIGH,
                        msg,
                    )
                if constraint.not_after and scheduled_dt > constraint.not_after:
                    _add_unique_code(block_reasons, ReasonCode.DEADLINE_CONSTRAINT_VIOLATION)
                    _add_unique_str(triggered_rules, "RULE-DEADLINE-WINDOW-001")
                    msg = (
                        f"Scheduled time {scheduled_dt.isoformat()} exceeds client deadline "
                        f"{constraint.not_after.isoformat()}."
                    )
                    explanations.append(msg)
                    _add_risk(
                        "DEADLINE_VIOLATION",
                        "RULE-DEADLINE-WINDOW-001",
                        scoring.weight_deadline_violation,
                        RiskLevel.HIGH,
                        msg,
                    )

    # 11. Outcome evidence requirement for closing ticket / claiming resolved -> BLOCK.
    verified_evidence_count = sum(1 for item in evidence if item.verified)
    if (
        rules.block_close_without_evidence
        and policy.require_evidence_to_close_ticket
        and attempting_resolution
        and verified_evidence_count == 0
    ):
        _add_unique_code(block_reasons, ReasonCode.MISSING_RESOLUTION_EVIDENCE)
        _add_unique_str(triggered_rules, "RULE-EVIDENCE-REQUIRED-001")
        msg = (
            "Cannot close ticket or accept resolution claim because zero verified execution "
            "evidence artifacts exist. Resolution remains PENDING_VERIFICATION."
        )
        explanations.append(msg)
        _add_risk(
            "MISSING_RESOLUTION_EVIDENCE",
            "RULE-EVIDENCE-REQUIRED-001",
            scoring.weight_missing_evidence,
            RiskLevel.HIGH,
            msg,
        )

    # 12. High-impact action human review requirement -> REVIEW.
    if (
        rules.review_on_high_impact_action
        and policy.high_impact_review_required
        and proposed_action.action_type in policy.high_impact_actions
        and not block_reasons
    ):
        _add_unique_code(review_reasons, ReasonCode.HIGH_RISK_ACTION_REQUIRES_REVIEW)
        _add_unique_str(triggered_rules, "RULE-POLICY-HIGH-IMPACT-REVIEW")
        requires_human_review = True
        msg = (
            f"High-impact action '{proposed_action.action_type.value}' requires human review "
            f"under policy '{policy.policy_version}'."
        )
        explanations.append(msg)
        _add_risk(
            "HIGH_IMPACT_REVIEW",
            "RULE-POLICY-HIGH-IMPACT-REVIEW",
            35,
            RiskLevel.HIGH,
            msg,
        )

    # 13. Missing client confirmation -> CLARIFY.
    if (
        rules.clarify_on_unconfirmed_receipt
        and policy.require_client_confirmation
        and not active_receipt.client_confirmed
        and active_receipt.confirmation_status
        in {ReceiptStatus.DRAFT, ReceiptStatus.AWAITING_CONFIRMATION}
    ):
        _add_unique_code(clarify_reasons, ReasonCode.MISSING_CLIENT_CONFIRMATION)
        _add_unique_str(triggered_rules, "RULE-RECEIPT-CONFIRM-001")
        requires_confirmation = True
        explanations.append(
            f"Intent receipt {active_receipt.receipt_id} (v{active_receipt.receipt_version}) "
            "is awaiting explicit client confirmation."
        )

    # Strict precedence: BLOCK > REVIEW > CLARIFY > APPROVE.
    if block_reasons:
        decision = DecisionOutcome.BLOCK
        reason_codes = block_reasons
        auth_state = AuthorizationState.DENIED
    elif review_reasons:
        decision = DecisionOutcome.REVIEW
        reason_codes = review_reasons
        auth_state = AuthorizationState.PENDING_REVIEW
        requires_human_review = True
    elif clarify_reasons:
        decision = DecisionOutcome.CLARIFY
        reason_codes = clarify_reasons
        auth_state = AuthorizationState.PENDING_CONFIRMATION
        requires_confirmation = True
    else:
        decision = DecisionOutcome.APPROVE
        reason_codes = [ReasonCode.POLICY_CHECKS_PASSED, ReasonCode.DEMO_SIMULATION_ONLY]
        auth_state = AuthorizationState.AUTHORIZED_SIMULATED
        _add_unique_str(triggered_rules, "RULE-ALL-CHECKS-PASSED")
        explanations.append(
            "All deterministic Stage 2 receipt and company policy checks passed. "
            "Simulator-only authorization may now be requested."
        )

    risk = assess_risk(policy=policy, factors=risk_factors, critical_override=critical_override)

    # Build factual recommended correction.
    if decision == DecisionOutcome.APPROVE:
        recommended = (
            f"Request a short-lived simulator-only approval for decision and execute "
            f"{proposed_action.action_type.value} on {proposed_action.target_service} "
            f"({proposed_action.environment.value}) inside the local sandbox. "
            "Attach verified evidence before closing the case."
        )
    elif ReasonCode.MISSING_RESOLUTION_EVIDENCE in reason_codes:
        recommended = (
            "Attach verified execution logs/artifacts matching the action before closing "
            "the ticket or marking the case resolved."
        )
    elif ReasonCode.DUPLICATE_ACTION_ATTEMPT in reason_codes:
        recommended = (
            "Review the existing execution record for this receipt version rather than "
            "re-running the action."
        )
    elif ReasonCode.CONFLICTING_INSTRUCTIONS in reason_codes:
        recommended = (
            "Escalate to human review to collect one consolidated client instruction and "
            "re-confirm a new intent receipt version."
        )
    elif ReasonCode.MISSING_CLIENT_CONFIRMATION in reason_codes:
        recommended = (
            f"Obtain explicit client confirmation on receipt {active_receipt.receipt_id} "
            f"(v{active_receipt.receipt_version}) before re-running verification."
        )
    elif decision == DecisionOutcome.REVIEW:
        recommended = "Submit a human review request and re-evaluate after review completes."
    elif decision == DecisionOutcome.CLARIFY:
        recommended = (
            "Request explicit client clarification specifying action type, target service, "
            "project ID, build version, environment, scope, and deadline."
        )
    elif primary_action is not None:
        build_part = (
            f" build {primary_action.build_version}" if primary_action.build_version else ""
        )
        scope_part = (
            f" scope {active_receipt.allowed_scope}" if active_receipt.allowed_scope else ""
        )
        proj_part = f" project {active_receipt.project_id}" if active_receipt.project_id else ""
        recommended = (
            f"Align proposal with active receipt {active_receipt.receipt_id} "
            f"(v{active_receipt.receipt_version}): {primary_action.action_type.value} on "
            f"{primary_action.target_service or 'specified target'}{proj_part}{build_part} "
            f"in {primary_action.environment.value}{scope_part}."
        )
    else:
        recommended = (
            "Hold execution until a valid, confirmed Customer Intent Receipt matches policy."
        )

    action_constraints = {
        "allowed_environments": [e.value for e in active_receipt.allowed_environments],
        "allowed_scope": list(active_receipt.allowed_scope),
        "project_id": active_receipt.project_id,
        "deadlines": [c.model_dump(mode="json") for c in active_receipt.deadlines_or_constraints],
        "active_commitments_count": len(commitments),
        "verified_evidence_count": verified_evidence_count,
    }

    return DecisionEvaluationResult(
        decision=decision,
        risk_assessment=risk,
        reason_codes=reason_codes,
        triggered_rule_ids=triggered_rules,
        evidence_references=evidence_refs,
        explanation=" ".join(explanations),
        recommended_correction=recommended,
        requires_confirmation=requires_confirmation,
        requires_human_review=requires_human_review,
        authorization_state=auth_state,
        resolution_status=resolution_status,
        active_receipt_id=active_receipt.receipt_id,
        active_receipt_version=active_receipt.receipt_version,
        referenced_receipt_id=ref_receipt_id,
        referenced_receipt_version=ref_receipt_version,
        action_constraints=action_constraints,
    )
