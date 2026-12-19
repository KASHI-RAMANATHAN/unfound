"""Admin-only research console for the UNFOUND intelligence engine.

Every route requires an admin/moderator user. Discovered records live in the
engine's research store and are never visible to ordinary users: publishing a
candidate into the public catalogue is a separate, explicit action.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional
from uuid import UUID

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.enums import AuditAction, IngestionStage, PublicationStatus
from app.core.errors import ConflictError, NotFoundError
from app.modules.analytics.models import AuditLog
from app.modules.auth.deps import get_admin_user
from app.modules.auth.service import write_audit
from app.modules.brands.models import Brand
from app.modules.ingestion.models import IngestionJob
from app.modules.intelligence import publish as publish_service, service as engine
from app.modules.intelligence.service import IntelligenceUnavailableError
from app.modules.users.models import User

router = APIRouter(prefix="/admin/intelligence", tags=["admin-intelligence"])

ENGINE_MARKER = "intelligence"


class DiscoveryIn(BaseModel):
    limit: Optional[int] = Field(default=None, ge=1, le=200)


class ResearchBatchIn(BaseModel):
    batch_size: int = Field(default=3, ge=1, le=25)


class ResearchUrlIn(BaseModel):
    url: str = Field(min_length=4, max_length=2048)
    brand_name: Optional[str] = Field(default=None, max_length=255)
    category: Optional[str] = Field(default=None, max_length=120)


class EvaluateIn(BaseModel):
    use_ai: bool = True


class CandidatePatch(BaseModel):
    name: Optional[str] = Field(default=None, max_length=300)
    description: Optional[str] = Field(default=None, max_length=5000)
    category: Optional[str] = Field(default=None, max_length=200)
    subcategory: Optional[str] = Field(default=None, max_length=200)
    official_website: Optional[str] = Field(default=None, max_length=500)
    location: Optional[str] = Field(default=None, max_length=200)
    brand_story: Optional[str] = Field(default=None, max_length=8000)


class ReviewIn(BaseModel):
    action: Literal["approve", "reject", "needs_review", "requeue_research"] = ...
    notes: Optional[str] = Field(default=None, max_length=500)


class SourceToggleIn(BaseModel):
    enabled: bool


# ──────────────────────────────────────────────────────────────────────
# Stats & sources
# ──────────────────────────────────────────────────────────────────────


async def _summarize(result: Any) -> dict[str, Any]:
    if result is None:
        return {}
    if isinstance(result, dict):
        return {k: (v.value if hasattr(v, "value") else v) for k, v in result.items()}
    return result


@router.get("/stats")
async def intelligence_stats(admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    return await engine.stats()


@router.get("/sources")
async def intelligence_sources(admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    return await engine.list_sources()


@router.post("/sources/{source_id}/active")
async def set_intelligence_source_active(
    source_id: str,
    body: SourceToggleIn,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Enable or disable an engine discovery source and record the decision."""
    updated = await engine.set_source_enabled(source_id, body.enabled)
    if updated is None:
        raise NotFoundError("Intelligence source not found")
    name = updated.get("name") or source_id
    try:
        audit_entity_id: Optional[UUID] = UUID(source_id)
    except (ValueError, TypeError):
        audit_entity_id = None
    await write_audit(
        db,
        action=AuditAction.ENABLE.value if body.enabled else AuditAction.DISABLE.value,
        actor_id=admin.id,
        entity_type="intelligence_source",
        entity_id=audit_entity_id,
        detail=f"Source {name} ({source_id}) {'enabled' if body.enabled else 'disabled'}",
    )
    await db.commit()
    return updated


# ──────────────────────────────────────────────────────────────────────
# Discovery
# ──────────────────────────────────────────────────────────────────────


@router.post("/discovery/run")
async def discovery_run(
    body: DiscoveryIn,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await _run_or_log(
        db,
        stage=IngestionStage.DISCOVERY.value,
        input_url=None,
        payload={"action": "discovery_run", "limit": body.limit},
        action=lambda: engine.discover_candidates(limit=body.limit),
        summarize=lambda r: r if isinstance(r, dict) else {"result": r},
    )


# ──────────────────────────────────────────────────────────────────────
# Research
# ──────────────────────────────────────────────────────────────────────


@router.post("/research/url")
async def research_url(body: ResearchUrlIn, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    return await _run_or_log(
        db,
        stage=IngestionStage.RESEARCHED.value,
        input_url=body.url,
        payload={"action": "research_url", "input_url": body.url, "brand_name": body.brand_name, "category": body.category},
        action=lambda: engine.research_brand_by_url(
            url=body.url, brand_name=body.brand_name, category=body.category
        ),
        summarize=lambda r: r if isinstance(r, dict) else {"result": r},
    )


@router.post("/research/batch")
async def research_batch(body: ResearchBatchIn, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    return await _run_or_log(
        db,
        stage=IngestionStage.RESEARCHED.value,
        input_url=None,
        payload={"action": "research_batch", "batch_size": body.batch_size},
        action=lambda: engine.research_pending_batch(batch_size=body.batch_size),
        summarize=lambda rows: {"researched": len(rows) if isinstance(rows, list) else 0},
    )


@router.post("/research/{brand_id}")
async def research_brand(brand_id: str, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    return await _run_or_log(
        db,
        stage=IngestionStage.RESEARCHED.value,
        input_url=None,
        payload={"action": "research_brand", "brand_id": brand_id},
        action=lambda: engine.research_brand(brand_id),
        summarize=lambda r: r if isinstance(r, dict) else {"result": r},
    )


# ──────────────────────────────────────────────────────────────────────
# Evaluate
# ──────────────────────────────────────────────────────────────────────


@router.post("/evaluate/batch")
async def evaluate_batch(body: EvaluateIn = EvaluateIn(), admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    return await _run_or_log(
        db,
        stage=IngestionStage.SCORE.value,
        input_url=None,
        payload={"action": "evaluate_batch", "use_ai": body.use_ai},
        action=lambda: engine.evaluate_all_researched(use_ai=body.use_ai),
        summarize=lambda rows: {"evaluated": len(rows) if isinstance(rows, list) else 0},
    )


@router.post("/evaluate/{brand_id}")
async def evaluate_brand(brand_id: str, body: EvaluateIn = EvaluateIn(), admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    result = await engine.evaluate_brand(brand_id, use_ai=body.use_ai)
    if result is None:
        raise NotFoundError("Research candidate not found")
    return result


# ──────────────────────────────────────────────────────────────────────
# Candidates
# ──────────────────────────────────────────────────────────────────────


@router.get("/candidates")
async def list_candidates(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    admin: User = Depends(get_admin_user),
):
    if status:
        allowed = {"DISCOVERED", "RESEARCHED", "EVALUATED", "NEEDS_REVIEW", "APPROVED", "REJECTED", "RESEARCHABLE_AGAIN"}
        if status.upper() not in allowed:
            raise HTTPException(status_code=422, detail=f"Unknown status. Use one of: {', '.join(sorted(allowed))}")
    return await engine.list_candidates(status=status.upper() if status else None, limit=limit)


@router.get("/candidates/{brand_id}")
async def candidate_dossier(brand_id: str, admin: User = Depends(get_admin_user)):
    dossier = await engine.get_dossier(brand_id)
    if dossier is None:
        raise NotFoundError("Research candidate not found")
    # Preview uses the same planning code as publishing, so the admin sees
    # exactly which extracted products will be kept, renamed or skipped.
    dossier["publish_preview"] = publish_service.preview_products(dossier)
    return dossier


@router.patch("/candidates/{brand_id}")
async def edit_candidate(brand_id: str, body: CandidatePatch, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    patch = body.model_dump(exclude_none=True)
    if not patch:
        raise ConflictError("No editable fields supplied")
    updated = await engine.edit_candidate(brand_id, patch, reviewer=admin.email)
    if updated is None:
        raise NotFoundError("Research candidate not found")
    await write_audit(
        db, action=AuditAction.UPDATE.value, actor_id=admin.id,
        entity_type="intelligence_candidate", entity_id=None,
        detail=f"Edited {brand_id}: {', '.join(patch)}",
    )
    await db.commit()
    return updated


@router.post("/candidates/{brand_id}/review")
async def review_candidate(brand_id: str, body: ReviewIn, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    updated = await engine.review_candidate(brand_id, body.action, reviewer=admin.email, notes=body.notes)
    if updated is None:
        raise NotFoundError("Research candidate not found")
    await write_audit(
        db,
        action=AuditAction.APPROVE.value if body.action == "approve" else AuditAction.REJECT.value,
        actor_id=admin.id,
        entity_type="intelligence_candidate",
        entity_id=None,
        detail=f"{body.action} {brand_id}",
    )
    await db.commit()
    return updated


# ──────────────────────────────────────────────────────────────────────
# Publish
# ──────────────────────────────────────────────────────────────────────


@router.post("/candidates/{brand_id}/publish")
async def publish_candidate(brand_id: str, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    dossier = await engine.get_dossier(brand_id)
    if dossier is None:
        raise NotFoundError("Research candidate not found")
    job = await _start_run(db, stage=IngestionStage.PUBLISHED.value, payload={"action": "publish", "brand_id": brand_id, "admin": admin.email})
    try:
        summary = await publish_service.publish_dossier(db, dossier, published_by=admin.email)
    except ConflictError as exc:
        await _finish_run(db, job, error=exc.message)
        raise
    except Exception as exc:  # noqa: BLE001
        await _finish_run(db, job, error=str(exc))
        raise
    await _finish_run(db, job, result=summary)
    return summary


# ──────────────────────────────────────────────────────────────────────
# Published brands
# ──────────────────────────────────────────────────────────────────────


@router.get("/published")
async def published_brands(admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(Brand)
            .where(Brand.publication_status == PublicationStatus.PUBLISHED.value)
            .order_by(Brand.published_at.desc().nullslast())
        )
    ).scalars().all()
    return [
        {
            "id": str(b.id),
            "name": b.name,
            "slug": b.slug,
            "domain": b.domain,
            "publication_status": b.publication_status,
            "published_at": b.published_at.isoformat() if b.published_at else None,
            "editorial_score": float(b.editorial_score) if b.editorial_score is not None else None,
            "image_permission_status": b.image_permission_status,
        }
        for b in rows
    ]


# ──────────────────────────────────────────────────────────────────────
# Runs & audit
# ──────────────────────────────────────────────────────────────────────


async def _run_or_log(
    db: AsyncSession,
    stage: str,
    input_url: Optional[str],
    payload: dict[str, Any],
    action: Any,
    summarize: Any,
) -> dict[str, Any]:
    """Run an engine operation and persist an ingestion job + audit log."""
    try:
        result = await action()
        summary = summarize(result) if result is not None else {}
        await _start_run(db, stage=stage, payload={**payload, "input_url": input_url}, result=summary)
        return summary
    except Exception as exc:  # noqa: BLE001
        await _start_run(db, stage=stage, payload={**payload, "input_url": input_url}, error=str(exc))
        raise


async def _start_run(
    db: AsyncSession,
    stage: str,
    payload: dict[str, Any],
    result: Any = None,
    error: Optional[str] = None,
) -> Any:
    """Create an ingestion_job row and return its ID."""
    job = IngestionJob(
        stage=stage,
        entity_type=payload.get("entity_type") or "brand",
        input_url=payload.get("input_url"),
        error_message=error,
        extracted={"pipeline": ENGINE_MARKER, "action": payload.get("action"), "result": result, "brand_id": payload.get("brand_id")},
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


async def _finish_run(
    db: AsyncSession,
    job: Any,
    result: Any = None,
    error: Optional[str] = None,
) -> None:
    """Finalise an ingestion_job: set result or error, and completion timestamp."""
    if result is not None:
        job.extracted = {**(job.extracted or {}), "result": result}
    job.error_message = error
    job.completed_at = datetime.now(timezone.utc)
    job.stage = "completed" if not error else "failed"
    await db.commit()


# ──────────────────────────────────────────────────────────────────────
# Runs listing
# ──────────────────────────────────────────────────────────────────────


@router.get("/runs")
async def intelligence_runs(limit: int = Query(default=50, ge=1, le=200), admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(IngestionJob)
            .where(IngestionJob.extracted["pipeline"].astext == ENGINE_MARKER)
            .order_by(IngestionJob.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "stage": r.stage,
            "action": (r.extracted or {}).get("action"),
            "input_url": r.input_url,
            "error": r.error_message,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "result": (r.extracted or {}).get("result"),
        }
        for r in rows
    ]


@router.get("/audit")
async def intelligence_audit(limit: int = Query(default=50, ge=1, le=200), admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.entity_type.in_(["intelligence_candidate", "brand"]))
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "action": r.action,
            "entity_type": r.entity_type,
            "detail": r.detail,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
