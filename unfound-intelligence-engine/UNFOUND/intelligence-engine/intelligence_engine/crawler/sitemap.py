"""Sitemap discovery and bounded XML URL extraction."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from intelligence_engine.crawler.fetcher import PoliteFetcher

logger = logging.getLogger(__name__)

_PRIORITY_PATTERNS = (
    ("about", ("about", "our-story", "story", "who-we-are", "heritage", "craft", "studio", "manifesto")),
    ("products", ("/product/", "/products/", "/item/", "/shop/", "/p/")),
    ("collections", ("/collections/", "/collection/", "/category/", "/catalog", "/shop")),
    ("contact", ("contact", "stockist", "stores", "visit")),
)


@dataclass
class SitemapHints:
    about_urls: list[str]
    collection_urls: list[str]
    product_urls: list[str]
    contact_urls: list[str]
    all_urls: list[str]


def _classify_url(url: str) -> str:
    lower = urlparse(url).path.lower()
    for bucket, keywords in _PRIORITY_PATTERNS:
        if any(kw in lower for kw in keywords):
            return bucket
    return "other"


def _parse_sitemap_xml(xml_text: str) -> tuple[list[str], list[str]]:
    """Return (child_sitemap_urls, page_urls) from XML text."""
    soup = BeautifulSoup(xml_text, "xml")
    child_sitemaps = [
        loc.get_text(strip=True)
        for loc in soup.select("sitemapindex > sitemap > loc")
        if loc.get_text(strip=True)
    ]
    page_urls = [
        loc.get_text(strip=True)
        for loc in soup.select("urlset > url > loc")
        if loc.get_text(strip=True)
    ]
    return child_sitemaps, page_urls


def discover_sitemap_urls(
    base_url: str,
    fetcher: PoliteFetcher,
    max_child_sitemaps: int = 3,
    max_urls: int = 80,
) -> SitemapHints:
    """Inspect robots.txt Sitemap directives or /sitemap.xml and return prioritized URLs."""
    parsed = urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    candidate_sitemaps = list(fetcher.robots.sitemaps(base_url))
    default_sitemap = urljoin(origin, "/sitemap.xml")
    if default_sitemap not in candidate_sitemaps:
        candidate_sitemaps.append(default_sitemap)

    collected_urls: list[str] = []
    seen_sitemaps: set[str] = set()
    queue = list(candidate_sitemaps[:max_child_sitemaps])

    while queue and len(collected_urls) < max_urls:
        sm_url = queue.pop(0)
        if sm_url in seen_sitemaps:
            continue
        seen_sitemaps.add(sm_url)

        res = fetcher.fetch(sm_url, check_robots=False, use_cache=True)
        if res.status != "ok" or not res.text:
            continue

        try:
            children, pages = _parse_sitemap_xml(res.text)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Failed to parse sitemap %s: %s", sm_url, exc)
            continue

        for child in children:
            if len(seen_sitemaps) + len(queue) < max_child_sitemaps + 2 and child not in seen_sitemaps:
                # Prioritize product and page sitemaps
                lower_child = child.lower()
                if any(k in lower_child for k in ("product", "page", "collection")) or len(queue) < max_child_sitemaps:
                    queue.append(child)

        for page in pages:
            if urlparse(page).netloc.lower() == parsed.netloc.lower():
                collected_urls.append(page)
                if len(collected_urls) >= max_urls:
                    break

    about_urls: list[str] = []
    collection_urls: list[str] = []
    product_urls: list[str] = []
    contact_urls: list[str] = []

    for u in dict.fromkeys(collected_urls):
        bucket = _classify_url(u)
        if bucket == "about":
            about_urls.append(u)
        elif bucket == "collections":
            collection_urls.append(u)
        elif bucket == "products":
            product_urls.append(u)
        elif bucket == "contact":
            contact_urls.append(u)

    return SitemapHints(
        about_urls=about_urls[:4],
        collection_urls=collection_urls[:6],
        product_urls=product_urls[:12],
        contact_urls=contact_urls[:2],
        all_urls=list(dict.fromkeys(collected_urls))[:max_urls],
    )
