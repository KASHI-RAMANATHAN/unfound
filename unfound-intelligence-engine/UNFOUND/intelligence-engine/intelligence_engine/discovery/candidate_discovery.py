"""Candidate discovery from configured sources (curated seeds, RSS, sitemaps, and HTML pages)."""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from intelligence_engine.crawler.fetcher import PoliteFetcher
from intelligence_engine.discovery.deduplication import (
    canonical_domain,
    deduplicate_candidates,
    is_official_brand_domain,
)
from intelligence_engine.discovery.source_registry import SourceRegistry
from intelligence_engine.schemas import (
    BrandCandidate,
    CrawlStatus,
    DiscoveryBatchResult,
    DiscoveryMethod,
)
from intelligence_engine.storage.models import SourceORM
from intelligence_engine.storage.repositories import BrandRepository

logger = logging.getLogger(__name__)


class CandidateDiscoverer:
    """Discovers and deduplicates independent brand candidates from enabled sources."""

    def __init__(
        self,
        registry: SourceRegistry,
        brand_repo: BrandRepository,
        fetcher: PoliteFetcher,
    ) -> None:
        self.registry = registry
        self.brand_repo = brand_repo
        self.fetcher = fetcher

    def _discover_from_source(self, source: SourceORM) -> tuple[list[BrandCandidate], CrawlStatus, Optional[str]]:
        method = DiscoveryMethod(source.discovery_method)

        if method == DiscoveryMethod.CURATED_JSON:
            raw_seeds = list((source.metadata_json or {}).get("seed_brands", []))
            candidates = [
                BrandCandidate(
                    name=item["name"],
                    official_website=item["official_website"],
                    category=item.get("category"),
                    subcategory=item.get("subcategory"),
                    location=item.get("location"),
                    description=item.get("description"),
                    discovery_source=source.name,
                    discovery_source_url=source.url,
                    notes=item.get("notes"),
                    is_synthetic_test=bool(item.get("is_synthetic_test", False)),
                )
                for item in raw_seeds
                if item.get("name") and item.get("official_website")
            ]
            return candidates, CrawlStatus.SUCCESS, None

        fetch_res = self.fetcher.fetch(source.url, check_robots=True, use_cache=True)
        if fetch_res.status == "not_modified":
            return [], CrawlStatus.SUCCESS, None
        if fetch_res.status in {"blocked", "disallowed_robots", "unsafe_url"}:
            return [], CrawlStatus.BLOCKED, fetch_res.error
        if fetch_res.status != "ok":
            return [], CrawlStatus.FAILED, fetch_res.error

        candidates: list[BrandCandidate] = []
        source_domain = canonical_domain(source.url)

        if method == DiscoveryMethod.RSS_FEED:
            soup = BeautifulSoup(fetch_res.text, "xml")
            for item in soup.find_all(["item", "entry"]):
                title_el = item.find("title")
                link_el = item.find("link")
                href = ""
                if link_el:
                    href = str(link_el.get("href") or link_el.get_text(strip=True)).strip()
                if not href or not is_official_brand_domain(href):
                    continue
                if canonical_domain(href) == source_domain:
                    continue
                name = title_el.get_text(strip=True) if title_el else canonical_domain(href)
                candidates.append(
                    BrandCandidate(
                        name=name[:120],
                        official_website=href,
                        discovery_source=source.name,
                        discovery_source_url=source.url,
                    )
                )
        elif method == DiscoveryMethod.SITEMAP_XML:
            soup = BeautifulSoup(fetch_res.text, "xml")
            for loc in soup.select("urlset > url > loc"):
                href = loc.get_text(strip=True)
                if href and is_official_brand_domain(href) and canonical_domain(href) != source_domain:
                    candidates.append(
                        BrandCandidate(
                            name=canonical_domain(href).split(".")[0].title(),
                            official_website=href,
                            discovery_source=source.name,
                            discovery_source_url=source.url,
                        )
                    )
        else:
            # HTML_LINKS: extract outbound brand links from editorial showcase / directory page
            soup = BeautifulSoup(fetch_res.text, "lxml")
            for anchor in soup.find_all("a", href=True):
                href = urljoin(source.url, str(anchor["href"]).strip())
                parsed = urlparse(href)
                if parsed.scheme not in {"http", "https"}:
                    continue
                if canonical_domain(href) == source_domain:
                    continue
                if not is_official_brand_domain(href):
                    continue
                label = " ".join(anchor.get_text(" ", strip=True).split())
                if not label or len(label) < 2 or len(label) > 80:
                    continue
                if any(
                    noise in label.lower()
                    for noise in ("read more", "click here", "privacy", "terms", "cookie", "subscribe", "http")
                ):
                    continue
                candidates.append(
                    BrandCandidate(
                        name=label,
                        official_website=href,
                        discovery_source=source.name,
                        discovery_source_url=source.url,
                    )
                )

        return candidates, CrawlStatus.SUCCESS, None

    def discover(
        self,
        source_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> DiscoveryBatchResult:
        sources = self.registry.repo.list_sources(enabled_only=True)
        if source_id:
            sources = [s for s in sources if s.id == source_id]

        existing_brands = self.brand_repo.list_brands(limit=5000)
        existing_domains = {b.canonical_domain for b in existing_brands}
        existing_names = [b.name for b in existing_brands]

        all_raw_candidates: list[BrandCandidate] = []
        errors: list[str] = []
        sources_checked = 0

        for src in sources:
            sources_checked += 1
            try:
                cands, status, err = self._discover_from_source(src)
                self.registry.mark_checked(src.id, status)
                if err:
                    errors.append(f"{src.name}: {err}")
                all_raw_candidates.extend(cands)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Discovery failed for source %s", src.name)
                self.registry.mark_checked(src.id, CrawlStatus.FAILED)
                errors.append(f"{src.name}: {exc}")

        unique_candidates, skipped = deduplicate_candidates(
            all_raw_candidates,
            existing_domains=existing_domains,
            existing_names=existing_names,
        )

        if limit is not None and limit >= 0:
            unique_candidates = unique_candidates[:limit]

        saved_count = 0
        for cand in unique_candidates:
            _, created = self.brand_repo.create_from_candidate(cand)
            if created:
                saved_count += 1
            else:
                skipped += 1

        return DiscoveryBatchResult(
            sources_checked=sources_checked,
            candidates_found=len(all_raw_candidates),
            new_brands_saved=saved_count,
            duplicates_skipped=skipped,
            errors=errors,
        )
