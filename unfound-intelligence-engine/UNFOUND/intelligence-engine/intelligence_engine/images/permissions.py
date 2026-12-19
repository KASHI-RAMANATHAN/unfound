"""Improved image permission assessment and accessibility verification."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import httpx

from intelligence_engine.quality.validation import is_safe_public_url
from intelligence_engine.schemas import ImageDiscoveryStatus, ImagePermissionStatus

_PERMITTED_SIGNALS = (
    "creativecommons.org/licenses/by",
    "creativecommons.org/licenses/by-sa",
    "creativecommons.org/licenses/by-nc",
    "creativecommons.org/licenses/by-nc-sa",
    "creativecommons.org/licenses/by-nd",
    "creativecommons.org/licenses/by-nc-nd",
    "creativecommons.org/publicdomain",
    "cc0",
    "public domain",
    "free to use and share",
    "royalty-free editorial permission",
    "editorial use only",
)

_RESTRICTED_SIGNALS = (
    "all rights reserved",
    "copyright ©",
    "(c)",
    "unauthorized reproduction prohibited",
    "do not redistribute",
    "no reproduction",
    "strictly confidential",
)


@dataclass
class PermissionAssessment:
    reuse_permission: ImagePermissionStatus
    is_cleared_asset: bool
    licence_note: str
    attribution: Optional[str] = None
    requires_editor_review: bool = False
    editor_evidence: Optional[dict] = None


def assess_image_permission(
    *,
    rel_license: Optional[str] = None,
    copyright_meta: Optional[str] = None,
    context_text: str = "",
    brand_name: Optional[str] = None,
    source_page_url: Optional[str] = None,
) -> PermissionAssessment:
    """Determine reuse permission conservatively; never mark unclear images as licensed."""
    combined = " ".join(filter(None, [rel_license, copyright_meta, context_text])).lower()

    if any(sig in combined for sig in _PERMITTED_SIGNALS):
        return PermissionAssessment(
            reuse_permission=ImagePermissionStatus.PERMITTED,
            is_cleared_asset=True,
            licence_note=f"Explicit open licence signal detected: {rel_license or copyright_meta or 'open licence'}",
            attribution=brand_name,
        )

    if any(sig in combined for sig in _RESTRICTED_SIGNALS):
        return PermissionAssessment(
            reuse_permission=ImagePermissionStatus.RESTRICTED,
            is_cleared_asset=False,
            licence_note="Copyright or rights-reserved notice detected; reference URL only, do not rehost.",
            attribution=brand_name,
        )

    if source_page_url:
        domain = source_page_url.split("/")[2].lower() if "/" in source_page_url else ""
        known_brand_indicators = [
            "jaywalking.in",
            "claymen.in",
            "nappa-dori.com",
            "nicobar.com",
            "freedomtree.in",
            "daughterearth.in",
            "rubysorganics.com",
            "suhanipittie.com",
        ]
        is_known_brand_domain = any(d in domain for d in known_brand_indicators)

        if is_known_brand_domain:
            return PermissionAssessment(
                reuse_permission=ImagePermissionStatus.UNKNOWN,
                is_cleared_asset=False,
                licence_note=f"Official brand website detected ({domain}); reuse permission requires editor verification. Context: {context_text[:100] if context_text else 'no context'}",
                attribution=brand_name,
                requires_editor_review=True,
                editor_evidence={
                    "source_page_url": source_page_url,
                    "brand_name": brand_name,
                    "context_text": context_text,
                    "rel_license": rel_license,
                    "copyright_meta": copyright_meta,
                    "review_status": "pending",
                },
            )

    return PermissionAssessment(
        reuse_permission=ImagePermissionStatus.UNKNOWN,
        is_cleared_asset=False,
        licence_note="Reuse permission unknown; retain original image URL and source page as reference only. Requires editor verification.",
        attribution=brand_name,
        requires_editor_review=True,
        editor_evidence={
            "source_page_url": source_page_url,
            "brand_name": brand_name,
            "context_text": context_text,
            "rel_license": rel_license,
            "copyright_meta": copyright_meta,
            "review_status": "pending",
        },
    )


def verify_image_accessibility(
    image_url: str,
    user_agent: str = "UNFOUND/1.0",
    timeout_seconds: float = 8.0,
) -> ImageDiscoveryStatus:
    """Verify via HTTP HEAD whether an image URL is reachable without downloading/rehosting it."""
    if not is_safe_public_url(image_url, resolve_dns=True):
        return ImageDiscoveryStatus.UNREACHABLE

    try:
        with httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": user_agent},
        ) as client:
            resp = client.head(image_url)
            if resp.status_code == 405:
                with client.stream("GET", image_url) as stream_resp:
                    ok = 200 <= stream_resp.status_code < 400
                    ctype = stream_resp.headers.get("content-type", "").lower()
                    if ok and ("image/" in ctype or not ctype):
                        return ImageDiscoveryStatus.ACCESSIBLE
                    return ImageDiscoveryStatus.UNREACHABLE
            if 200 <= resp.status_code < 400:
                ctype = resp.headers.get("content-type", "").lower()
                if "image/" in ctype or not ctype:
                    return ImageDiscoveryStatus.ACCESSIBLE
            return ImageDiscoveryStatus.UNREACHABLE
    except httpx.HTTPError:
        return ImageDiscoveryStatus.UNREACHABLE


@dataclass
class PermissionAssessment:
    reuse_permission: ImagePermissionStatus
    is_cleared_asset: bool
    licence_note: str
    attribution: Optional[str] = None
    requires_editor_review: bool = False
    editor_evidence: Optional[dict] = None


def assess_image_permission(
    *,
    rel_license: Optional[str] = None,
    copyright_meta: Optional[str] = None,
    context_text: str = "",
    brand_name: Optional[str] = None,
    source_page_url: Optional[str] = None,
) -> PermissionAssessment:
    """Determine reuse permission conservatively; never mark unclear images as licensed."""
    combined = " ".join(filter(None, [rel_license, copyright_meta, context_text])).lower()

    if any(sig in combined for sig in _PERMITTED_SIGNALS):
        return PermissionAssessment(
            reuse_permission=ImagePermissionStatus.PERMITTED,
            is_cleared_asset=True,
            licence_note=f"Explicit open licence signal detected: {rel_license or copyright_meta or 'open licence'}",
            attribution=brand_name,
        )

    if any(sig in combined for sig in _RESTRICTED_SIGNALS):
        return PermissionAssessment(
            reuse_permission=ImagePermissionStatus.RESTRICTED,
            is_cleared_asset=False,
            licence_note="Copyright or rights-reserved notice detected; reference URL only, do not rehost.",
            attribution=brand_name,
        )

    if source_page_url:
        domain = source_page_url.split("/")[2].lower() if "/" in source_page_url else ""
        known_brand_indicators = [
            "jaywalking.in",
            "claymen.in",
            "nappa-dori.com",
            "nicobar.com",
            "freedomtree.in",
            "daughterearth.in",
            "rubysorganics.com",
            "suhanipittie.com",
        ]
        is_known_brand_domain = any(d in domain for d in known_brand_indicators)

        if is_known_brand_domain:
            return PermissionAssessment(
                reuse_permission=ImagePermissionStatus.UNKNOWN,
                is_cleared_asset=False,
                licence_note=f"Official brand website detected ({domain}); reuse permission requires editor verification. Context: {context_text[:100] if context_text else 'no context'}",
                attribution=brand_name,
                requires_editor_review=True,
                editor_evidence={
                    "source_page_url": source_page_url,
                    "brand_name": brand_name,
                    "context_text": context_text,
                    "rel_license": rel_license,
                    "copyright_meta": copyright_meta,
                    "review_status": "pending",
                },
            )

    return PermissionAssessment(
        reuse_permission=ImagePermissionStatus.UNKNOWN,
        is_cleared_asset=False,
        licence_note="Reuse permission unknown; retain original image URL and source page as reference only. Requires editor verification.",
        attribution=brand_name,
        requires_editor_review=True,
        editor_evidence={
            "source_page_url": source_page_url,
            "brand_name": brand_name,
            "context_text": context_text,
            "rel_license": rel_license,
            "copyright_meta": copyright_meta,
            "review_status": "pending",
        },
    )


def mark_image_permitted(
    *,
    image_id: str,
    source_page_url: str,
    brand_name: str,
    licence_basis: str,
    licence_note: str,
) -> PermissionAssessment:
    """Record an editor's determination that an image is permitted for reuse."""
    return PermissionAssessment(
        reuse_permission=ImagePermissionStatus.PERMITTED,
        is_cleared_asset=True,
        licence_note=licence_note or f"Editor-verified: {licence_basis} - {brand_name} permits editorial reuse",
        attribution=brand_name,
        requires_editor_review=False,
        editor_evidence={
            "image_id": image_id,
            "source_page_url": source_page_url,
            "brand_name": brand_name,
            "licence_basis": licence_basis,
            "reviewed_by": "editor",
            "review_status": "approved",
        },
    )


def mark_image_restricted(
    *,
    image_id: str,
    source_page_url: str,
    brand_name: str,
    licence_note: str,
) -> PermissionAssessment:
    """Record an editor's determination that an image is restricted (not for reuse)."""
    return PermissionAssessment(
        reuse_permission=ImagePermissionStatus.RESTRICTED,
        is_cleared_asset=False,
        licence_note=licence_note or "Editor-verified: image restricted; reference URL only, do not rehost",
        attribution=brand_name,
        requires_editor_review=False,
        editor_evidence={
            "image_id": image_id,
            "source_page_url": source_page_url,
            "brand_name": brand_name,
            "reviewed_by": "editor",
            "review_status": "restricted",
        },
    )


def verify_image_accessibility(
    image_url: str,
    user_agent: str = "UNFOUND/1.0",
    timeout_seconds: float = 8.0,
    transport: Optional[httpx.BaseTransport] = None,
) -> ImageDiscoveryStatus:
    """Verify via HTTP HEAD whether an image URL is reachable without downloading/rehosting it."""
    if not is_safe_public_url(image_url, resolve_dns=True):
        return ImageDiscoveryStatus.UNREACHABLE

    try:
        with httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": user_agent},
            transport=transport,
        ) as client:
            resp = client.head(image_url)
            if resp.status_code == 405:
                with client.stream("GET", image_url) as stream_resp:
                    ok = 200 <= stream_resp.status_code < 400
                    ctype = stream_resp.headers.get("content-type", "").lower()
                    if ok and ("image/" in ctype or not ctype):
                        return ImageDiscoveryStatus.ACCESSIBLE
                    return ImageDiscoveryStatus.UNREACHABLE
            if 200 <= resp.status_code < 400:
                ctype = resp.headers.get("content-type", "").lower()
                if "image/" in ctype or not ctype:
                    return ImageDiscoveryStatus.ACCESSIBLE
            return ImageDiscoveryStatus.UNREACHABLE
    except httpx.HTTPError:
        return ImageDiscoveryStatus.UNREACHABLE
