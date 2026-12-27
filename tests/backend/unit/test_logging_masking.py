"""Unit tests for sensitive data masking and ID generation."""

from __future__ import annotations

from datetime import UTC

from clarix.utils import generate_id, mask_sensitive_data, utc_now


def test_generate_id_uses_prefix_and_uniqueness() -> None:
    first = generate_id("req")
    second = generate_id("req")
    assert first.startswith("req_")
    assert first != second


def test_utc_now_is_timezone_aware_utc() -> None:
    now = utc_now()
    assert now.tzinfo == UTC


def test_mask_sensitive_data_redacts_keys_and_tokens() -> None:
    payload = {
        "authorization": "Bearer super-secret-jwt-token",
        "nested": {
            "api_key": "sk-123456789",
            "safe_field": "hello",
            "note": "password=MySecretPassword123 token: abcdef",
        },
        "items": [{"client_secret": "shhh"}, "Basic dXNlcjpwYXNz"],
    }
    masked = mask_sensitive_data(payload)
    assert masked["authorization"] == "[REDACTED]"
    assert masked["nested"]["api_key"] == "[REDACTED]"
    assert masked["nested"]["safe_field"] == "hello"
    assert "MySecretPassword123" not in masked["nested"]["note"]
    assert "abcdef" not in masked["nested"]["note"]
    assert masked["items"][0]["client_secret"] == "[REDACTED]"
    assert "dXNlcjpwYXNz" not in masked["items"][1]
