"""Password hashing and JWT (task D1). Owner: group D.

Token claims: ``sub`` (user id), ``email``, ``deps`` (department ids), ``role``, ``exp``.
Department ids are re-read from Postgres on each request, so the token is not trusted for ACL.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from docmind.config import Settings
from docmind.types import Principal


def hash_password(password: str) -> str:
    raise NotImplementedError("D1")


def verify_password(password: str, password_hash: str) -> bool:
    raise NotImplementedError("D1")


def create_access_token(principal: Principal, settings: Settings) -> str:
    raise NotImplementedError("D1")


def principal_from_token(token: str, session: Session, settings: Settings) -> Principal:
    """Decode the JWT, load the user and its departments; raise ``PermissionError`` if invalid."""
    raise NotImplementedError("D1")
