"""Adapters for UNFOUND Intelligence Engine.

Sale Radar does NOT perform brand discovery, brand verification, or image crawling.
It consumes verified brand and product records from the main UNFOUND Intelligence Engine
via either a live REST endpoint (`RestIntelligenceAdapter`) or a configurable JSON export
(`FileIntelligenceAdapter`).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from sale_radar.config import RadarConfig
from sale_radar.models import BrandRecord, ProductRecord


class IntelligenceEngineAdapter(ABC):
    """Contract for fetching verified brands and products from UNFOUND."""

    @abstractmethod
    def fetch_catalog(self) -> tuple[list[BrandRecord], list[ProductRecord]]:
        """Returns verified brands and products ready for sale verification."""


class FileIntelligenceAdapter(IntelligenceEngineAdapter):
    """Loads pre-verified brand/product records from a configurable JSON catalog."""

    def __init__(self, catalog_path: Path) -> None:
        self.catalog_path = catalog_path

    def fetch_catalog(self) -> tuple[list[BrandRecord], list[ProductRecord]]:
        raw = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        return _parse_catalog_payload(raw)


class RestIntelligenceAdapter(IntelligenceEngineAdapter):
    """Consumes verified brand and product records from UNFOUND Intelligence Engine REST API."""

    def __init__(
        self,
        base_url: str,
        api_token: str = "",
        timeout_seconds: float = 8.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token
        self.timeout_seconds = timeout_seconds

    def fetch_catalog(self) -> tuple[list[BrandRecord], list[ProductRecord]]:
        url = f"{self.base_url}/v1/verified-catalog"
        headers = {"Accept": "application/json", "User-Agent": "UNFOUND-SaleRadar/1.0"}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Failed to query UNFOUND Intelligence Engine API ({url}): {exc}") from exc
        return _parse_catalog_payload(payload)


def _text(value: Any) -> str:
    """Return a trimmed string; missing/null stays empty instead of crashing."""
    if value is None:
        return ""
    return str(value).strip()


def _optional_float(value: Any) -> float | None:
    """Parse an optional number without inventing a value."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_catalog_payload(payload: dict[str, Any]) -> tuple[list[BrandRecord], list[ProductRecord]]:
    brands: list[BrandRecord] = []
    products: list[ProductRecord] = []

    for b in payload.get("brands", []):
        if not b.get("verified_by_unfound", True):
            continue
        brand_id = _text(b.get("brand_id"))
        slug = _text(b.get("slug"))
        if not brand_id or not slug:
            continue
        brands.append(
            BrandRecord(
                brand_id=brand_id,
                name=_text(b.get("name")) or slug,
                slug=slug,
                official_website=_text(b.get("official_website")),
                category=_text(b.get("category")),
                city=_text(b.get("city")),
                state=_text(b.get("state")),
                latitude=_optional_float(b.get("latitude")),
                longitude=_optional_float(b.get("longitude")),
                craft_heritage=_text(b.get("craft_heritage")),
                verified_by_unfound=bool(b.get("verified_by_unfound", True)),
            )
        )

    brand_ids = {b.brand_id for b in brands}
    for p in payload.get("products", []):
        product_id = _text(p.get("product_id"))
        brand_id = _text(p.get("brand_id"))
        product_url = _text(p.get("official_product_url"))
        if not product_id or brand_id not in brand_ids or not product_url:
            continue
        products.append(
            ProductRecord(
                product_id=product_id,
                brand_id=brand_id,
                title=_text(p.get("title")) or product_id,
                category=_text(p.get("category")),
                official_product_url=product_url,
                official_image_url=_text(p.get("official_image_url")),
                currency=_text(p.get("currency")) or "INR",
                sku=_text(p.get("sku")),
                snapshot_filename=p.get("snapshot_filename"),
                historical_prices=tuple(p.get("historical_prices") or ()),
            )
        )

    return brands, products


def build_adapter(config: RadarConfig) -> IntelligenceEngineAdapter:
    """Factory creating the configured UNFOUND Intelligence Engine adapter."""
    if config.adapter_mode == "rest" and config.intelligence_api_url:
        return RestIntelligenceAdapter(
            base_url=config.intelligence_api_url,
            api_token=config.intelligence_api_token,
            timeout_seconds=config.request_timeout_seconds,
        )
    return FileIntelligenceAdapter(catalog_path=config.catalog_file)
