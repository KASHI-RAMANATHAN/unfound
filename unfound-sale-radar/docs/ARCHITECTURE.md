# Architecture & Database Schema

## System Overview

UNFOUND Sale Radar operates as an independent verification pipeline with zero coupling to paid external services:

```
UNFOUND Intelligence Engine (REST API or JSON Export)
        │
        ▼
[1] IntelligenceEngineAdapter (sale_radar/adapters/intelligence_adapter.py)
        │  Ingests verified BrandRecord & ProductRecord items
        ▼
[2] RespectfulFetcher (sale_radar/crawler/fetcher.py)
        │  robots.txt check · per-domain rate limiter · ETag/TTL cache · backoff retries
        │  Refuses CAPTCHA / login walls / HTTP 401/403/429 without bypass
        ▼
[3] OfferExtractor (sale_radar/extractor/offer_extractor.py)
        │  Schema.org JSON-LD -> OpenGraph meta -> semantic <del>/sale HTML -> promo & expiry
        ▼
[4] PriceAnalyzer & RadarRanker (sale_radar/intelligence/)
        │  Compares against historical median & max · flags INFLATED_MRP_ANCHOR / STALE_CROSSED_OUT_PRICE
        │  Assigns VerificationStatus: active | expired | unavailable | unverified
        │  Scores by savings %, genuine historical drop, freshness, promo presence
        ▼
[5] RadarStore (SQLite — sale_radar/db/schema.sql)
        │
        ▼
[6] REST API (sale_radar/api/server.py) ──► Sale Radar Frontend (React + Vite)
                                        └──► Main UNFOUND Website & Future Deal Map
```

## SQLite Database Schema (`sale_radar/db/schema.sql`)

### `brands`
- `brand_id` (TEXT PK), `name`, `slug` (UNIQUE), `official_website`, `category`
- Location-ready fields: `city`, `state`, `latitude` (REAL), `longitude` (REAL)
- `craft_heritage`, `verified_by_unfound` (INTEGER), `updated_at`

### `products`
- `product_id` (TEXT PK), `brand_id` (FK → `brands`), `title`, `category`
- `official_product_url`, `official_image_url`, `currency` (`INR`), `sku`, `updated_at`

### `offers`
- `offer_id` (TEXT PK), `brand_id` (FK), `product_id` (FK UNIQUE)
- `original_price` (REAL), `sale_price` (REAL), `currency`, `discount_percentage` (REAL)
- `official_product_url`, `source_evidence_url`, `last_verified_at`, `expires_at`
- `verification_status` (`active` | `expired` | `unavailable` | `unverified`)
- `promo_code`, `campaign_name`, `suspicious_flags_json`
- `is_genuine_drop`, `is_new_sale`, `is_significant_drop`
- `price_drop_vs_median_pct`, `historical_median_price`, `historical_min_price`
- `radar_score`, `verification_note`

### `price_observations`
- `observation_id` (INTEGER PK AUTOINCREMENT), `product_id` (FK), `brand_id` (FK)
- `observed_price`, `original_price`, `currency`, `source_url`, `observed_at`, `in_stock`, `notes`
- Indexed on `(product_id, observed_at DESC)`.

### `scan_runs` & `fetch_cache`
- `scan_runs`: tracks `scan_id`, `started_at`, `finished_at`, `status`, `mode`, counts, and `summary`.
- `fetch_cache`: caches HTTP `etag`, `last_modified`, `status_code`, `body_text`, and `fetched_at` per URL.

## Price Intelligence Rules

1. **Genuine Price Drop**: Current sale price is at least 5% below prior historical median (18%+ marks `is_significant_drop`).
2. **Inflated MRP Anchor (`INFLATED_MRP_ANCHOR`)**: Original compare-at price jumps >15% above historical maximum observed price while sale price is not meaningfully below historical median. Downgraded to `unverified`.
3. **Stale Strikethrough (`STALE_CROSSED_OUT_PRICE`)**: Identical sale and compare-at prices unchanged for 45+ days. Explicitly NOT treated as an active offer (`unverified`).
4. **Expiry Enforcement**: Explicit `priceValidUntil` or page expiry dates in the past automatically transition the offer to `expired`.
