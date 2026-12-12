"""``mita-admin``: create the root account and, for local demonstrations, one account per role.

    mita-admin create-root EMAIL NAME            password from MITA_ROOT_PASSWORD (never on the command line)
    mita-admin seed-demo [OUTFILE]               root + superadmin (ID) + end user with random passwords,
                                                 written to OUTFILE (default data/demo-accounts.txt, git-ignored)

    mita-admin backup                            take a verified, compressed backup of the SQLite database now
    mita-admin restore FILE [TARGET]             write a verified copy of a backup to TARGET (default: the configured database;
                                                 stop the app first)

Root cannot be created through the API: there is no sign-up path to a higher role.
"""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

from sqlalchemy import select

from .config import REPO_ROOT
from .db import Country, User, init_engine, session_scope
from .security import hash_password


def _upsert(email: str, name: str, password: str, role: str, country: str | None) -> str:
    session = session_scope()
    try:
        user = session.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            user = User(email=email.lower(), name=name, password_hash=hash_password(password), role=role, country=country)
            session.add(user)
            verb = "created"
        else:
            user.name, user.password_hash, user.role, user.country = name, hash_password(password), role, country
            verb = "updated"
        session.commit()
        return verb
    finally:
        session.close()


def create_root(email: str, name: str) -> None:
    password = os.getenv("MITA_ROOT_PASSWORD", "")
    if len(password) < 12:
        sys.exit("Set MITA_ROOT_PASSWORD to at least 12 characters (it is read from the environment, not the command line).")
    init_engine()
    print(f"root account {_upsert(email, name, password, 'root', None)}: {email}")


def seed_demo(outfile: Path) -> None:
    init_engine()
    session = session_scope()
    try:
        assert session.get(Country, "ID") is not None
    finally:
        session.close()
    session = session_scope()
    try:
        for stale in session.scalars(select(User).where(User.email.like("%@mita.local"))):  # an earlier seed used a domain the API rejects
            session.delete(stale)
        session.commit()
    finally:
        session.close()
    accounts = [
        ("root@example.com", "Root (platform)", "root", None),
        ("admin.id@example.com", "Superadmin Indonesia", "superadmin", "ID"),
        ("nelayan@example.com", "Pak Ali (end user)", "enduser", "ID"),
    ]
    lines = ["Local demonstration accounts. Test values for this machine only; not committed.\n"]
    for email, name, role, country in accounts:
        password = secrets.token_urlsafe(12)
        _upsert(email, name, password, role, country)
        lines.append(f"{role:<10} {email:<24} {password}")
    outfile.parent.mkdir(parents=True, exist_ok=True)
    outfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"3 demo accounts written to {outfile}")


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["create-root"] and len(args) == 3:
        create_root(args[1], args[2])
    elif args[:1] == ["seed-demo"]:
        seed_demo(Path(args[1]) if len(args) > 1 else REPO_ROOT / "data" / "demo-accounts.txt")
    elif args[:1] == ["backup"]:
        from . import backup

        print(backup.create_backup())
    elif args[:1] == ["restore"] and len(args) in (2, 3):
        from . import backup
        from .config import get_settings

        target = Path(args[2]) if len(args) == 3 else backup.db_path(get_settings())
        print("restored to", backup.restore_to(args[1], target))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
