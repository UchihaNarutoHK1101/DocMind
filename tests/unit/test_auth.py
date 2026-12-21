"""Password hashing and JWT (D1) without a database."""

import time
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from pydantic import SecretStr

from docmind.auth import (
    create_access_token,
    hash_password,
    principal_from_token,
    verify_password,
)
from docmind.config import Settings
from docmind.types import Principal

S = Settings(_env_file=None, jwt_secret=SecretStr("s3cret"), jwt_expire_minutes=5)  # type: ignore[call-arg]
P = Principal(user_id=7, email="a@x", department_ids=frozenset({2, 1}), is_admin=True)


class FakeSession:
    def __init__(self, user: Any) -> None:
        self.user = user

    def get(self, model: Any, ident: int) -> Any:
        return self.user if self.user is not None and self.user.id == ident else None


def _user(deps: list[int], role: str = "member") -> SimpleNamespace:
    return SimpleNamespace(id=7, email="a@x", department_ids=deps, role=role)


def test_hash_and_verify() -> None:
    h = hash_password("mật khẩu")
    assert h.startswith("$2") and verify_password("mật khẩu", h)
    assert not verify_password("sai", h)
    assert not verify_password("x", "not-a-hash")
    with pytest.raises(ValueError):
        hash_password("x" * 73)


def test_token_claims() -> None:
    claims = jwt.decode(create_access_token(P, S), "s3cret", algorithms=["HS256"])
    assert claims["sub"] == "7" and claims["deps"] == [1, 2] and claims["role"] == "admin"
    assert claims["exp"] - time.time() <= 5 * 60 + 1


def test_departments_come_from_db_not_token() -> None:
    token = create_access_token(P, S)
    p = principal_from_token(token, FakeSession(_user([3])), S)  # type: ignore[arg-type]
    assert p.department_ids == frozenset({3}) and not p.is_admin


def test_invalid_tokens() -> None:
    sess = FakeSession(_user([1]))
    with pytest.raises(PermissionError):
        principal_from_token("garbage", sess, S)  # type: ignore[arg-type]
    other = Settings(_env_file=None, jwt_secret=SecretStr("other"))  # type: ignore[call-arg]
    with pytest.raises(PermissionError):
        principal_from_token(create_access_token(P, other), sess, S)  # type: ignore[arg-type]
    expired = jwt.encode({"sub": "7", "exp": int(time.time()) - 10}, "s3cret", algorithm="HS256")
    with pytest.raises(PermissionError):
        principal_from_token(expired, sess, S)  # type: ignore[arg-type]
    with pytest.raises(PermissionError, match="unknown user"):
        principal_from_token(create_access_token(P, S), FakeSession(None), S)  # type: ignore[arg-type]
