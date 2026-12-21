"""Password hashing and JWT (task D1). Owner: group D.

Token claims: ``sub`` (user id), ``email``, ``deps`` (department ids), ``role``, ``exp``.
Department ids are re-read from Postgres on each request, so the token is not trusted for ACL.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from sqlalchemy.orm import Session

from docmind.config import Settings
from docmind.db.models import User, UserRole
from docmind.types import Principal

JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """bcrypt hash (cost 12). bcrypt only reads 72 bytes, so longer input is rejected."""
    raw = password.encode("utf-8")
    if len(raw) > 72:
        raise ValueError("password longer than 72 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    raw = password.encode("utf-8")
    if len(raw) > 72:
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except ValueError:  # malformed hash
        return False


def principal_for_user(user: User) -> Principal:
    return Principal(
        user_id=user.id,
        email=user.email,
        department_ids=frozenset(user.department_ids),
        is_admin=user.role == UserRole.ADMIN,
    )


def create_access_token(principal: Principal, settings: Settings) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(principal.user_id),
        "email": principal.email,
        "deps": sorted(principal.department_ids),
        "role": UserRole.ADMIN.value if principal.is_admin else UserRole.MEMBER.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=JWT_ALGORITHM)


def principal_from_token(token: str, session: Session, settings: Settings) -> Principal:
    """Decode the JWT, load the user and its departments; raise ``PermissionError`` if invalid."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.PyJWTError, ValueError) as e:
        raise PermissionError("invalid token") from e
    user = session.get(User, user_id)
    if user is None:
        raise PermissionError("unknown user")
    return principal_for_user(user)


def authenticate(session: Session, email: str, password: str) -> User | None:
    """The user with this email and password, or None."""
    user = session.query(User).filter(User.email == email.strip().lower()).one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user
