from typing import Any, Dict, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.enums import AuditAction, SubmissionStatus
from app.core.errors import ForbiddenError
from app.modules.auth.deps import get_current_user_optional
from app.modules.auth.service import write_audit
from app.modules.security.urls import validate_external_url
from app.modules.submissions.models import Submission
from app.modules.users.models import User

router = APIRouter(prefix="/submissions", tags=["submissions"])

class SubmissionIn(BaseModel):
    kind: str = Field(..., pattern="^(brand|product|event|correction)$")
    title: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    source_url: Optional[str] = None
    notes: Optional[str] = None

class SubmissionOut(BaseModel):
    id: UUID
    kind: str
    status: str
    title: Optional[str] = None
    class Config:
        from_attributes = True

@router.post("", response_model=SubmissionOut)
async def create_submission(body: SubmissionIn, request: Request, user: Optional[User] = Depends(get_current_user_optional), db: AsyncSession = Depends(get_db)):
    if body.kind in ("brand", "product", "event") and not (body.title or body.payload.get("name") or body.payload.get("title")):
        raise ForbiddenError("Title or name is required")
    source_url = validate_external_url(body.source_url, field="source_url")
    payload = dict(body.payload)
    if isinstance(payload.get("email"), str):
        payload["email"] = payload["email"].strip()[:320]
    sub = Submission(kind=body.kind, status=SubmissionStatus.RECEIVED.value, submitter_id=user.id if user else None, submitter_email=user.email if user else None, title=body.title or body.payload.get("name") or body.payload.get("title"), payload=payload, source_url=source_url, notes=body.notes)
    db.add(sub)
    await db.flush()
    await write_audit(db, action=AuditAction.SUBMIT.value, actor_id=user.id if user else None, entity_type="submission", entity_id=sub.id, ip_address=request.client.host if request.client else None)
    return SubmissionOut.model_validate(sub)
