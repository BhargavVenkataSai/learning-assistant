"""
Shared helper for turning an AI-generation failure into a safe API error
message. Full exception detail is always logged server-side; only a
generic message reaches the client in production so internal error text
(library internals, stack fragments) is never exposed over the API.
"""
from django.conf import settings


class RetrievalUnavailable(RuntimeError):
    """A lesson cannot be grounded because its research context is unavailable."""


def safe_generation_error_detail(action: str, exc: Exception) -> str:
    """
    Build a client-facing error message for a failed AI generation step.

    In DEBUG, includes the exception text to speed up local debugging.
    In production, returns a stable generic message only.
    """
    if settings.DEBUG:
        return f"Failed to {action}: {exc}"
    return f"Failed to {action}. Please try again in a moment."
