"""Radar intelligence ranking, summary telemetry, and location-ready geo payload."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from sale_radar.models import OfferRecord, VerificationStatus


class RadarRanker:
    """Scores and ranks offers by meaningful savings, genuine drops, and freshness."""

    @staticmethod
    def score_offer(offer: OfferRecord, now: datetime | None = None) -> float:
        if offer.verification_status != VerificationStatus.ACTIVE or offer.suspicious_flags:
            return 0.0

        now_dt = now or datetime.now(timezone.utc)
        # Base score from discount % (capped at 50 pts)
        score = min(offer.discount_percentage, 60.0) * 0.8

        # Genuine historical drop bonus (up to +30 pts)
        if offer.is_genuine_drop and offer.price_drop_vs_median_pct:
            score += min(offer.price_drop_vs_median_pct, 40.0) * 0.75

        if offer.is_new_sale:
            score += 8.0
        if offer.is_significant_drop:
            score += 7.0
        if offer.promo_code:
            score += 4.0

        # Freshness decay (up to +10 pts if verified within last 24h)
        try:
            ver_dt = datetime.fromisoformat(offer.last_verified_at.replace("Z", "+00:00"))
            hours_old = max(0.0, (now_dt - ver_dt).total_seconds() / 3600.0)
            score += max(0.0, 10.0 - (hours_old * 0.25))
        except ValueError:
            pass

        return round(min(score, 100.0), 2)

    @staticmethod
    def build_summary(offers: list[dict[str, Any]], brands: list[dict[str, Any]], latest_scan: dict[str, Any] | None) -> dict[str, Any]:
        active_verified = [
            o for o in offers if o["verification_status"] == "active" and not o["is_flagged"]
        ]
        flagged = [o for o in offers if o["is_flagged"]]
        expired = [o for o in offers if o["verification_status"] == "expired"]
        unavailable = [o for o in offers if o["verification_status"] == "unavailable"]
        unverified = [o for o in offers if o["verification_status"] == "unverified"]

        avg_discount = (
            round(sum(o["discount_percentage"] for o in active_verified) / len(active_verified), 1)
            if active_verified
            else 0.0
        )
        total_savings_inr = round(sum(o["savings_amount"] for o in active_verified), 2)
        new_sales_count = sum(1 for o in active_verified if o["is_new_sale"])
        significant_drops_count = sum(1 for o in active_verified if o["is_significant_drop"])

        return {
            "total_offers_tracked": len(offers),
            "active_verified_count": len(active_verified),
            "flagged_suspicious_count": len(flagged),
            "expired_count": len(expired),
            "unavailable_count": len(unavailable),
            "unverified_count": len(unverified),
            "avg_verified_discount_pct": avg_discount,
            "combined_verified_savings_inr": total_savings_inr,
            "new_sales_detected": new_sales_count,
            "significant_drops_detected": significant_drops_count,
            "brands_tracked": len(brands),
            "latest_scan": latest_scan,
            # Shared definitions so summary, scan and UI use the same counts.
            "definitions": {
                "active_verified_count": "offers with verification_status=active and no suspicious flags",
                "flagged_suspicious_count": "offers with one or more suspicious pricing flags (any status)",
                "expired_count": "offers with verification_status=expired",
                "unavailable_count": "offers with verification_status=unavailable",
                "unverified_count": "offers with verification_status=unverified",
                "errors_count": "checks that failed or returned unavailable in the latest scan",
                "timestamps": "all timestamps are ISO 8601 in UTC",
            },
        }

    @staticmethod
    def build_location_deal_map(offers: list[dict[str, Any]]) -> dict[str, Any]:
        """Produces structured geo-clustered data ready for a future location-aware deal map."""
        clusters: dict[tuple[str, str], dict[str, Any]] = {}
        by_city_brands: dict[tuple[str, str], set[str]] = defaultdict(set)

        for offer in offers:
            # A cluster needs a real city and real coordinates. UNFOUND leaves
            # both empty when they are not verified, so skip those offers here
            # instead of placing a brand at a made-up point.
            if (
                not offer.get("brand_city")
                or offer.get("latitude") is None
                or offer.get("longitude") is None
            ):
                continue
            key = (offer["brand_city"], offer["brand_state"] or "")
            if key not in clusters:
                clusters[key] = {
                    "cluster_id": f"in_{offer['brand_city'].lower().replace(' ', '_')}",
                    "city": offer["brand_city"],
                    "state": offer["brand_state"],
                    "country": "IN",
                    "coordinates": {
                        "lat": offer["latitude"],
                        "lng": offer["longitude"],
                    },
                    "active_offers_count": 0,
                    "flagged_count": 0,
                    "top_discount_pct": 0.0,
                    "categories": set(),
                    "brands": [],
                    "offers": [],
                }
            cluster = clusters[key]
            by_city_brands[key].add(offer["brand_name"])
            cluster["categories"].add(offer["category"])
            if offer["verification_status"] == "active" and not offer["is_flagged"]:
                cluster["active_offers_count"] += 1
                cluster["top_discount_pct"] = max(
                    cluster["top_discount_pct"], offer["discount_percentage"]
                )
            elif offer["is_flagged"]:
                cluster["flagged_count"] += 1

            cluster["offers"].append(
                {
                    "offer_id": offer["offer_id"],
                    "brand_id": offer["brand_id"],
                    "brand_name": offer["brand_name"],
                    "product_title": offer["product_title"],
                    "category": offer["category"],
                    "sale_price": offer["sale_price"],
                    "original_price": offer["original_price"],
                    "currency": offer["currency"],
                    "discount_percentage": offer["discount_percentage"],
                    "verification_status": offer["verification_status"],
                    "is_flagged": offer["is_flagged"],
                    "official_product_url": offer["official_product_url"],
                }
            )

        result_clusters = []
        for key, cluster in clusters.items():
            cluster["brands"] = sorted(by_city_brands[key])
            cluster["categories"] = sorted(cluster["categories"])
            cluster["top_discount_pct"] = round(cluster["top_discount_pct"], 2)
            result_clusters.append(cluster)

        result_clusters.sort(
            key=lambda c: (c["active_offers_count"], c["top_discount_pct"]),
            reverse=True,
        )
        return {
            "schema_version": "1.0",
            "region": "India",
            "total_clusters": len(result_clusters),
            "clusters": result_clusters,
        }
