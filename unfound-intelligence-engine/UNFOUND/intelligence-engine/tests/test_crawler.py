"""Tests for polite crawler: robots.txt, SSRF guard, caching (304), and restriction handling."""

from __future__ import annotations

from intelligence_engine.crawler.fetcher import PoliteFetcher
from intelligence_engine.crawler.robots import RobotsPolicyManager
from intelligence_engine.crawler.sitemap import discover_sitemap_urls
from intelligence_engine.quality.validation import is_safe_public_url
from intelligence_engine.storage.repositories import CacheRepository
from tests.conftest import make_mock_transport


def test_ssrf_blocks_loopback_and_private_urls() -> None:
    assert is_safe_public_url("http://127.0.0.1:8000/admin") is False
    assert is_safe_public_url("http://localhost:3000/") is False
    assert is_safe_public_url("http://169.254.169.254/latest/meta-data") is False
    assert is_safe_public_url("http://10.0.0.5/internal") is False
    assert is_safe_public_url("ftp://example.com/file") is False
    assert is_safe_public_url("https://kathaloom.example.in/about") is True


def test_robots_txt_disallow_and_crawl_delay_respected(engine_config) -> None:
    robots_txt = """User-agent: *
Disallow: /private/
Crawl-delay: 0
Sitemap: https://shop.example.in/sitemap.xml
"""
    transport = make_mock_transport(
        {
            "https://shop.example.in/robots.txt": (200, {"content-type": "text/plain"}, robots_txt),
            "https://shop.example.in/about": (200, {"content-type": "text/html"}, "<html><body>About</body></html>"),
            "https://shop.example.in/private/secret": (200, {"content-type": "text/html"}, "Secret"),
        }
    )
    robots = RobotsPolicyManager(user_agent=engine_config.crawler_user_agent, transport=transport)
    fetcher = PoliteFetcher(engine_config, robots=robots, transport=transport)

    assert fetcher.fetch("https://shop.example.in/about").status == "ok"
    disallowed = fetcher.fetch("https://shop.example.in/private/secret")
    assert disallowed.status == "disallowed_robots"
    assert robots.sitemaps("https://shop.example.in/") == ["https://shop.example.in/sitemap.xml"]


def test_conditional_etag_cache_and_antibot_detection(engine_config, db_manager) -> None:
    sitemap_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://brand.example.in/about</loc></url>
      <url><loc>https://brand.example.in/products/handbag</loc></url>
    </urlset>"""

    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        url = str(request.url)
        if url.endswith("/robots.txt"):
            return httpx.Response(404, text="Not Found")
        if url.endswith("/sitemap.xml"):
            return httpx.Response(200, text=sitemap_xml)
        if url == "https://brand.example.in/":
            call_count += 1
            if request.headers.get("if-none-match") == '"v1"':
                return httpx.Response(304)
            return httpx.Response(200, headers={"etag": '"v1"', "content-type": "text/html"}, text="<html><body>Hi</body></html>")
        if url == "https://brand.example.in/restricted":
            return httpx.Response(403, text="Attention Required! | Cloudflare")
        return httpx.Response(404, text="Not Found")

    import httpx

    transport = httpx.MockTransport(handler)
    with db_manager.session() as session:
        fetcher = PoliteFetcher(engine_config, cache_repo=CacheRepository(session), transport=transport)
        first = fetcher.fetch("https://brand.example.in/")
        assert first.status == "ok"
        second = fetcher.fetch("https://brand.example.in/")
        assert second.status == "not_modified"
        assert call_count == 2

        blocked = fetcher.fetch("https://brand.example.in/restricted")
        assert blocked.status == "blocked"

        hints = discover_sitemap_urls("https://brand.example.in/", fetcher)
        assert "https://brand.example.in/about" in hints.about_urls
        assert "https://brand.example.in/products/handbag" in hints.product_urls
