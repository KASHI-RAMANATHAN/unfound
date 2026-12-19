# UNFOUND — Intelligence Engine

Standalone Brand & Product Discovery, Research, and Editorial Evaluation System for **UNFOUND**, an India-first discovery platform focused on independent Indian fashion, streetwear, jewellery, footwear/bags, beauty/skincare, home decor, and creative studios.

## Key Capabilities

- **Configurable Source Discovery (`discovery/`)**: Registry supporting curated seeds, RSS feeds, XML sitemaps, and HTML editorial lists with canonical-domain and name-similarity deduplication.
- **Polite Website Crawler (`crawler/`)**: Respects `robots.txt` and `Crawl-delay`, enforces per-domain rate limits, crawl depth, and page budgets, validates public URLs (SSRF guard), supports `ETag` / `Last-Modified` conditional caching, and halts cleanly on HTTP 401/403/429 or anti-bot challenges without bypassing restrictions.
- **Provenance-Backed Extraction (`crawler/`, `products/`, `quality/`)**: Extracts brand metadata, stories, social links, contacts, Indian city/location mentions, visual/typography signals, and structured products (JSON-LD, OpenGraph, HTML cards) with source URLs and extraction timestamps.
- **Image Reference & Permission Tracking (`images/`)**: Tracks discovered image URLs and source pages without downloading or rehosting uncleared assets. Explicitly distinguishes `discovered` / `accessible` / `unreachable` from `permitted` / `restricted` / `unknown` reuse permission.
- **Zero-AI Deterministic + Optional Groq Evaluation (`evaluation/`, `integrations/`)**: Scores brands across 5 UNFOUND dimensions (`brand_identity`, `product_originality`, `visual_quality`, `audience_relevance`, `editorial_suitability`) with zero required AI keys, plus optional schema-validated Groq integration with SQLite caching and automatic fallback.
- **Human Review & Export (`review/`, `export/`)**: Supports `DISCOVERED -> RESEARCHED -> EVALUATED -> NEEDS_REVIEW -> APPROVED / REJECTED -> RESEARCHABLE_AGAIN` lifecycle, manual field editing with `human_verified` evidence, and structured JSON / JSONL exports.

## Installation (Python 3.12+)

```bash
cd UNFOUND/intelligence-engine
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Or using `uv`:

```bash
cd UNFOUND/intelligence-engine
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

## Configuration

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

All settings have free zero-config defaults (`sqlite:///data/unfound_intelligence.db`).
To enable optional Groq AI evaluation, set:

```ini
GROQ_API_KEY=your_groq_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

If `GROQ_API_KEY` is blank, the engine automatically uses its deterministic rubric.

## CLI Workflow

Initialize the database and load default sources (`data/sources.json`):

```bash
python -m intelligence_engine.main init-db
```

Manage sources:

```bash
python -m intelligence_engine.main sources list
python -m intelligence_engine.main sources add --name "Indie List" --url "https://example.in/brands" --type directory --method html_links
python -m intelligence_engine.main sources disable <source_id>
```

Discover brand candidates:

```bash
python -m intelligence_engine.main discover
```

Research a single brand URL or a pending batch:

```bash
python -m intelligence_engine.main research --brand-url https://www.nicobar.com/ --brand-name "Nicobar"
python -m intelligence_engine.main research --batch-size 10
```

Evaluate researched brands:

```bash
python -m intelligence_engine.main evaluate
python -m intelligence_engine.main evaluate --no-ai
```

Or run a complete controlled batch (`discover -> research -> evaluate`):

```bash
python -m intelligence_engine.main run-batch --discover-limit 15 --research-limit 15
```

Human review workflow:

```bash
python -m intelligence_engine.main review list --status EVALUATED
python -m intelligence_engine.main review show <brand_id>
python -m intelligence_engine.main review edit <brand_id> --category "Beauty & Skincare" --location "Mumbai, India"
python -m intelligence_engine.main review approve <brand_id> --notes "Strong craft direction"
python -m intelligence_engine.main review reject <brand_id> --notes "Domain mismatch"
python -m intelligence_engine.main review requeue <brand_id>
```

Export validated records:

```bash
python -m intelligence_engine.main export --status APPROVED --format json
python -m intelligence_engine.main export --status APPROVED --format jsonl
```

View pipeline statistics:

```bash
python -m intelligence_engine.main stats
```

## Running Tests

```bash
pytest
```
