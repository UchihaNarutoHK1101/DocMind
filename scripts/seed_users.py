"""Seed departments and the 6 demo users (task D1): 2 per department, one of them admin.

Idempotent: re-running resets passwords, roles and memberships to the values below.
Password for every demo user: ``SEED_USER_PASSWORD`` (default ``docmind123``, demo only).

    uv run python scripts/seed_users.py
"""

from __future__ import annotations

import os

from sqlalchemy.orm import Session

from docmind.auth import hash_password
from docmind.db.models import Department, User, UserRole
from docmind.db.session import get_sessionmaker
from docmind.types import DEPARTMENTS

DEFAULT_PASSWORD = "docmind123"

# (email, departments, role)
DEMO_USERS: list[tuple[str, tuple[str, ...], UserRole]] = [
    ("hr1@docmind.local", ("HR",), UserRole.MEMBER),
    ("hr2@docmind.local", ("HR",), UserRole.MEMBER),
    ("finance1@docmind.local", ("Finance",), UserRole.MEMBER),
    ("finance2@docmind.local", ("Finance",), UserRole.MEMBER),
    ("eng1@docmind.local", ("Engineering",), UserRole.MEMBER),
    ("admin@docmind.local", ("Engineering",), UserRole.ADMIN),
]


def seed(session: Session, password: str = DEFAULT_PASSWORD) -> dict[str, User]:
    depts: dict[str, Department] = {}
    for name in DEPARTMENTS:
        d = session.query(Department).filter(Department.name == name).one_or_none()
        if d is None:
            d = Department(name=name)
            session.add(d)
        depts[name] = d
    session.flush()

    pw_hash = hash_password(password)
    users: dict[str, User] = {}
    for email, dep_names, role in DEMO_USERS:
        u = session.query(User).filter(User.email == email).one_or_none()
        if u is None:
            u = User(email=email, password_hash=pw_hash)
            session.add(u)
        u.password_hash = pw_hash
        u.role = role
        u.departments = [depts[n] for n in dep_names]
        users[email] = u
    session.flush()
    return users


def main() -> None:
    password = os.environ.get("SEED_USER_PASSWORD") or DEFAULT_PASSWORD
    with get_sessionmaker()() as session:
        users = seed(session, password)
        session.commit()
        for email, u in users.items():
            print(f"{email:28} role={u.role:6} departments={[d.name for d in u.departments]}")


if __name__ == "__main__":
    main()
