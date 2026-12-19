"""Shared synthetic test fixtures for UNFOUND Intelligence Engine."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import httpx
import pytest

from intelligence_engine.config import EngineConfig
from intelligence_engine.storage.database import DatabaseManager, create_database_manager

SYNTHETIC_BRAND_HOME_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="description" content="Katha Loom is a synthetic test independent handloom and slow fashion studio in Jaipur, India." />
  <meta name="theme-color" content="#2d2621" />
  <meta property="og:site_name" content="Katha Loom" />
  <meta property="og:title" content="Katha Loom — Handcrafted Block Print Apparel" />
  <meta property="og:description" content="Small-batch natural dye apparel crafted with artisans in Jaipur." />
  <meta property="og:image" content="https://kathaloom.example.in/images/hero-loom.jpg" />
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@400;600&family=Inter:wght@400;500&display=swap" />
  <title>Katha Loom | Indie Handloom Studio (Synthetic Test)</title>
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Organization",
    "name": "Katha Loom",
    "url": "https://kathaloom.example.in/"
  }
  </script>
</head>
<body>
  <header>
    <nav>
      <a href="/about">Our Story</a>
      <a href="/collections/all">Shop Collection</a>
      <a href="/products/indigo-kurta">Indigo Kurta</a>
      <a href="/contact">Contact</a>
      <a href="https://instagram.com/kathaloom_test">Instagram</a>
    </nav>
  </header>
  <main>
    <h1>Contemporary Handloom Crafted in Jaipur</h1>
    <p>We are an independent slow fashion studio working directly with block-printing families in Bagru and Jaipur, India to create contemporary genderless silhouettes.</p>
    <img src="/images/indigo-kurta.webp" alt="Indigo hand-block printed linen kurta" width="1200" height="1500" />
  </main>
  <footer>
    <p>Write to us at hello@kathaloom.example.in | Jaipur, India</p>
  </footer>
</body>
</html>
"""

SYNTHETIC_ABOUT_HTML = """<!doctype html>
<html>
<head><title>Our Story | Katha Loom</title></head>
<body>
  <main>
    <h1>Craft &amp; Provenance</h1>
    <p>Founded in Jaipur in 2022, Katha Loom creates small-batch natural dye clothing using organic Kala cotton and botanical indigo.</p>
    <p>Every piece is hand-loomed and tailored in our independent atelier with fair artisan wages.</p>
  </main>
</body>
</html>
"""

SYNTHETIC_PRODUCT_HTML = """<!doctype html>
<html>
<head>
  <title>Bagru Indigo Overshirt — Katha Loom</title>
  <meta property="og:type" content="product" />
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Product",
    "name": "Bagru Indigo Overshirt",
    "description": "Small-batch organic cotton overshirt dyed in natural indigo vats in Jaipur.",
    "category": "Apparel",
    "image": ["https://kathaloom.example.in/images/overshirt-1.jpg"],
    "url": "https://kathaloom.example.in/products/indigo-kurta",
    "offers": {
      "@type": "Offer",
      "price": "3850",
      "priceCurrency": "INR"
    }
  }
  </script>
</head>
<body>
  <h1>Bagru Indigo Overshirt</h1>
  <img src="https://kathaloom.example.in/images/overshirt-1.jpg" alt="Bagru Indigo Overshirt front view" width="1000" height="1200" />
</body>
</html>
"""


@pytest.fixture
def engine_config(tmp_path: Path) -> EngineConfig:
    return EngineConfig(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        crawler_rate_limit_seconds=0.0,
        crawler_max_pages_per_domain=6,
        crawler_max_depth=2,
        crawler_respect_robots=True,
        sources_file=tmp_path / "sources.json",
        export_dir=tmp_path / "exports",
    )


@pytest.fixture
def db_manager(engine_config: EngineConfig) -> DatabaseManager:
    return create_database_manager(engine_config.database_url, init_schema=True)


def make_mock_transport(routes: dict[str, tuple[int, dict[str, str], str]]) -> httpx.MockTransport:
    """Create deterministic httpx MockTransport keyed by exact URL."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url in routes:
            status_code, headers, body = routes[url]
            return httpx.Response(status_code=status_code, headers=headers, text=body)
        return httpx.Response(status_code=404, text="Not Found")

    return httpx.MockTransport(handler)
