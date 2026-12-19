"""Image Engine backend service.

- Reads existing catalogue images and provenance.
- Requests relevant alternatives from the existing Intelligence Engine image store.
- Stores alternatives as candidates; never changes an approved image automatically.
- Resolves images for products, brands, editorial collections and Sale Radar offers.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from math import ceil
from sqlalchemy import case, func, literal, or_, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import AuditAction, PublicationStatus
from app.core.errors import AppError, ConflictError, NotFoundError
from app.modules.auth.service import write_audit
from app.modules.brands.models import Brand
from app.modules.collections.models import Collection, CollectionItem
from app.modules.events.models import Event
from app.modules.evidence.models import Evidence
from app.modules.images import engine as image_engine
from app.modules.images.engine import ImageEngineUnavailableError
from app.modules.images.models import ImageAsset
from app.modules.products.models import Product

DISPLAYABLE_PERMISSIONS = {"allowed", "permitted", "source_display", "attribution_required"}
SUPPORTED_ENTITY_TYPES = ("product", "brand", "event")
APPROVAL_PERMISSIONS = {"source_display", "allowed", "attribution_required"}
_MANIFEST_RELATIVE = Path("scripts") / "output" / "official_images.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def _asset_dict(asset: ImageAsset) -> dict[str, Any]:
    displayable = asset.status == "current" and asset.permission_status in DISPLAYABLE_PERMISSIONS
    return {
        "id": str(asset.id),
        "entity_type": asset.entity_type,
        "entity_id": str(asset.entity_id),
        "brand_id": str(asset.brand_id) if asset.brand_id else None,
        "product_id": str(asset.product_id) if asset.product_id else None,
        "role": asset.role,
        "status": asset.status,
        "image_url": asset.image_url,
        "source_url": asset.source_url,
        "source_page_url": asset.source_page_url,
        "local_path": asset.local_path,
        "alt_text": asset.alt_text,
        "width": asset.width,
        "height": asset.height,
        "image_format": asset.image_format,
        "permission_status": asset.permission_status,
        "displayable": displayable,
        "licence_note": asset.licence_note,
        "attribution": asset.attribution,
        "provenance": asset.provenance or {},
        "engine_image_id": asset.engine_image_id,
        "engine_brand_id": asset.engine_brand_id,
        "engine_product_id": asset.engine_product_id,
        "approved_by": asset.approved_by,
        "approved_at": _iso(asset.approved_at),
        "reviewed_by": asset.reviewed_by,
        "reviewed_at": _iso(asset.reviewed_at),
        "review_notes": asset.review_notes,
        "created_at": _iso(asset.created_at),
        "updated_at": _iso(asset.updated_at),
    }


async def _load_entity(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID | str,
    *,
    require_published: bool = False,
) -> tuple[Any, Optional[Brand], Optional[Product]]:
    if entity_type not in SUPPORTED_ENTITY_TYPES:
        raise NotFoundError(f"Unsupported image entity type: {entity_type}")
    try:
        eid = entity_id if isinstance(entity_id, UUID) else UUID(str(entity_id))
    except (ValueError, TypeError):
        raise NotFoundError("Entity not found")
    model = {"product": Product, "brand": Brand, "event": Event}[entity_type]
    entity = (await session.execute(select(model).where(model.id == eid))).scalar_one_or_none()
    if entity is None:
        raise NotFoundError(f"{entity_type.capitalize()} not found")
    if require_published:
        if (
            getattr(entity, "publication_status", None) != PublicationStatus.PUBLISHED.value
            or getattr(entity, "archived_at", None) is not None
        ):
            raise NotFoundError(f"{entity_type.capitalize()} not found")
    if entity_type == "brand":
        return entity, entity, None
    if entity_type == "product":
        brand = (await session.execute(select(Brand).where(Brand.id == entity.brand_id))).scalar_one_or_none()
        if brand is None:
            raise NotFoundError("Brand not found")
        return entity, brand, entity
    return entity, None, None


async def _latest_image_evidence(
    session: AsyncSession, entity_type: str, entity_id: UUID
) -> Optional[Evidence]:
    return (
        await session.execute(
            select(Evidence)
            .where(
                Evidence.entity_type == entity_type,
                Evidence.entity_id == entity_id,
                Evidence.evidence_type == "image_rights",
            )
            .order_by(Evidence.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


def _current_from_entity(
    entity_type: str,
    entity: Any,
    *,
    brand: Optional[Brand] = None,
    evidence: Optional[Evidence] = None,
) -> Optional[dict[str, Any]]:
    url = getattr(entity, "image_url", None)
    if not url:
        return None
    permission = getattr(entity, "image_permission_status", None) or "unknown"
    observed = evidence.observed_value if evidence else None
    source_url = observed if observed and str(observed).startswith(("http://", "https://")) else (
        url if str(url).startswith(("http://", "https://")) else None
    )
    source_page = evidence.source_url if evidence else getattr(entity, "official_url", None)
    local_path = url if str(url).startswith("/static/") else None
    provenance: dict[str, Any] = {
        "source": "catalogue_field",
        "retrieval_method": "entity_image_field",
        "persisted": False,
    }
    if evidence:
        provenance.update(
            {
                "evidence_id": str(evidence.id),
                "evidence_observed_value": observed,
                "evidence_notes": evidence.notes,
                "evidence_permission_status": evidence.permission_status,
                "evidence_review_status": evidence.review_status,
                "checked_at": _iso(evidence.checked_at),
            }
        )
    return {
        "id": None,
        "entity_type": entity_type,
        "entity_id": str(entity.id),
        "brand_id": str(brand.id) if brand else (str(entity.id) if entity_type == "brand" else None),
        "product_id": str(entity.id) if entity_type == "product" else None,
        "role": "primary",
        "status": "current",
        "image_url": url,
        "source_url": source_url,
        "source_page_url": source_page,
        "local_path": local_path,
        "alt_text": None,
        "width": None,
        "height": None,
        "image_format": None,
        "permission_status": permission,
        "displayable": permission in DISPLAYABLE_PERMISSIONS,
        "licence_note": evidence.notes if evidence else None,
        "attribution": None,
        "provenance": provenance,
        "engine_image_id": None,
        "engine_brand_id": None,
        "engine_product_id": None,
        "approved_by": None,
        "approved_at": _iso(getattr(entity, "published_at", None)),
        "reviewed_by": None,
        "reviewed_at": None,
        "review_notes": None,
        "created_at": None,
        "updated_at": None,
    }


async def inspect_entity(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID | str,
    *,
    require_published: bool = True,
    include_history: bool = False,
    include_candidates: bool = False,
) -> dict[str, Any]:
    entity, brand, _product = await _load_entity(
        session, entity_type, entity_id, require_published=require_published
    )
    current_asset = (
        await session.execute(
            select(ImageAsset)
            .where(
                ImageAsset.entity_type == entity_type,
                ImageAsset.entity_id == entity.id,
                ImageAsset.status == "current",
            )
            .order_by(ImageAsset.created_at.desc())
            .limit(1)
        )
    ).scalars().first()

    if current_asset is not None:
        current = _asset_dict(current_asset)
    else:
        evidence = await _latest_image_evidence(session, entity_type, entity.id)
        current = _current_from_entity(entity_type, entity, brand=brand, evidence=evidence)

    candidates: list[dict[str, Any]] = []
    if include_candidates:
        # Pending candidates are admin-only and never exposed publicly.
        pending = (
            await session.execute(
                select(ImageAsset)
                .where(
                    ImageAsset.entity_type == entity_type,
                    ImageAsset.entity_id == entity.id,
                    ImageAsset.status == "candidate",
                )
                .order_by(ImageAsset.created_at.desc())
            )
        ).scalars().all()
        candidates = [_asset_dict(a) for a in pending]

    payload: dict[str, Any] = {
        "entity_type": entity_type,
        "entity_id": str(entity.id),
        "name": getattr(entity, "name", None) or getattr(entity, "title", None),
        "current": current,
        "displayable": bool(current and current.get("displayable")),
        "missing": current is None,
        "notice": None,
    }
    if include_candidates:
        payload["candidates"] = candidates
        payload["candidate_count"] = len(candidates)
    if current is None:
        payload["notice"] = "No image is recorded for this record. No substitute image was added."
    elif not current.get("displayable"):
        payload["notice"] = "Existing image is kept. It is not displayable until rights are approved."
    elif include_candidates and candidates:
        payload["notice"] = "Existing image is kept until a replacement candidate is explicitly approved."

    if include_history:
        history = (
            await session.execute(
                select(ImageAsset)
                .where(ImageAsset.entity_type == entity_type, ImageAsset.entity_id == entity.id)
                .order_by(ImageAsset.created_at.desc())
            )
        ).scalars().all()
        payload["assets"] = [_asset_dict(a) for a in history]
        payload["rejected_count"] = sum(1 for a in history if a.status == "rejected")
        payload["superseded_count"] = sum(1 for a in history if a.status == "superseded")
    return payload


async def get_asset(session: AsyncSession, asset_id: UUID | str) -> dict[str, Any]:
    try:
        aid = asset_id if isinstance(asset_id, UUID) else UUID(str(asset_id))
    except (ValueError, TypeError):
        raise NotFoundError("Image asset not found")
    asset = (await session.execute(select(ImageAsset).where(ImageAsset.id == aid))).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("Image asset not found")
    return _asset_dict(asset)


def _parse_uuid_filter(value: Optional[str], field: str) -> tuple[Optional[UUID], bool]:
    if not value:
        return None, True
    try:
        return UUID(str(value)), True
    except (ValueError, TypeError):
        return None, False


async def list_candidates(
    session: AsyncSession,
    *,
    status: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    brand_id: Optional[str] = None,
    product_id: Optional[str] = None,
    limit: int = 100,
    page: int = 1,
    page_size: Optional[int] = None,
) -> dict[str, Any]:
    page = max(1, int(page or 1))
    size = max(1, min(int(page_size or limit or 100), 200))
    filters = []
    if status:
        filters.append(ImageAsset.status == status)
    if entity_type:
        filters.append(ImageAsset.entity_type == entity_type)
    eid, ok = _parse_uuid_filter(entity_id, "entity_id")
    if not ok:
        return {"count": 0, "total": 0, "page": page, "page_size": size, "pages": 0, "assets": []}
    if eid:
        filters.append(ImageAsset.entity_id == eid)
    bid, ok = _parse_uuid_filter(brand_id, "brand_id")
    if not ok:
        return {"count": 0, "total": 0, "page": page, "page_size": size, "pages": 0, "assets": []}
    if bid:
        filters.append(ImageAsset.brand_id == bid)
    pid, ok = _parse_uuid_filter(product_id, "product_id")
    if not ok:
        return {"count": 0, "total": 0, "page": page, "page_size": size, "pages": 0, "assets": []}
    if pid:
        filters.append(ImageAsset.product_id == pid)
    total = (
        await session.execute(select(func.count()).select_from(ImageAsset).where(*filters))
    ).scalar_one()
    query = (
        select(ImageAsset)
        .where(*filters)
        .order_by(ImageAsset.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    rows = (await session.execute(query)).scalars().all()
    return {
        "count": len(rows),
        "total": int(total),
        "page": page,
        "page_size": size,
        "pages": ceil(total / size) if total else 0,
        "assets": [_asset_dict(a) for a in rows],
    }


async def request_alternatives(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID | str,
    *,
    refresh: bool = False,
    limit: Optional[int] = None,
    actor_email: Optional[str] = None,
) -> dict[str, Any]:
    """Ask the existing Image Engine for relevant alternatives for one record.

    New references are stored as pending candidates. The catalogue record keeps
    its existing image until an admin explicitly approves a candidate.
    """
    settings = get_settings()
    if not settings.image_engine_enabled:
        raise ImageEngineUnavailableError(
            "Image Engine integration is disabled (IMAGE_ENGINE_ENABLED=false)."
        )
    if entity_type not in ("product", "brand"):
        entity, brand, _ = await _load_entity(session, entity_type, entity_id)
        return {
            "entity_type": entity_type,
            "entity_id": str(entity.id),
            "engine": {"enabled": True, "brand_matched": False, "refreshed": False},
            "created": 0,
            "count": 0,
            "candidates": [],
            "notice": "Image Engine alternatives are available for products and brands only.",
        }

    entity, brand, product = await _load_entity(session, entity_type, entity_id)
    assert brand is not None
    max_limit = max(1, min(int(limit or settings.image_engine_alternative_limit), 50))

    engine_brands = await image_engine.list_engine_brands(limit=1000)
    engine_brand = image_engine.match_engine_brand(brand, engine_brands)
    if engine_brand is None:
        return {
            "entity_type": entity_type,
            "entity_id": str(entity.id),
            "engine": {
                "enabled": True,
                "brand_matched": False,
                "engine_brand_id": None,
                "engine_brand_name": None,
                "refreshed": False,
            },
            "created": 0,
            "count": 0,
            "candidates": [],
            "notice": "No matching Image Engine brand was found for this record. No candidate was created.",
        }

    engine_brand_id = str(engine_brand["id"])
    refreshed = False
    retrieval_method = "engine_get_brand_images"
    if refresh:
        await image_engine.refresh_engine_brand(engine_brand_id)
        refreshed = True
        retrieval_method = "engine_get_brand_images_after_refresh"

    engine_images = await image_engine.get_engine_brand_images(engine_brand_id)
    engine_products = await image_engine.get_engine_brand_products(engine_brand_id)
    backend_products = (
        await session.execute(select(Product).where(Product.brand_id == brand.id))
    ).scalars().all()

    existing_assets = (
        await session.execute(
            select(ImageAsset).where(
                ImageAsset.entity_type == entity_type,
                ImageAsset.entity_id == entity.id,
            )
        )
    ).scalars().all()
    skip_urls = {
        (a.source_url or a.image_url)
        for a in existing_assets
        if a.source_url or a.image_url
    }
    if getattr(entity, "image_url", None):
        skip_urls.add(entity.image_url)

    now = _now().isoformat()
    if entity_type == "product" and product is not None:
        candidates = image_engine.product_alternatives(
            brand=brand,
            product=product,
            engine_brand=engine_brand,
            engine_brand_products=engine_products,
            backend_brand_products=backend_products,
            engine_images=engine_images,
            skip_urls=skip_urls,
            limit=max_limit,
            retrieval_method=retrieval_method,
            now=now,
        )
    else:
        candidates = image_engine.brand_alternatives(
            brand=brand,
            engine_brand=engine_brand,
            engine_brand_products=engine_products,
            backend_brand_products=backend_products,
            engine_images=engine_images,
            skip_urls=skip_urls,
            limit=max_limit,
            retrieval_method=retrieval_method,
            now=now,
        )

    for cand in candidates:
        session.add(
            ImageAsset(
                entity_type=entity_type,
                entity_id=entity.id,
                brand_id=brand.id,
                product_id=UUID(cand["product_id"]) if cand.get("product_id") else None,
                role=cand.get("role") or "primary",
                status="candidate",
                image_url=cand["image_url"],
                source_url=cand.get("source_url"),
                source_page_url=cand.get("source_page_url"),
                alt_text=cand.get("alt_text"),
                width=cand.get("width"),
                height=cand.get("height"),
                image_format=cand.get("image_format"),
                permission_status=cand.get("permission_status") or "unknown",
                licence_note=cand.get("licence_note"),
                attribution=cand.get("attribution"),
                provenance=cand.get("provenance") or {},
                engine_image_id=cand.get("engine_image_id"),
                engine_brand_id=cand.get("engine_brand_id"),
                engine_product_id=cand.get("engine_product_id"),
            )
        )
    await session.flush()

    pending = (
        await session.execute(
            select(ImageAsset)
            .where(
                ImageAsset.entity_type == entity_type,
                ImageAsset.entity_id == entity.id,
                ImageAsset.status == "candidate",
            )
            .order_by(ImageAsset.created_at.desc())
        )
    ).scalars().all()
    # Newest first, then highest alternative rank.
    pending_sorted = sorted(
        pending,
        key=lambda a: float((a.provenance or {}).get("alternative_rank") or 0),
        reverse=True,
    )

    current_asset = (
        await session.execute(
            select(ImageAsset)
            .where(
                ImageAsset.entity_type == entity_type,
                ImageAsset.entity_id == entity.id,
                ImageAsset.status == "current",
            )
            .order_by(ImageAsset.created_at.desc())
            .limit(1)
        )
    ).scalars().first()
    if current_asset is not None:
        current = _asset_dict(current_asset)
    else:
        current = _current_from_entity(entity_type, entity, brand=brand)

    if actor_email:
        await write_audit(
            session,
            action=AuditAction.CREATE.value,
            entity_type="image_asset",
            entity_id=entity.id,
            detail=(
                f"Requested {len(candidates)} image alternatives for {entity_type} {entity.id} "
                f"from Image Engine brand {engine_brand_id} ({actor_email})"
            ),
        )
    await session.flush()

    notice = None
    if not pending_sorted:
        notice = (
            "No product-specific alternatives were found in the Image Engine. "
            "No unrelated image was added."
            if entity_type == "product"
            else "No brand alternatives were found in the Image Engine. No unrelated image was added."
        )
    elif current is not None:
        notice = "Existing image is kept until a replacement candidate is explicitly approved."

    return {
        "entity_type": entity_type,
        "entity_id": str(entity.id),
        "engine": {
            "enabled": True,
            "brand_matched": True,
            "engine_brand_id": engine_brand_id,
            "engine_brand_name": engine_brand.get("name"),
            "refreshed": refreshed,
            "engine_image_count": len(engine_images),
            "engine_product_count": len(engine_products),
        },
        "created": len(candidates),
        "count": len(pending_sorted),
        "current": current,
        "candidates": [_asset_dict(a) for a in pending_sorted],
        "notice": notice,
    }


async def approve_candidate(
    session: AsyncSession,
    asset_id: UUID | str,
    *,
    actor_email: str,
    actor_id: Optional[UUID] = None,
    notes: Optional[str] = None,
    permission_status: Optional[str] = None,
) -> dict[str, Any]:
    """Explicitly approve one candidate and replace the current catalogue image."""
    try:
        aid = asset_id if isinstance(asset_id, UUID) else UUID(str(asset_id))
    except (ValueError, TypeError):
        raise NotFoundError("Image candidate not found")
    asset = (await session.execute(select(ImageAsset).where(ImageAsset.id == aid))).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("Image candidate not found")
    if asset.status == "current":
        return {"asset": _asset_dict(asset), "updated": False, "note": "Asset is already the current image."}
    if asset.status != "candidate":
        raise ConflictError(f"Image asset is {asset.status}, not a pending candidate")

    if permission_status is not None and permission_status not in APPROVAL_PERMISSIONS:
        raise AppError(
            "permission_status must be one of: source_display, allowed, attribution_required",
            code="validation_error",
            status_code=422,
        )
    entity, brand, product = await _load_entity(session, asset.entity_type, asset.entity_id, require_published=False)
    now = _now()
    final_permission = permission_status or (
        "allowed" if asset.permission_status in ("allowed", "permitted", "attribution_required") else "source_display"
    )
    new_image_url = asset.local_path or asset.image_url
    previous_image_url = getattr(entity, "image_url", None)
    previous_permission = getattr(entity, "image_permission_status", None)

    old_current = (
        await session.execute(
            select(ImageAsset).where(
                ImageAsset.entity_type == asset.entity_type,
                ImageAsset.entity_id == asset.entity_id,
                ImageAsset.status == "current",
                ImageAsset.id != asset.id,
            )
        )
    ).scalars().all()
    for old in old_current:
        old.status = "superseded"
        old_prov = dict(old.provenance or {})
        old_prov.update({"superseded_by": str(asset.id), "superseded_at": now.isoformat()})
        old.provenance = old_prov

    prov = dict(asset.provenance or {})
    prov.update(
        {
            "approved_by": actor_email,
            "approved_at": now.isoformat(),
            "approval_notes": notes,
            "replaces_image_url": previous_image_url,
            "replaces_permission_status": previous_permission,
        }
    )
    asset.provenance = prov
    asset.status = "current"
    asset.permission_status = final_permission
    asset.approved_by = actor_email
    asset.approved_at = now
    asset.reviewed_by = actor_email
    asset.reviewed_at = now
    asset.review_notes = notes

    setattr(entity, "image_url", new_image_url[:2048])
    setattr(entity, "image_permission_status", final_permission)

    evidence_source = asset.source_page_url or asset.source_url or new_image_url
    session.add(
        Evidence(
            entity_type=asset.entity_type,
            entity_id=asset.entity_id,
            source_url=(evidence_source or "")[:500],
            evidence_type="image_rights",
            observed_field="image_url",
            observed_value=asset.source_url or new_image_url,
            payload={
                "image_asset_id": str(asset.id),
                "replaces_image_url": previous_image_url,
                "permission_status": final_permission,
                "approved_by": actor_email,
                "approval_notes": notes,
                "engine_image_id": asset.engine_image_id,
                "engine_brand_id": asset.engine_brand_id,
                "engine_product_id": asset.engine_product_id,
                "provenance": prov,
            },
            reviewer_id=actor_id,
            permission_status=final_permission,
            review_status="verified",
            checked_at=now,
            notes=f"Approved via Image Engine integration by {actor_email}."
            + (f" {notes}" if notes else ""),
        )
    )
    await write_audit(
        session,
        action=AuditAction.APPROVE.value,
        actor_id=actor_id,
        entity_type="image_asset",
        entity_id=asset.id,
        detail=f"Approved image candidate for {asset.entity_type} {asset.entity_id}",
    )
    await session.flush()
    await session.refresh(asset)
    return {
        "updated": True,
        "asset": _asset_dict(asset),
        "entity": {
            "entity_type": asset.entity_type,
            "entity_id": str(asset.entity_id),
            "image_url": new_image_url,
            "image_permission_status": final_permission,
            "previous_image_url": previous_image_url,
            "previous_permission_status": previous_permission,
        },
        "brand_id": str(brand.id) if brand else None,
        "product_id": str(product.id) if product else None,
    }


async def reject_candidate(
    session: AsyncSession,
    asset_id: UUID | str,
    *,
    actor_email: str,
    actor_id: Optional[UUID] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    try:
        aid = asset_id if isinstance(asset_id, UUID) else UUID(str(asset_id))
    except (ValueError, TypeError):
        raise NotFoundError("Image candidate not found")
    asset = (await session.execute(select(ImageAsset).where(ImageAsset.id == aid))).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("Image candidate not found")
    if asset.status == "current":
        raise ConflictError("Cannot reject the current approved image. Approve a replacement first.")
    if asset.status != "candidate":
        raise ConflictError(f"Image asset is {asset.status}, not a pending candidate")
    now = _now()
    prov = dict(asset.provenance or {})
    prov.update({"rejected_by": actor_email, "rejected_at": now.isoformat(), "rejection_notes": notes})
    asset.provenance = prov
    asset.status = "rejected"
    asset.reviewed_by = actor_email
    asset.reviewed_at = now
    asset.review_notes = notes
    await write_audit(
        session,
        action=AuditAction.REJECT.value,
        actor_id=actor_id,
        entity_type="image_asset",
        entity_id=asset.id,
        detail=f"Rejected image candidate for {asset.entity_type} {asset.entity_id}",
    )
    await session.flush()
    await session.refresh(asset)
    return {"updated": True, "asset": _asset_dict(asset)}


async def keep_current_image(
    session: AsyncSession,
    entity_type: str,
    entity_id: UUID | str,
    *,
    actor_email: str,
    actor_id: Optional[UUID] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    """Record an explicit editor decision to keep the current image.

    This does not change any catalogue field. It persists a review timestamp,
    reviewer and notes on the current asset row (when one exists) and writes an
    audit entry so the decision is real and traceable.
    """
    entity, _brand, _product = await _load_entity(session, entity_type, entity_id, require_published=False)
    now = _now()
    current_asset = (
        await session.execute(
            select(ImageAsset)
            .where(
                ImageAsset.entity_type == entity_type,
                ImageAsset.entity_id == entity.id,
                ImageAsset.status == "current",
            )
            .order_by(ImageAsset.created_at.desc())
            .limit(1)
        )
    ).scalars().first()
    if current_asset is not None:
        prov = dict(current_asset.provenance or {})
        prov.update(
            {
                "keep_decision": "kept",
                "kept_by": actor_email,
                "kept_at": now.isoformat(),
                "keep_notes": notes,
            }
        )
        current_asset.provenance = prov
        current_asset.reviewed_by = actor_email
        current_asset.reviewed_at = now
        current_asset.review_notes = notes
        current = _asset_dict(current_asset)
    else:
        current = _current_from_entity(entity_type, entity)
        if current is not None:
            prov = dict(current.get("provenance") or {})
            prov.update(
                {
                    "keep_decision": "kept",
                    "kept_by": actor_email,
                    "kept_at": now.isoformat(),
                    "keep_notes": notes,
                }
            )
            current["provenance"] = prov
    await write_audit(
        session,
        action=AuditAction.KEEP.value,
        actor_id=actor_id,
        entity_type="image_asset",
        entity_id=current_asset.id if current_asset is not None else entity.id,
        detail=f"Kept current image for {entity_type} {entity.id}" + (f": {notes}" if notes else ""),
        meta={"entity_type": entity_type, "entity_id": str(entity.id), "decision": "keep"},
    )
    await session.flush()
    return {
        "kept": True,
        "decision": "keep",
        "entity_type": entity_type,
        "entity_id": str(entity.id),
        "recorded_at": now.isoformat(),
        "recorded_by": actor_email,
        "current": current,
    }


PHOTO_CHECK_STATUSES = {"all", "missing", "pending", "unknown", "restricted"}


async def photo_check_overview(
    session: AsyncSession,
    *,
    view: str = "review",
    entity_type: str = "all",
    brand_id: Optional[str] = None,
    product_id: Optional[str] = None,
    status: str = "all",
    q: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    """Server-side paginated Photo Check queue over published catalogue rows."""
    page = max(1, int(page or 1))
    size = max(1, min(int(page_size or 25), 100))
    bid, ok = _parse_uuid_filter(brand_id, "brand_id")
    if not ok:
        return {"items": [], "total": 0, "page": page, "page_size": size, "pages": 0, "counts": {}}
    pid, ok = _parse_uuid_filter(product_id, "product_id")
    if not ok:
        return {"items": [], "total": 0, "page": page, "page_size": size, "pages": 0, "counts": {}}

    product_pending = (
        select(func.count())
        .select_from(ImageAsset)
        .where(
            ImageAsset.entity_type == "product",
            ImageAsset.entity_id == Product.id,
            ImageAsset.status == "candidate",
        )
        .scalar_subquery()
    )
    brand_pending = (
        select(func.count())
        .select_from(ImageAsset)
        .where(
            ImageAsset.entity_type == "brand",
            ImageAsset.entity_id == Brand.id,
            ImageAsset.status == "candidate",
        )
        .scalar_subquery()
    )
    # Both branches of the UNION share typed columns.
    product_select = select(
        literal("product").label("entity_type"),
        Product.id.label("entity_id"),
        Product.brand_id.label("brand_id"),
        Brand.name.label("brand_name"),
        Product.name.label("name"),
        Product.image_url.label("image_url"),
        Product.image_permission_status.label("image_permission_status"),
        product_pending.label("pending_candidates"),
    ).join(Brand, Product.brand_id == Brand.id).where(
        Product.publication_status == PublicationStatus.PUBLISHED.value,
        Product.archived_at.is_(None),
        Brand.publication_status == PublicationStatus.PUBLISHED.value,
    )
    brand_select = select(
        literal("brand").label("entity_type"),
        Brand.id.label("entity_id"),
        Brand.id.label("brand_id"),
        Brand.name.label("brand_name"),
        Brand.name.label("name"),
        Brand.image_url.label("image_url"),
        Brand.image_permission_status.label("image_permission_status"),
        brand_pending.label("pending_candidates"),
    ).where(
        Brand.publication_status == PublicationStatus.PUBLISHED.value,
        Brand.archived_at.is_(None),
    )
    combined = union_all(product_select, brand_select).subquery()
    columns = combined.c
    filters = []
    if entity_type in ("product", "brand"):
        filters.append(columns.entity_type == entity_type)
    if bid:
        filters.append(columns.brand_id == bid)
    if pid:
        filters.append(columns.entity_id == pid)
        filters.append(columns.entity_type == "product")
    if view == "missing":
        filters.append(or_(columns.image_url.is_(None), columns.image_url == ""))
    elif status == "missing":
        filters.append(or_(columns.image_url.is_(None), columns.image_url == ""))
    elif status == "pending":
        filters.append(columns.pending_candidates > 0)
    elif status == "unknown":
        filters.append(columns.image_permission_status == "unknown")
    elif status == "restricted":
        filters.append(columns.image_permission_status.in_(["restricted", "denied"]))
    if q and q.strip():
        pattern = f"%{q.strip()[:100]}%"
        filters.append(or_(columns.name.ilike(pattern), columns.brand_name.ilike(pattern)))

    total = (await session.execute(select(func.count()).select_from(combined).where(*filters))).scalar_one()
    order = (
        case((columns.pending_candidates > 0, 0), else_=1),
        case((or_(columns.image_url.is_(None), columns.image_url == ""), 0), else_=1),
        columns.name.asc(),
        columns.entity_id.asc(),
    )
    rows = (
        await session.execute(
            select(combined)
            .where(*filters)
            .order_by(*order)
            .offset((page - 1) * size)
            .limit(size)
        )
    ).mappings().all()
    items = [
        {
            "key": f"{row['entity_type']}:{row['entity_id']}",
            "entity_type": row["entity_type"],
            "entity_id": str(row["entity_id"]),
            "brand_id": str(row["brand_id"]),
            "brand_name": row["brand_name"],
            "name": row["name"],
            "image_url": row["image_url"],
            "image_permission_status": row["image_permission_status"] or "unknown",
            "pending_candidates": int(row["pending_candidates"] or 0),
        }
        for row in rows
    ]

    # Counts cover the full published catalogue so tabs stay accurate.
    count_rows = (
        await session.execute(
            select(
                func.count(),
                func.coalesce(func.sum(case((or_(columns.image_url.is_(None), columns.image_url == ""), 1), else_=0)), 0),
                func.coalesce(func.sum(case((columns.entity_type == "brand", 1), else_=0)), 0),
                func.coalesce(func.sum(case((columns.entity_type == "product", 1), else_=0)), 0),
            ).select_from(combined)
        )
    ).one()
    pending_total = (
        await session.execute(
            select(func.count()).select_from(ImageAsset).where(ImageAsset.status == "candidate")
        )
    ).scalar_one()
    return {
        "items": items,
        "total": int(total),
        "page": page,
        "page_size": size,
        "pages": ceil(total / size) if total else 0,
        "counts": {
            "total": int(count_rows[0] or 0),
            "missing": int(count_rows[1] or 0),
            "brands": int(count_rows[2] or 0),
            "products": int(count_rows[3] or 0),
            "pending": int(pending_total or 0),
        },
    }


async def _current_map(
    session: AsyncSession, entity_type: str, entity_ids: list[UUID]
) -> dict[str, dict[str, Any]]:
    if not entity_ids:
        return {}
    assets = (
        await session.execute(
            select(ImageAsset)
            .where(
                ImageAsset.entity_type == entity_type,
                ImageAsset.entity_id.in_(entity_ids),
                ImageAsset.status == "current",
            )
            .order_by(ImageAsset.created_at.desc())
        )
    ).scalars().all()
    result: dict[str, dict[str, Any]] = {}
    for asset in assets:
        key = str(asset.entity_id)
        if key not in result:
            result[key] = _asset_dict(asset)
    return result


async def resolve_collection_images(
    session: AsyncSession, collection: Collection, *, include_candidates: bool = False
) -> dict[str, Any]:
    items = (
        await session.execute(
            select(CollectionItem)
            .where(CollectionItem.collection_id == collection.id)
            .order_by(CollectionItem.position.asc(), CollectionItem.created_at.asc())
        )
    ).scalars().all()
    resolved_items: list[dict[str, Any]] = []
    cover: Optional[dict[str, Any]] = None
    missing_count = 0
    for item in items:
        entry: dict[str, Any] = {
            "item_id": str(item.id),
            "entity_type": item.entity_type,
            "entity_id": str(item.entity_id),
            "position": item.position,
            "note": item.note,
            "image": None,
            "displayable": False,
            "missing": True,
            "notice": None,
        }
        if item.entity_type not in SUPPORTED_ENTITY_TYPES:
            entry["notice"] = "Images are not supported for this entity type."
        else:
            try:
                info = await inspect_entity(
                    session,
                    item.entity_type,
                    item.entity_id,
                    require_published=True,
                    include_history=False,
                )
                entry["image"] = info["current"]
                entry["displayable"] = info["displayable"]
                entry["missing"] = info["missing"]
                entry["notice"] = info["notice"]
                if include_candidates:
                    entry["candidates"] = info["candidates"]
                if cover is None and info["displayable"] and info["current"]:
                    cover = {
                        "item_id": str(item.id),
                        "entity_type": item.entity_type,
                        "entity_id": str(item.entity_id),
                        "image_url": info["current"]["image_url"],
                        "permission_status": info["current"]["permission_status"],
                        "source": info["current"].get("provenance"),
                    }
            except NotFoundError:
                entry["notice"] = "Item record is not published or does not exist. No image was added."
        if entry["missing"] or not entry["displayable"]:
            missing_count += 1
        resolved_items.append(entry)
    return {
        "collection_id": str(collection.id),
        "title": collection.title,
        "slug": collection.slug,
        "visibility": collection.visibility,
        "item_count": len(resolved_items),
        "cover": cover,
        "items": resolved_items,
        "missing_image_count": missing_count,
        "notice": None if cover else "No displayable image is available for this collection.",
    }


def _parse_uuid(value: Any) -> Optional[UUID]:
    if not value or not isinstance(value, str):
        return None
    try:
        return UUID(value)
    except (ValueError, TypeError):
        return None


async def attach_images_to_offers(
    session: AsyncSession, offers: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Attach matched UNFOUND product images to Sale Radar offers.

    Offers whose product ID does not match a canonical UNFOUND product get no
    image (``official_image_url`` is cleared) so bundled demo images never show.
    """
    product_ids = []
    for offer in offers:
        pid = _parse_uuid(offer.get("product_id"))
        if pid is not None:
            product_ids.append(pid)
    products: dict[str, Product] = {}
    if product_ids:
        rows = (
            await session.execute(select(Product).where(Product.id.in_(set(product_ids))))
        ).scalars().all()
        products = {str(p.id): p for p in rows}
    current_map = await _current_map(session, "product", product_ids)

    attached: list[dict[str, Any]] = []
    for offer in offers:
        body = dict(offer)
        pid = _parse_uuid(body.get("product_id"))
        bid = _parse_uuid(body.get("brand_id"))
        product = products.get(str(pid)) if pid else None
        matched = False
        reason = "no_matching_unfound_product"
        if product is not None:
            if bid is not None and product.brand_id != bid:
                reason = "brand_id_mismatch"
            else:
                matched = True
                reason = "product_id"
        original_image = body.get("official_image_url")
        if not matched or product is None:
            body["official_image_url"] = None
            body["product_image"] = None
            body["image_available"] = False
            body["image_source"] = "unavailable"
            body["image_match"] = {
                "matched": False,
                "reason": reason,
                "hidden_radar_image": bool(original_image),
            }
            attached.append(body)
            continue

        asset = current_map.get(str(product.id))
        if asset is None:
            asset = _current_from_entity("product", product, brand=None)
            if asset is not None:
                asset["brand_id"] = str(product.brand_id)
                asset["product_id"] = str(product.id)
                asset["entity_id"] = str(product.id)
        displayable = bool(asset and asset.get("displayable"))
        body["product_image"] = asset
        body["image_available"] = displayable
        body["image_source"] = "unfound_catalogue"
        body["image_match"] = {
            "matched": True,
            "reason": "product_id",
            "product_id": str(product.id),
            "brand_id": str(product.brand_id),
            "used_fallback": False,
        }
        body["official_image_url"] = asset["image_url"] if displayable and asset else None
        if not displayable:
            body["image_match"]["reason"] = "matched_product_has_no_displayable_image"
        attached.append(body)
    return attached


async def backfill_existing(session: AsyncSession, *, limit: Optional[int] = None) -> dict[str, Any]:
    """Store provenance rows for existing catalogue images. Does not change images."""
    root = Path(__file__).resolve().parents[3]
    manifest_path = root / _MANIFEST_RELATIVE
    manifest_products: dict[str, dict[str, Any]] = {}
    if manifest_path.exists():
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_products = {str(item.get("id")): item for item in data.get("products", []) if item.get("id")}
        except (ValueError, OSError):
            manifest_products = {}

    created = 0
    skipped = 0
    missing_evidence = 0
    now = _now()
    per_type_limit = limit

    async def existing_ids(entity_type: str, ids: list[UUID]) -> set[str]:
        if not ids:
            return set()
        rows = (
            await session.execute(
                select(ImageAsset.entity_id).where(
                    ImageAsset.entity_type == entity_type,
                    ImageAsset.entity_id.in_(ids),
                    ImageAsset.status == "current",
                )
            )
        ).scalars().all()
        return {str(x) for x in rows}

    async def evidence_map(entity_type: str, ids: list[UUID]) -> dict[str, Evidence]:
        if not ids:
            return {}
        rows = (
            await session.execute(
                select(Evidence)
                .where(
                    Evidence.entity_type == entity_type,
                    Evidence.entity_id.in_(ids),
                    Evidence.evidence_type == "image_rights",
                )
                .order_by(Evidence.created_at.desc())
            )
        ).scalars().all()
        result: dict[str, Evidence] = {}
        for ev in rows:
            result.setdefault(str(ev.entity_id), ev)
        return result

    for entity_type, model in (("brand", Brand), ("product", Product), ("event", Event)):
        query = select(model).where(model.image_url.is_not(None), model.image_url != "")
        if per_type_limit:
            query = query.limit(per_type_limit)
        rows = (await session.execute(query)).scalars().all()
        ids = [row.id for row in rows]
        already = await existing_ids(entity_type, ids)
        ev_map = await evidence_map(entity_type, ids)
        for row in rows:
            if str(row.id) in already:
                skipped += 1
                continue
            ev = ev_map.get(str(row.id))
            if ev is None:
                missing_evidence += 1
            observed = ev.observed_value if ev else None
            source_url = (
                observed
                if observed and str(observed).startswith(("http://", "https://"))
                else (row.image_url if str(row.image_url).startswith(("http://", "https://")) else None)
            )
            local_path = row.image_url if str(row.image_url).startswith("/static/") else None
            provenance: dict[str, Any] = {
                "source": "existing_catalogue",
                "retrieval_method": "catalogue_backfill",
                "retrieved_at": now.isoformat(),
                "entity_image_url": row.image_url,
                "persisted": True,
                "evidence_id": str(ev.id) if ev else None,
                "evidence_observed_value": observed,
                "evidence_notes": ev.notes if ev else None,
                "evidence_permission_status": ev.permission_status if ev else None,
                "evidence_review_status": ev.review_status if ev else None,
            }
            width = height = None
            image_format = None
            if entity_type == "product":
                meta = manifest_products.get(str(row.id))
                if meta:
                    dims = str(meta.get("dims") or "")
                    match = re.match(r"^(\d+)x(\d+)$", dims)
                    if match:
                        width, height = int(match.group(1)), int(match.group(2))
                    provenance["manifest"] = {
                        "sha1": meta.get("sha1"),
                        "dims": meta.get("dims"),
                        "bytes": meta.get("bytes"),
                        "source_image": meta.get("source_image"),
                        "page_url": meta.get("page_url"),
                    }
                    if not source_url and meta.get("source_image"):
                        source_url = meta.get("source_image")
                    if meta.get("source_image"):
                        ext = str(meta.get("source_image")).split("?")[0].rsplit(".", 1)[-1].lower()
                        if ext in ("webp", "avif", "jpg", "jpeg", "png"):
                            image_format = "jpeg" if ext == "jpg" else ext
            brand_id = row.brand_id if entity_type == "product" else (row.id if entity_type == "brand" else None)
            product_id = row.id if entity_type == "product" else None
            session.add(
                ImageAsset(
                    entity_type=entity_type,
                    entity_id=row.id,
                    brand_id=brand_id,
                    product_id=product_id,
                    role="primary",
                    status="current",
                    image_url=row.image_url,
                    source_url=source_url,
                    source_page_url=(ev.source_url if ev else getattr(row, "official_url", None)),
                    local_path=local_path,
                    width=width,
                    height=height,
                    image_format=image_format,
                    permission_status=row.image_permission_status or "unknown",
                    licence_note=ev.notes if ev else None,
                    provenance=provenance,
                    approved_by="existing_catalogue",
                    approved_at=getattr(row, "published_at", None) or now,
                )
            )
            created += 1
        await session.flush()
    return {
        "created": created,
        "skipped": skipped,
        "missing_evidence": missing_evidence,
    }
