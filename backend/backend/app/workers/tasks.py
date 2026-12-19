"""Lightweight idempotent background tasks. Run: python -m app.workers.tasks"""
import asyncio
from datetime import datetime, timezone
from sqlalchemy import and_, or_, select, update
from app.core.database import AsyncSessionLocal
from app.core.enums import PublicationStatus
from app.core.logging import get_logger, setup_logging
from app.modules.brands.models import Brand
from app.modules.events.models import Event
from app.modules.ingestion.models import IngestionJob
from app.modules.sources.models import Source

logger = get_logger(__name__)

async def expire_events(session, now=None) -> int:
    now = now or datetime.now(timezone.utc)
    result = await session.execute(update(Event).where(Event.is_expired.is_(False), Event.publication_status == PublicationStatus.PUBLISHED.value, or_(and_(Event.ends_at.isnot(None), Event.ends_at < now), and_(Event.ends_at.is_(None), Event.starts_at.isnot(None), Event.starts_at < now))).values(is_expired=True))
    return result.rowcount or 0

async def refresh_brand_freshness(session) -> int:
    rows = (await session.execute(select(Brand).where(Brand.publication_status == PublicationStatus.PUBLISHED.value, Brand.last_checked_at.is_(None)).limit(50))).scalars().all()
    for b in rows:
        b.last_checked_at = datetime.now(timezone.utc)
    return len(rows)

async def check_source_health(session) -> int:
    sources = (await session.execute(select(Source).where(Source.is_active.is_(True)))).scalars().all()
    for s in sources:
        if s.last_checked_at is None:
            s.health_status = "unknown"
        else:
            age = (datetime.now(timezone.utc) - s.last_checked_at).total_seconds()
            s.health_status = "ok" if age < 86400 * 7 else "stale"
    return len(sources)

async def run_all():
    setup_logging()
    async with AsyncSessionLocal() as session:
        results = {"expire_events": await expire_events(session), "refresh_brand_freshness": await refresh_brand_freshness(session), "check_source_health": await check_source_health(session)}
        await session.commit()
        logger.info("workers done: %s", results)
        return results

if __name__ == "__main__":
    print(asyncio.run(run_all()))
