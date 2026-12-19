"""Image reference discovery from parsed pages and product listings."""

from __future__ import annotations

from urllib.parse import urlparse

from intelligence_engine.crawler.parser import ParsedPage
from intelligence_engine.images.permissions import (
    assess_image_permission,
    mark_image_permitted,
    mark_image_restricted,
    PermissionAssessment,
    ImagePermissionStatus,
)
from intelligence_engine.schemas import ImageDiscoveryStatus, ImageReferenceCreate, ImageReferenceCreate


def _infer_format(url: str) -> str | None:
    path = urlparse(url).path.lower()
    for ext in ("webp", "avif", "jpg", "jpeg", "png", "gif", "svg"):
        if path.endswith(f".{ext}"):
            return "jpeg" if ext == "jpg" else ext
    return None


def _build_image_reference(
    *,
    brand_id: str,
    product_id: str | None,
    image_url: str,
    source_page_url: str,
    alt_text: str | None,
    width: int | None,
    height: int | None,
    image_format: str | None,
    discovery_status: ImageDiscoveryStatus,
    reuse_permission: ImagePermissionStatus,
    is_cleared_asset: bool,
    licence_note: str | None,
    attribution: str | None,
) -> ImageReferenceCreate:
    """Helper to create an ImageReferenceCreate with consistent fields."""
    return ImageReferenceCreate(
        brand_id=brand_id,
        product_id=product_id,
        image_url=image_url,
        source_page_url=source_page_url,
        alt_text=alt_text,
        width=width,
        height=height,
        image_format=image_format,
        discovery_status=discovery_status,
        reuse_permission=reuse_permission,
        is_cleared_asset=is_cleared_asset,
        licence_note=licence_note,
        attribution=attribution,
    )


def discover_images_from_page(
    *,
    brand_id: str,
    brand_name: str,
    page: ParsedPage,
    product_image_map: dict[str, str] | None = None,
    max_images: int = 20,
) -> list[ImageReferenceCreate]:
    """Convert raw page image signals into ImageReferenceCreate records with permission metadata."""
    product_image_map = product_image_map or {}
    refs: dict[str, ImageReferenceCreate] = {}

    # --- Phase 1: Images from raw page signals (raw_images) ---
    for raw in page.raw_images:
        if len(refs) >= max_images:
            break

        # Assess permission using improved function
        assessment: PermissionAssessment = assess_image_permission(
            rel_license=getattr(raw, "rel_license", None),
            copyright_meta=getattr(raw, "copyright_meta", None),
            context_text=getattr(raw, "context_text", ""),
            brand_name=brand_name,
            source_page_url=getattr(raw, "source_page_url", None),
        )

        refs[raw.image_url] = _build_image_reference(
            brand_id=brand_id,
            product_id=product_image_map.get(raw.image_url),
            image_url=raw.image_url,
            source_page_url=raw.source_page_url or page.url,
            alt_text=raw.alt_text,
            width=raw.width,
            height=raw.height,
            image_format=raw.image_format or _infer_format(raw.image_url),
            discovery_status=ImageDiscoveryStatus.DISCOVERED,
            reuse_permission=assessment.reuse_permission,
            is_cleared_asset=assessment.is_cleared_asset,
            licence_note=assessment.licence_note,
            attribution=assessment.attribution,
        )

    # --- Phase 2: Images from product_image_map (additional product gallery images) ---
    for img_url, product_id in product_image_map.items():
        if img_url not in refs and len(refs) < max_images:
            assessment: PermissionAssessment = assess_image_permission(
                rel_license=page.licence_links[0] if hasattr(page, "licence_links") and page.licence_links else None,
                copyright_meta=page.copyright_meta,
                brand_name=brand_name,
                source_page_url=page.url,
            )

            refs[img_url] = _build_image_reference(
                brand_id=brand_id,
                product_id=product_id,
                image_url=img_url,
                source_page_url=page.url,
                alt_text=None,
                width=None,
                height=None,
                image_format=_infer_format(img_url),
                discovery_status=ImageDiscoveryStatus.DISCOVERED,
                reuse_permission=assessment.reuse_permission,
                is_cleared_asset=assessment.is_cleared_asset,
                licence_note=assessment.licence_note,
                attribution=assessment.attribution,
            )

    # --- Phase 3: Flag images requiring editor review ---
    # Count how many images need editor review
    needing_review = sum(
        1 for r in refs.values()
        if r.reuse_permission == ImagePermissionStatus.UNKNOWN
        and r.licence_note
        and "requires editor" in r.licence_note.lower()
    )

    # If more than half the images need review, that's informative but
    # we don't block - the editor UI will handle the review flow.

    return list(refs.values())


def flag_for_editor_review(
    *,
    image_ref: ImageReferenceCreate,
    reason: str,
    evidence: dict,
) -> ImageReferenceCreate:
    """
    Create an updated ImageReferenceCreate flagged for editor review.
    
    This is used when an editor needs to review an image's permission status.
    The image remains in the system with UNKNOWN permission until reviewed.
    """
    from intelligence_engine.schemas import ImageDiscoveryStatus
    
    # We update the licence_note to include the review reason and flag
    # the discovery_status stays DISCOVERED until review
    updated_note = image_ref.licence_note or ""
    if updated_note:
        updated_note += f" | {reason}"
    else:
        updated_note = reason
    
    return _build_image_reference(
        brand_id=image_ref.brand_id,
        product_id=image_ref.product_id,
        image_url=image_ref.image_url,
        source_page_url=image_ref.source_page_url,
        alt_text=image_ref.alt_text,
        width=image_ref.width,
        height=image_ref.height,
        image_format=image_ref.image_format,
        discovery_status=ImageDiscoveryStatus.DISCOVERED,
        reuse_permission=ImagePermissionStatus.UNKNOWN,
        is_cleared_asset=False,
        licence_note=updated_note,
        attribution=image_ref.attribution,
    )


def editor_approve_image(
    *,
    image_ref: ImageReferenceCreate,
    brand_name: str,
    licence_basis: str,
    reviewed_by: str = "editor",
) -> PermissionAssessment:
    licence_note = f"Editor-verified: {licence_basis} - {brand_name} permits editorial reuse"
    return mark_image_permitted(
        image_id=image_ref.brand_id,
        source_page_url=image_ref.source_page_url,
        brand_name=brand_name,
        licence_basis=licence_basis,
        licence_note=licence_note,
    )


def editor_reject_image(
    *,
    image_ref: ImageReferenceCreate,
    brand_name: str,
) -> PermissionAssessment:
    licence_note = "Editor-verified: image restricted; reference URL only, do not rehost (image review)"
    return mark_image_restricted(
        image_id=image_ref.brand_id,
        source_page_url=image_ref.source_page_url,
        brand_name=brand_name,
        licence_note=licence_note,
    )
