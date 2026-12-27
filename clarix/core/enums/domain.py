"""Typed domain enums for ClariX Stage 1 and Stage 2 contracts and verification."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """Supported RBAC roles derived strictly from server-side authentication state."""

    CLIENT = "client"
    SUPPORT_AGENT = "support_agent"
    REVIEWER = "reviewer"
    COMPANY_ADMIN = "company_admin"


class ReceiptStatus(StrEnum):
    """Controlled lifecycle states for a Customer Intent Receipt."""

    DRAFT = "DRAFT"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    SUPERSEDED = "SUPERSEDED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class AuthorizationState(StrEnum):
    """Authorization state reported alongside each verification decision."""

    NOT_AUTHORIZED = "NOT_AUTHORIZED"
    AUTHORIZED_SIMULATED = "AUTHORIZED_SIMULATED"
    PENDING_REVIEW = "PENDING_REVIEW"
    PENDING_CONFIRMATION = "PENDING_CONFIRMATION"
    DENIED = "DENIED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"
    CONSUMED = "CONSUMED"
    INVALIDATED = "INVALIDATED"


class ReviewStatus(StrEnum):
    """Controlled lifecycle states for human review and escalation records."""

    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    NEEDS_CLIENT_CONFIRMATION = "NEEDS_CLIENT_CONFIRMATION"
    APPROVED_FOR_REEVALUATION = "APPROVED_FOR_REEVALUATION"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"


class ReviewOutcome(StrEnum):
    """Recorded resolution outcomes submitted by an authorized reviewer."""

    APPROVED_FOR_REEVALUATION = "APPROVED_FOR_REEVALUATION"
    NEEDS_CLIENT_CONFIRMATION = "NEEDS_CLIENT_CONFIRMATION"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"


class SimulationExecutionStatus(StrEnum):
    """Execution status values for the isolated local simulator."""

    EXECUTED_SIMULATED = "EXECUTED_SIMULATED"
    FAILED_SIMULATED = "FAILED_SIMULATED"
    INTERRUPTED_UNCERTAIN = "INTERRUPTED_UNCERTAIN"


class DecisionOutcome(StrEnum):
    """Primary verification outcomes produced by the ClariX decision engine."""

    APPROVE = "APPROVE"
    BLOCK = "BLOCK"
    CLARIFY = "CLARIFY"
    REVIEW = "REVIEW"


class SimulatedOutcome(StrEnum):
    """Non-executing outcomes produced by isolated What-If simulations."""

    WOULD_APPROVE = "WOULD_APPROVE"
    WOULD_BLOCK = "WOULD_BLOCK"
    WOULD_CLARIFY = "WOULD_CLARIFY"
    WOULD_REVIEW = "WOULD_REVIEW"


class RiskLevel(StrEnum):
    """Risk classification for a proposed action."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ResolutionStatus(StrEnum):
    """Outcome verification status, kept strictly independent from action approval."""

    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED_RESOLVED = "VERIFIED_RESOLVED"
    DISPUTED = "DISPUTED"
    FAILED = "FAILED"


class ApprovalStatus(StrEnum):
    """Lifecycle states for action authorizations."""

    SIMULATED_ONLY = "SIMULATED_ONLY"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CONSUMED = "CONSUMED"
    REVOKED = "REVOKED"
    INVALIDATED = "INVALIDATED"


class ExecutionMode(StrEnum):
    """Execution mode flag separating demos/simulations from future live execution."""

    DEMO = "demo"
    SIMULATION = "simulation"
    PRODUCTION = "production"


class EnvironmentType(StrEnum):
    """Supported software delivery target environments."""

    DEV = "dev"
    TESTING = "testing"
    UAT = "uat"
    STAGING = "staging"
    PRODUCTION = "production"
    UNSPECIFIED = "unspecified"


class ActionType(StrEnum):
    """Supported service action types across IT, ecommerce, and food delivery scenarios."""

    DEPLOY_BUILD = "deploy_build"
    ROLLBACK_BUILD = "rollback_build"
    UPDATE_UI = "update_ui"
    UPDATE_DATABASE = "update_database"
    UPDATE_UI_AND_DATABASE = "update_ui_and_database"
    UPDATE_CONFIG = "update_config"
    UPDATE_SERVICE = "update_service"
    CLOSE_TICKET = "close_ticket"
    GRANT_ACCESS = "grant_access"
    MODIFY_SCHEMA = "modify_schema"
    UPDATE_DEADLINE = "update_deadline"
    ISSUE_REFUND = "issue_refund"
    CANCEL_ORDER = "cancel_order"


class AmbiguityFlag(StrEnum):
    """Machine-readable ambiguity flags provided by the AI/NLP layer."""

    MISSING_TARGET = "MISSING_TARGET"
    MISSING_ENVIRONMENT = "MISSING_ENVIRONMENT"
    MISSING_VERSION = "MISSING_VERSION"
    MISSING_TIME_WINDOW = "MISSING_TIME_WINDOW"
    CONFLICTING_STAKEHOLDERS = "CONFLICTING_STAKEHOLDERS"
    UNCLEAR_SCOPE = "UNCLEAR_SCOPE"
    LOW_TRANSLATION_CONFIDENCE = "LOW_TRANSLATION_CONFIDENCE"


class ReasonCode(StrEnum):
    """Machine-readable decision and resolution explanation codes."""

    POLICY_CHECKS_PASSED = "POLICY_CHECKS_PASSED"
    EXPLICIT_REJECTION_VIOLATION = "EXPLICIT_REJECTION_VIOLATION"
    ENVIRONMENT_MISMATCH = "ENVIRONMENT_MISMATCH"
    SCOPE_MISMATCH = "SCOPE_MISMATCH"
    BUILD_VERSION_MISMATCH = "BUILD_VERSION_MISMATCH"
    ACTION_TYPE_MISMATCH = "ACTION_TYPE_MISMATCH"
    TARGET_SERVICE_MISMATCH = "TARGET_SERVICE_MISMATCH"
    PROJECT_ID_MISMATCH = "PROJECT_ID_MISMATCH"
    UNAUTHORIZED_ADDITIONAL_ACTION = "UNAUTHORIZED_ADDITIONAL_ACTION"
    ACCESS_LEVEL_ESCALATION = "ACCESS_LEVEL_ESCALATION"
    OUTDATED_RECEIPT_VERSION = "OUTDATED_RECEIPT_VERSION"
    NO_ACTIVE_RECEIPT = "NO_ACTIVE_RECEIPT"
    MISSING_CLIENT_CONFIRMATION = "MISSING_CLIENT_CONFIRMATION"
    RECEIPT_EXPIRED = "RECEIPT_EXPIRED"
    RECEIPT_CANCELLED = "RECEIPT_CANCELLED"
    AMBIGUOUS_CLIENT_INTENT = "AMBIGUOUS_CLIENT_INTENT"
    MISSING_REQUIRED_DETAIL = "MISSING_REQUIRED_DETAIL"
    LOW_CONFIDENCE_EXTRACTION = "LOW_CONFIDENCE_EXTRACTION"
    AI_EXTRACTION_UNAVAILABLE = "AI_EXTRACTION_UNAVAILABLE"
    CONFLICTING_INSTRUCTIONS = "CONFLICTING_INSTRUCTIONS"
    HIGH_RISK_ACTION_REQUIRES_REVIEW = "HIGH_RISK_ACTION_REQUIRES_REVIEW"
    DEADLINE_CONSTRAINT_VIOLATION = "DEADLINE_CONSTRAINT_VIOLATION"
    POLICY_VIOLATION = "POLICY_VIOLATION"
    DISALLOWED_ACTION_TYPE = "DISALLOWED_ACTION_TYPE"
    RESTRICTED_ENVIRONMENT = "RESTRICTED_ENVIRONMENT"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    MISSING_COMPANY_POLICY = "MISSING_COMPANY_POLICY"
    INVALID_COMPANY_POLICY = "INVALID_COMPANY_POLICY"
    DUPLICATE_ACTION_ATTEMPT = "DUPLICATE_ACTION_ATTEMPT"
    APPROVAL_INVALIDATED = "APPROVAL_INVALIDATED"
    MULTILINGUAL_RESTRICTION_VIOLATION = "MULTILINGUAL_RESTRICTION_VIOLATION"
    MISSING_RESOLUTION_EVIDENCE = "MISSING_RESOLUTION_EVIDENCE"
    RESOLUTION_EVIDENCE_PRESENT_UNVERIFIED = "RESOLUTION_EVIDENCE_PRESENT_UNVERIFIED"
    DEMO_SIMULATION_ONLY = "DEMO_SIMULATION_ONLY"
    POLICY_RULE_UNAVAILABLE = "POLICY_RULE_UNAVAILABLE"
    UNAUTHORIZED_ACCESS = "UNAUTHORIZED_ACCESS"
    CROSS_TENANT_ACCESS_DENIED = "CROSS_TENANT_ACCESS_DENIED"
