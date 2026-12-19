"""Backend Image Engine endpoints.

Public routes retrieve the current approved image and pending candidates for
products, brands and editorial collections. Admin routes inspect provenance,
request alternatives from the existing Intelligence Engine image store, and
explicitly approve or reject candidates. Approval is the only action that changes
a catalogue image.
"""
from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import AppError
from app.modules.auth.deps import get_admin_user, get_current_user_optional
from app.modules.collections.service import CollectionService
from app.modules.images import service as image_service
from app.modules.users.models import User

router = APIRouter(prefix="/images", tags=["images"])
admin_router = APIRouter(prefix="/admin/images", tags=["admin-images"])


@router.get("/products/{product_id}")
async def product_images(product_id: UUID, db: AsyncSession = Depends(get_db)):
    return await image_service.inspect_entity(db, "product", product_id, require_published=True)


@router.get("/brands/{brand_id}")
async def brand_images(brand_id: UUID, db: AsyncSession = Depends(get_db)):
    return await image_service.inspect_entity(db, "brand", brand_id, require_published=True)


@router.get("/collections/share/{share_slug}")
async def shared_collection_images(share_slug: str, db: AsyncSession = Depends(get_db)):
    collection = await CollectionService(db).get_public_by_share_slug(share_slug)
    return await image_service.resolve_collection_images(db, collection)


@router.get("/collections/{collection_id}")
async def collection_images(
    collection_id: UUID,
    user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    collection = await CollectionService(db).get_for_viewer(collection_id, user)
    return await image_service.resolve_collection_images(db, collection)


# ---------------------------------------------------------------------------
# Admin: inspect, alternatives and explicit approval
# ---------------------------------------------------------------------------

class AlternativesIn(BaseModel):
    refresh: bool = Field(default=False, description="Ask the engine to re-research this brand first")
    limit: Optional[int] = Field(default=None, ge=1, le=50)


class ApproveIn(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)
    permission_status: Optional[str] = Field(
        default=None,
        description="source_display | allowed | attribution_required. Defaults from candidate permission.",
    )


class RejectIn(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)


class BackfillIn(BaseModel):
    limit: Optional[int] = Field(default=None, ge=1, le=5000)


class KeepIn(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=1000)


@admin_router.get("/photo-check")
async def admin_photo_check(
    view: str = Query(default="review", pattern="^(review|missing)$"),
    entity_type: str = Query(default="all", pattern="^(all|product|brand)$"),
    brand_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    status: str = Query(default="all"),
    q: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    if status not in image_service.PHOTO_CHECK_STATUSES:
        raise AppError(
            "status must be one of: all, missing, pending, unknown, restricted",
            code="validation_error",
            status_code=422,
        )
    return await image_service.photo_check_overview(
        db,
        view=view,
        entity_type=entity_type,
        brand_id=brand_id,
        product_id=product_id,
        status=status,
        q=q,
        page=page,
        page_size=page_size,
    )


@admin_router.get("/candidates")
async def admin_list_candidates(
    status: Optional[str] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    entity_id: Optional[str] = Query(default=None),
    brand_id: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    page: int = Query(default=1, ge=1),
    page_size: Optional[int] = Query(default=None, ge=1, le=200),
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await image_service.list_candidates(
        db,
        status=status,
        entity_type=entity_type,
        entity_id=entity_id,
        brand_id=brand_id,
        product_id=product_id,
        limit=limit,
        page=page,
        page_size=page_size,
    )


@admin_router.get("/assets/{asset_id}")
async def admin_get_asset(
    asset_id: UUID,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await image_service.get_asset(db, asset_id)


@admin_router.get("/entities/{entity_type}/{entity_id}")
async def admin_inspect_entity(
    entity_type: str,
    entity_id: UUID,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await image_service.inspect_entity(
        db,
        entity_type,
        entity_id,
        require_published=False,
        include_history=True,
        include_candidates=True,
    )


@admin_router.post("/entities/{entity_type}/{entity_id}/keep")
async def admin_keep_current_image(
    entity_type: str,
    entity_id: UUID,
    body: Optional[KeepIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Record an explicit Keep decision for the current catalogue image."""
    body = body or KeepIn()
    return await image_service.keep_current_image(
        db,
        entity_type,
        entity_id,
        actor_email=admin.email,
        actor_id=admin.id,
        notes=body.notes,
    )


@admin_router.post("/entities/{entity_type}/{entity_id}/alternatives")
async def admin_request_alternatives(
    entity_type: str,
    entity_id: UUID,
    body: Optional[AlternativesIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    body = body or AlternativesIn()
    return await image_service.request_alternatives(
        db,
        entity_type,
        entity_id,
        refresh=body.refresh,
        limit=body.limit,
        actor_email=admin.email,
    )


@admin_router.post("/candidates/{asset_id}/approve")
async def admin_approve_candidate(
    asset_id: UUID,
    body: Optional[ApproveIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    body = body or ApproveIn()
    return await image_service.approve_candidate(
        db,
        asset_id,
        actor_email=admin.email,
        actor_id=admin.id,
        notes=body.notes,
        permission_status=body.permission_status,
    )


@admin_router.post("/candidates/{asset_id}/reject")
async def admin_reject_candidate(
    asset_id: UUID,
    body: Optional[RejectIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    body = body or RejectIn()
    return await image_service.reject_candidate(
        db,
        asset_id,
        actor_email=admin.email,
        actor_id=admin.id,
        notes=body.notes,
    )


@admin_router.post("/backfill")
async def admin_backfill_images(
    body: Optional[BackfillIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    body = body or BackfillIn()
    return await image_service.backfill_existing(db, limit=body.limit)
