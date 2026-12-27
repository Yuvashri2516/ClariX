"""Safe YAML company policy registry supporting versioned multi-tenant policies."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from clarix.core.exceptions import PolicyConfigurationError
from clarix.core.policies.company_policy import CompanyPolicyConfig


def get_default_company_policy_dir() -> Path:
    """Return the bundled ``clarix/core/policies/companies`` directory."""
    resource = resources.files("clarix.core.policies").joinpath("companies")
    return Path(str(resource))


def load_company_policy_yaml(policy_path: str | Path) -> CompanyPolicyConfig:
    """Safely parse and validate a company policy YAML file via ``yaml.safe_load``."""
    path = Path(policy_path)
    if not path.is_file():
        raise PolicyConfigurationError(
            f"Company policy file not found: {path.name}",
            error_code="MISSING_COMPANY_POLICY",
        )
    try:
        parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise PolicyConfigurationError(
            f"Invalid YAML syntax in company policy file '{path.name}'.",
            error_code="INVALID_COMPANY_POLICY",
        ) from exc

    if not isinstance(parsed, dict):
        raise PolicyConfigurationError(
            f"Company policy file '{path.name}' must contain a YAML mapping object.",
            error_code="INVALID_COMPANY_POLICY",
        )
    try:
        return CompanyPolicyConfig.model_validate(parsed)
    except ValidationError as exc:
        raise PolicyConfigurationError(
            f"Company policy validation failed for '{path.name}'.",
            error_code="INVALID_COMPANY_POLICY",
            details=[
                {
                    "field": ".".join(str(part) for part in err.get("loc", ())) or None,
                    "code": str(err.get("type", "INVALID_VALUE")).upper(),
                    "message": str(err.get("msg", "Invalid policy field.")),
                }
                for err in exc.errors()
            ],
        ) from exc


class PolicyRegistry:
    """Registry storing validated company policies keyed by ``company_id`` and version."""

    def __init__(
        self,
        policies: list[CompanyPolicyConfig] | None = None,
        *,
        allow_default_fallback: bool = True,
    ) -> None:
        self._active_by_company: dict[str, CompanyPolicyConfig] = {}
        self._by_company_version: dict[tuple[str, str], CompanyPolicyConfig] = {}
        self._allow_default_fallback = allow_default_fallback
        for policy in policies or []:
            self.register(policy)

    @classmethod
    def from_directory(
        cls,
        policy_dir: str | Path | None = None,
        *,
        allow_default_fallback: bool = True,
    ) -> PolicyRegistry:
        """Load all ``*.yaml`` / ``*.yml`` company policies safely from a directory."""
        directory = Path(policy_dir) if policy_dir is not None else get_default_company_policy_dir()
        if not directory.is_dir():
            raise PolicyConfigurationError(
                "Configured company policy directory does not exist.",
                error_code="MISSING_COMPANY_POLICY",
            )
        files = sorted(
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() in {".yaml", ".yml"}
        )
        policies = [load_company_policy_yaml(path) for path in files]
        return cls(policies, allow_default_fallback=allow_default_fallback)

    def register(self, policy: CompanyPolicyConfig) -> None:
        """Register a validated policy (raises on duplicate exact company+version mismatch)."""
        key = (policy.company_id, policy.policy_version)
        self._by_company_version[key] = policy
        self._active_by_company[policy.company_id] = policy

    def get_policy(
        self,
        company_id: str,
        *,
        version: str | None = None,
        allow_fallback: bool | None = None,
    ) -> tuple[CompanyPolicyConfig, bool]:
        """Return ``(policy, used_default_fallback)`` for a company.

        Raises ``PolicyConfigurationError`` with ``MISSING_COMPANY_POLICY`` if no policy
        matches and fallback is disabled or absent.
        """
        if version is not None:
            exact = self._by_company_version.get((company_id, version))
            if exact is not None:
                return exact, False
            raise PolicyConfigurationError(
                f"Policy version '{version}' is unavailable for company '{company_id}'.",
                error_code="MISSING_COMPANY_POLICY",
                status_code=400,
            )

        company_policy = self._active_by_company.get(company_id)
        if company_policy is not None:
            return company_policy, False

        use_fallback = self._allow_default_fallback if allow_fallback is None else allow_fallback
        if use_fallback and "*" in self._active_by_company:
            return self._active_by_company["*"], True

        raise PolicyConfigurationError(
            f"No mandatory policy configuration exists for company '{company_id}'.",
            error_code="MISSING_COMPANY_POLICY",
            status_code=400,
        )

    def list_policies(self, company_id: str | None = None) -> list[CompanyPolicyConfig]:
        """List active policies optionally filtered to a single company (plus default template)."""
        if company_id is None:
            return list(self._active_by_company.values())
        items: list[CompanyPolicyConfig] = []
        if company_id in self._active_by_company:
            items.append(self._active_by_company[company_id])
        elif self._allow_default_fallback and "*" in self._active_by_company:
            items.append(self._active_by_company["*"])
        return items

    def export_public_summary(self, policy: CompanyPolicyConfig) -> dict[str, Any]:
        """Return a safe, read-only policy dictionary for Admin inspection & snapshots."""
        return policy.model_dump(mode="json")
