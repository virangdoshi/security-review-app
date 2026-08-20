#!/usr/bin/env python
"""Bootstrap or reset the password for an administrative user.

Usage (from the backend/ directory, with the venv active and DATABASE_URL set):

    python -m scripts.create_admin \\
        --email admin@example.com \\
        --name "Operator" \\
        --role admin

The password is read from stdin (or the ``ADMIN_PASSWORD`` env var) so it
never appears in shell history.

If the email already exists, the script will refuse to overwrite unless
``--reset-password`` is passed, in which case only the password_hash and
role/is_superuser flags are updated.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from typing import Optional

# Make ``app.*`` importable when this script is run directly.
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))

from app.database import SessionLocal, init_db  # noqa: E402
from app.services import user_service  # noqa: E402


def _read_password(from_env_var: str = "ADMIN_PASSWORD") -> str:
    password = os.getenv(from_env_var)
    if password:
        return password
    if not sys.stdin.isatty():
        password = sys.stdin.readline().rstrip("\n")
        if password:
            return password
        raise SystemExit("No password provided on stdin or in ADMIN_PASSWORD.")
    # Prompt twice to catch typos.
    while True:
        pw1 = getpass.getpass("New admin password: ")
        pw2 = getpass.getpass("Confirm admin password: ")
        if pw1 != pw2:
            print("Passwords do not match. Try again.", file=sys.stderr)
            continue
        return pw1


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="Admin user email address.")
    parser.add_argument(
        "--name",
        default=None,
        help="Display name; defaults to the local-part of the email.",
    )
    parser.add_argument(
        "--role",
        default="admin",
        help="User role string (default: admin).",
    )
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="If the user already exists, update their password instead of failing.",
    )
    parser.add_argument(
        "--no-superuser",
        action="store_true",
        help="Create the user without the is_superuser flag (default: is_superuser=true).",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()

    # Make sure the users table exists; safe on fresh DBs, idempotent otherwise.
    import asyncio

    asyncio.run(init_db())

    password = _read_password()

    is_superuser = not args.no_superuser

    with SessionLocal() as db:
        existing: Optional = user_service.get_user_by_email(db, args.email)
        if existing is None:
            try:
                user = user_service.create_user(
                    db,
                    email=args.email,
                    password=password,
                    name=args.name,
                    role=args.role,
                    is_superuser=is_superuser,
                )
            except user_service.InvalidPasswordError as exc:
                print(f"Password policy violation: {exc}", file=sys.stderr)
                return 2
            print(f"Created admin user id={user.id} email={user.email}")
            return 0

        if not args.reset_password:
            print(
                f"User {args.email} already exists. Pass --reset-password to update.",
                file=sys.stderr,
            )
            return 1

        try:
            user_service.validate_password_policy(password)
        except user_service.InvalidPasswordError as exc:
            print(f"Password policy violation: {exc}", file=sys.stderr)
            return 2

        existing.password_hash = user_service.hash_password(password)
        existing.token_version = int(getattr(existing, "token_version", 0) or 0) + 1
        existing.role = args.role
        existing.is_superuser = is_superuser
        existing.is_active = True
        db.commit()
        print(f"Updated admin user id={existing.id} email={existing.email} (tokens revoked)")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
