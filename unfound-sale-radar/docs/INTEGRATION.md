# Integration with Main UNFOUND Platform

## 1. Feeding Verified Brands & Products into Sale Radar

Sale Radar does **not** perform brand discovery or image scraping. Point it at UNFOUND's existing Intelligence Engine via environment variables:

```bash
export UNFOUND_ADAPTER_MODE=rest
export UNFOUND_INTELLIGENCE_API_URL=https://internal.unfound.in/intelligence
export UNFOUND_INTELLIGENCE_API_TOKEN=your-service-token
```

Expected response schema for `GET {UNFOUND_INTELLIGENCE_API_URL}/v1/verified-catalog`:

```json
{
  "brands": [
    {
      "brand_id": "brand_neelam_loom",
      "name": "Neelam Loom Studio",
      "slug": "neelam-loom-studio",
      "official_website": "https://neelamloom.in",
      "category": "Apparel",
      "city": "Jaipur",
      "state": "Rajasthan",
      "latitude": 26.9124,
      "longitude": 75.7873,
      "craft_heritage": "Natural indigo & handspun Chanderi weaving",
      "verified_by_unfound": true
    }
  ],
  "products": [
    {
      "product_id": "prod_neelam_chanderi_01",
      "brand_id": "brand_neelam_loom",
      "title": "Indigo Chanderi Handloom Overshirt",
      "category": "Apparel",
      "official_product_url": "https://neelamloom.in/products/indigo-chanderi-handloom-overshirt",
      "official_image_url": "https://cdn.unfound.in/verified/...",
      "currency": "INR",
      "sku": "NLS-CHN-014"
    }
  ]
}
```

## 2. Consuming Verified Offers on the Main UNFOUND Website

Query active, non-flagged verified offers from your UNFOUND web backend or storefront widgets:

```ts
// Fetch top verified active genuine drops for UNFOUND homepage / brand pages
const res = await fetch(
  'http://sale-radar.internal:8000/api/offers?status=active&genuine_only=true&sort=radar_score'
);
const { offers } = await res.json();
```

- Always render `offer.official_product_url` as an outbound link (`rel="noopener noreferrer"`) so buyers purchase directly on the official brand website.
- For the future location-aware deal map, fetch `GET /api/radar/map-ready`, which returns India city clusters with `coordinates.lat`, `coordinates.lng`, `active_offers_count`, and brand lists.
- Never display items with `is_flagged === true` as verified active sales on customer-facing deal carousels.
