"""Operator commands, run inside the backend container:

    docker compose run --rm backend python -m app.cli create-admin ops@yourdomain.in
    docker compose run --rm backend python -m app.cli reset-password someone@yourdomain.in

The password is read from the NEW_PASSWORD environment variable, or asked for
without echo, so it never lands in shell history. Resetting signs that login out
everywhere.
"""

import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app import models
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.services.auth_service import AuthService

MIN_LENGTH = 12


def _password() -> str:
    password = os.getenv("NEW_PASSWORD") or getpass.getpass("New password: ")
    if len(password) < MIN_LENGTH:
        sys.exit(f"Use at least {MIN_LENGTH} characters.")
    return password


def create_admin(email: str) -> None:
    with SessionLocal() as db:
        if db.scalar(select(models.User).where(models.User.email == email.lower())):
            sys.exit(f"{email} already has a login.")
        role = db.scalar(select(models.Role).where(models.Role.name == "super_admin"))
        if role is None:
            sys.exit("Run `python -m app.seed` first (it creates the roles).")
        db.add(models.User(gym_id=None, role=role, name="Platform admin", email=email.lower(), password_hash=hash_password(_password())))
        db.commit()
    print(f"Platform admin {email} created.")


def reset_password(email: str) -> None:
    with SessionLocal() as db:
        user = db.scalar(select(models.User).where(models.User.email == email.lower()))
        if user is None:
            sys.exit(f"No login for {email}.")
        user.password_hash = hash_password(_password())
        AuthService(db).revoke(user)
    print(f"Password for {email} changed; its sessions were ended.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("create-admin").add_argument("email")
    sub.add_parser("reset-password").add_argument("email")
    args = parser.parse_args(argv)
    {"create-admin": create_admin, "reset-password": reset_password}[args.command](args.email)


if __name__ == "__main__":
    main()
