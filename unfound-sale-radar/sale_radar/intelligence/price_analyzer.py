"""Price intelligence engine: historical analysis, genuine drop detection, and anti-fake-discount auditing."""

from __future__ import annotations

import statistics
from datetime import datetime, timezone
from typing import Any, Optional

from sale_radar.config import RadarConfig
from sale_radar.models import (
    ExtractedOfferSignal,
    OfferRecord,
    ProductRecord,
    SuspiciousFlag,
    VerificationStatus,
)


class PriceAnalyzer:
    """Evaluates extracted pricing signals against historical price observations."""

    def __init__(self, config: RadarConfig) -> None:
        self.config = config

    def evaluate(
        self,
        *,
        product: ProductRecord,
        signal: ExtractedOfferSignal,
        observations: list[dict[str, Any]],
        source_evidence_url: str,
        fetch_ok: bool,
        access_restricted: bool = False,
        fetch_error: str = "",
        now: Optional[datetime] = None,
    ) -> OfferRecord:
        now_dt = now or datetime.now(timezone.utc)
        now_iso = now_dt.replace(microsecond=0).isoformat()
        offer_id = f"offer_{product.product_id}"

        # 1. Handle unreachable / access-restricted / out-of-stock states honestly
        if not fetch_ok:
            status = VerificationStatus.UNVERIFIED if access_restricted else VerificationStatus.UNAVAILABLE
            return OfferRecord(
                offer_id=offer_id,
                brand_id=product.brand_id,
                product_id=product.product_id,
                original_price=None,
                sale_price=None,
                currency=product.currency,
                discount_percentage=0.0,
                official_product_url=product.official_product_url,
                source_evidence_url=source_evidence_url,
                last_verified_at=now_iso,
                expires_at=None,
                verification_status=status,
                verification_note=fetch_error or "Could not verify product page",
            )

        if signal.in_stock is False:
            return OfferRecord(
                offer_id=offer_id,
                brand_id=product.brand_id,
                product_id=product.product_id,
                original_price=signal.original_price,
                sale_price=signal.sale_price,
                currency=signal.currency,
                discount_percentage=0.0,
                official_product_url=product.official_product_url,
                source_evidence_url=source_evidence_url,
                last_verified_at=now_iso,
                expires_at=signal.expires_at,
                verification_status=VerificationStatus.UNAVAILABLE,
                promo_code=signal.promo_code,
                campaign_name=signal.campaign_name,
                verification_note="Product currently marked out of stock on official store.",
            )

        if signal.sale_price is None:
            return OfferRecord(
                offer_id=offer_id,
                brand_id=product.brand_id,
                product_id=product.product_id,
                original_price=signal.original_price,
                sale_price=None,
                currency=product.currency,
                discount_percentage=0.0,
                official_product_url=product.official_product_url,
                source_evidence_url=source_evidence_url,
                last_verified_at=now_iso,
                expires_at=signal.expires_at,
                verification_status=VerificationStatus.UNVERIFIED,
                verification_note="No structured or explicit price detected on product page.",
            )

        sale_price = float(signal.sale_price)
        # Use prior observations for baseline comparison if available; fall back to all observations
        prior_obs = observations[:-1] if len(observations) > 1 else observations
        observed_prices = [float(o["observed_price"]) for o in prior_obs if o.get("observed_price")]
        hist_median = round(statistics.median(observed_prices), 2) if observed_prices else None
        hist_min = round(min(observed_prices), 2) if observed_prices else None
        hist_max = round(max(observed_prices), 2) if observed_prices else None

        original_price = float(signal.original_price) if signal.original_price else None
        flags: list[str] = []

        # Calculate discount percentage strictly from original_price -> sale_price
        discount_pct = 0.0
        if original_price and original_price > sale_price:
            discount_pct = ((original_price - sale_price) / original_price) * 100.0
        elif original_price and original_price < sale_price:
            flags.append(SuspiciousFlag.INCONSISTENT_PRICE_CLAIM.value)

        # Cross-check stated discount badge vs actual numbers (>6% discrepancy)
        if signal.stated_discount_pct is not None and discount_pct > 0:
            if abs(signal.stated_discount_pct - discount_pct) > 6.0:
                flags.append(SuspiciousFlag.INCONSISTENT_PRICE_CLAIM.value)
        elif signal.stated_discount_pct is not None and discount_pct == 0:
            flags.append(SuspiciousFlag.INCONSISTENT_PRICE_CLAIM.value)

        # Historical price intelligence: compare current sale_price against median
        drop_vs_median_pct: Optional[float] = None
        is_genuine_drop = False
        is_significant_drop = False
        is_new_sale = False

        if hist_median and hist_median > 0:
            drop_vs_median_pct = ((hist_median - sale_price) / hist_median) * 100.0
            if drop_vs_median_pct >= 5.0:
                is_genuine_drop = True
            if drop_vs_median_pct >= 18.0:
                is_significant_drop = True

        # Detect new sale: previous observation had no discount (or higher price) and current has genuine drop
        if len(observations) >= 2 and is_genuine_drop:
            prev_obs = observations[-2] if observations[-1]["observed_price"] == sale_price else observations[-1]
            if float(prev_obs["observed_price"]) > sale_price * 1.04:
                is_new_sale = True

        # Suspicious pattern 1: Inflated MRP / Anchor Manipulation
        # Original crossed-out price suddenly exceeds historical max observed price by >15% while sale price is NOT meaningfully cheaper than historical median
        if original_price and hist_max and hist_max > 0 and hist_median and hist_median > 0:
            anchor_markup_pct = ((original_price - hist_max) / hist_max) * 100.0
            if anchor_markup_pct > self.config.anchor_inflation_threshold_pct and (
                drop_vs_median_pct is None or drop_vs_median_pct < 3.0
            ):
                flags.append(SuspiciousFlag.INFLATED_MRP_ANCHOR.value)

        # Suspicious pattern 2: Stale crossed-out price (unchanged sale+original for >= N days without expiry/campaign)
        if discount_pct > 0 and self._is_stale_strikethrough(observations, sale_price, original_price, now_dt):
            flags.append(SuspiciousFlag.STALE_CROSSED_OUT_PRICE.value)

        # Negligible (<3%) discount check
        if 0 < discount_pct < 3.0 and not signal.promo_code:
            flags.append(SuspiciousFlag.NEGLIGIBLE_DISCOUNT.value)

        # Check explicit expiry date
        is_expired = False
        if signal.expires_at:
            try:
                exp_dt = datetime.fromisoformat(signal.expires_at.replace("Z", "+00:00"))
                if exp_dt < now_dt:
                    is_expired = True
            except ValueError:
                pass

        # Verification status state machine
        if is_expired:
            status = VerificationStatus.EXPIRED
            note = f"Offer expired on {signal.expires_at[:10]}."
        elif discount_pct <= 0 and not signal.promo_code:
            status = VerificationStatus.UNVERIFIED
            flags.append(SuspiciousFlag.NO_EVIDENCE_OF_DISCOUNT.value)
            note = "Listed at standard price with no active discount or promo code."
        elif SuspiciousFlag.STALE_CROSSED_OUT_PRICE.value in flags:
            # Explicitly avoid treating stale crossed-out prices as active offers
            status = VerificationStatus.UNVERIFIED
            note = (
                f"Flagged: crossed-out price unchanged for {self.config.stale_strikethrough_days}+ days; "
                "not treated as an active sale."
            )
        elif SuspiciousFlag.INFLATED_MRP_ANCHOR.value in flags:
            status = VerificationStatus.UNVERIFIED
            note = (
                f"Flagged: compare-at price (₹{original_price:,.0f}) exceeds historical median "
                f"(₹{hist_median:,.0f}) with no real price drop."
            )
        else:
            status = VerificationStatus.ACTIVE
            if is_genuine_drop and drop_vs_median_pct is not None:
                note = (
                    f"Verified {discount_pct:.1f}% off ({drop_vs_median_pct:.1f}% below historical median "
                    f"₹{hist_median:,.0f})."
                )
            else:
                note = f"Verified {discount_pct:.1f}% off official product page price."

        # Deduplicate flags preserving order
        unique_flags = list(dict.fromkeys(flags))
        if unique_flags:
            is_genuine_drop = False
            is_significant_drop = False

        return OfferRecord(
            offer_id=offer_id,
            brand_id=product.brand_id,
            product_id=product.product_id,
            original_price=original_price,
            sale_price=sale_price,
            currency=signal.currency,
            discount_percentage=round(discount_pct, 2),
            official_product_url=product.official_product_url,
            source_evidence_url=source_evidence_url,
            last_verified_at=now_iso,
            expires_at=signal.expires_at,
            verification_status=status,
            promo_code=signal.promo_code,
            campaign_name=signal.campaign_name,
            suspicious_flags=unique_flags,
            is_genuine_drop=is_genuine_drop,
            is_new_sale=is_new_sale,
            is_significant_drop=is_significant_drop,
            price_drop_vs_median_pct=round(drop_vs_median_pct, 2) if drop_vs_median_pct is not None else None,
            historical_median_price=hist_median,
            historical_min_price=hist_min,
            radar_score=0.0,
            verification_note=note,
        )

    def _is_stale_strikethrough(
        self,
        observations: list[dict[str, Any]],
        current_sale: float,
        current_original: Optional[float],
        now_dt: datetime,
    ) -> bool:
        if not current_original or current_original <= current_sale or len(observations) < 3:
            return False
        earliest_same: Optional[datetime] = None
        for obs in observations:
            obs_price = float(obs["observed_price"])
            obs_orig = float(obs["original_price"]) if obs.get("original_price") else None
            if abs(obs_price - current_sale) < 1.0 and obs_orig and abs(obs_orig - current_original) < 1.0:
                try:
                    obs_dt = datetime.fromisoformat(str(obs["observed_at"]).replace("Z", "+00:00"))
                    if earliest_same is None or obs_dt < earliest_same:
                        earliest_same = obs_dt
                except ValueError:
                    continue
            else:
                earliest_same = None
        if earliest_same is None:
            return False
        return (now_dt - earliest_same).days >= self.config.stale_strikethrough_days
