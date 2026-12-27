"""Consistent language-tag normalization for English, Tamil, and Tanglish."""

from __future__ import annotations

_LANGUAGE_MAP: dict[str, tuple[str, str]] = {
    "en": ("en", "english"),
    "en-us": ("en", "english"),
    "en-gb": ("en", "english"),
    "en-in": ("en", "english"),
    "english": ("en", "english"),
    "ta": ("ta", "tamil"),
    "ta-in": ("ta", "tamil"),
    "tamil": ("ta", "tamil"),
    "tanglish": ("ta-Latn-en", "tanglish"),
    "ta-latn": ("ta-Latn-en", "tanglish"),
    "ta-latn-en": ("ta-Latn-en", "tanglish"),
    "ta-en": ("ta-Latn-en", "tanglish"),
}

SUPPORTED_CANONICAL_TAGS: frozenset[str] = frozenset({"en", "ta", "ta-Latn-en"})


def normalize_language_tag(raw_tag: str | None) -> str:
    """Map free-form or BCP-47 language labels into canonical ClariX tags.

    Returns ``"en"``, ``"ta"``, or ``"ta-Latn-en"`` for supported languages;
    otherwise returns the stripped lower-cased input tag (or ``"und"`` if empty).
    """
    if not raw_tag:
        return "und"
    cleaned = raw_tag.strip().lower().replace("_", "-")
    if cleaned in _LANGUAGE_MAP:
        return _LANGUAGE_MAP[cleaned][0]
    if cleaned.startswith("en-"):
        return "en"
    if cleaned.startswith("ta-latn"):
        return "ta-Latn-en"
    if cleaned.startswith("ta-"):
        return "ta"
    return cleaned


def language_group(raw_tag: str | None) -> str:
    """Return human-readable group key (``english``, ``tamil``, ``tanglish``, or ``other``)."""
    normalized = normalize_language_tag(raw_tag)
    return _LANGUAGE_MAP.get(normalized.lower(), (normalized, "other"))[1]


def is_non_english(raw_tag: str | None) -> bool:
    """Return True when the normalized language tag is not English."""
    return normalize_language_tag(raw_tag) != "en"
