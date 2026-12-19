# UNFOUND API Contract v0.5

Base URL: `http://localhost:8000`  
API prefix: `/api/v1`  
OpenAPI: `GET /openapi.json` · Swagger UI: `GET /docs`

Auth header: `Authorization: Bearer <access_token>`

Error shape:
```json
{"error": {"code": "not_found", "message": "…", "details": null}}
```

Common codes: `unauthorized` (401), `forbidden` (403), `not_found` (404), `conflict` (409), `validation_error` (422), `rate_limited` (429), `internal_error` (500).

Pagination (list endpoints): `page` (default 1), `page_size` (default 20, max 100).  
Response: `{ "items": [...], "total": N, "page": 1, "page_size": 20, "pages": P }`.

---

## Public

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/` | No | App info |
| GET | `/api/v1/health` | No | Readiness + DB |
| GET | `/api/v1/health/live` | No | Liveness |
| GET | `/api/v1/brands` | No | Published brands (`city`, `category`) |
| GET | `/api/v1/brands/{slug}` | No | Brand detail |
| GET | `/api/v1/products` | No | Published products (`brand_id`, `category`) |
| GET | `/api/v1/products/{id}` | No | Product detail |
| GET | `/api/v1/events` | No | Published events (`city`, `category`, `date_from`, `date_to`, `include_expired`) |
| GET | `/api/v1/events/{slug}` | No | Event detail |
| GET | `/api/v1/search` | No | Search (`q`, `entity_type`, `city`, `category`, `budget_max_minor`, preference query params) |
| GET | `/api/v1/discover` | No | Discovery feed |
| GET | `/api/v1/collections/share/{share_slug}` | No | Public collection by share slug |
| GET | `/api/v1/images/products/{product_id}` | No | Product image, provenance, pending candidates |
| GET | `/api/v1/images/products/{product_id}/candidates` | No | Pending product image candidates |
| GET | `/api/v1/images/brands/{brand_id}` | No | Brand image, provenance, pending candidates |
| GET | `/api/v1/images/brands/{brand_id}/candidates` | No | Pending brand image candidates |
| GET | `/api/v1/images/collections/{collection_id}` | Optional | Resolved images for a visible collection |
| GET | `/api/v1/images/collections/share/{share_slug}` | No | Resolved images for a public shared collection |
| POST | `/api/v1/submissions` | Optional | Submit brand/event/correction |

### Search query params

- `q` string — natural language or keywords  
- `entity_type` — `brand` \| `product` \| `event`  
- `city`, `category`  
- `budget_max_minor` int — max price in **paise**  
- `preferred_categories`, `preferred_styles`, `preferred_cities` — optional; sets `personalised=true`  

Response includes `parsed` filters and ranked `items` with `score`.

### Submission body

```json
{"kind": "brand|event|correction", "title": "…", "payload": {}, "source_url": "https://…", "notes": "…"}
```

Always returns `status: "received"`. Never auto-publishes.

---

## Auth

| Method | Path | Auth | Body |
|--------|------|------|------|
| POST | `/api/v1/auth/register` | No | `{email, password≥8, display_name}` |
| POST | `/api/v1/auth/login` | No | `{email, password}` |
| POST | `/api/v1/auth/logout` | Yes | — |
| GET | `/api/v1/auth/me` | Yes | — |
| GET | `/api/v1/auth/preferences` | Yes | — |
| PUT | `/api/v1/auth/preferences` | Yes | `{preferred_cities?, preferred_categories?, preferred_styles?, preferred_regions?, budget_max_minor?, locale?}` |

Token response: `{access_token, token_type, user_id, email, display_name, role, email_verified}`.

---

## Saves (auth required)

| Method | Path | Body / params |
|--------|------|----------------|
| POST | `/api/v1/saves` | `{entity_type, entity_id, note?}` |
| DELETE | `/api/v1/saves` | query: `entity_type`, `entity_id` |
| GET | `/api/v1/saves` | query: `entity_type?` |

---

## Collections (auth required except share + public get)

| Method | Path | Notes |
|--------|------|-------|
| POST | `/api/v1/collections` | `{title, slug, description?, visibility}` |
| GET | `/api/v1/collections/mine` | Owner list |
| GET | `/api/v1/collections/{id}` | Owner or public only |
| PATCH | `/api/v1/collections/{id}` | Owner update; private clears share_slug |
| DELETE | `/api/v1/collections/{id}` | Owner |
| POST | `/api/v1/collections/{id}/items` | `{entity_type, entity_id, note?, position?}` |
| DELETE | `/api/v1/collections/{id}/items/{item_id}` | Owner |
| PUT | `/api/v1/collections/{id}/reorder` | `{ordered_ids: [uuid,…]}` |

---

## Admin (role: admin or moderator)

| Method | Path | Body |
|--------|------|------|
| GET | `/api/v1/admin/submissions` | `status?` |
| POST | `/api/v1/admin/submissions/{id}/review` | `{status, reviewer_notes?}` |
| POST | `/api/v1/admin/brands/{id}/status` | `{status, notes?}` |
| POST | `/api/v1/admin/events/{id}/status` | `{status, notes?}` |
| GET | `/api/v1/admin/sources` | — |
| POST | `/api/v1/admin/sources/{id}/active` | query `active=true\|false` |
| GET | `/api/v1/admin/audit-logs` | `limit?` |

Publication statuses: `draft`, `pending`, `published`, `rejected`, `needs_recheck`, `archived`.

### Intelligence research console (role: admin or moderator)

Research happens in the standalone engine's own store. Discovery/research never
writes to the public catalogue; only `publish` copies an **APPROVED** dossier into
`brands` / `products` / `evidence`, and it is idempotent by domain and product URL.

| Method | Path | Body |
|--------|------|------|
| GET | `/api/v1/admin/intelligence/stats` | — |
| GET | `/api/v1/admin/intelligence/sources` | — |
| POST | `/api/v1/admin/intelligence/sources/{id}/enabled` | `{enabled}` |
| POST | `/api/v1/admin/intelligence/discovery/run` | `{limit?}` |
| POST | `/api/v1/admin/intelligence/research/url` | `{url, brand_name?, category?}` |
| POST | `/api/v1/admin/intelligence/research/batch` | `{batch_size?}` |
| POST | `/api/v1/admin/intelligence/research/{brand_id}` | — |
| POST | `/api/v1/admin/intelligence/evaluate/batch` | `{use_ai?}` |
| POST | `/api/v1/admin/intelligence/evaluate/{brand_id}` | `{use_ai?}` |
| GET | `/api/v1/admin/intelligence/candidates` | `status?`, `limit?` |
| GET | `/api/v1/admin/intelligence/candidates/{brand_id}` | dossier + `publish_preview` |
| PATCH | `/api/v1/admin/intelligence/candidates/{brand_id}` | editable brand fields |
| POST | `/api/v1/admin/intelligence/candidates/{brand_id}/review` | `{action: approve\|reject\|needs_review\|requeue_research, notes?}` |
| POST | `/api/v1/admin/intelligence/candidates/{brand_id}/publish` | — |
| GET | `/api/v1/admin/intelligence/published` | — |
| GET | `/api/v1/admin/intelligence/runs` | `limit?` |
| GET | `/api/v1/admin/intelligence/audit` | `limit?` |

### Image Engine console (role: admin or moderator)

Alternatives from the existing Intelligence Engine image store are stored as
pending candidates. Only explicit approval changes a catalogue image. See
`docs/IMAGE_ENGINE.md`.

| Method | Path | Body / params |
|--------|------|---------------|
| GET | `/api/v1/admin/images/candidates` | `status?`, `entity_type?`, `entity_id?`, `brand_id?`, `product_id?`, `limit?` |
| GET | `/api/v1/admin/images/assets/{asset_id}` | — |
| GET | `/api/v1/admin/images/entities/{entity_type}/{entity_id}` | — |
| POST | `/api/v1/admin/images/entities/{entity_type}/{entity_id}/alternatives` | `{refresh?, limit?}` |
| POST | `/api/v1/admin/images/candidates/{asset_id}/approve` | `{notes?, permission_status?}` |
| POST | `/api/v1/admin/images/candidates/{asset_id}/reject` | `{notes?}` |
| POST | `/api/v1/admin/images/backfill` | `{limit?}` |

Sale Radar offer responses include the matched UNFOUND product image in
`official_image_url` and `product_image`. Unmatched demo offers return
`official_image_url: null` and `image_available: false`.

Images are only attached/rendered when the engine records `reuse_permission =
permitted`; `unknown` images remain visible to editors but never reach the public
catalogue. Each run/failure is persisted in `ingestion_jobs` with
`extracted.pipeline = "intelligence"`.

---

## Data types

- IDs: UUID strings  
- Prices: integer **minor units** (paise for INR); currency ISO 4217 (`INR`)  
- Timestamps: ISO-8601 with timezone  
- Country: ISO 3166-1 alpha-2 (`IN`)  
