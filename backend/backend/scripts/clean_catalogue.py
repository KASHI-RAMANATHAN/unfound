"""Safe catalogue cleanup for QA-06.

Default mode is a dry run: it prints affected counts per rule and writes a
proposed-change report. ``--apply`` saves a JSON backup first, then applies
changes in small committed batches. ``--rollback <backup.json>`` restores the
original values.

Rules (explicit and reviewable):
- junk_title: obvious scraped junk titles -> publication_status = needs_recheck
- duplicate_url: same brand + same canonical official_url -> keep the best row,
  archive the duplicate (never merge by title)
- invalid_price: negative or non-finite prices -> price_minor = NULL
- category_mapping: explicit category labels -> canonical catalogue categories
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.database import AsyncSessionLocal  # noqa: E402
from app.modules.brands.models import Brand  # noqa: E402
from app.modules.products.models import Product  # noqa: E402
from app.modules.products.quality import (  # noqa: E402
    canonical_product_url,
    junk_title_reason,
    map_category,
    normalize_currency,
)

OUTPUT_DIR = BACKEND_DIR / "scripts" / "output"


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _product_snapshot(p: Product) -> dict:
    return {
        "name": p.name,
        "category": p.category,
        "price_minor": p.price_minor,
        "currency": p.currency,
        "publication_status": p.publication_status,
        "archived_at": p.archived_at.isoformat() if p.archived_at else None,
    }


def _brand_snapshot(b: Brand) -> dict:
    return {"categories": list(b.categories or [])}


def _score_keep(p: Product) -> tuple:
    """Higher tuple wins for duplicate URL groups."""
    return (
        1 if p.image_url else 0,
        1 if p.publication_status == "published" else 0,
        0 if junk_title_reason(p.name) else 1,
        len(p.description or ""),
        -p.created_at.timestamp() if p.created_at else 0,
    )


async def build_plan(session: AsyncSession) -> tuple[list[dict], dict]:
    products = (await session.execute(select(Product).order_by(Product.created_at.asc().nulls_last()))).scalars().all()
    brands = (await session.execute(select(Brand))).scalars().all()
    plan: list[dict] = []
    counts: dict[str, int] = defaultdict(int)
    samples: dict[str, list] = defaultdict(list)
    # Track changes per product so later rules see the planned state.
    planned_product = {p.id: _product_snapshot(p) for p in products}
    planned_brand = {b.id: _brand_snapshot(b) for b in brands}

    def add(rule: str, table: str, row_id, field: str, before, after, label: str, entity_id=None):
        plan.append(
            {
                "rule": rule,
                "table": table,
                "id": str(row_id),
                "entity_id": str(entity_id) if entity_id else None,
                "field": field,
                "before": before.isoformat() if hasattr(before, "isoformat") else before,
                "after": after.isoformat() if hasattr(after, "isoformat") else after,
                "label": label,
            }
        )
        counts[rule] += 1
        if len(samples[rule]) < 12:
            samples[rule].append({"id": str(row_id), "label": label, "before": before, "after": after})

    # 1. Junk titles -> needs_recheck (out of public catalogue, reviewable).
    for p in products:
        reason = junk_title_reason(p.name)
        if reason and p.publication_status != "needs_recheck":
            add("junk_title", "products", p.id, "publication_status", p.publication_status, "needs_recheck", f"{p.name!r} ({reason})", p.brand_id)
            planned_product[p.id]["publication_status"] = "needs_recheck"

    # 2. Duplicate official product URLs within the same brand.
    groups: dict[tuple, list[Product]] = defaultdict(list)
    for p in products:
        key = canonical_product_url(p.official_url)
        if key:
            groups[(p.brand_id, key)].append(p)
    for (brand_id, url), group in groups.items():
        if len(group) < 2:
            continue
        ordered = sorted(group, key=_score_keep, reverse=True)
        keeper = ordered[0]
        for dup in ordered[1:]:
            if planned_product[dup.id]["publication_status"] == "archived":
                continue
            add(
                "duplicate_url",
                "products",
                dup.id,
                "publication_status",
                dup.publication_status,
                "archived",
                f"{dup.name!r} duplicates {keeper.name!r} ({url})",
                brand_id,
            )
            planned_product[dup.id]["publication_status"] = "archived"
            add("duplicate_url", "products", dup.id, "archived_at", None, datetime.now(timezone.utc), f"{dup.name!r} duplicate archived", brand_id)
            planned_product[dup.id]["archived_at"] = datetime.now(timezone.utc).isoformat()

    # 3. Invalid prices never become zero.
    for p in products:
        if p.price_minor is not None and (p.price_minor < 0 or not math.isfinite(float(p.price_minor))):
            add("invalid_price", "products", p.id, "price_minor", p.price_minor, None, f"{p.name!r} negative/invalid price", p.brand_id)
            planned_product[p.id]["price_minor"] = None
        if p.currency and normalize_currency(p.currency) is None:
            add("invalid_price", "products", p.id, "currency", p.currency, "INR", f"{p.name!r} invalid currency", p.brand_id)
            planned_product[p.id]["currency"] = "INR"

    # 4. Explicit category mapping on products and brands.
    for p in products:
        mapped = map_category(p.category)
        if mapped and mapped != p.category:
            add("category_mapping", "products", p.id, "category", p.category, mapped, f"{p.name!r}", p.brand_id)
            planned_product[p.id]["category"] = mapped
    for b in brands:
        if not b.categories:
            continue
        mapped_list = [map_category(c) or c for c in b.categories]
        if mapped_list != list(b.categories):
            add("category_mapping", "brands", b.id, "categories", list(b.categories), mapped_list, b.name, b.id)
            planned_brand[b.id]["categories"] = mapped_list

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": dict(counts),
        "samples": {k: v for k, v in samples.items()},
        "notes": {
            "missing_price_rows": sum(1 for p in products if p.price_minor is None),
            "published_products_before": sum(1 for p in products if p.publication_status == "published"),
            "total_products": len(products),
            "total_brands": len(brands),
        },
        "planned_changes": len(plan),
    }
    return plan, report


async def apply_plan(session: AsyncSession, plan: list[dict], backup_path: Path, batch_size: int) -> dict:
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    backup_path.write_text(json.dumps(plan, indent=2, default=str), encoding="utf-8")
    applied = 0
    for start in range(0, len(plan), batch_size):
        batch = plan[start:start + batch_size]
        for change in batch:
            model = Product if change["table"] == "products" else Brand
            row = (await session.execute(select(model).where(model.id == change["id"]))).scalar_one_or_none()
            if row is None:
                continue
            value = change["after"]
            if change["field"] == "archived_at" and isinstance(value, str):
                value = datetime.fromisoformat(value)
            setattr(row, change["field"], value)
            applied += 1
        await session.commit()
    return {"applied": applied, "backup": str(backup_path)}


async def rollback(session: AsyncSession, backup_path: Path, batch_size: int) -> dict:
    changes = json.loads(backup_path.read_text(encoding="utf-8"))
    restored = 0
    for start in range(0, len(changes), batch_size):
        for change in changes[start:start + batch_size]:
            model = Product if change["table"] == "products" else Brand
            row = (await session.execute(select(model).where(model.id == change["id"]))).scalar_one_or_none()
            if row is None:
                continue
            value = change["before"]
            if change["field"] == "archived_at" and isinstance(value, str):
                value = datetime.fromisoformat(value)
            setattr(row, change["field"], value)
            restored += 1
        await session.commit()
    return {"restored": restored}


async def summary(session: AsyncSession) -> dict:
    products = (await session.execute(select(Product))).scalars().all()
    brands = (await session.execute(select(Brand))).scalars().all()
    orphan_count = (await session.execute(select(func.count()).select_from(Product).where(Product.brand_id.notin_(select(Brand.id))))).scalar_one()
    return {
        "products_total": len(products),
        "products_published": sum(1 for p in products if p.publication_status == "published"),
        "products_needs_recheck": sum(1 for p in products if p.publication_status == "needs_recheck"),
        "products_archived": sum(1 for p in products if p.publication_status == "archived"),
        "brands_total": len(brands),
        "products_without_brand": int(orphan_count or 0),
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Save a backup and apply the plan in batches")
    parser.add_argument("--rollback", metavar="BACKUP_JSON", help="Restore original values from a backup file")
    parser.add_argument("--batch-size", type=int, default=50)
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    async with AsyncSessionLocal() as session:
        if args.rollback:
            result = await rollback(session, Path(args.rollback), args.batch_size)
            print(json.dumps({"rollback": result, "after": await summary(session)}, indent=2))
            return
        before = await summary(session)
        plan, report = await build_plan(session)
        report["summary_before"] = before
        report_path = OUTPUT_DIR / f"catalogue_cleanup_report_{_ts()}.json"
        report_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        print(json.dumps({"report": str(report_path), **report["counts"], **report["notes"]}, indent=2))
        if args.apply:
            backup_path = OUTPUT_DIR / f"catalogue_cleanup_backup_{_ts()}.json"
            result = await apply_plan(session, plan, backup_path, args.batch_size)
            print(json.dumps({"apply": result, "after": await summary(session)}, indent=2))
            print(f"Rollback command: python -m scripts.clean_catalogue --rollback {backup_path}")


if __name__ == "__main__":
    asyncio.run(main())
