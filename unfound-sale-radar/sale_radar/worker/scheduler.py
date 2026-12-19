"""Background verification pipeline and periodic scheduler."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sale_radar.adapters.intelligence_adapter import IntelligenceEngineAdapter
from sale_radar.config import RadarConfig
from sale_radar.crawler.fetcher import RespectfulFetcher
from sale_radar.db.store import RadarStore, utc_now_iso
from sale_radar.extractor.offer_extractor import OfferExtractor
from sale_radar.intelligence.price_analyzer import PriceAnalyzer
from sale_radar.intelligence.radar_ranker import RadarRanker
from sale_radar.models import (
    OfferRecord,
    PriceObservation,
    ProductRecord,
    VerificationStatus,
)


class VerificationEngine:
    """Coordinates adapter ingestion, respectful fetching, extraction, analysis, and storage."""

    def __init__(
        self,
        config: RadarConfig,
        store: RadarStore,
        adapter: IntelligenceEngineAdapter,
        fetcher: RespectfulFetcher,
        extractor: OfferExtractor,
        analyzer: PriceAnalyzer,
    ) -> None:
        self.config = config
        self.store = store
        self.adapter = adapter
        self.fetcher = fetcher
        self.extractor = extractor
        self.analyzer = analyzer
        self._scan_lock = threading.Lock()
        self._products_by_id: dict[str, ProductRecord] = {}
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start_background_scheduler(self) -> None:
        if self.config.background_scan_interval_seconds <= 0:
            return
        if self._thread and self._thread.is_alive():
            return

        def _loop() -> None:
            while not self._stop_event.wait(self.config.background_scan_interval_seconds):
                try:
                    # Scheduled scans stay bounded to the conservative default.
                    self.run_scan_cycle(mode="scheduled", limit=self.config.scan_default_limit)
                except Exception:
                    pass

        self._thread = threading.Thread(target=_loop, name="sale-radar-scheduler", daemon=True)
        self._thread.start()

    def stop_background_scheduler(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def sync_catalog(self) -> list[ProductRecord]:
        brands, products = self.adapter.fetch_catalog()
        for brand in brands:
            self.store.upsert_brand(brand)
        self._products_by_id = {}
        for product in products:
            self.store.upsert_product(product)
            self._products_by_id[product.product_id] = product
            # Seed historical baseline observations supplied by Intelligence Engine if absent
            for hist in product.historical_prices:
                self.store.add_observation_if_new(
                    PriceObservation(
                        product_id=product.product_id,
                        brand_id=product.brand_id,
                        observed_price=float(hist["price"]),
                        original_price=float(hist["original_price"]) if hist.get("original_price") else None,
                        currency=product.currency,
                        source_url=product.official_product_url,
                        observed_at=str(hist["observed_at"]),
                        in_stock=bool(hist.get("in_stock", True)),
                        notes=str(hist.get("notes", "Historical observation")),
                    )
                )
        # A successful fetch is authoritative: drop rows that left the verified
        # catalogue. This prevents demo offers surviving a switch to real data.
        self.store.prune_catalog(
            {brand.brand_id for brand in brands},
            {product.product_id for product in products},
        )
        return products

    def verify_product(self, product: ProductRecord, *, force_live: bool = False) -> OfferRecord:
        """Verifies a single product from live official URL or official snapshot evidence."""
        if not force_live and product.snapshot_filename:
            evidence_url = f"/api/evidence/{product.snapshot_filename}"
            outcome = self.fetcher.fetch_snapshot(product.snapshot_filename, evidence_url)
        else:
            outcome = self.fetcher.fetch_live_url(product.official_product_url, bypass_cache=force_live)

        signal = (
            self.extractor.extract(outcome.html, fallback_currency=product.currency)
            if outcome.ok
            else self.extractor.extract("", fallback_currency=product.currency)
        )

        # Record new price observation if extraction succeeded
        if outcome.ok and signal.sale_price is not None:
            self.store.add_observation_if_new(
                PriceObservation(
                    product_id=product.product_id,
                    brand_id=product.brand_id,
                    observed_price=float(signal.sale_price),
                    original_price=signal.original_price,
                    currency=signal.currency,
                    source_url=outcome.source_evidence_url,
                    observed_at=utc_now_iso(),
                    in_stock=signal.in_stock is not False,
                    notes=f"Extracted via {signal.extraction_method}",
                )
            )

        observations = self.store.get_observations(product.product_id)
        offer = self.analyzer.evaluate(
            product=product,
            signal=signal,
            observations=observations,
            source_evidence_url=outcome.source_evidence_url,
            fetch_ok=outcome.ok,
            access_restricted=outcome.access_restricted,
            fetch_error=outcome.error_reason,
        )
        offer.radar_score = RadarRanker.score_offer(offer)
        self.store.upsert_offer(offer)
        return offer

    def verify_offer_by_id(self, offer_id: str, *, force_live: bool = False) -> Optional[dict[str, Any]]:
        if not self._products_by_id:
            self.sync_catalog()
        existing = self.store.get_offer(offer_id)
        if not existing:
            return None
        product = self._products_by_id.get(existing["product_id"])
        if not product:
            return existing
        self.verify_product(product, force_live=force_live)
        return self.store.get_offer(offer_id)

    def inspect_url(self, url: str) -> dict[str, Any]:
        """Inspects an arbitrary official product URL respectfully without mutating catalog offers."""
        outcome = self.fetcher.fetch_live_url(url)
        if not outcome.ok:
            return {
                "url": url,
                "reachable": False,
                "access_restricted": outcome.access_restricted,
                "status_code": outcome.status_code,
                "verification_status": (
                    VerificationStatus.UNVERIFIED.value
                    if outcome.access_restricted
                    else VerificationStatus.UNAVAILABLE.value
                ),
                "reason": outcome.error_reason,
                "extracted": None,
            }

        signal = self.extractor.extract(outcome.html)
        discount_pct = 0.0
        if signal.original_price and signal.sale_price and signal.original_price > signal.sale_price:
            discount_pct = round(
                ((signal.original_price - signal.sale_price) / signal.original_price) * 100.0, 2
            )

        return {
            "url": url,
            "reachable": True,
            "access_restricted": False,
            "status_code": outcome.status_code,
            "from_cache": outcome.from_cache,
            "verification_status": (
                VerificationStatus.ACTIVE.value
                if discount_pct > 0 or signal.promo_code
                else VerificationStatus.UNVERIFIED.value
            ),
            "checked_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "extracted": {
                "title": signal.title,
                "currency": signal.currency,
                "original_price": signal.original_price,
                "sale_price": signal.sale_price,
                "discount_percentage": discount_pct,
                "promo_code": signal.promo_code,
                "campaign_name": signal.campaign_name,
                "expires_at": signal.expires_at,
                "in_stock": signal.in_stock,
                "extraction_method": signal.extraction_method,
                "stated_discount_pct": signal.stated_discount_pct,
            },
        }

    def run_scan_cycle(
        self,
        *,
        mode: str = "manual",
        force_live: bool = False,
        product_ids: Optional[list[str]] = None,
        brand_ids: Optional[list[str]] = None,
        limit: Optional[int] = None,
    ) -> dict[str, Any]:
        if not self._scan_lock.acquire(blocking=False):
            latest = self.store.get_latest_scan()
            return latest or {"status": "running", "summary": "Verification scan already in progress"}

        scan_id = f"scan_{uuid.uuid4().hex[:10]}"
        self.store.record_scan_start(scan_id, mode)
        checked = 0
        active_count = 0
        flagged_count = 0
        unavailable_count = 0
        errors_count = 0
        error_messages: list[str] = []

        try:
            products = self.sync_catalog()
            selected = products
            if product_ids:
                wanted_products = set(product_ids)
                selected = [p for p in selected if p.product_id in wanted_products]
            if brand_ids:
                wanted_brands = set(brand_ids)
                selected = [p for p in selected if p.brand_id in wanted_brands]
            effective_limit = self.config.scan_default_limit if limit is None else max(1, int(limit))
            effective_limit = min(effective_limit, self.config.scan_max_limit)
            selected = selected[:effective_limit]
            for product in selected:
                checked += 1
                try:
                    offer = self.verify_product(product, force_live=force_live)
                    if offer.verification_status == VerificationStatus.ACTIVE and not offer.suspicious_flags:
                        active_count += 1
                    if offer.suspicious_flags:
                        flagged_count += 1
                    if offer.verification_status == VerificationStatus.UNAVAILABLE:
                        unavailable_count += 1
                        errors_count += 1
                        error_messages.append(f"{product.product_id}: unavailable")
                except Exception as exc:  # noqa: BLE001
                    errors_count += 1
                    error_messages.append(f"{product.product_id}: {exc}")

            summary = (
                f"Checked {checked} verified product(s) of {len(products)} in the catalogue: "
                f"{active_count} active genuine offers, {flagged_count} flagged for suspicious/stale pricing, "
                f"{unavailable_count} unavailable and {errors_count} check error(s)."
            )
            self.store.record_scan_finish(
                scan_id,
                status="completed",
                products_checked=checked,
                active_offers_found=active_count,
                flagged_offers_count=flagged_count,
                errors_count=errors_count,
                summary=summary,
            )
        except Exception as exc:
            self.store.record_scan_finish(
                scan_id,
                status="failed",
                products_checked=checked,
                active_offers_found=active_count,
                flagged_offers_count=flagged_count,
                errors_count=errors_count + 1,
                summary=f"Scan failed: {exc}",
            )
        finally:
            self._scan_lock.release()

        return self.store.get_latest_scan() or {"scan_id": scan_id, "status": "completed"}
