"""Tests for image permission classification and accessibility checks."""

from __future__ import annotations

import httpx

from intelligence_engine.images.permissions import assess_image_permission, verify_image_accessibility
from intelligence_engine.schemas import ImageDiscoveryStatus, ImagePermissionStatus


def test_permission_assessment_conservative_defaults() -> None:
    unclear = assess_image_permission(brand_name="Katha Loom")
    assert unclear.reuse_permission == ImagePermissionStatus.UNKNOWN
    assert unclear.is_cleared_asset is False

    restricted = assess_image_permission(
        copyright_meta="Copyright © 2026 Katha Loom. All rights reserved.",
        brand_name="Katha Loom",
    )
    assert restricted.reuse_permission == ImagePermissionStatus.RESTRICTED
    assert restricted.is_cleared_asset is False

    permitted = assess_image_permission(
        rel_license="https://creativecommons.org/licenses/by/4.0/",
        brand_name="Open Studio",
    )
    assert permitted.reuse_permission == ImagePermissionStatus.PERMITTED
    assert permitted.is_cleared_asset is True


def test_image_accessibility_uses_head_without_downloading() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "HEAD"
        if "valid.jpg" in str(request.url):
            return httpx.Response(200, headers={"content-type": "image/jpeg"})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    assert (
        verify_image_accessibility(
            "https://cdn.example.in/valid.jpg",
            user_agent="UNFOUND-Test/0.1",
            transport=transport,
        )
        == ImageDiscoveryStatus.ACCESSIBLE
    )
    assert (
        verify_image_accessibility(
            "https://cdn.example.in/missing.jpg",
            user_agent="UNFOUND-Test/0.1",
            transport=transport,
        )
        == ImageDiscoveryStatus.UNREACHABLE
    )
    assert verify_image_accessibility("http://127.0.0.1/img.jpg", user_agent="UNFOUND-Test/0.1") == ImageDiscoveryStatus.UNREACHABLE
