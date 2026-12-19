# Official image recovery and rights ledger

## What was recovered

Official photographs were read from each brand's own website: product pages,
OpenGraph/JSON-LD product data, and product galleries. Every downloaded file is a
local copy of the image the brand publishes for that exact product page.

- Brands crawled: 17
- Products with an official photograph: 638 of 640
- Brand hero photographs: 17 of 17
- Wikimedia references left in the database: 0
- Broken images in the browser check: 0

Unresolved: 2 products whose official pages answer HTTP 429 / were discontinued
(`NorBlack NorWhite — Aunty Smocked Edition`, `Olfa Originals — Year of The Dragon
Candle`). Their image fields stay empty. No substitute image was added.

## Permission is not claimed

`image_permission_status = "source_display"` means: the file is a copy of an image
published by the brand on its own site, displayed with a tracked source URL. It is
not a licence to reuse the photograph.

Each image has one row in `evidence`:

- `evidence_type = 'image_rights'`
- `permission_status = 'unknown'`
- `review_status = 'pending'`
- `source_url` = the official product or brand page
- `observed_value` = the original image URL on the brand site
- `notes` = local copy path and pixel size

Review these rows before any commercial reuse. The CSV export is
`scripts/output/image_rights.csv`.

## Crawl policy

- `robots.txt` is fetched and enforced before every page request.
- One request at a time per host, with a delay between requests.
- No login, CAPTCHA, paywall or anti-bot protection is bypassed. HTTP 429/403 pages
  are recorded and skipped.
- Files smaller than 500 px on the short edge, logos, icons, SVGs and duplicates
  are rejected.
- Images are normalised to JPEG, maximum 1600 px, quality 88.

## Reproduce

```bash
cd backend/backend
./.venv/Scripts/python.exe scripts/recover_official_images.py
./.venv/Scripts/python.exe scripts/recover_brand_heroes.py
./.venv/Scripts/python.exe scripts/recover_image_gaps.py
```

The manifest is `scripts/output/official_images.json`.
