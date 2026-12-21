"""FastAPI dependencies (task D1). Owner: group D."""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from docmind.auth import principal_from_token
from docmind.config import Settings, get_config, get_settings
from docmind.db.session import get_session, get_sessionmaker
from docmind.observability.tracing import NoopTracer, Tracer, build_tracer
from docmind.rag import RagService
from docmind.types import Principal

_bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_current_principal(
    session: SessionDep,
    settings: SettingsDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> Principal:
    """Resolve the bearer token to a ``Principal`` (401 if missing / invalid)."""
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "not authenticated", {"WWW-Authenticate": "Bearer"}
        )
    try:
        return principal_from_token(creds.credentials, session, settings)
    except PermissionError as e:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, str(e), {"WWW-Authenticate": "Bearer"}
        ) from e


PrincipalDep = Annotated[Principal, Depends(get_current_principal)]


def require_admin(principal: PrincipalDep) -> Principal:
    if not principal.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin only")
    return principal


AdminDep = Annotated[Principal, Depends(require_admin)]


def get_session_factory() -> Callable[[], Session]:
    """New sessions outside the request scope (e.g. after an SSE stream has finished)."""
    return get_sessionmaker()


@lru_cache(maxsize=1)
def get_tracer() -> Tracer:
    """Process-wide tracer: Langfuse when its keys are set, else a no-op."""
    try:
        return build_tracer()
    except NotImplementedError:  # D4 not merged yet
        return NoopTracer()


@lru_cache(maxsize=1)
def _rag() -> RagService:
    return RagService(get_config(), get_settings(), get_tracer())


def get_rag() -> RagService:
    """Process-wide RAG service built from ``DOCMIND_CONFIG`` (models load once)."""
    return _rag()
