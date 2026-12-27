"""Centralized API exception handling producing ``StandardErrorResponse`` JSON."""

from api.errors.handlers import register_error_handlers

__all__ = ["register_error_handlers"]
