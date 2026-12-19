"""Promote an existing account to admin so it can open the research console.

The intelligence workflow is admin-only, and the normal app has no self-service
role change, so a fresh deployment needs one bootstrap step:

    python -m scripts.promote_admin editor@example.com
    python -m scripts.promote_admin editor@example.com --role moderator
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

import app.modules.models  # noqa: E402,F401  (register every mapper before queries)
from app.core.database import AsyncSessionLocal  # noqa: E402
from app.modules.users.models import User  # noqa: E402


async def promote(email: str, role: str) -> int:
    async with AsyncSessionLocal() as session:
        user = (await session.execute(select(User).where(User.email == email.lower()))).scalars().first()
        if user is None:
            print(f"No account for {email}. Register it first, then run this again.")
            return 1
        user.role = role
        await session.commit()
        print(f"{user.email} is now {role}.")
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Grant admin/moderator access to an existing UNFOUND account.")
    parser.add_argument("email")
    parser.add_argument("--role", choices=("admin", "moderator", "user"), default="admin")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(promote(args.email, args.role)))


if __name__ == "__main__":
    main()
