"""Tests for source registry, candidate discovery, and deduplication."""

from __future__ import annotations

import json
from pathlib import Path

from intelligence_engine.crawler.fetcher import PoliteFetcher
from intelligence_engine.discovery.candidate_discovery import CandidateDiscoverer
from intelligence_engine.discovery.deduplication import (
    brand_similarity,
    deduplicate_candidates,
    is_official_brand_domain,
    normalize_website_url,
)
from intelligence_engine.discovery.source_registry import SourceRegistry
from intelligence_engine.schemas import BrandCandidate, CrawlStatus, DiscoveryMethod, SourceCreate, SourceType
from intelligence_engine.storage.repositories import BrandRepository, SourceRepository
from tests.conftest import make_mock_transport


def test_url_normalization_and_official_domain_filtering() -> None:
    assert normalize_website_url("https://www.ExampleBrand.in/?utm_source=ig&ref=1", root_only=True) == "https://examplebrand.in/"
    assert is_official_brand_domain("https://jaypore.example.in") is True
    assert is_official_brand_domain("https://www.instagram.com/somebrand") is False
    assert is_official_brand_domain("https://www.amazon.in/dp/B001") is False


def test_deduplication_catches_domain_and_name_variants() -> None:
    candidates = [
        BrandCandidate(name="Katha Loom", official_website="https://www.kathaloom.example.in", discovery_source="seed", is_synthetic_test=True),
        BrandCandidate(name="Katha Loom Studio", official_website="https://kathaloom-alt.example.in", discovery_source="seed", is_synthetic_test=True),
        BrandCandidate(name="Duplicate Domain", official_website="https://kathaloom.example.in/shop", discovery_source="seed", is_synthetic_test=True),
        BrandCandidate(name="Instagram Handle", official_website="https://instagram.com/katha", discovery_source="seed", is_synthetic_test=True),
        BrandCandidate(name="Mitti Ceramics", official_website="https://mitticeramics.example.in", discovery_source="seed", is_synthetic_test=True),
    ]
    assert brand_similarity("Katha Loom", "Katha Loom Studio") >= 0.95
    unique, skipped = deduplicate_candidates(candidates)
    assert len(unique) == 2
    assert skipped == 3
    assert {c.name for c in unique} == {"Katha Loom", "Mitti Ceramics"}


def test_source_registry_and_html_rss_discovery(engine_config, db_manager, tmp_path: Path) -> None:
    sources_file = tmp_path / "sources.json"
    sources_file.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "name": "Synthetic Curated Seed",
                        "url": "seed://synthetic-test",
                        "source_type": "curated_seed",
                        "discovery_method": "curated_json",
                        "enabled": True,
                        "seed_brands": [
                            {
                                "name": "Katha Loom",
                                "official_website": "https://kathaloom.example.in",
                                "category": "Fashion & Apparel",
                                "is_synthetic_test": True,
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>Indie India RSS</title>
      <item><title>Zari &amp; Clay</title><link>https://zariandclay.example.in</link></item>
      <item><title>Katha Loom</title><link>https://www.kathaloom.example.in/</link></item>
    </channel></rss>"""

    transport = make_mock_transport(
        {
            "https://indiefeed.example.in/robots.txt": (404, {}, ""),
            "https://indiefeed.example.in/feed.xml": (200, {"content-type": "application/xml"}, rss_xml),
        }
    )

    with db_manager.session() as session:
        registry = SourceRegistry(SourceRepository(session))
        loaded = registry.load_from_file(sources_file)
        assert len(loaded) == 1

        rss_src = registry.add_source(
            SourceCreate(
                name="Synthetic RSS",
                url="https://indiefeed.example.in/feed.xml",
                source_type=SourceType.RSS,
                discovery_method=DiscoveryMethod.RSS_FEED,
            )
        )

        discoverer = CandidateDiscoverer(
            registry=registry,
            brand_repo=BrandRepository(session),
            fetcher=PoliteFetcher(engine_config, transport=transport),
        )
        result = discoverer.discover()
        assert result.sources_checked == 2
        assert result.new_brands_saved == 2
        assert result.duplicates_skipped == 1

        # Disable RSS source and verify status
        disabled = registry.set_enabled(rss_src.id, False)
        assert disabled is not None
        assert disabled.enabled is False
        assert disabled.crawl_status == CrawlStatus.DISABLED
