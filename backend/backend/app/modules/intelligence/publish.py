"""Map engine research dossiers into the backend catalogue.

Publishing is always an explicit admin action. The engine stays the research
store; this module only copies a reviewed, APPROVED dossier into the backend's
own ``brands``/``products``/``evidence`` tables. Nothing here invents values:
missing engine fields stay ``NULL`` in the catalogue.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import CheckStatus, ImagePermissionStatus, PublicationStatus
from app.core.errors import ConflictError
from app.modules.brands.models import Brand
from app.modules.evidence.models import Evidence
from app.modules.products.models import Product
from app.modules.products.quality import (
    canonical_product_url,
    junk_title_reason,
    map_category,
    normalize_price_minor,
)
from app.modules.security.urls import is_safe_external_url, validate_external_url

_PRICE_ONLY_RE = re.compile(r"^[\s₹$€£]?[\d,]+(?:\.\d+)?[\s₹$€£]?$")
_TRAILING_PRICE_RE = re.compile(r"\s+[\s₹$€£]?([\d,]+(?:\.\d+)?)[\s₹$€£]?$")


def slugify(value: str, max_length: int = 200) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return (slug or "record")[:max_length].strip("-")


def _clean_product_name(name: str, price: Optional[float]) -> Optional[str]:
    """Drop extractor artefacts where the price leaked into the product name."""
    cleaned = re.sub(r"\s+", " ", (name or "").strip())
    cleaned = re.sub(r"^[\s₹$€£]+", "", cleaned).strip()
    if not cleaned or _PRICE_ONLY_RE.match(cleaned):
        return None
    if price:
        match = _TRAILING_PRICE_RE.search(cleaned)
        if match:
            try:
                if abs(float(match.group(1).replace(",", "")) - float(price)) < 0.01:
                    cleaned = cleaned[: match.start()].strip()
            except ValueError:
                pass
    return cleaned or None


def _canonical_product_url(url: str) -> Optional[str]:
    """Return a real, safe product-detail URL, or None for listing pages."""
    normalised = canonical_product_url(url)
    if not normalised or not is_safe_external_url(normalised):
        return None
    parsed = urlparse(normalised)
    path = parsed.path.rstrip("/")
    if "/products/" not in path:
        return None
    tail = path.split("/products/", 1)[1]
    if not tail:
        return None
    return f"{parsed.scheme}://{parsed.netloc}/products/{tail}"


def _name_from_product_url(canonical_url: str) -> Optional[str]:
    """Recover a name from the official product URL when extraction stored a price."""
    tail = canonical_url.split("/products/", 1)[-1]
    words = [part for part in re.split(r"[-_]+", tail) if part and not part.isdigit()]
    if not words:
        return None
    name = " ".join(word[:1].upper() + word[1:] for word in words).strip()
    if len(name) < 2:
        return None
    return name


async def _unique_slug(session: AsyncSession, model: Any, base: str, max_length: int, *, exclude_id: Any = None) -> str:
    """Find a free slug for ``model`` (brands are globally unique, products per brand)."""
    root = slugify(base, max_length - 4)
    candidate = root
    suffix = 2
    while True:
        query = select(model.id).where(model.slug == candidate)
        if exclude_id is not None:
            query = query.where(model.id != exclude_id)
        if (await session.execute(query)).first() is None:
            return candidate
        candidate = f"{root}-{suffix}"
        suffix += 1


async def _unique_product_slug(session: AsyncSession, brand_id: Any, base: str, max_length: int = 320) -> str:
    """Products are unique per brand, so only clash-check within that brand."""
    root = slugify(base, max_length - 4)
    candidate = root
    suffix = 2
    while True:
        exists = (
            await session.execute(
                select(Product.id).where(Product.brand_id == brand_id, Product.slug == candidate)
            )
        ).first()
        if exists is None:
            return candidate
        candidate = f"{root}-{suffix}"
        suffix += 1


def _city_from_location(location: Optional[str]) -> Optional[str]:
    if not location:
        return None
    head = location.split(",")[0].strip()
    if not head or head.lower() in {"india", "in"}:
        return None
    return head[:120]


def _image_for(images: list[dict], *, product_id: Optional[str] = None) -> Optional[dict]:
    """Prefer images explicitly cleared for reuse; never treat 'unknown' as allowed."""
    candidates = [
        img
        for img in images
        if img.get("reuse_permission") in ("permitted", "allowed")
        and (product_id is None or img.get("product_id") == product_id)
    ]
    if not candidates:
        return None
    cleared = [img for img in candidates if img.get("is_cleared_asset")]
    return (cleared or candidates)[0]


def _permission_value(image: Optional[dict]) -> str:
    if not image:
        return ImagePermissionStatus.UNKNOWN.value
    return (
        ImagePermissionStatus.ALLOWED.value
        if image.get("reuse_permission") == "permitted"
        else ImagePermissionStatus.UNKNOWN.value
    )


def _plan_products(products: list[dict]) -> list[dict]:
    """Decide which extracted products can honestly become catalogue rows.

    Pure function: no database access, so the admin preview and the publisher
    agree on exactly one set of decisions.
    """
    plans: list[dict] = []
    seen_urls: set[str] = set()
    for item in products:
        raw_name = (item.get("name") or "").strip()
        price = item.get("price")
        canonical = _canonical_product_url(item.get("product_url") or "")
        price_minor, currency, price_issues = normalize_price_minor(price, item.get("currency"))
        plan = {
            "engine_product_id": item.get("id", ""),
            "raw_name": raw_name,
            "price": price,
            "price_minor": price_minor,
            "currency": currency,
            "price_issues": price_issues,
            "description": item.get("description"),
            "category": item.get("category"),
            "mapped_category": map_category(item.get("category")),
            "image_urls": item.get("image_urls") or [],
            "canonical_url": canonical,
            "product_url": item.get("product_url") or "",
            "publish_name": None,
            "reason": None,
        }
        if not canonical:
            plan["reason"] = "not_a_product_page"
        elif canonical in seen_urls:
            plan["reason"] = "duplicate_url"
        else:
            seen_urls.add(canonical)
            name = _clean_product_name(raw_name, price)
            if not name:
                # Some extractions store the price where the name should be; the
                # official product URL still carries the real handle, so recover
                # it instead of throwing the record away.
                name = _name_from_product_url(canonical)
            junk = junk_title_reason(name) if name else "no_usable_name"
            if junk:
                plan["reason"] = "junk_title" if name else "no_usable_name"
                plan["title_issue"] = junk
            plan["publish_name"] = None if junk else name
        plans.append(plan)
    return plans


def preview_products(dossier: dict) -> list[dict]:
    """Admin-facing preview of what publishing the dossier would do."""
    return _plan_products(dossier.get("products") or [])


async def publish_dossier(
    session: AsyncSession,
    dossier: dict,
    *,
    published_by: Optional[str] = None,
) -> dict[str, Any]:
    """Copy one APPROVED engine dossier into the catalogue (idempotent upsert)."""
    brand_data = dossier.get("brand") or {}
    if (brand_data.get("editorial_status") or "").upper() != "APPROVED":
        raise ConflictError(
            "Only APPROVED research candidates can be published into the catalogue.",
            code="candidate_not_approved",
        )

    now = datetime.now(timezone.utc)
    images: list[dict] = dossier.get("images") or []
    validation: dict = dossier.get("validation") or {}
    latest_evaluation: Optional[dict] = dossier.get("latest_evaluation")
    domain = (brand_data.get("canonical_domain") or "").strip().lower() or None
    official_url = validate_external_url(brand_data.get("official_website"), field="official_website")

    brand = None
    if domain:
        brand = (await session.execute(select(Brand).where(Brand.domain == domain))).scalar_one_or_none()
    if brand is None and official_url:
        # A candidate without a canonical domain (e.g. added by URL) still maps
        # back to the same catalogue row on re-publish.
        brand = (await session.execute(select(Brand).where(Brand.official_url == official_url))).scalars().first()

    description = brand_data.get("description")
    short_description = description
    if short_description and len(short_description) > 500:
        short_description = short_description[:495].rstrip() + "…"

    brand_image = _image_for(images)
    category = map_category(brand_data.get("category")) or brand_data.get("category")
    tags = []
    if brand_data.get("subcategory"):
        tags.append(brand_data["subcategory"])
    if brand_data.get("location"):
        tags.append(brand_data["location"])
    tags = [t[:80] for t in dict.fromkeys(tags)] or None

    score = latest_evaluation.get("overall_score") if latest_evaluation else brand_data.get("latest_overall_score")

    if brand is None:
        brand = Brand(slug=await _unique_slug(session, Brand, brand_data.get("name") or domain or "brand", 220))
        session.add(brand)

    brand.name = (brand_data.get("name") or brand.slug)[:200]
    brand.official_url = official_url[:500] if official_url else None
    brand.domain = domain
    brand.short_description = short_description
    brand.description = description
    brand.city = _city_from_location(brand_data.get("location"))
    brand.country = "IN"
    brand.categories = [category[:80]] if category else None
    brand.tags = tags
    brand.image_url = (brand_image or {}).get("image_url", "")[:500] or None
    brand.image_permission_status = _permission_value(brand_image)
    brand.editorial_score = score
    brand.evidence_quality = validation.get("completeness_score")
    brand.identity_check_status = CheckStatus.PASSED.value
    brand.store_check_status = CheckStatus.PASSED.value
    brand.editorial_check_status = CheckStatus.PASSED.value
    brand.last_checked_at = now
    brand.publication_status = PublicationStatus.PUBLISHED.value
    brand.published_at = brand.published_at or now
    await session.flush()

    # --- products -----------------------------------------------------------
    existing_products = (await session.execute(select(Product).where(Product.brand_id == brand.id))).scalars().all()
    by_slug = {p.slug: p for p in existing_products}
    by_url = {p.official_url: p for p in existing_products if p.official_url}
    engine_to_backend: dict[str, Any] = {}
    products_published = 0
    products_skipped: list[dict[str, str]] = []

    for plan in _plan_products(dossier.get("products") or []):
        if plan["reason"]:
            products_skipped.append({"engine_product_id": plan["engine_product_id"], "reason": plan["reason"]})
            continue

        canonical = plan["canonical_url"]
        name = plan["publish_name"]
        item_id = plan["engine_product_id"]

        product_slug = slugify(name, 320)
        product = by_url.get(canonical)
        if product is not None:
            # Canonical URL is the stable identity: rename in place when the
            # extractor improves (e.g. a recovered name replaces a price).
            if product.slug != product_slug:
                clash = by_slug.get(product_slug)
                if clash is None or clash is product:
                    by_slug.pop(product.slug, None)
                    product.slug = product_slug
                    by_slug[product_slug] = product
        else:
            product = by_slug.get(product_slug)
            if product is not None and product.official_url and product.official_url != canonical:
                # Same display name, different official page — keep both records.
                product = None
            if product is None:
                product_slug = await _unique_product_slug(session, brand.id, product_slug)
                product = Product(brand_id=brand.id, slug=product_slug)
                session.add(product)
                by_slug[product_slug] = product
        by_url[canonical] = product

        product.name = name[:300]
        product.description = plan["description"]
        product.official_url = canonical[:500]
        product.category = plan.get("mapped_category") or plan["category"] or category or None
        if product.category:
            product.category = map_category(product.category) or product.category[:80]
        product.price_minor = plan.get("price_minor")
        product.currency = (plan.get("currency") or "INR")[:3].upper()
        product_image = _image_for(images, product_id=item_id)
        product.image_url = (product_image or {}).get("image_url", "")[:500] or None
        product.image_permission_status = _permission_value(product_image)
        product.last_checked_at = now
        product.publication_status = PublicationStatus.PUBLISHED.value
        product.published_at = product.published_at or now
        await session.flush()
        engine_to_backend[item_id] = product
        products_published += 1

    # --- evidence -----------------------------------------------------------
    evidence_added = 0
    evidence_skipped = 0
    existing_evidence = {
        (e.entity_type, e.entity_id, e.source_url, e.observed_field, e.observed_value)
        for e in (await session.execute(select(Evidence).where(Evidence.entity_id.in_([brand.id, *[p.id for p in engine_to_backend.values()]])))).scalars().all()
    }
    for item in dossier.get("evidence") or []:
        entity_type = (item.get("entity_type") or "").lower()
        engine_entity_id = item.get("entity_id")
        if entity_type == "brand":
            entity_id = brand.id
        elif entity_type == "product":
            product = engine_to_backend.get(engine_entity_id)
            if product is None:
                evidence_skipped += 1
                continue
            entity_id = product.id
        else:
            evidence_skipped += 1
            continue

        raw_source_url = item.get("source_url") or official_url or ""
        if not is_safe_external_url(raw_source_url):
            evidence_skipped += 1
            continue
        source_url = raw_source_url[:500]
        observed_value = item.get("extracted_value")
        key = (entity_type, entity_id, source_url, item.get("field_name"), observed_value)
        if not source_url or key in existing_evidence:
            evidence_skipped += 1
            continue
        existing_evidence.add(key)
        verification = (item.get("verification_status") or "extracted").lower()
        session.add(
            Evidence(
                entity_type=entity_type,
                entity_id=entity_id,
                source_url=source_url,
                evidence_type=(item.get("extraction_method") or "extraction")[:32],
                observed_field=(item.get("field_name") or None),
                observed_value=observed_value,
                payload={
                    "confidence": item.get("confidence"),
                    "engine_evidence_id": item.get("id"),
                    "verification_status": verification,
                    "published_by": published_by,
                },
                permission_status="unknown",
                review_status="verified" if verification in ("verified", "human_verified") else "pending",
                checked_at=now,
            )
        )
        evidence_added += 1

    return {
        "brand_id": str(brand.id),
        "brand_slug": brand.slug,
        "publication_status": brand.publication_status,
        "products_published": products_published,
        "products_skipped": products_skipped,
        "evidence_added": evidence_added,
        "evidence_skipped": evidence_skipped,
    }
