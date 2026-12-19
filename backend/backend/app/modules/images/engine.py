"""Adapter to the existing Intelligence Engine image subsystem.

The engine already discovers images, stores image references with permission
metadata, and exposes them through ``IntelligenceEngineService.get_brand_images``
and ``get_brand_products``. This module only maps those records to canonical
UNFOUND brand/product IDs and ranks relevant candidates. It does not crawl,
download or fabricate images.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlparse

from app.core.errors import AppError
from app.modules.intelligence import service as intelligence_service
from app.modules.intelligence.service import IntelligenceUnavailableError


class ImageEngineUnavailableError(AppError):
    def __init__(self, message: str, **kw: Any):
        super().__init__(message, code="image_engine_unavailable", status_code=503, **kw)


_BAD_IMAGE_PATH_RE = re.compile(r"(logo|favicon|icon|sprite|placeholder|payment|badge)", re.I)
_BAD_IMAGE_EXT_RE = re.compile(r"\.(svg|gif)(\?|$)", re.I)


def _wrap_engine_error(exc: Exception) -> ImageEngineUnavailableError:
    return ImageEngineUnavailableError(str(exc))


async def list_engine_brands(limit: int = 1000) -> list[dict]:
    try:
        return await intelligence_service.list_engine_brands(limit=limit)
    except IntelligenceUnavailableError as exc:
        raise _wrap_engine_error(exc) from exc


async def get_engine_brand_images(engine_brand_id: str) -> list[dict]:
    try:
        return await intelligence_service.get_brand_images(engine_brand_id)
    except IntelligenceUnavailableError as exc:
        raise _wrap_engine_error(exc) from exc


async def get_engine_brand_products(engine_brand_id: str) -> list[dict]:
    try:
        return await intelligence_service.get_brand_products(engine_brand_id)
    except IntelligenceUnavailableError as exc:
        raise _wrap_engine_error(exc) from exc


async def refresh_engine_brand(engine_brand_id: str) -> dict | None:
    """Ask the engine to re-research one brand through its existing method."""
    try:
        return await intelligence_service.research_brand(engine_brand_id)
    except IntelligenceUnavailableError as exc:
        raise _wrap_engine_error(exc) from exc


# ---------------------------------------------------------------------------
# URL / domain helpers
# ---------------------------------------------------------------------------

def host_of(url: Optional[str]) -> str:
    if not url:
        return ""
    try:
        host = (urlparse(url).hostname or "").lower().strip(".")
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def canonical_url(url: Optional[str]) -> str:
    if not url:
        return ""
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return ""
    if not parsed.scheme or not parsed.netloc:
        return ""
    host = host_of(url)
    path = parsed.path.rstrip("/")
    scheme = "https" if parsed.scheme.lower() in ("http", "https") else parsed.scheme.lower()
    return f"{scheme}://{host}{path}"


def brand_domains(brand: Any) -> set[str]:
    domains: set[str] = set()
    for value in (
        getattr(brand, "domain", None),
        host_of(getattr(brand, "official_url", None)),
    ):
        if value:
            cleaned = str(value).lower().strip().removeprefix("www.").strip("/")
            if cleaned:
                domains.add(cleaned)
    return domains


def is_official_host(url: Optional[str], brand: Any) -> bool:
    host = host_of(url)
    if not host:
        return False
    for domain in brand_domains(brand):
        if host == domain or host.endswith("." + domain):
            return True
    return False


def match_engine_brand(brand: Any, engine_brands: list[dict]) -> Optional[dict]:
    """Match a backend brand to an engine brand by domain, URL host, then name."""
    domains = brand_domains(brand)
    if domains:
        for eb in engine_brands:
            if (eb.get("canonical_domain") or "").lower().strip().removeprefix("www.") in domains:
                return eb
        for eb in engine_brands:
            if host_of(eb.get("official_website")) in domains:
                return eb
    name = (getattr(brand, "name", "") or "").strip().lower()
    if name:
        for eb in engine_brands:
            if (eb.get("name") or "").strip().lower() == name:
                return eb
    return None


def is_usable_image_url(url: Optional[str]) -> bool:
    if not url or not isinstance(url, str):
        return False
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return False
    if _BAD_IMAGE_EXT_RE.search(url):
        return False
    try:
        path = urlparse(url).path or ""
    except ValueError:
        return False
    if _BAD_IMAGE_PATH_RE.search(path):
        return False
    return True


def _map_permission(image: dict) -> str:
    raw = (image.get("reuse_permission") or "unknown").lower()
    if raw in ("permitted", "allowed"):
        return "allowed"
    if raw in ("restricted", "denied"):
        return "restricted"
    return "unknown"


def _iso(value: Any) -> Optional[str]:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat() if value.tzinfo else value.isoformat()
    return str(value) if value else None


def _area(image: dict) -> int:
    try:
        return int(image.get("width") or 0) * int(image.get("height") or 0)
    except (TypeError, ValueError):
        return 0


def _is_small(image: dict) -> bool:
    width = image.get("width")
    height = image.get("height")
    if width is not None and height is not None:
        try:
            return min(int(width), int(height)) < 200
        except (TypeError, ValueError):
            return False
    return False


def _token_overlap(alt: Optional[str], product_name: Optional[str]) -> bool:
    if not alt or not product_name:
        return False
    words = {w for w in re.split(r"[^a-z0-9]+", product_name.lower()) if len(w) >= 4}
    alt_lower = alt.lower()
    return any(w in alt_lower for w in words)


def _candidate(
    *,
    brand: Any,
    product_id: Optional[str],
    engine_brand: dict,
    image: dict,
    associated_product_id: Optional[str],
    score: int,
    reasons: list[str],
    match_method: str,
    retrieval_method: str,
    now: str,
) -> dict:
    return {
        "image_url": image["image_url"],
        "source_url": image["image_url"],
        "source_page_url": image.get("source_page_url"),
        "alt_text": image.get("alt_text"),
        "width": image.get("width"),
        "height": image.get("height"),
        "image_format": image.get("image_format"),
        "permission_status": _map_permission(image),
        "licence_note": image.get("licence_note"),
        "attribution": image.get("attribution"),
        "engine_image_id": image.get("id"),
        "engine_brand_id": engine_brand.get("id"),
        "engine_product_id": image.get("product_id"),
        "brand_id": str(brand.id),
        "product_id": associated_product_id,
        "role": "product" if product_id else "brand",
        "provenance": {
            "source": "intelligence_engine",
            "retrieval_method": retrieval_method,
            "retrieved_at": now,
            "engine_brand_id": engine_brand.get("id"),
            "engine_brand_name": engine_brand.get("name"),
            "engine_product_id": image.get("product_id"),
            "engine_image_id": image.get("id"),
            "engine_reuse_permission": image.get("reuse_permission"),
            "is_cleared_asset": bool(image.get("is_cleared_asset")),
            "discovery_status": image.get("discovery_status"),
            "discovered_at": _iso(image.get("discovered_at")),
            "match": {
                "method": match_method,
                "product_id": product_id,
                "associated_product_id": associated_product_id,
            },
            "alternative_rank": score,
            "alternative_reasons": reasons,
        },
    }


def build_engine_product_map(engine_products: list[dict], backend_products: list[Any]) -> dict[str, str]:
    """Map engine product IDs to canonical backend product IDs by official URL."""
    by_url: dict[str, str] = {}
    by_path: dict[str, str] = {}
    for bp in backend_products:
        canon = canonical_url(getattr(bp, "official_url", None))
        if not canon:
            continue
        by_url[canon] = str(bp.id)
        parsed = urlparse(canon)
        by_path[(host_of(canon), parsed.path)] = str(bp.id)
    mapping: dict[str, str] = {}
    for ep in engine_products:
        canon = canonical_url(ep.get("product_url"))
        if not canon:
            continue
        found = by_url.get(canon)
        if not found:
            parsed = urlparse(canon)
            found = by_path.get((host_of(canon), parsed.path))
        if found:
            mapping[str(ep.get("id"))] = found
    return mapping


def product_alternatives(
    *,
    brand: Any,
    product: Any,
    engine_brand: dict,
    engine_brand_products: list[dict],
    backend_brand_products: list[Any],
    engine_images: list[dict],
    skip_urls: set[str],
    limit: int,
    retrieval_method: str,
    now: str,
) -> list[dict]:
    product_url = canonical_url(getattr(product, "official_url", None))
    if not product_url:
        return []
    engine_to_backend = build_engine_product_map(engine_brand_products, backend_brand_products)
    target_engine_product_ids = {
        str(ep.get("id"))
        for ep in engine_brand_products
        if canonical_url(ep.get("product_url")) == product_url
    }
    target_product_id = str(product.id)
    scored: list[tuple[int, list[str], dict]] = []
    for image in engine_images:
        image_url = image.get("image_url")
        if not is_usable_image_url(image_url) or image_url in skip_urls:
            continue
        source_page = image.get("source_page_url")
        if not is_official_host(source_page, brand):
            continue
        engine_product_id = str(image.get("product_id")) if image.get("product_id") else None
        linked_backend = engine_to_backend.get(engine_product_id) if engine_product_id else None
        page_canon = canonical_url(source_page)
        page_product = next(
            (str(bp.id) for bp in backend_brand_products if canonical_url(getattr(bp, "official_url", None)) == page_canon),
            None,
        )
        associated = linked_backend or page_product
        if target_product_id not in (linked_backend, page_product):
            continue
        score = 0
        reasons: list[str] = []
        match_method = "product_url"
        if engine_product_id in target_engine_product_ids:
            score += 50
            reasons.append("engine_product_link")
        if page_canon == product_url:
            score += 30
            reasons.append("official_product_page")
        if (image.get("reuse_permission") or "").lower() in ("permitted", "allowed"):
            score += 15
            reasons.append("engine_permission_permitted")
        if _is_small(image):
            continue
        area = _area(image)
        if area:
            score += min(10, area // 300000)
            reasons.append("image_dimensions")
        if _token_overlap(image.get("alt_text"), getattr(product, "name", None)):
            score += 5
            reasons.append("alt_text_matches_product")
        scored.append(
            (
                score,
                reasons,
                _candidate(
                    brand=brand,
                    product_id=target_product_id,
                    engine_brand=engine_brand,
                    image=image,
                    associated_product_id=target_product_id,
                    score=score,
                    reasons=reasons,
                    match_method=match_method,
                    retrieval_method=retrieval_method,
                    now=now,
                ),
            )
        )
    scored.sort(key=lambda item: (item[0], _area(item[2])), reverse=True)
    return [item[2] for item in scored[:limit]]


def brand_alternatives(
    *,
    brand: Any,
    engine_brand: dict,
    engine_brand_products: list[dict],
    backend_brand_products: list[Any],
    engine_images: list[dict],
    skip_urls: set[str],
    limit: int,
    retrieval_method: str,
    now: str,
) -> list[dict]:
    engine_to_backend = build_engine_product_map(engine_brand_products, backend_brand_products)
    by_url = {
        canonical_url(getattr(bp, "official_url", None)): str(bp.id)
        for bp in backend_brand_products
        if canonical_url(getattr(bp, "official_url", None))
    }
    brand_url = canonical_url(getattr(brand, "official_url", None))
    scored: list[tuple[int, list[str], dict]] = []
    for image in engine_images:
        image_url = image.get("image_url")
        if not is_usable_image_url(image_url) or image_url in skip_urls:
            continue
        source_page = image.get("source_page_url")
        if not is_official_host(source_page, brand):
            continue
        if _is_small(image):
            continue
        engine_product_id = str(image.get("product_id")) if image.get("product_id") else None
        associated = engine_to_backend.get(engine_product_id) if engine_product_id else None
        if associated is None:
            associated = by_url.get(canonical_url(source_page))
        page_canon = canonical_url(source_page)
        parsed_page = urlparse(page_canon)
        is_home = parsed_page.path in ("", "/") or (brand_url and page_canon == brand_url)
        score = 0
        reasons: list[str] = []
        if is_home:
            score += 40
            reasons.append("official_brand_page")
        if associated is None:
            score += 20
            reasons.append("brand_level_image")
        if (image.get("reuse_permission") or "").lower() in ("permitted", "allowed"):
            score += 15
            reasons.append("engine_permission_permitted")
        area = _area(image)
        if area:
            score += min(10, area // 500000)
            reasons.append("image_dimensions")
        alt = image.get("alt_text") or ""
        brand_name = (getattr(brand, "name", "") or "").lower()
        if brand_name and brand_name in alt.lower():
            score += 5
            reasons.append("alt_text_matches_brand")
        scored.append(
            (
                score,
                reasons,
                _candidate(
                    brand=brand,
                    product_id=None,
                    engine_brand=engine_brand,
                    image=image,
                    associated_product_id=associated,
                    score=score,
                    reasons=reasons,
                    match_method="brand_domain",
                    retrieval_method=retrieval_method,
                    now=now,
                ),
            )
        )
    scored.sort(key=lambda item: (item[0], _area(item[2])), reverse=True)
    return [item[2] for item in scored[:limit]]
