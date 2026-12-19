"""Bridge between the UNFOUND backend and the standalone intelligence engine.

The engine keeps its own research store (SQLite by default, configurable) and is
imported as a plain Python package from ``INTELLIGENCE_ENGINE_PATH``. Nothing in
this bridge re-implements discovery, crawling, extraction or evaluation — it only
adapts the engine's public service contract to backend API calls.
"""
from __future__ import annotations

import asyncio
import os
import sys
import threading
from dataclasses import asdict, is_dataclass
from functools import lru_cache
from typing import Any, Callable, Optional, TypeVar

from app.core.config import get_settings
from app.core.errors import AppError

T = TypeVar("T")

_import_lock = threading.Lock()


class IntelligenceUnavailableError(AppError):
    def __init__(self, message: str, **kw):
        super().__init__(message, code="intelligence_unavailable", status_code=503, **kw)


def _ensure_importable() -> None:
    settings = get_settings()
    root = settings.engine_dir
    if not (root / "intelligence_engine").is_dir():
        raise IntelligenceUnavailableError(
            "Intelligence engine package not found. Set INTELLIGENCE_ENGINE_PATH to the "
            f"'intelligence-engine' directory (looked in: {root})."
        )
    with _import_lock:
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))


@lru_cache(maxsize=1)
def get_engine() -> Any:
    """Create (once) the engine facade with its own research database."""
    _ensure_importable()
    settings = get_settings()
    if not settings.intelligence_enabled:
        raise IntelligenceUnavailableError("Intelligence engine is disabled (INTELLIGENCE_ENABLED=false).")

    from intelligence_engine.config import EngineConfig
    from intelligence_engine.service import IntelligenceEngineService

    config = EngineConfig(
        database_url=settings.intelligence_database_url,
        groq_api_key=(os.getenv("GROQ_API_KEY") or None) if settings.intelligence_use_groq else None,
    )
    engine = IntelligenceEngineService(config=config)
    engine.init_db(load_default_sources=True)
    return engine


def reset_engine_cache() -> None:
    """Test helper: force re-initialisation of the engine facade."""
    get_engine.cache_clear()


async def run_engine(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Run a blocking engine call off the event loop."""
    engine = get_engine()
    bound = getattr(engine, fn) if isinstance(fn, str) else fn
    return await asyncio.to_thread(bound, *args, **kwargs)


# ---------------------------------------------------------------------------
# Thin typed wrappers (all results are plain JSON-serialisable values)
# ---------------------------------------------------------------------------

def _dump(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if is_dataclass(value) and not isinstance(value, type):
        return _dump(asdict(value))
    if isinstance(value, dict):
        return {str(k): _dump(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_dump(v) for v in value]
    return value


async def stats() -> dict:
    return _dump(await run_engine("get_stats"))


async def list_sources(enabled_only: bool = False) -> list[dict]:
    return _dump(await run_engine("list_sources", enabled_only=enabled_only))


async def set_source_enabled(source_id: str, enabled: bool) -> Optional[dict]:
    return _dump(await run_engine("set_source_enabled", source_id, enabled))


async def discover_candidates(limit: Optional[int] = None) -> dict:
    return _dump(await run_engine("discover_candidates", limit=limit))


async def research_brand(brand_id: str) -> Optional[dict]:
    return _dump(await run_engine("research_brand", brand_id))


async def research_brand_by_url(url: str, brand_name: Optional[str] = None, category: Optional[str] = None) -> dict:
    return _dump(await run_engine("research_brand_by_url", url, brand_name=brand_name, category=category))


async def research_pending_batch(batch_size: int = 5) -> list[dict]:
    return _dump(await run_engine("research_pending_batch", batch_size=batch_size))


async def evaluate_brand(brand_id: str, use_ai: bool = True) -> Optional[dict]:
    return _dump(await run_engine("evaluate_brand", brand_id, use_ai=use_ai))


async def evaluate_all_researched(use_ai: bool = True, limit: int = 25) -> list[dict]:
    return _dump(await run_engine("evaluate_all_researched", use_ai=use_ai, limit=limit))


async def list_engine_brands(status: Optional[str] = None, limit: int = 500) -> list[dict]:
    """Read engine brand records through the existing service interface."""
    _ensure_importable()
    from intelligence_engine.schemas import BrandStatus

    status_enum = BrandStatus(status) if status else None
    return _dump(await run_engine("list_brands", status=status_enum, limit=limit))


async def get_brand_products(brand_id: str) -> list[dict]:
    """Read the engine's researched products for one engine brand."""
    return _dump(await run_engine("get_brand_products", brand_id))


async def get_brand_images(brand_id: str) -> list[dict]:
    """Read the engine's stored image references for one engine brand."""
    return _dump(await run_engine("get_brand_images", brand_id))


async def list_candidates(status: Optional[str] = None, limit: int = 100) -> list[dict]:
    from intelligence_engine.schemas import BrandStatus

    status_enum = BrandStatus(status) if status else None
    return _dump(await run_engine("list_brands", status=status_enum, limit=limit))


async def get_dossier(brand_id: str) -> Optional[dict]:
    dossier = await run_engine("get_brand_dossier", brand_id)
    if dossier is None:
        return None
    if hasattr(dossier, "model_dump"):
        return dossier.model_dump(mode="json")
    # BrandReviewDossier is a dataclass
    return {
        "brand": _dump(dossier.brand),
        "products": _dump(dossier.products),
        "images": _dump(dossier.images),
        "evidence": _dump(dossier.evidence),
        "latest_evaluation": _dump(dossier.latest_evaluation),
        "reviews": _dump(dossier.reviews),
        "validation": _dump(dossier.validation),
    }


async def edit_candidate(brand_id: str, patch: dict, reviewer: str, notes: Optional[str] = None) -> Optional[dict]:
    from intelligence_engine.schemas import BrandUpdate

    return _dump(await run_engine("edit_brand", brand_id, BrandUpdate(**patch), reviewer=reviewer, notes=notes))


async def review_candidate(brand_id: str, action: str, reviewer: str, notes: Optional[str] = None) -> Optional[dict]:
    from intelligence_engine.schemas import ReviewAction

    return _dump(await run_engine("review_brand", brand_id, ReviewAction(action), reviewer=reviewer, notes=notes))
