# Image Engine integration

The UNFOUND backend uses the **existing image subsystem in the UNFOUND Intelligence
Engine**. This subsystem is `intelligence_engine/images/` plus the stored
`image_references` rows. The backend reads it through the existing
`IntelligenceEngineService` methods:

- `get_brand_images(brand_id)` — stored image references with permission metadata.
- `get_brand_products(brand_id)` — product URLs used to match images to products.
- `list_brands(...)` — map a backend brand to its engine brand by domain/name.
- `research_brand(brand_id)` — optional refresh when an admin asks for alternatives.

No second crawler or image engine was added. The backend does not download or
fabricate images. Existing catalogue images stay unchanged until an admin
explicitly approves a replacement.

## Configuration

The integration reuses the Intelligence Engine settings:

```bash
INTELLIGENCE_ENABLED=true
INTELLIGENCE_ENGINE_PATH=unfound-intelligence-engine/UNFOUND/intelligence-engine
INTELLIGENCE_DATABASE_URL=sqlite:///data/unfound_intelligence.db
```

New optional settings:

```bash
IMAGE_ENGINE_ENABLED=true
IMAGE_ENGINE_ALTERNATIVE_LIMIT=12
```

## Storage and provenance

Table `image_assets` stores every current image and every candidate:

- `entity_type` / `entity_id` — canonical UNFOUND brand, product or event UUID.
- `brand_id` / `product_id` — canonical catalogue IDs for quick joins.
- `status` — `current`, `candidate`, `rejected` or `superseded`.
- `image_url` — the URL shown by the catalogue when the asset is current.
- `source_url` / `source_page_url` — original image URL and the official page.
- `permission_status` / `licence_note` / `attribution` — rights metadata.
- `engine_image_id` / `engine_brand_id` / `engine_product_id` — Image Engine refs.
- `provenance` — JSON with retrieval method, retrieval time, matching method,
  rank/reasons, engine permission, manifest data and approval history.
- `approved_by` / `approved_at` / `reviewed_by` / `reviewed_at` / `review_notes`.

Run the additive migration:

```bash
cd backend/backend
./.venv/Scripts/python.exe -m alembic upgrade head
```

Create provenance rows for images that already exist in the catalogue. This does
not change any image URL:

```bash
./.venv/Scripts/python.exe scripts/backfill_image_provenance.py
```

## Public endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/images/products/{product_id}` | Current product image, provenance, pending candidates, missing flag |
| GET | `/api/v1/images/products/{product_id}/candidates` | Pending candidate list for a product |
| GET | `/api/v1/images/brands/{brand_id}` | Current brand image, provenance, pending candidates |
| GET | `/api/v1/images/brands/{brand_id}/candidates` | Pending candidate list for a brand |
| GET | `/api/v1/images/collections/{collection_id}` | Resolved images for a collection (respects visibility) |
| GET | `/api/v1/images/collections/share/{share_slug}` | Resolved images for a public shared collection |

Unpublished records return 404 on public routes. A record with no image returns
`current: null`, `missing: true` and a clear notice. No substitute image is added.

## Admin endpoints (admin or moderator)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/admin/images/candidates` | List assets. Query: `status`, `entity_type`, `entity_id`, `brand_id`, `product_id`, `limit` |
| GET | `/api/v1/admin/images/assets/{asset_id}` | Inspect one asset and its provenance |
| GET | `/api/v1/admin/images/entities/{entity_type}/{entity_id}` | Inspect current image plus full history |
| POST | `/api/v1/admin/images/entities/{entity_type}/{entity_id}/alternatives` | Request alternatives from the Image Engine. Body: `{refresh?, limit?}` |
| POST | `/api/v1/admin/images/candidates/{asset_id}/approve` | Explicitly approve and apply a candidate. Body: `{notes?, permission_status?}` |
| POST | `/api/v1/admin/images/candidates/{asset_id}/reject` | Reject a candidate. Body: `{notes?}` |
| POST | `/api/v1/admin/images/backfill` | Create provenance rows for existing catalogue images. Body: `{limit?}` |

`entity_type` is `product`, `brand` or `event`. Alternatives are produced for
products and brands. Collection images are resolved from their items.

## Matching and prioritisation

- Backend brand → engine brand: domain or official URL host, then brand name.
- Engine product → backend product: canonical official product URL.
- Product candidates: only images linked to the engine product or its official
  product page are used. Unrelated brand images are not proposed for a product.
- Brand candidates: only official brand-domain images are used. Homepage and
  brand-level images rank higher.
- Tie-breakers: engine-permitted images, larger dimensions, matching alt text.
- Logos, icons, placeholders, SVG and GIF files and images under 200 px are skipped.
- Already known, pending, rejected or superseded image URLs are not duplicated.

If no engine brand or no relevant image is found, the endpoint returns 200 with
an empty candidate list and a notice. If the engine itself is disabled or missing,
it returns 503 with code `image_engine_unavailable`.

## Approval rule

Requesting alternatives never changes `brands.image_url`, `products.image_url` or
`events.image_url`. Only `POST .../approve` changes the current image. Approval:

1. Marks the previous current asset `superseded` and records `superseded_by`.
2. Sets the candidate to `current` and updates the canonical catalogue record.
3. Writes an `evidence` row with `evidence_type = 'image_rights'` and an audit log.
4. Keeps the old image URL in the new candidate's provenance.

Default permission on approval is `allowed` when the engine already marks the
image permitted/cleared. Otherwise it is `source_display` (shown with source
tracking; reuse rights stay unresolved). An admin can pass `permission_status`
to set `source_display`, `allowed` or `attribution_required` explicitly.

## Sale Radar offers

`GET /api/v1/sale-radar/offers` and `GET /api/v1/sale-radar/offers/{offer_id}`
match each offer's canonical `product_id` and `brand_id` to a backend product.
When matched, the offer gets that product's current approved image:

- `official_image_url` — matched catalogue image URL, or `null`.
- `product_image` — image details and provenance, or `null`.
- `image_available` / `image_source` / `image_match` — match result.

Offers that do not match a canonical UNFOUND product (for example bundled demo
offers in mock mode) get `official_image_url: null` and `image_available: false`.
Bundled demo images are never shown as official product images. If a matched
product has no displayable image, the offer shows no image and reports why.

## Tests

```bash
cd backend/backend
./.venv/Scripts/python.exe -m pytest tests -q
```
