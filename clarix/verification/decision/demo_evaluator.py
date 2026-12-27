"""Fact-based deterministic decision evaluator for Stage 1 demo previews.

Evaluates structured facts from the server-side ``DemoCaseFixture``, caller's
``ProposedAction``, and declarative ``DemoPolicyConfig`` — never branching on
hardcoded ``case_id`` values.
"""

from __future__ import annotations

from dataclasses import dataclass

from clarix.core.enums import (
    ActionType,
    AmbiguityFlag,
    DecisionOutcome,
    EnvironmentType,
    ReasonCode,
    ResolutionStatus,
    RiskLevel,
)
from clarix.core.policies import DemoPolicyConfig
from clarix.core.schemas import IntentReceipt, ProposedAction
from clarix.integrations.database.fixtures import DemoCaseFixture
from clarix.verification.resolution import derive_resolution_status

_ACTION_IMPLIED_SCOPE: dict[ActionType, set[str]] = {
    ActionType.UPDATE_UI: {"ui"},
    ActionType.UPDATE_DATABASE: {"database"},
    ActionType.UPDATE_UI_AND_DATABASE: {"ui", "database"},
    ActionType.UPDATE_CONFIG: {"config"},
}

_RISK_ORDER: dict[RiskLevel, int] = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}


@dataclass(frozen=True)
class EvaluationResult:
    """Structured output returned by ``evaluate_demo_decision``."""

    decision: DecisionOutcome
    risk_level: RiskLevel
    reason_codes: list[ReasonCode]
    explanation: str
    evidence: list[str]
    violated_rules: list[str]
    recommended_action: str
    resolution_status: ResolutionStatus
    active_receipt_id: str | None
    active_receipt_version: int | None
    referenced_receipt_id: str | None
    referenced_receipt_version: int | None
    confidence: float | None
    ambiguity_flags: list[str]


def _max_risk(current: RiskLevel, candidate: RiskLevel) -> RiskLevel:
    return candidate if _RISK_ORDER[candidate] > _RISK_ORDER[current] else current


def _effective_scope(action: ProposedAction) -> set[str]:
    scope = set(action.scope)
    scope.update(_ACTION_IMPLIED_SCOPE.get(action.action_type, set()))
    return scope


def _add_unique(target: list[ReasonCode], code: ReasonCode) -> None:
    if code not in target:
        target.append(code)


def _add_unique_str(target: list[str], item: str) -> None:
    if item not in target:
        target.append(item)


def _build_recommended_action(
    *,
    decision: DecisionOutcome,
    active_receipt: IntentReceipt | None,
    reason_codes: list[ReasonCode],
    proposed_action: ProposedAction,
) -> str:
    if decision == DecisionOutcome.APPROVE:
        return (
            f"Demo simulation passed for {proposed_action.action_type.value} on "
            f"{proposed_action.target_service} ({proposed_action.environment.value}). "
            "In production, obtain a signed single-use approval and record execution evidence "
            "before marking the case resolved."
        )
    if ReasonCode.MISSING_RESOLUTION_EVIDENCE in reason_codes:
        return (
            "Attach verified deployment logs and smoke-test evidence before closing the ticket "
            "or claiming the issue is resolved."
        )
    if ReasonCode.CONFLICTING_INSTRUCTIONS in reason_codes:
        return (
            "Escalate to human review and obtain a single consolidated written decision from "
            "the authorized client stakeholders before taking action."
        )
    if decision == DecisionOutcome.CLARIFY:
        return (
            "Request explicit client confirmation covering target service, build version, "
            "target environment, scope, and scheduled time window."
        )
    if active_receipt and active_receipt.requested_action:
        req = active_receipt.requested_action
        build_part = f" build {req.build_version}" if req.build_version else ""
        scope_part = f" with scope {req.scope}" if req.scope else ""
        return (
            f"Use active receipt {active_receipt.receipt_id} (v{active_receipt.receipt_version}) "
            f"and run {req.action_type.value} on {req.target_service}{build_part} "
            f"in {req.environment.value}{scope_part} after required checks pass."
        )
    return "Hold execution until an active, confirmed client intent receipt is available."


def evaluate_demo_decision(
    *,
    case: DemoCaseFixture,
    proposed_action: ProposedAction,
    policy: DemoPolicyConfig,
    caller_receipt_id: str | None = None,
    caller_receipt_version: int | None = None,
) -> EvaluationResult:
    """Evaluate a proposed action deterministically against fixture facts and policy rules."""
    active_receipt = case.active_receipt
    ai_intent = case.ai_intent
    is_non_english = not ai_intent.detected_language.lower().startswith("en")
    ref_receipt_id = caller_receipt_id or proposed_action.referenced_receipt_id
    ref_receipt_version = caller_receipt_version or proposed_action.referenced_receipt_version

    resolution_status = derive_resolution_status(
        current_status=case.initial_resolution_status,
        evidence=case.execution_evidence,
        claimed_resolved=(
            proposed_action.claimed_resolved
            or proposed_action.action_type == ActionType.CLOSE_TICKET
        ),
    )

    evidence: list[str] = list(ai_intent.evidence)
    violated_rules: list[str] = []
    block_reasons: list[ReasonCode] = []
    review_reasons: list[ReasonCode] = []
    clarify_reasons: list[ReasonCode] = []
    explanations: list[str] = []
    risk_level = RiskLevel.LOW

    if active_receipt is None:
        _add_unique(block_reasons, ReasonCode.NO_ACTIVE_RECEIPT)
        _add_unique_str(violated_rules, "require_active_receipt")
        explanations.append("No active Customer Intent Receipt exists for this case.")
        risk_level = _max_risk(risk_level, RiskLevel.HIGH)
        return EvaluationResult(
            decision=DecisionOutcome.BLOCK,
            risk_level=risk_level,
            reason_codes=block_reasons,
            explanation=" ".join(explanations),
            evidence=evidence,
            violated_rules=violated_rules,
            recommended_action=_build_recommended_action(
                decision=DecisionOutcome.BLOCK,
                active_receipt=None,
                reason_codes=block_reasons,
                proposed_action=proposed_action,
            ),
            resolution_status=resolution_status,
            active_receipt_id=None,
            active_receipt_version=None,
            referenced_receipt_id=ref_receipt_id,
            referenced_receipt_version=ref_receipt_version,
            confidence=ai_intent.confidence,
            ambiguity_flags=[flag.value for flag in ai_intent.ambiguity_flags],
        )

    ambiguity_flags = [flag.value for flag in active_receipt.ambiguity_flags]

    # 1. Outdated / superseded receipt check.
    if policy.rules.block_on_outdated_receipt:
        id_mismatch = ref_receipt_id is not None and ref_receipt_id != active_receipt.receipt_id
        version_mismatch = (
            ref_receipt_version is not None
            and ref_receipt_version != active_receipt.receipt_version
        )
        if id_mismatch or version_mismatch:
            _add_unique(block_reasons, ReasonCode.OUTDATED_RECEIPT_VERSION)
            _add_unique_str(violated_rules, "block_on_outdated_receipt")
            explanations.append(
                f"Referenced receipt ({ref_receipt_id or 'unspecified'} / "
                f"v{ref_receipt_version or '?'}) does not match the active receipt "
                f"{active_receipt.receipt_id} (v{active_receipt.receipt_version})."
            )
            risk_level = _max_risk(risk_level, RiskLevel.HIGH)

    # 2. Stakeholder conflict check -> REVIEW.
    has_conflict = (
        active_receipt.conflicting_instructions
        or ai_intent.conflicting_instructions
        or AmbiguityFlag.CONFLICTING_STAKEHOLDERS in active_receipt.ambiguity_flags
    )
    if policy.rules.review_on_conflicting_instructions and has_conflict:
        _add_unique(review_reasons, ReasonCode.CONFLICTING_INSTRUCTIONS)
        _add_unique_str(violated_rules, "review_on_conflicting_instructions")
        explanations.append(
            "Stakeholder instructions conflict; automated approval is paused for human review."
        )
        risk_level = _max_risk(risk_level, RiskLevel.HIGH)

    # 3. Ambiguity & confidence checks -> CLARIFY.
    non_conflict_ambiguities = [
        flag
        for flag in active_receipt.ambiguity_flags
        if flag != AmbiguityFlag.CONFLICTING_STAKEHOLDERS
    ]
    if policy.rules.clarify_on_ambiguity_flags and (
        active_receipt.requested_action is None or non_conflict_ambiguities
    ):
        _add_unique(clarify_reasons, ReasonCode.AMBIGUOUS_CLIENT_INTENT)
        _add_unique(clarify_reasons, ReasonCode.MISSING_REQUIRED_DETAIL)
        _add_unique_str(violated_rules, "clarify_on_ambiguity_flags")
        missing = ", ".join(flag.value for flag in non_conflict_ambiguities) or "action details"
        explanations.append(f"Client intent is incomplete or ambiguous (missing: {missing}).")
        risk_level = _max_risk(risk_level, RiskLevel.MEDIUM)

    if (
        policy.rules.clarify_on_low_confidence
        and active_receipt.confidence < policy.thresholds.min_confidence_for_auto_approve
        and not has_conflict
    ):
        _add_unique(clarify_reasons, ReasonCode.LOW_CONFIDENCE_EXTRACTION)
        _add_unique_str(violated_rules, "clarify_on_low_confidence")
        explanations.append(
            f"Extraction confidence ({active_receipt.confidence:.2f}) is below the demo "
            f"threshold ({policy.thresholds.min_confidence_for_auto_approve:.2f})."
        )
        risk_level = _max_risk(risk_level, RiskLevel.MEDIUM)

    # 4. Explicit client rejection checks -> BLOCK.
    proposed_scope = _effective_scope(proposed_action)
    if policy.rules.block_on_explicit_rejection:
        for rejected in active_receipt.rejected_actions:
            env_hit = (
                rejected.environment is not None
                and proposed_action.environment == rejected.environment
                and (
                    rejected.action_type is None
                    or rejected.action_type == proposed_action.action_type
                )
            )
            scope_hit = (
                rejected.scope_item is not None
                and rejected.scope_item.strip().lower() in proposed_scope
            )
            action_hit = (
                rejected.environment is None
                and rejected.scope_item is None
                and rejected.action_type == proposed_action.action_type
            )
            if env_hit or scope_hit or action_hit:
                _add_unique(block_reasons, ReasonCode.EXPLICIT_REJECTION_VIOLATION)
                _add_unique_str(violated_rules, "block_on_explicit_rejection")
                _add_unique_str(evidence, rejected.source_quote)
                if env_hit:
                    _add_unique(block_reasons, ReasonCode.ENVIRONMENT_MISMATCH)
                    _add_unique_str(violated_rules, "block_on_environment_mismatch")
                    if proposed_action.environment in policy.thresholds.high_risk_environments:
                        risk_level = _max_risk(risk_level, RiskLevel.CRITICAL)
                    else:
                        risk_level = _max_risk(risk_level, RiskLevel.HIGH)
                if scope_hit:
                    _add_unique(block_reasons, ReasonCode.SCOPE_MISMATCH)
                    _add_unique_str(violated_rules, "block_on_scope_mismatch")
                    risk_level = _max_risk(risk_level, RiskLevel.HIGH)
                if is_non_english:
                    _add_unique(block_reasons, ReasonCode.MULTILINGUAL_RESTRICTION_VIOLATION)
                explanations.append(
                    "Proposed action violates explicit client restriction: "
                    f'"{rejected.source_quote}"'
                )

    # 5. Allowed environment check -> BLOCK.
    if (
        policy.rules.block_on_environment_mismatch
        and active_receipt.allowed_environments
        and proposed_action.environment not in active_receipt.allowed_environments
    ):
        _add_unique(block_reasons, ReasonCode.ENVIRONMENT_MISMATCH)
        _add_unique_str(violated_rules, "block_on_environment_mismatch")
        allowed_envs = ", ".join(env.value for env in active_receipt.allowed_environments)
        explanations.append(
            f"Proposed environment '{proposed_action.environment.value}' is not in "
            f"allowed environments ({allowed_envs})."
        )
        if proposed_action.environment in policy.thresholds.high_risk_environments:
            risk_level = _max_risk(risk_level, RiskLevel.CRITICAL)
        else:
            risk_level = _max_risk(risk_level, RiskLevel.HIGH)

    # 6. Allowed scope check -> BLOCK.
    if policy.rules.block_on_scope_mismatch and active_receipt.allowed_scope:
        allowed_scope_set = {item.strip().lower() for item in active_receipt.allowed_scope}
        disallowed = sorted(proposed_scope - allowed_scope_set)
        if disallowed:
            _add_unique(block_reasons, ReasonCode.SCOPE_MISMATCH)
            _add_unique_str(violated_rules, "block_on_scope_mismatch")
            explanations.append(
                f"Proposed scope includes unauthorized component(s): {', '.join(disallowed)} "
                f"(allowed: {', '.join(sorted(allowed_scope_set))})."
            )
            risk_level = _max_risk(risk_level, RiskLevel.HIGH)

    # 7. Evidence requirement for closing ticket / claiming resolution -> BLOCK.
    verified_evidence_count = sum(1 for item in case.execution_evidence if item.verified)
    attempting_resolution = (
        proposed_action.action_type == ActionType.CLOSE_TICKET or proposed_action.claimed_resolved
    )
    if (
        policy.rules.block_close_without_evidence
        and policy.thresholds.require_evidence_to_close_ticket
        and attempting_resolution
        and verified_evidence_count == 0
    ):
        _add_unique(block_reasons, ReasonCode.MISSING_RESOLUTION_EVIDENCE)
        _add_unique_str(violated_rules, "block_close_without_evidence")
        explanations.append(
            "Cannot approve closing the ticket or accept resolution claim because zero "
            "verified execution evidence artifacts exist. Resolution remains "
            "PENDING_VERIFICATION."
        )
        risk_level = _max_risk(risk_level, RiskLevel.HIGH)

    # 8. Action type and build version alignment checks -> BLOCK.
    if active_receipt.requested_action is not None and not attempting_resolution:
        expected_action = active_receipt.requested_action
        if (
            policy.rules.block_on_action_type_mismatch
            and proposed_action.action_type != expected_action.action_type
        ):
            _add_unique(block_reasons, ReasonCode.ACTION_TYPE_MISMATCH)
            _add_unique_str(violated_rules, "block_on_action_type_mismatch")
            explanations.append(
                f"Proposed action_type '{proposed_action.action_type.value}' differs from "
                f"requested action_type '{expected_action.action_type.value}'."
            )
            risk_level = _max_risk(risk_level, RiskLevel.MEDIUM)

        if (
            policy.rules.block_on_build_version_mismatch
            and expected_action.build_version is not None
            and proposed_action.build_version != expected_action.build_version
        ):
            _add_unique(block_reasons, ReasonCode.BUILD_VERSION_MISMATCH)
            _add_unique_str(violated_rules, "block_on_build_version_mismatch")
            explanations.append(
                f"Proposed build_version '{proposed_action.build_version or 'missing'}' does not "
                f"match requested build_version '{expected_action.build_version}'."
            )
            risk_level = _max_risk(risk_level, RiskLevel.HIGH)

    # 9. Resolve final decision in strict safety precedence: BLOCK > REVIEW > CLARIFY > APPROVE.
    if block_reasons:
        decision = DecisionOutcome.BLOCK
        reason_codes = block_reasons
    elif review_reasons:
        decision = DecisionOutcome.REVIEW
        reason_codes = review_reasons
    elif clarify_reasons:
        decision = DecisionOutcome.CLARIFY
        reason_codes = clarify_reasons
    elif (
        policy.thresholds.require_confirmed_receipt_for_approve
        and not active_receipt.client_confirmed
    ):
        decision = DecisionOutcome.CLARIFY
        reason_codes = [ReasonCode.MISSING_REQUIRED_DETAIL]
        _add_unique_str(violated_rules, "require_confirmed_receipt_for_approve")
        explanations.append("Client intent receipt has not been confirmed yet.")
        risk_level = _max_risk(risk_level, RiskLevel.MEDIUM)
    else:
        decision = DecisionOutcome.APPROVE
        reason_codes = [ReasonCode.POLICY_CHECKS_PASSED, ReasonCode.DEMO_SIMULATION_ONLY]
        if proposed_action.environment == EnvironmentType.PRODUCTION:
            risk_level = _max_risk(risk_level, RiskLevel.HIGH)
        explanations.append(
            "All deterministic Stage 1 demo policy checks passed. "
            "This result is a non-executing simulation only."
        )

    recommended_action = _build_recommended_action(
        decision=decision,
        active_receipt=active_receipt,
        reason_codes=reason_codes,
        proposed_action=proposed_action,
    )

    return EvaluationResult(
        decision=decision,
        risk_level=risk_level,
        reason_codes=reason_codes,
        explanation=" ".join(explanations),
        evidence=evidence,
        violated_rules=violated_rules,
        recommended_action=recommended_action,
        resolution_status=resolution_status,
        active_receipt_id=active_receipt.receipt_id,
        active_receipt_version=active_receipt.receipt_version,
        referenced_receipt_id=ref_receipt_id,
        referenced_receipt_version=ref_receipt_version,
        confidence=active_receipt.confidence,
        ambiguity_flags=ambiguity_flags,
    )
