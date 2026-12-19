"""Thread-safe SQLite repository for UNFOUND Sale Radar."""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from sale_radar.models import (
    BrandRecord,
    OfferRecord,
    PriceObservation,
    ProductRecord,
    VerificationStatus,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class RadarStore:
    """Manages SQLite connections, schema initialization, and domain CRUD."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = threading.RLock()
        if str(db_path) != ":memory:":
            db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            str(db_path),
            check_same_thread=False,
            isolation_level=None,
        )
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        schema_path = Path(__file__).resolve().parent / "schema.sql"
        schema_sql = schema_path.read_text(encoding="utf-8")
        with self._lock:
            self._conn.executescript(schema_sql)
            self._allow_null_coordinates()

    def _allow_null_coordinates(self) -> None:
        """Upgrade older databases where coordinates were NOT NULL.

        UNFOUND does not verify brand coordinates, so a missing location must be
        stored as NULL rather than a made-up number.
        """
        columns = {
            row["name"]: row
            for row in self._conn.execute("PRAGMA table_info(brands)").fetchall()
        }
        latitude = columns.get("latitude")
        if latitude is None or not latitude["notnull"]:
            return
        self._conn.execute("PRAGMA foreign_keys=OFF")
        try:
            self._conn.executescript(
                """
                BEGIN;
                CREATE TABLE brands_migrated (
                    brand_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    slug TEXT NOT NULL UNIQUE,
                    official_website TEXT NOT NULL,
                    category TEXT NOT NULL,
                    city TEXT NOT NULL,
                    state TEXT NOT NULL,
                    latitude REAL,
                    longitude REAL,
                    craft_heritage TEXT DEFAULT '',
                    verified_by_unfound INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );
                INSERT INTO brands_migrated (
                    brand_id, name, slug, official_website, category, city, state,
                    latitude, longitude, craft_heritage, verified_by_unfound, updated_at
                )
                SELECT
                    brand_id, name, slug, official_website, category, city, state,
                    latitude, longitude, craft_heritage, verified_by_unfound, updated_at
                FROM brands;
                DROP TABLE brands;
                ALTER TABLE brands_migrated RENAME TO brands;
                COMMIT;
                """
            )
        finally:
            self._conn.execute("PRAGMA foreign_keys=ON")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._conn.execute("BEGIN")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def upsert_brand(self, brand: BrandRecord) -> None:
        now = utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO brands (
                    brand_id, name, slug, official_website, category,
                    city, state, latitude, longitude, craft_heritage,
                    verified_by_unfound, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(brand_id) DO UPDATE SET
                    name = excluded.name,
                    slug = excluded.slug,
                    official_website = excluded.official_website,
                    category = excluded.category,
                    city = excluded.city,
                    state = excluded.state,
                    latitude = excluded.latitude,
                    longitude = excluded.longitude,
                    craft_heritage = excluded.craft_heritage,
                    verified_by_unfound = excluded.verified_by_unfound,
                    updated_at = excluded.updated_at
                """,
                (
                    brand.brand_id,
                    brand.name,
                    brand.slug,
                    brand.official_website,
                    brand.category,
                    brand.city,
                    brand.state,
                    brand.latitude,
                    brand.longitude,
                    brand.craft_heritage,
                    1 if brand.verified_by_unfound else 0,
                    now,
                ),
            )

    def upsert_product(self, product: ProductRecord) -> None:
        now = utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO products (
                    product_id, brand_id, title, category,
                    official_product_url, official_image_url, currency, sku, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(product_id) DO UPDATE SET
                    brand_id = excluded.brand_id,
                    title = excluded.title,
                    category = excluded.category,
                    official_product_url = excluded.official_product_url,
                    official_image_url = excluded.official_image_url,
                    currency = excluded.currency,
                    sku = excluded.sku,
                    updated_at = excluded.updated_at
                """,
                (
                    product.product_id,
                    product.brand_id,
                    product.title,
                    product.category,
                    product.official_product_url,
                    product.official_image_url,
                    product.currency,
                    product.sku,
                    now,
                ),
            )

    def prune_catalog(self, brand_ids: set[str], product_ids: set[str]) -> tuple[int, int]:
        """Remove catalogue rows that are no longer in the verified source.

        Offers and price observations cascade with their product, so switching
        from the bundled demonstration catalogue to the real UNFOUND catalogue
        cannot leave old demo offers behind.
        """
        removed_products = 0
        removed_brands = 0
        with self.transaction() as conn:
            product_rows = conn.execute("SELECT product_id FROM products").fetchall()
            stale_products = [r["product_id"] for r in product_rows if r["product_id"] not in product_ids]
            for product_id in stale_products:
                conn.execute("DELETE FROM products WHERE product_id = ?", (product_id,))
            removed_products = len(stale_products)

            brand_rows = conn.execute("SELECT brand_id FROM brands").fetchall()
            stale_brands = [r["brand_id"] for r in brand_rows if r["brand_id"] not in brand_ids]
            for brand_id in stale_brands:
                conn.execute("DELETE FROM brands WHERE brand_id = ?", (brand_id,))
            removed_brands = len(stale_brands)
        return removed_products, removed_brands

    def add_observation_if_new(self, obs: PriceObservation) -> bool:
        """Records a historical observation unless identical timestamp+price already exists."""
        with self.transaction() as conn:
            existing = conn.execute(
                """
                SELECT observation_id FROM price_observations
                WHERE product_id = ? AND observed_at = ?
                """,
                (obs.product_id, obs.observed_at),
            ).fetchone()
            if existing is not None:
                return False
            conn.execute(
                """
                INSERT INTO price_observations (
                    product_id, brand_id, observed_price, original_price,
                    currency, source_url, observed_at, in_stock, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    obs.product_id,
                    obs.brand_id,
                    obs.observed_price,
                    obs.original_price,
                    obs.currency,
                    obs.source_url,
                    obs.observed_at,
                    1 if obs.in_stock else 0,
                    obs.notes,
                ),
            )
            return True

    def get_observations(self, product_id: str, limit: int = 90) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT observation_id, product_id, brand_id, observed_price,
                       original_price, currency, source_url, observed_at,
                       in_stock, notes
                FROM price_observations
                WHERE product_id = ?
                ORDER BY observed_at ASC
                LIMIT ?
                """,
                (product_id, limit),
            ).fetchall()
        return [
            {
                "observation_id": r["observation_id"],
                "product_id": r["product_id"],
                "brand_id": r["brand_id"],
                "observed_price": r["observed_price"],
                "original_price": r["original_price"],
                "currency": r["currency"],
                "source_url": r["source_url"],
                "observed_at": r["observed_at"],
                "in_stock": bool(r["in_stock"]),
                "notes": r["notes"],
            }
            for r in rows
        ]

    def upsert_offer(self, offer: OfferRecord) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO offers (
                    offer_id, brand_id, product_id, original_price, sale_price,
                    currency, discount_percentage, official_product_url,
                    source_evidence_url, last_verified_at, expires_at,
                    verification_status, promo_code, campaign_name,
                    suspicious_flags_json, is_genuine_drop, is_new_sale,
                    is_significant_drop, price_drop_vs_median_pct,
                    historical_median_price, historical_min_price,
                    radar_score, verification_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(product_id) DO UPDATE SET
                    offer_id = excluded.offer_id,
                    brand_id = excluded.brand_id,
                    original_price = excluded.original_price,
                    sale_price = excluded.sale_price,
                    currency = excluded.currency,
                    discount_percentage = excluded.discount_percentage,
                    official_product_url = excluded.official_product_url,
                    source_evidence_url = excluded.source_evidence_url,
                    last_verified_at = excluded.last_verified_at,
                    expires_at = excluded.expires_at,
                    verification_status = excluded.verification_status,
                    promo_code = excluded.promo_code,
                    campaign_name = excluded.campaign_name,
                    suspicious_flags_json = excluded.suspicious_flags_json,
                    is_genuine_drop = excluded.is_genuine_drop,
                    is_new_sale = excluded.is_new_sale,
                    is_significant_drop = excluded.is_significant_drop,
                    price_drop_vs_median_pct = excluded.price_drop_vs_median_pct,
                    historical_median_price = excluded.historical_median_price,
                    historical_min_price = excluded.historical_min_price,
                    radar_score = excluded.radar_score,
                    verification_note = excluded.verification_note
                """,
                (
                    offer.offer_id,
                    offer.brand_id,
                    offer.product_id,
                    offer.original_price,
                    offer.sale_price,
                    offer.currency,
                    offer.discount_percentage,
                    offer.official_product_url,
                    offer.source_evidence_url,
                    offer.last_verified_at,
                    offer.expires_at,
                    offer.verification_status.value,
                    offer.promo_code,
                    offer.campaign_name,
                    json.dumps(offer.suspicious_flags),
                    1 if offer.is_genuine_drop else 0,
                    1 if offer.is_new_sale else 0,
                    1 if offer.is_significant_drop else 0,
                    offer.price_drop_vs_median_pct,
                    offer.historical_median_price,
                    offer.historical_min_price,
                    offer.radar_score,
                    offer.verification_note,
                ),
            )

    def _hydrate_offer_row(self, r: sqlite3.Row) -> dict[str, Any]:
        flags = json.loads(r["suspicious_flags_json"] or "[]")
        original = r["original_price"]
        sale = r["sale_price"]
        savings_amount = (
            round(original - sale, 2)
            if original is not None and sale is not None and original > sale
            else 0.0
        )
        return {
            "offer_id": r["offer_id"],
            "brand_id": r["brand_id"],
            "product_id": r["product_id"],
            "brand_name": r["brand_name"],
            "brand_slug": r["brand_slug"],
            "brand_website": r["official_website"],
            "brand_city": r["city"],
            "brand_state": r["state"],
            "latitude": r["latitude"],
            "longitude": r["longitude"],
            "craft_heritage": r["craft_heritage"],
            "product_title": r["product_title"],
            "category": r["category"],
            "official_image_url": r["official_image_url"],
            "sku": r["sku"],
            "original_price": original,
            "sale_price": sale,
            "savings_amount": savings_amount,
            "currency": r["currency"],
            "discount_percentage": round(float(r["discount_percentage"]), 2),
            "official_product_url": r["official_product_url"],
            "source_evidence_url": r["source_evidence_url"],
            "last_verified_at": r["last_verified_at"],
            "expires_at": r["expires_at"],
            "verification_status": r["verification_status"],
            "promo_code": r["promo_code"],
            "campaign_name": r["campaign_name"],
            "suspicious_flags": flags,
            "is_flagged": len(flags) > 0,
            "is_genuine_drop": bool(r["is_genuine_drop"]),
            "is_new_sale": bool(r["is_new_sale"]),
            "is_significant_drop": bool(r["is_significant_drop"]),
            "price_drop_vs_median_pct": r["price_drop_vs_median_pct"],
            "historical_median_price": r["historical_median_price"],
            "historical_min_price": r["historical_min_price"],
            "radar_score": round(float(r["radar_score"]), 2),
            "verification_note": r["verification_note"],
        }

    def list_offers(
        self,
        *,
        status: Optional[str] = None,
        category: Optional[str] = None,
        brand_id: Optional[str] = None,
        search: Optional[str] = None,
        flagged_only: bool = False,
        genuine_only: bool = False,
        sort: str = "radar_score",
    ) -> list[dict[str, Any]]:
        clauses = ["1=1"]
        params: list[Any] = []
        if status and status != "all":
            clauses.append("o.verification_status = ?")
            params.append(status)
        if category and category != "all":
            clauses.append("LOWER(p.category) = LOWER(?)")
            params.append(category)
        if brand_id and brand_id != "all":
            clauses.append("o.brand_id = ?")
            params.append(brand_id)
        if search:
            clauses.append(
                "(LOWER(p.title) LIKE LOWER(?) OR LOWER(b.name) LIKE LOWER(?) OR LOWER(COALESCE(o.promo_code, '')) LIKE LOWER(?))"
            )
            like = f"%{search.strip()}%"
            params.extend([like, like, like])
        if flagged_only:
            clauses.append("o.suspicious_flags_json != '[]'")
        if genuine_only:
            clauses.append("o.is_genuine_drop = 1 AND o.suspicious_flags_json = '[]'")

        order_by = "o.radar_score DESC, o.discount_percentage DESC"
        if sort == "discount":
            order_by = "o.discount_percentage DESC, o.radar_score DESC"
        elif sort == "price_asc":
            order_by = "COALESCE(o.sale_price, 9999999) ASC"
        elif sort == "recent":
            order_by = "o.last_verified_at DESC"

        sql = f"""
            SELECT o.*, b.name AS brand_name, b.slug AS brand_slug,
                   b.official_website, b.city, b.state, b.latitude, b.longitude,
                   b.craft_heritage, p.title AS product_title, p.category,
                   p.official_image_url, p.sku
            FROM offers o
            JOIN brands b ON o.brand_id = b.brand_id
            JOIN products p ON o.product_id = p.product_id
            WHERE {' AND '.join(clauses)}
            ORDER BY {order_by}
        """
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._hydrate_offer_row(r) for r in rows]

    def get_offer(self, offer_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT o.*, b.name AS brand_name, b.slug AS brand_slug,
                       b.official_website, b.city, b.state, b.latitude, b.longitude,
                       b.craft_heritage, p.title AS product_title, p.category,
                       p.official_image_url, p.sku
                FROM offers o
                JOIN brands b ON o.brand_id = b.brand_id
                JOIN products p ON o.product_id = p.product_id
                WHERE o.offer_id = ? OR o.product_id = ?
                """,
                (offer_id, offer_id),
            ).fetchone()
        if row is None:
            return None
        offer = self._hydrate_offer_row(row)
        offer["price_history"] = self.get_observations(offer["product_id"])
        return offer

    def list_brands(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT b.*,
                       COUNT(o.offer_id) AS total_tracked,
                       SUM(CASE WHEN o.verification_status = 'active' AND o.suspicious_flags_json = '[]' THEN 1 ELSE 0 END) AS active_verified_count
                FROM brands b
                LEFT JOIN offers o ON b.brand_id = o.brand_id
                GROUP BY b.brand_id
                ORDER BY b.name ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def list_categories(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT p.category AS name,
                       COUNT(*) AS total_count,
                       SUM(CASE WHEN o.verification_status = 'active' AND o.suspicious_flags_json = '[]' THEN 1 ELSE 0 END) AS active_count
                FROM products p
                LEFT JOIN offers o ON p.product_id = o.product_id
                GROUP BY p.category
                ORDER BY p.category ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def record_scan_start(self, scan_id: str, mode: str) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO scan_runs (scan_id, started_at, status, mode)
                VALUES (?, ?, 'running', ?)
                """,
                (scan_id, utc_now_iso(), mode),
            )

    def record_scan_finish(
        self,
        scan_id: str,
        *,
        status: str,
        products_checked: int,
        active_offers_found: int,
        flagged_offers_count: int,
        errors_count: int,
        summary: str,
    ) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                UPDATE scan_runs
                SET finished_at = ?,
                    status = ?,
                    products_checked = ?,
                    active_offers_found = ?,
                    flagged_offers_count = ?,
                    errors_count = ?,
                    summary = ?
                WHERE scan_id = ?
                """,
                (
                    utc_now_iso(),
                    status,
                    products_checked,
                    active_offers_found,
                    flagged_offers_count,
                    errors_count,
                    summary,
                    scan_id,
                ),
            )

    def get_latest_scan(self) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                # started_at has second precision, so two scans started in the
                # same second tie; rowid breaks the tie in favour of the newest.
                "SELECT * FROM scan_runs ORDER BY started_at DESC, rowid DESC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None

    def get_cached_fetch(self, url: str) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM fetch_cache WHERE url = ?",
                (url,),
            ).fetchone()
        return dict(row) if row else None

    def save_fetch_cache(
        self,
        url: str,
        *,
        etag: Optional[str],
        last_modified: Optional[str],
        status_code: int,
        body_text: str,
    ) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO fetch_cache (url, etag, last_modified, status_code, body_text, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    etag = excluded.etag,
                    last_modified = excluded.last_modified,
                    status_code = excluded.status_code,
                    body_text = excluded.body_text,
                    fetched_at = excluded.fetched_at
                """,
                (url, etag, last_modified, status_code, body_text, utc_now_iso()),
            )
