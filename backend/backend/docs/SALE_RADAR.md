# Sale Radar integration

Sale Radar is a separate, modular project in `unfound-sale-radar/`. It finds
discounts on official product pages. It does not discover brands, verify brands,
or crawl images. The UNFOUND Intelligence Engine stays the only source of
verified brands and products.

## Data flow

```
Intelligence Engine (unchanged)
        │ approved + published by an admin
        ▼
UNFOUND backend (Postgres brands / products)      <- stable IDs reused
        │ GET /api/v1/verified-catalog
        ▼
Sale Radar (file mode or REST mode, SQLite)
        │ GET /api/sale-radar/offers
        ▼
UNFOUND frontend (official purchase links)
```

- The backend never copies Sale Radar brands into Postgres. It only exports the
  brands and products that are already published.
- Sale Radar stores `brand_id` and `product_id` as the backend UUIDs. No duplicate
  brand or product records are created.
- Sale Radar keeps its own SQLite database for offers and price observations.

## Contracts

`unfound-sale-radar/docs/INTEGRATION.md` defines both directions.

1. **Verified catalogue** (backend -> Sale Radar)

   `GET /api/v1/verified-catalog`

   With `UNFOUND_INTELLIGENCE_API_URL=http://127.0.0.1:8000/api`, Sale Radar calls
   `GET /api/v1/verified-catalog`, as documented.

   The response has `brands` and `products` with the documented fields. It uses
   the backend UUIDs for `brand_id` and `product_id`. Coordinates are left out
   because the backend does not store verified coordinates; Sale Radar keeps
   them `NULL` and leaves those offers out of the map.

2. **Offers** (Sale Radar -> backend -> frontend)

   The backend proxies the documented Sale Radar API:

   | Backend endpoint | Sale Radar endpoint | Auth |
   |---|---|---|
   | `GET /api/v1/sale-radar/offers` | `GET /api/offers` | public |
   | `GET /api/v1/sale-radar/offers/{id}` | `GET /api/offers/{id}` | public |
   | `GET /api/v1/sale-radar/offers/{id}/history` | `GET /api/offers/{id}/history` | public |
   | `GET /api/v1/sale-radar/summary` | `GET /api/radar/summary` | public |
   | `GET /api/v1/sale-radar/map-ready` | `GET /api/radar/map-ready` | public |
   | `GET /api/v1/sale-radar/brands` | `GET /api/brands` | public |
   | `GET /api/v1/sale-radar/categories` | `GET /api/categories` | public |
   | `POST /api/v1/sale-radar/scans/run` | `POST /api/scans/run` | admin |
   | `POST /api/v1/sale-radar/inspect-url` | `POST /api/inspect-url` | admin |

   `GET /api/v1/sale-radar/offers` accepts `status`, `category`, `brand_id`,
   `search`, `flagged_only`, `genuine_only`, `sort` and `limit`.

   Each offer includes `official_product_url` and `source_evidence_url`. The
   frontend must open `official_product_url` with `rel="noopener noreferrer"`.
   Do not show an offer when `is_flagged` is true.

## Modes

| `SALE_RADAR_MODE` | Behaviour |
|---|---|
| `mock` (default) | Runs Sale Radar inside the backend process with its bundled demonstration catalogue and snapshot evidence. Offline. No credentials. |
| `live` | Calls the standalone service at `SALE_RADAR_BASE_URL`. |
| `auto` | Tries `live`; returns mock data with a `warning` field when the service is unreachable. |

Responses include `mode` and `mock`. Mock offers come from Sale Radar's
demonstration fixtures, not from the live UNFOUND catalogue.

## Startup

1. Start the UNFOUND backend as usual (`python scripts/run_local.py` or uvicorn).
2. For live mode, start Sale Radar in a second terminal:

```bash
cd backend/backend
python scripts/run_sale_radar.py
```

The script uses REST mode against `http://127.0.0.1:8000/api` and listens on
`127.0.0.1:8010` (separate from FastAPI on 8000). It fetches the verified
catalogue, verifies the bundled snapshots, and stores offers in the Sale Radar
SQLite database.

3. Set `SALE_RADAR_MODE=live` (or `auto`) in `backend/backend/.env` and restart
   the backend.

To run one verification pass and exit:

```bash
python scripts/run_sale_radar.py --scan-once
```

## Environment variables

Backend:

- `SALE_RADAR_ENABLED` (default `true`)
- `SALE_RADAR_MODE` (default `mock`)
- `SALE_RADAR_BASE_URL` (default `http://127.0.0.1:8010`)
- `SALE_RADAR_SERVICE_TOKEN` (optional; sent as a bearer token)
- `SALE_RADAR_TIMEOUT_SECONDS` (default `8`)
- `SALE_RADAR_ENGINE_PATH` (default `<repo>/unfound-sale-radar`)
- `INTELLIGENCE_SERVICE_TOKEN` (optional; protects the catalogue export)

Sale Radar (set by `scripts/run_sale_radar.py` when missing):

- `UNFOUND_ADAPTER_MODE=rest`
- `UNFOUND_INTELLIGENCE_API_URL=http://127.0.0.1:8000/api`
- `UNFOUND_INTELLIGENCE_API_TOKEN` (optional, copied from `INTELLIGENCE_SERVICE_TOKEN`)
- `SALE_RADAR_HOST=127.0.0.1`, `SALE_RADAR_PORT=8010`
- `SALE_RADAR_SCAN_INTERVAL=0` (manual scans only)

## Tests

```bash
# Backend
cd backend/backend
./.venv/Scripts/python.exe -m pytest tests -q

# Sale Radar (independent)
cd unfound-sale-radar
python -m unittest discover -s tests -v
```
