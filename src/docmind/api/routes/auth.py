"""POST /auth/login, GET /auth/me (task D1)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from docmind.api.deps import PrincipalDep, SessionDep, SettingsDep
from docmind.auth import authenticate, create_access_token, principal_for_user
from docmind.db.models import AuditLog, Department

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    is_admin: bool
    department_ids: list[int]
    departments: list[str]


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def _user_out(
    session: SessionDep, user_id: int, email: str, is_admin: bool, deps: list[int]
) -> UserOut:
    names = [
        d.name
        for d in session.query(Department).filter(Department.id.in_(deps)).order_by(Department.id)
    ]
    return UserOut(
        id=user_id, email=email, is_admin=is_admin, department_ids=deps, departments=names
    )


@router.post("/login")
def login(body: LoginRequest, session: SessionDep, settings: SettingsDep) -> LoginResponse:
    user = authenticate(session, body.email, body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong email or password")
    p = principal_for_user(user)
    session.add(AuditLog(user_id=user.id, action="login", target=user.email))
    session.commit()
    return LoginResponse(
        access_token=create_access_token(p, settings),
        user=_user_out(session, p.user_id, p.email, p.is_admin, sorted(p.department_ids)),
    )


@router.get("/me")
def me(principal: PrincipalDep, session: SessionDep) -> UserOut:
    p = principal
    return _user_out(session, p.user_id, p.email, p.is_admin, sorted(p.department_ids))
