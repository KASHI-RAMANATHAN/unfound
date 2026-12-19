# REST API Documentation

Base URL (standalone Python backend): `http://127.0.0.1:8000/api`
OpenAPI 3.0 JSON Specification: `GET /api/openapi.json`

## Endpoints

### `GET /api/health`
Returns service status, configured UNFOUND adapter mode, and latest verification scan run.

### `GET /api/offers`
Lists tracked offers ordered by `radar_score` (or requested sort).

Query parameters:
- `status`: `active` | `expired` | `unavailable` | `unverified` | `all`
- `category`: exact category name (e.g. `Apparel`, `Fragrance`, `Lighting`)
- `brand_id`: filter by brand ID
- `search`: case-insensitive match on product title, brand name, or promo code
- `flagged_only`: `true` to return only offers with suspicious pricing flags
- `genuine_only`: `true` to return only unflagged genuine drops
- `sort`: `radar_score` (default) | `discount` | `price_asc` | `recent`

### `GET /api/offers/{offer_id}`
Returns full offer record including `price_history` observations.

### `GET /api/offers/{offer_id}/history`
Returns historical price observations, `historical_median_price`, and `historical_min_price`.

### `POST /api/offers/{offer_id}/verify`
Re-verifies an individual offer immediately. Optional JSON body: `{ "force_live": false }`.

### `GET /api/brands` & `GET /api/categories`
Lists UNFOUND-verified brands and category offer counts.

### `GET /api/radar/summary`
Returns aggregate counts (`active_verified_count`, `flagged_suspicious_count`, `avg_verified_discount_pct`, `combined_verified_savings_inr`, `brands_tracked`, `latest_scan`).

### `GET /api/radar/map-ready`
Returns geo-clustered Indian deal nodes (`cluster_id`, `city`, `state`, `coordinates: { lat, lng }`, `active_offers_count`, `top_discount_pct`, `brands`, `offers`) ready for a future location-aware deal map.

### `POST /api/scans/run` & `GET /api/scans/latest`
Triggers an immediate background-safe verification cycle or retrieves the latest scan status.

### `POST /api/inspect-url`
Inspects a single official product URL (or `snapshot://<filename>`) respectfully using `RespectfulFetcher` + `OfferExtractor`.
Body: `{ "url": "https://brand.in/products/item" }`

### `GET /api/evidence/{snapshot_filename}`
Serves raw HTML source evidence for snapshot-verified records.
