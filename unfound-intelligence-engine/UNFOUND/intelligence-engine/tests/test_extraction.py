"""Tests for HTML parsing, product extraction, and end-to-end BrandResearcher."""

from __future__ import annotations

from intelligence_engine.crawler.extraction import BrandResearcher
from intelligence_engine.crawler.fetcher import PoliteFetcher
from intelligence_engine.crawler.parser import parse_html_page
from intelligence_engine.products.product_extractor import extract_products_from_page, parse_price_and_currency
from intelligence_engine.schemas import BrandCandidate, CrawlStatus
from intelligence_engine.storage.repositories import (
    BrandRepository,
    CacheRepository,
    EvidenceRepository,
    ImageRepository,
    ProductRepository,
)
from tests.conftest import (
    SYNTHETIC_ABOUT_HTML,
    SYNTHETIC_BRAND_HOME_HTML,
    SYNTHETIC_PRODUCT_HTML,
    make_mock_transport,
)


def test_parser_and_product_extractor() -> None:
    parsed_home = parse_html_page("https://kathaloom.example.in/", SYNTHETIC_BRAND_HOME_HTML)
    assert parsed_home.open_graph["og:site_name"] == "Katha Loom"
    assert "Jaipur" in parsed_home.location_mentions
    assert "instagram" in parsed_home.social_links
    assert "hello@kathaloom.example.in" in parsed_home.contact_emails
    assert "Cormorant Garamond" in parsed_home.visual_signals["fonts_detected"]

    parsed_pdp = parse_html_page("https://kathaloom.example.in/products/indigo-kurta", SYNTHETIC_PRODUCT_HTML)
    products = extract_products_from_page("brand-1", parsed_pdp, raw_html=SYNTHETIC_PRODUCT_HTML)
    assert len(products) == 1
    assert products[0].name == "Bagru Indigo Overshirt"
    assert products[0].price == 3850.0
    assert products[0].currency == "INR"
    assert products[0].source_url == "https://kathaloom.example.in/products/indigo-kurta"

    p, c = parse_price_and_currency("Rs. 2,499.00")
    assert p == 2499.0 and c == "INR"


def test_brand_researcher_full_extraction_with_provenance(engine_config, db_manager) -> None:
    transport = make_mock_transport(
        {
            "https://kathaloom.example.in/robots.txt": (404, {}, ""),
            "https://kathaloom.example.in/": (200, {"content-type": "text/html"}, SYNTHETIC_BRAND_HOME_HTML),
            "https://kathaloom.example.in/about": (200, {"content-type": "text/html"}, SYNTHETIC_ABOUT_HTML),
            "https://kathaloom.example.in/collections/all": (
                200,
                {"content-type": "text/html"},
                "<html><body><h1>All Collections</h1></body></html>",
            ),
            "https://kathaloom.example.in/contact": (
                200,
                {"content-type": "text/html"},
                "<html><body><p>Studio in Jaipur, India</p></body></html>",
            ),
            "https://kathaloom.example.in/products/indigo-kurta": (
                200,
                {"content-type": "text/html"},
                SYNTHETIC_PRODUCT_HTML,
            ),
        }
    )

    with db_manager.session() as session:
        brand_repo = BrandRepository(session)
        prod_repo = ProductRepository(session)
        img_repo = ImageRepository(session)
        ev_repo = EvidenceRepository(session)

        created, _ = brand_repo.create_from_candidate(
            BrandCandidate(
                name="Katha Loom",
                official_website="https://kathaloom.example.in/",
                discovery_source="synthetic_seed",
                is_synthetic_test=True,
            )
        )
        brand_row = brand_repo.get_by_id(created.id)
        assert brand_row is not None

        researcher = BrandResearcher(
            config=engine_config,
            fetcher=PoliteFetcher(engine_config, cache_repo=CacheRepository(session), transport=transport),
            brand_repo=brand_repo,
            product_repo=prod_repo,
            image_repo=img_repo,
            evidence_repo=ev_repo,
        )
        result = researcher.research_brand(brand_row)
        assert result.crawl_status == CrawlStatus.SUCCESS
        assert result.pages_fetched == 5
        assert result.products_extracted >= 1
        assert result.images_discovered >= 2
        assert result.evidence_recorded >= 4

        refreshed = brand_repo.get_by_id(created.id)
        assert refreshed is not None
        assert "Jaipur" in (refreshed.location or "")
        assert refreshed.contact_email == "hello@kathaloom.example.in"
        assert "Kala cotton" in (refreshed.brand_story or "")

        images = img_repo.list_by_brand(created.id)
        assert all(img.is_cleared_asset is False for img in images)
        assert all(img.reuse_permission.value == "unknown" for img in images)
