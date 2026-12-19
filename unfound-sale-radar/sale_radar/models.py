"""Typed domain models for UNFOUND Sale Radar."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class VerificationStatus(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    UNAVAILABLE = "unavailable"
    UNVERIFIED = "unverified"


class SuspiciousFlag(str, Enum):
    INFLATED_MRP_ANCHOR = "INFLATED_MRP_ANCHOR"
    STALE_CROSSED_OUT_PRICE = "STALE_CROSSED_OUT_PRICE"
    INCONSISTENT_PRICE_CLAIM = "INCONSISTENT_PRICE_CLAIM"
    NEGLIGIBLE_DISCOUNT = "NEGLIGIBLE_DISCOUNT"
    NO_EVIDENCE_OF_DISCOUNT = "NO_EVIDENCE_OF_DISCOUNT"


@dataclass(frozen=True)
class BrandRecord:
    brand_id: str
    name: str
    slug: str
    official_website: str
    category: str = ""
    city: str = ""
    state: str = ""
    # UNFOUND does not store verified coordinates. They stay optional so the
    # adapter never invents a location for a brand.
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    craft_heritage: str = ""
    verified_by_unfound: bool = True


@dataclass(frozen=True)
class ProductRecord:
    product_id: str
    brand_id: str
    title: str
    category: str
    official_product_url: str
    official_image_url: str
    currency: str = "INR"
    sku: str = ""
    snapshot_filename: Optional[str] = None
    historical_prices: tuple[dict[str, Any], ...] = ()


@dataclass
class ExtractedOfferSignal:
    """Raw evidence extracted directly from an official product page."""

    title: Optional[str] = None
    currency: str = "INR"
    original_price: Optional[float] = None
    sale_price: Optional[float] = None
    stated_discount_pct: Optional[float] = None
    promo_code: Optional[str] = None
    campaign_name: Optional[str] = None
    expires_at: Optional[str] = None
    in_stock: Optional[bool] = None
    extraction_method: str = "none"
    raw_evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class PriceObservation:
    product_id: str
    brand_id: str
    observed_price: float
    original_price: Optional[float]
    currency: str
    source_url: str
    observed_at: str
    in_stock: bool = True
    notes: str = ""


@dataclass
class OfferRecord:
    offer_id: str
    brand_id: str
    product_id: str
    original_price: Optional[float]
    sale_price: Optional[float]
    currency: str
    discount_percentage: float
    official_product_url: str
    source_evidence_url: str
    last_verified_at: str
    expires_at: Optional[str]
    verification_status: VerificationStatus
    promo_code: Optional[str] = None
    campaign_name: Optional[str] = None
    suspicious_flags: list[str] = field(default_factory=list)
    is_genuine_drop: bool = False
    is_new_sale: bool = False
    is_significant_drop: bool = False
    price_drop_vs_median_pct: Optional[float] = None
    historical_median_price: Optional[float] = None
    historical_min_price: Optional[float] = None
    radar_score: float = 0.0
    verification_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "offer_id": self.offer_id,
            "brand_id": self.brand_id,
            "product_id": self.product_id,
            "original_price": self.original_price,
            "sale_price": self.sale_price,
            "currency": self.currency,
            "discount_percentage": round(self.discount_percentage, 2),
            "official_product_url": self.official_product_url,
            "source_evidence_url": self.source_evidence_url,
            "last_verified_at": self.last_verified_at,
            "expires_at": self.expires_at,
            "verification_status": self.verification_status.value,
            "promo_code": self.promo_code,
            "campaign_name": self.campaign_name,
            "suspicious_flags": self.suspicious_flags,
            "is_genuine_drop": self.is_genuine_drop,
            "is_new_sale": self.is_new_sale,
            "is_significant_drop": self.is_significant_drop,
            "price_drop_vs_median_pct": (
                round(self.price_drop_vs_median_pct, 2)
                if self.price_drop_vs_median_pct is not None
                else None
            ),
            "historical_median_price": self.historical_median_price,
            "historical_min_price": self.historical_min_price,
            "radar_score": round(self.radar_score, 2),
            "verification_note": self.verification_note,
        }
