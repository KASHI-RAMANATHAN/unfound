# UNFOUND Engine — Sale Radar

Standalone, independently runnable discount discovery, price history intelligence, and offer verification engine built for **UNFOUND** (Indian independent-brand discovery platform).

## Design Principles

- **₹0 Budget & Zero Mandatory Cloud Services**: Built purely on Python 3.11+ standard library + SQLite and a modular React + Vite frontend.
- **No Duplicate Brand Discovery**: Consumes pre-verified Indian brand and product records from UNFOUND's Intelligence Engine via a configurable `IntelligenceEngineAdapter` (`rest` or `file` mode).
- **Evidence-Grounded Verification**: Extracts structured prices, promo codes, and expiry dates strictly from Schema.org JSON-LD, OpenGraph meta tags, and semantic HTML—never fabricating discounts or codes.
- **Anti-Fake-Discount Auditing**: Compares current sale prices against historical observations to flag inflated compare-at MRP anchors (`INFLATED_MRP_ANCHOR`), stale 45+ day strikethroughs (`STALE_CROSSED_OUT_PRICE`), and mismatched discount claims.
- **Respectful Fetching**: Checks `robots.txt`, enforces per-domain rate limits, uses ETag/Last-Modified + TTL caching, and refuses CAPTCHA/login walls/403/429 without bypass.

## Documentation Index

- [Architecture & Database Schema](docs/ARCHITECTURE.md)
- [REST API Documentation](docs/API.md)
- [Local Setup Instructions](docs/SETUP.md)
- [Main UNFOUND Website Integration](docs/INTEGRATION.md)
