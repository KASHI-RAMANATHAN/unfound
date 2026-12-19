"""Backfill provenance rows for existing catalogue images.

Creates ``image_assets`` rows with status ``current`` for brands, products and
events that already have an ``image_url``. It does not change any catalogue
record or image URL. Safe to run more than once.

Usage: ./.venv/Scripts/python.exe scripts/backfill_image_provenance.py [--limit N]
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.database import AsyncSessionLocal  # noqa: E402
from app.modules.images.service import backfill_existing  # noqa: E402


async def run(limit: int | None) -> dict:
    async with AsyncSessionLocal() as session:
        result = await backfill_existing(session, limit=limit)
        await session.commit()
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill image provenance from the existing catalogue")
    parser.add_argument("--limit", type=int, default=None, help="Max rows per entity type")
    args = parser.parse_args()
    result = asyncio.run(run(args.limit))
    print(
        f"Image provenance backfill complete: created={result['created']} "
        f"skipped={result['skipped']} missing_evidence={result['missing_evidence']}"
    )


if __name__ == "__main__":
    main()
