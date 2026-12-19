from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.enums import AuditAction, PublicationStatus, SubmissionStatus
from app.core.errors import NotFoundError
from app.core.transitions import validate_publication_transition, validate_submission_transition
from app.modules.analytics.models import AuditLog
from app.modules.auth.deps import get_admin_user
from app.modules.auth.service import write_audit
from app.modules.brands.models import Brand
from app.modules.events.models import Event
from app.modules.products.models import Product
from app.modules.sources.models import Source
from app.modules.submissions.models import Submission
from app.modules.users.models import User

router = APIRouter(prefix="/admin", tags=["admin"])

class StatusIn(BaseModel):
    status: PublicationStatus
    notes: Optional[str] = None

class ReviewIn(BaseModel):
    status: SubmissionStatus
    reviewer_notes: Optional[str] = None

def _apply_publication_status(entity, target: str, now: datetime) -> None:
    """Set status and keep lifecycle timestamps consistent."""
    entity.publication_status = target
    if target == PublicationStatus.PUBLISHED.value:
        if not getattr(entity, "published_at", None):
            entity.published_at = now
        entity.archived_at = None
    elif target == PublicationStatus.ARCHIVED.value:
        entity.archived_at = now

@router.get("/submissions")
async def list_submissions(status: Optional[SubmissionStatus] = None, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    q = select(Submission).order_by(Submission.created_at.asc())
    if status:
        q = q.where(Submission.status == status.value)
    rows = (await db.execute(q)).scalars().all()
    return [{"id": str(r.id), "kind": r.kind, "status": r.status, "title": r.title} for r in rows]

@router.post("/submissions/{submission_id}/review")
async def review_submission(submission_id: UUID, body: ReviewIn, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    sub = (await db.execute(select(Submission).where(Submission.id == submission_id))).scalar_one_or_none()
    if not sub:
        raise NotFoundError("Submission not found")
    target = validate_submission_transition(sub.status, body.status.value)
    sub.status = target
    if body.reviewer_notes is not None:
        sub.reviewer_notes = body.reviewer_notes
    await write_audit(db, action=AuditAction.APPROVE.value if target == SubmissionStatus.ACCEPTED.value else AuditAction.REJECT.value if target == SubmissionStatus.REJECTED.value else AuditAction.UPDATE.value, actor_id=admin.id, entity_type="submission", entity_id=sub.id, detail=body.reviewer_notes)
    return {"id": str(sub.id), "status": sub.status}

@router.post("/brands/{brand_id}/status")
async def brand_status(brand_id: UUID, body: StatusIn, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    b = (await db.execute(select(Brand).where(Brand.id == brand_id))).scalar_one_or_none()
    if not b:
        raise NotFoundError("Brand not found")
    target = validate_publication_transition(b.publication_status, body.status.value)
    _apply_publication_status(b, target, datetime.now(timezone.utc))
    await write_audit(db, action=AuditAction.APPROVE.value if target == PublicationStatus.PUBLISHED.value else AuditAction.REJECT.value if target in (PublicationStatus.REJECTED.value, PublicationStatus.ARCHIVED.value) else AuditAction.UPDATE.value, actor_id=admin.id, entity_type="brand", entity_id=b.id, detail=body.notes)
    return {"id": str(b.id), "publication_status": b.publication_status}

@router.post("/products/{product_id}/status")
async def product_status(product_id: UUID, body: StatusIn, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    p = (await db.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
    if not p:
        raise NotFoundError("Product not found")
    target = validate_publication_transition(p.publication_status, body.status.value)
    _apply_publication_status(p, target, datetime.now(timezone.utc))
    await write_audit(db, action=AuditAction.APPROVE.value if target == PublicationStatus.PUBLISHED.value else AuditAction.REJECT.value if target in (PublicationStatus.REJECTED.value, PublicationStatus.ARCHIVED.value) else AuditAction.UPDATE.value, actor_id=admin.id, entity_type="product", entity_id=p.id, detail=body.notes)
    return {"id": str(p.id), "publication_status": p.publication_status}

@router.post("/events/{event_id}/status")
async def event_status(event_id: UUID, body: StatusIn, admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    e = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not e:
        raise NotFoundError("Event not found")
    target = validate_publication_transition(e.publication_status, body.status.value)
    _apply_publication_status(e, target, datetime.now(timezone.utc))
    await write_audit(db, action=AuditAction.APPROVE.value if target == PublicationStatus.PUBLISHED.value else AuditAction.REJECT.value if target in (PublicationStatus.REJECTED.value, PublicationStatus.ARCHIVED.value) else AuditAction.UPDATE.value, actor_id=admin.id, entity_type="event", entity_id=e.id, detail=body.notes)
    return {"id": str(e.id), "publication_status": e.publication_status}

@router.get("/sources")
async def list_sources(admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Source).order_by(Source.domain))).scalars().all()
    return [{"id": str(r.id), "name": r.name, "domain": r.domain, "is_active": r.is_active, "allows_indexing": r.allows_indexing} for r in rows]

@router.post("/sources/{source_id}/active")
async def set_source_active(source_id: UUID, active: bool = Query(...), admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    src = (await db.execute(select(Source).where(Source.id == source_id))).scalar_one_or_none()
    if not src:
        raise NotFoundError("Source not found")
    src.is_active = active
    await write_audit(db, action=AuditAction.ENABLE.value if active else AuditAction.DISABLE.value, actor_id=admin.id, entity_type="source", entity_id=src.id)
    return {"id": str(src.id), "is_active": src.is_active}

@router.get("/audit-logs")
async def audit_logs(limit: int = Query(50, ge=1, le=200), admin: User = Depends(get_admin_user), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(AuditLog, User.email)
            .outerjoin(User, AuditLog.actor_id == User.id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": str(r.id),
            "action": r.action,
            "actor_id": str(r.actor_id) if r.actor_id else None,
            "actor_email": email,
            "entity_type": r.entity_type,
            "entity_id": str(r.entity_id) if r.entity_id else None,
            "detail": r.detail,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r, email in rows
    ]
