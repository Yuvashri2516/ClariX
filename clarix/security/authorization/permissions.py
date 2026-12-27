"""Explicit RBAC permission matrix and tenant/object authorization guards."""

from __future__ import annotations

from enum import StrEnum

from clarix.core.enums import UserRole
from clarix.core.exceptions import AuthorizationError
from clarix.security.authentication.context import ActorContext


class Permission(StrEnum):
    """Fine-grained server-side permissions enforced by both REST APIs and SDK."""

    RECEIPT_CREATE = "receipt:create"
    RECEIPT_READ_OWN = "receipt:read_own"
    RECEIPT_READ_COMPANY = "receipt:read_company"
    RECEIPT_CONFIRM_OWN = "receipt:confirm_own"
    RECEIPT_CORRECT_OWN = "receipt:correct_own"
    RECEIPT_CANCEL_OWN = "receipt:cancel_own"

    DECISION_VERIFY = "decision:verify"
    DECISION_READ_OWN = "decision:read_own"
    DECISION_READ_COMPANY = "decision:read_company"
    DECISION_SNAPSHOT_READ = "decision:snapshot_read"

    APPROVAL_CREATE = "approval:create"
    APPROVAL_READ_COMPANY = "approval:read_company"
    APPROVAL_REVOKE = "approval:revoke"

    SANDBOX_EXECUTE = "sandbox:execute"

    REVIEW_CREATE = "review:create"
    REVIEW_READ_OWN = "review:read_own"
    REVIEW_READ_COMPANY = "review:read_company"
    REVIEW_RESOLVE = "review:resolve"

    POLICY_READ_COMPANY = "policy:read_company"
    AUDIT_READ_COMPANY = "audit:read_company"


PERMISSION_MATRIX: dict[UserRole, frozenset[Permission]] = {
    UserRole.CLIENT: frozenset(
        {
            Permission.RECEIPT_CREATE,
            Permission.RECEIPT_READ_OWN,
            Permission.RECEIPT_CONFIRM_OWN,
            Permission.RECEIPT_CORRECT_OWN,
            Permission.RECEIPT_CANCEL_OWN,
            Permission.DECISION_READ_OWN,
            Permission.REVIEW_READ_OWN,
        }
    ),
    UserRole.SUPPORT_AGENT: frozenset(
        {
            Permission.RECEIPT_CREATE,
            Permission.RECEIPT_READ_COMPANY,
            Permission.DECISION_VERIFY,
            Permission.DECISION_READ_COMPANY,
            Permission.DECISION_SNAPSHOT_READ,
            Permission.APPROVAL_CREATE,
            Permission.APPROVAL_READ_COMPANY,
            Permission.SANDBOX_EXECUTE,
            Permission.REVIEW_CREATE,
            Permission.REVIEW_READ_COMPANY,
        }
    ),
    UserRole.REVIEWER: frozenset(
        {
            Permission.RECEIPT_READ_COMPANY,
            Permission.DECISION_VERIFY,
            Permission.DECISION_READ_COMPANY,
            Permission.DECISION_SNAPSHOT_READ,
            Permission.APPROVAL_READ_COMPANY,
            Permission.APPROVAL_REVOKE,
            Permission.REVIEW_CREATE,
            Permission.REVIEW_READ_COMPANY,
            Permission.REVIEW_RESOLVE,
        }
    ),
    UserRole.COMPANY_ADMIN: frozenset(
        {
            Permission.RECEIPT_READ_COMPANY,
            Permission.DECISION_VERIFY,
            Permission.DECISION_READ_COMPANY,
            Permission.DECISION_SNAPSHOT_READ,
            Permission.APPROVAL_READ_COMPANY,
            Permission.APPROVAL_REVOKE,
            Permission.REVIEW_CREATE,
            Permission.REVIEW_READ_COMPANY,
            Permission.POLICY_READ_COMPANY,
            Permission.AUDIT_READ_COMPANY,
        }
    ),
}

SEPARATION_OF_DUTIES_INVARIANTS: tuple[str, ...] = (
    "Only the owning CLIENT may confirm, correct, or cancel their Customer Intent Receipt.",
    "No role (including Company Admin or Reviewer) may silently override an explicit "
    "client rejection.",
    "No role may bypass mandatory company policy checks.",
    "Support Agents cannot resolve human review escalations.",
    "Approval tokens are bound to tenant, case, receipt version, policy version, and parameters.",
    "Cross-company access is denied at the service and repository layers.",
)


def list_role_permissions(role: UserRole) -> list[str]:
    return sorted(perm.value for perm in PERMISSION_MATRIX.get(role, frozenset()))


def export_permission_matrix() -> dict[str, list[str]]:
    return {role.value: list_role_permissions(role) for role in UserRole}


def has_permission(actor: ActorContext, permission: Permission) -> bool:
    return permission in PERMISSION_MATRIX.get(actor.role, frozenset())


def require_permission(actor: ActorContext, permission: Permission) -> None:
    """Enforce server-side role permission check."""
    if not has_permission(actor, permission):
        raise AuthorizationError(
            f"Role '{actor.role.value}' does not hold permission '{permission.value}'.",
            error_code="PERMISSION_DENIED",
        )


def require_any_permission(actor: ActorContext, *permissions: Permission) -> None:
    if not any(has_permission(actor, perm) for perm in permissions):
        allowed = ", ".join(p.value for p in permissions)
        raise AuthorizationError(
            f"Role '{actor.role.value}' lacks required permission ({allowed}).",
            error_code="PERMISSION_DENIED",
        )


def require_same_company(actor: ActorContext, resource_company_id: str) -> None:
    """Enforce strict multi-tenant company isolation."""
    if actor.company_id != resource_company_id:
        raise AuthorizationError(
            "Cross-company access is prohibited.",
            error_code="CROSS_TENANT_ACCESS_DENIED",
        )


def require_client_owner(actor: ActorContext, owner_client_id: str, action_label: str) -> None:
    """Enforce that only the owning CLIENT may confirm, correct, or cancel their receipt."""
    if actor.role != UserRole.CLIENT or actor.user_id != owner_client_id:
        raise AuthorizationError(
            f"Only the owning client may {action_label} this intent receipt.",
            error_code="CLIENT_CONFIRMATION_ONLY",
        )
