"""Public Sale Radar endpoints for the UNFOUND frontend.

These endpoints proxy the documented Sale Radar API contract. Every offer keeps
``official_product_url`` so the frontend links buyers to the brand's own store.
Scan execution is admin-only and always resolves an explicit, limited scope
before any outbound request is made.
"""
from __future__ import annotations

import re
from math import ceil
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.enums import PublicationStatus
from app.core.errors import AppError, NotFoundError
from app.modules.auth.deps import get_admin_user
from app.modules.brands.models import Brand
from app.modules.images.service import attach_images_to_offers
from app.modules.products.models import Product
from app.modules.sale_radar.service import SaleRadarError, get_sale_radar_service
from app.modules.security.urls import validate_external_url
from app.modules.users.models import User

router = APIRouter(prefix="/sale-radar", tags=["sale-radar"])

_EVIDENCE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


class InspectIn(BaseModel):
    url: str = Field(min_length=4, max_length=2048)


class ScanScopeIn(BaseModel):
    mode: str = Field(default="manual", pattern="^(manual|manual_live)$")
    force_live: bool = False
    brand_ids: list[str] = Field(default_factory=list, max_length=100)
    product_ids: list[str] = Field(default_factory=list, max_length=200)
    limit: Optional[int] = Field(default=None, ge=1, le=200)


class ScanIn(ScanScopeIn):
    confirm: bool = False
    acknowledge_large_scan: bool = False
    expected_products: Optional[int] = Field(default=None, ge=0)


class VerifyIn(BaseModel):
    force_live: bool = False


def _parse_ids(values: list[str], field: str) -> list[UUID]:
    parsed: list[UUID] = []
    for value in values:
        try:
            parsed.append(UUID(str(value)))
        except (ValueError, TypeError):
            raise AppError(f"{field} contains an invalid UUID", code="validation_error", status_code=422)
    return parsed


async def _resolve_scan_scope(db: AsyncSession, body: ScanScopeIn) -> dict:
    settings = get_settings()
    default_limit = max(1, int(settings.sale_radar_scan_default_limit))
    max_limit = max(default_limit, int(settings.sale_radar_scan_max_limit))
    threshold = max(1, int(settings.sale_radar_scan_confirm_threshold))
    requested_limit = body.limit if body.limit is not None else default_limit
    if requested_limit > max_limit:
        raise AppError(
            f"limit must not exceed the configured scan maximum of {max_limit} products",
            code="scan_limit_exceeded",
            status_code=422,
        )
    brand_uuids = _parse_ids(body.brand_ids, "brand_ids")
    product_uuids = _parse_ids(body.product_ids, "product_ids")

    base_filters = [
        Product.publication_status == PublicationStatus.PUBLISHED.value,
        Product.archived_at.is_(None),
        Product.official_url.isnot(None),
        Product.official_url != "",
        Brand.publication_status == PublicationStatus.PUBLISHED.value,
        Brand.archived_at.is_(None),
    ]
    total_catalogue = (
        await db.execute(
            select(func.count()).select_from(Product).join(Brand, Product.brand_id == Brand.id).where(*base_filters)
        )
    ).scalar_one()

    filters = list(base_filters)
    if brand_uuids:
        filters.append(Product.brand_id.in_(brand_uuids))
    if product_uuids:
        filters.append(Product.id.in_(product_uuids))
    rows = (
        await db.execute(
            select(Product.id, Product.name, Product.brand_id, Brand.name.label("brand_name"))
            .join(Brand, Product.brand_id == Brand.id)
            .where(*filters)
            .order_by(Product.name.asc(), Product.id.asc())
        )
    ).all()
    matched = len(rows)
    selected = rows[:requested_limit]
    selected_ids = [str(row.id) for row in selected]
    requires_large = len(selected_ids) > threshold
    return {
        "mode": body.mode,
        "force_live": bool(body.force_live),
        "brand_ids": [str(x) for x in brand_uuids],
        "product_ids": [str(x) for x in product_uuids],
        "limit": requested_limit,
        "default_limit": default_limit,
        "max_limit": max_limit,
        "confirm_threshold": threshold,
        "total_catalogue_products": int(total_catalogue or 0),
        "matched_products": matched,
        "will_check": len(selected_ids),
        "is_full_catalogue": matched > 0 and len(selected_ids) >= matched and matched >= int(total_catalogue or 0),
        "requires_large_confirmation": requires_large,
        "selected_product_ids": selected_ids,
        "sample": [
            {"product_id": str(row.id), "name": row.name, "brand_name": row.brand_name}
            for row in selected[:10]
        ],
    }


@router.get("/health")
async def sale_radar_health():
    return await get_sale_radar_service().health()


@router.get("/offers")
async def list_offers(
    status: Optional[str] = Query(None, description="active | expired | unavailable | unverified | all"),
    category: Optional[str] = None,
    brand_id: Optional[str] = None,
    search: Optional[str] = None,
    flagged_only: bool = False,
    genuine_only: bool = False,
    sort: str = Query("radar_score", description="radar_score | discount | price_asc | recent"),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    result = await get_sale_radar_service().offers(
        {
            "status": status,
            "category": category,
            "brand_id": brand_id,
            "search": search,
            "flagged_only": "true" if flagged_only else None,
            "genuine_only": "true" if genuine_only else None,
            "sort": sort,
            "limit": limit,
        }
    )
    offers = result.get("offers")
    if offers:
        result["offers"] = await attach_images_to_offers(db, offers)
    return result


@router.get("/offers/{offer_id}")
async def get_offer(offer_id: str, db: AsyncSession = Depends(get_db)):
    result = await get_sale_radar_service().offer(offer_id)
    if result.get("offer_id"):
        attached = await attach_images_to_offers(db, [result])
        return attached[0]
    return result


@router.post("/offers/{offer_id}/verify")
async def verify_offer(
    offer_id: str,
    body: Optional[VerifyIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Re-verify one offer. Editor-only: it may make an outbound request."""
    body = body or VerifyIn()
    result = await get_sale_radar_service().verify_offer(offer_id, force_live=body.force_live)
    attached = await attach_images_to_offers(db, [result])
    return attached[0]


@router.get("/offers/{offer_id}/history")
async def get_offer_history(offer_id: str):
    return await get_sale_radar_service().history(offer_id)


@router.get("/evidence/{filename}")
async def get_evidence(filename: str, admin: User = Depends(get_admin_user)):
    """Editor-only proxy for raw source evidence snapshots."""
    if not _EVIDENCE_FILENAME_RE.match(filename) or ".." in filename:
        raise NotFoundError("Evidence snapshot not found")
    payload = await get_sale_radar_service().evidence(filename)
    media_type = payload.get("content_type") or "text/html; charset=utf-8"
    return Response(content=payload.get("content") or "", media_type=media_type.split(";")[0])


@router.get("/summary")
async def radar_summary():
    return await get_sale_radar_service().summary()


@router.get("/map-ready")
async def radar_map_ready():
    return await get_sale_radar_service().map_ready()


@router.get("/brands")
async def radar_brands():
    return await get_sale_radar_service().brands()


@router.get("/categories")
async def radar_categories():
    return await get_sale_radar_service().categories()


@router.post("/scans/plan")
async def plan_scan(
    body: Optional[ScanScopeIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Show the exact scope a scan would cover. Makes no outbound request."""
    return await _resolve_scan_scope(db, body or ScanScopeIn())


@router.post("/scans/run")
async def run_scan(
    body: Optional[ScanIn] = None,
    admin: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Run a bounded verification cycle. Admin only and confirmation-gated."""
    body = body or ScanIn()
    scope = await _resolve_scan_scope(db, body)
    if scope["matched_products"] == 0:
        raise AppError("No published products match this scan scope", code="empty_scan_scope", status_code=422, details={"scope": scope})
    if not body.confirm:
        raise AppError(
            "Scan confirmation is required. Review the scope and confirm before running.",
            code="confirmation_required",
            status_code=422,
            details={"scope": scope},
        )
    if body.expected_products is not None and body.expected_products != scope["will_check"]:
        raise AppError(
            "Scan scope changed. Review the current scope and confirm again.",
            code="scan_scope_changed",
            status_code=422,
            details={"scope": scope},
        )
    if scope["requires_large_confirmation"] and (
        not body.acknowledge_large_scan
        or body.expected_products != scope["will_check"]
    ):
        raise AppError(
            "This scan is larger than the conservative limit. Explicit acknowledgement with the exact product count is required.",
            code="large_scan_confirmation_required",
            status_code=422,
            details={"scope": scope},
        )
    try:
        result = await get_sale_radar_service().scan(
            {
                "mode": body.mode,
                "force_live": bool(body.force_live),
                "product_ids": scope["selected_product_ids"],
                "limit": len(scope["selected_product_ids"]),
            }
        )
    except SaleRadarError:
        raise
    result["scope"] = {k: v for k, v in scope.items() if k != "selected_product_ids"}
    return result


@router.post("/inspect-url")
async def inspect_url(body: InspectIn, admin: User = Depends(get_admin_user)):
    """Inspect one official product URL. Admin only: it fetches the page."""
    settings = get_settings()
    url = body.url.strip()
    if url.startswith("snapshot://"):
        if (settings.sale_radar_mode or "").strip().lower() != "mock":
            raise AppError(
                "Bundled snapshot presets are only available in Sale Radar mock mode.",
                code="demo_preset_disabled",
                status_code=422,
            )
    else:
        url = validate_external_url(url, field="url", allow_blank=False)
    return await get_sale_radar_service().inspect_url(url)
