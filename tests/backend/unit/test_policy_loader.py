"""Unit tests for safe YAML policy loading."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from clarix.core.policies import get_default_policy_path, load_policy_yaml


def test_loads_default_demo_policy() -> None:
    policy = load_policy_yaml(get_default_policy_path())
    assert policy.policy_version == "demo-policy-v1.0.0"
    assert policy.thresholds.min_confidence_for_auto_approve == 0.75


def test_missing_policy_file_raises() -> None:
    with pytest.raises(FileNotFoundError):
        load_policy_yaml("does_not_exist_policy.yaml")


def test_invalid_yaml_mapping_raises(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.yaml"
    bad_file.write_text("- not-a-mapping\n", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        load_policy_yaml(bad_file)


def test_invalid_confidence_threshold_rejected(tmp_path: Path) -> None:
    bad_file = tmp_path / "invalid_threshold.yaml"
    bad_file.write_text(
        "policy_version: test-v1\n"
        "decision_engine_version: engine-v1\n"
        "thresholds:\n"
        "  min_confidence_for_auto_approve: 1.5\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_policy_yaml(bad_file)


def test_safe_load_blocks_python_object_tags(tmp_path: Path) -> None:
    unsafe_file = tmp_path / "unsafe.yaml"
    unsafe_file.write_text("!!python/object/apply:os.system ['echo hi']\n", encoding="utf-8")
    with pytest.raises(yaml.constructor.ConstructorError):
        load_policy_yaml(unsafe_file)
