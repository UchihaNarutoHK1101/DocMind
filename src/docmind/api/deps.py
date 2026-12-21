"""FastAPI dependencies (task D1). Owner: group D."""

from __future__ import annotations

from fastapi import HTTPException, status

from docmind.types import Principal


def get_current_principal() -> Principal:
    """Resolve the bearer token to a ``Principal`` (401 if missing / invalid)."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "auth not implemented (D1)")


def require_admin() -> Principal:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "auth not implemented (D1)")
