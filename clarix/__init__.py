"""ClariX backend package.

AI-powered client intent verification and service resolution intelligence platform.
Stage 1.5 integrates the backend foundation into the official team repository layout
(single canonical ``clarix`` package alongside ``api/``).
"""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from api.app import create_app

__version__ = "0.1.0"
__api_version__ = "v1"

__all__ = ["__api_version__", "__version__", "create_app"]


def __getattr__(name: str) -> Any:
    if name == "create_app":
        from api.app import create_app

        return create_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
