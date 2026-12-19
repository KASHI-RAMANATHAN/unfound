"""End-to-end polite website research & structured extraction for a brand."""

from __future__ import annotations

import logging
from typing import Any, Optional

from intelligence_engine.config import EngineConfig
from intelligence_engine.crawler.fetcher import PoliteFetcher
from intelligence_engine.crawler.parser import ParsedPage, parse_html_page
from intelligence_engine.crawler.sitemap import discover_sitemap_urls
from intelligence_engine.images.image_discovery import discover_images_from_page
from intelligence_engine.products.product_extractor import extract_products_from_page
from intelligence_engine.quality.evidence import build_brand_evidence, make_evidence
from intelligence_engine.quality.validation import sanitize_text
from intelligence_engine.schemas import CrawlStatus, ResearchResult
from intelligence_engine.storage.models import BrandORM
from intelligence_engine.storage.repositories import (
    BrandRepository,
    EvidenceRepository,
    ImageRepository,
    ProductRepository,
)

logger = logging.getLogger(__name__)

_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Streetwear": ("streetwear", "oversized", "hoodie", "graphic tee", "cargo", "skate", "drop"),
    "Fashion & Apparel": ("apparel", "handloom", "kurta", "saree", "linen", "cotton", "menswear", "womenswear", "clothing", "tailored"),
    "Jewellery & Accessories": ("jewellery", "jewelry", "silver", "brass", "earring", "necklace", "ring", "bracelet", "eyewear", "sunglasses"),
    "Footwear & Bags": ("footwear", "sneaker", "shoes", "sandal", "loafers", "bag", "tote", "backpack", "leather goods"),
    "Beauty & Skincare": ("skincare", "serum", "cleanser", "fragrance", "perfume", "botanical", "cosmetics", "haircare", "lip balm"),
    "Home & Lifestyle": ("ceramic", "home decor", "candle", "tableware", "furniture", "textile", "cushion", "living", "stationary"),
}


def infer_category_from_text(text: str) -> Optional[str]:
    lower = text.lower()
    scores: dict[str, int] = {}
    for category, keywords in _CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > 0:
            scores[category] = hits
    if not scores:
        return None
    return max(scores.items(), key=lambda item: item[1])[0]


class BrandResearcher:
    """Researches an official brand website politely and records provenance-backed facts."""

    def __init__(
        self,
        config: EngineConfig,
        fetcher: PoliteFetcher,
        brand_repo: BrandRepository,
        product_repo: ProductRepository,
        image_repo: ImageRepository,
        evidence_repo: EvidenceRepository,
    ) -> None:
        self.config = config
        self.fetcher = fetcher
        self.brand_repo = brand_repo
        self.product_repo = product_repo
        self.image_repo = image_repo
        self.evidence_repo = evidence_repo

    def research_brand(self, brand: BrandORM) -> ResearchResult:
        errors: list[str] = []
        pages_fetched = 0
        pages_cached = 0
        parsed_pages: list[tuple[ParsedPage, str]] = []
        visited_urls: set[str] = set()

        home_url = brand.official_website
        home_res = self.fetcher.fetch(home_url, check_robots=True, use_cache=True)

        if home_res.status == "not_modified":
            pages_cached += 1
            return ResearchResult(
                brand_id=brand.id,
                brand_name=brand.name,
                official_website=brand.official_website,
                crawl_status=CrawlStatus.SUCCESS,
                pages_fetched=0,
                pages_cached_304=pages_cached,
                products_extracted=len(self.product_repo.list_by_brand(brand.id)),
                images_discovered=len(self.image_repo.list_by_brand(brand.id)),
                evidence_recorded=0,
                errors=[],
            )

        if home_res.status in {"blocked", "disallowed_robots", "unsafe_url"}:
            self.brand_repo.update_research_outcome(brand.id, CrawlStatus.BLOCKED, {})
            return ResearchResult(
                brand_id=brand.id,
                brand_name=brand.name,
                official_website=brand.official_website,
                crawl_status=CrawlStatus.BLOCKED,
                pages_fetched=0,
                pages_cached_304=0,
                products_extracted=0,
                images_discovered=0,
                evidence_recorded=0,
                errors=[home_res.error or "Blocked or disallowed"],
            )

        if home_res.status != "ok" or not home_res.text:
            self.brand_repo.update_research_outcome(brand.id, CrawlStatus.FAILED, {})
            return ResearchResult(
                brand_id=brand.id,
                brand_name=brand.name,
                official_website=brand.official_website,
                crawl_status=CrawlStatus.FAILED,
                pages_fetched=0,
                pages_cached_304=0,
                products_extracted=0,
                images_discovered=0,
                evidence_recorded=0,
                errors=[home_res.error or "Failed to fetch homepage"],
            )

        pages_fetched += 1
        visited_urls.add(home_url)
        visited_urls.add(home_res.final_url)
        home_page = parse_html_page(home_res.final_url, home_res.text)
        parsed_pages.append((home_page, home_res.text))

        # Build prioritized crawl queue (depth <= config.crawler_max_depth)
        sitemap_hints = discover_sitemap_urls(home_res.final_url, self.fetcher)
        prioritized_queue: list[str] = []

        if self.config.crawler_max_depth >= 1:
            for candidate_list in (
                home_page.internal_links.get("about", [])[:2],
                sitemap_hints.about_urls[:2],
                home_page.internal_links.get("collections", [])[:2],
                sitemap_hints.collection_urls[:2],
                home_page.internal_links.get("products", [])[:3],
                sitemap_hints.product_urls[:3],
                home_page.internal_links.get("contact", [])[:1],
                sitemap_hints.contact_urls[:1],
            ):
                for url in candidate_list:
                    if url not in visited_urls and url not in prioritized_queue:
                        prioritized_queue.append(url)

        max_subpages = max(0, self.config.crawler_max_pages_per_domain - 1)
        for next_url in prioritized_queue[:max_subpages]:
            visited_urls.add(next_url)
            res = self.fetcher.fetch(next_url, check_robots=True, use_cache=True)
            if res.status == "not_modified":
                pages_cached += 1
                continue
            if res.status != "ok" or not res.text:
                if res.error:
                    errors.append(f"{next_url}: {res.error}")
                continue
            pages_fetched += 1
            parsed = parse_html_page(res.final_url, res.text)
            parsed_pages.append((parsed, res.text))

        # Aggregate facts & provenance
        extracted_fields: dict[str, Any] = {}
        field_sources: dict[str, tuple[str, str, float]] = {}

        # Brand name from JSON-LD / og:site_name / title
        for page, _ in parsed_pages:
            for node in page.json_ld:
                ntype = str(node.get("@type", ""))
                if ntype in {"Organization", "Brand", "Store", "LocalBusiness"} and node.get("name"):
                    extracted_fields["name"] = sanitize_text(str(node["name"]), 200)
                    field_sources["name"] = (page.url, "json_ld", 0.9)
                    break
            if "name" not in extracted_fields and page.open_graph.get("og:site_name"):
                extracted_fields["name"] = page.open_graph["og:site_name"]
                field_sources["name"] = (page.url, "open_graph", 0.85)
            if "name" in extracted_fields:
                break

        # Description
        desc = home_page.meta_description or home_page.open_graph.get("og:description")
        if desc:
            extracted_fields["description"] = desc
            method = "meta_description" if home_page.meta_description else "open_graph"
            field_sources["description"] = (home_page.url, method, 0.85)

        # Brand story from About pages or homepage paragraphs
        story_chunks: list[str] = []
        story_url = home_page.url
        for page, _ in parsed_pages[1:]:
            if any(k in page.url.lower() for k in ("about", "story", "heritage", "craft", "studio")):
                story_chunks.extend(page.paragraphs[:4])
                if story_chunks:
                    story_url = page.url
                    break
        if not story_chunks:
            story_chunks.extend(home_page.paragraphs[:3])
        if story_chunks:
            extracted_fields["brand_story"] = " ".join(story_chunks)[:2500]
            field_sources["brand_story"] = (story_url, "html_paragraphs", 0.75)

        # Social links & contact email
        merged_socials: dict[str, str] = {}
        merged_emails: list[str] = []
        all_locations: list[str] = []
        combined_text_parts: list[str] = []

        for page, _ in parsed_pages:
            merged_socials.update(page.social_links)
            for email in page.contact_emails:
                if email not in merged_emails:
                    merged_emails.append(email)
            for loc in page.location_mentions:
                if loc not in all_locations:
                    all_locations.append(loc)
            combined_text_parts.append(page.title or "")
            combined_text_parts.append(page.meta_description or "")
            combined_text_parts.extend(page.headings[:10])

        if merged_socials:
            extracted_fields["social_links"] = merged_socials
            field_sources["social_links"] = (home_page.url, "html_links", 0.9)
        if merged_emails:
            extracted_fields["contact_email"] = merged_emails[0]
            field_sources["contact_email"] = (home_page.url, "html_text_email", 0.8)

        # Prefer specific Indian city over generic "India"
        specific_cities = [loc for loc in all_locations if loc.lower() != "india"]
        if specific_cities:
            extracted_fields["location"] = f"{specific_cities[0]}, India"
            field_sources["location"] = (home_page.url, "location_mention", 0.7)
        elif all_locations:
            extracted_fields["location"] = "India"
            field_sources["location"] = (home_page.url, "location_mention", 0.6)

        inferred_category = infer_category_from_text(" ".join(combined_text_parts))
        if inferred_category and not brand.category:
            extracted_fields["category"] = inferred_category
            field_sources["category"] = (home_page.url, "keyword_classification", 0.65)

        # Aggregate visual signals
        all_fonts: list[str] = []
        alt_ratios: list[float] = []
        for page, _ in parsed_pages:
            for f in page.visual_signals.get("fonts_detected", []):
                if f not in all_fonts:
                    all_fonts.append(f)
            alt_ratios.append(float(page.visual_signals.get("alt_text_ratio", 0.0)))

        visual_signals = {
            "pages_inspected": len(parsed_pages),
            "fonts_detected": all_fonts[:10],
            "theme_color": home_page.visual_signals.get("theme_color"),
            "has_responsive_viewport": home_page.visual_signals.get("has_responsive_viewport", False),
            "has_open_graph": home_page.visual_signals.get("has_open_graph", False),
            "has_json_ld": any(p.visual_signals.get("has_json_ld") for p, _ in parsed_pages),
            "avg_alt_text_ratio": round(sum(alt_ratios) / len(alt_ratios), 2) if alt_ratios else 0.0,
        }

        crawl_status = CrawlStatus.PARTIAL if errors else CrawlStatus.SUCCESS
        self.brand_repo.update_research_outcome(
            brand_id=brand.id,
            crawl_status=crawl_status,
            extracted_fields=extracted_fields,
            visual_signals=visual_signals,
        )

        # Save brand evidence
        evidence_records = build_brand_evidence(
            brand_id=brand.id,
            extracted_fields=extracted_fields,
            field_sources=field_sources,
        )
        for ev in evidence_records:
            self.evidence_repo.add_evidence(ev)
        evidence_count = len(evidence_records)

        # Extract & persist products + link product images
        product_image_map: dict[str, str] = {}
        products_saved = 0
        for page, raw_html in parsed_pages:
            products = extract_products_from_page(brand.id, page, raw_html=raw_html)
            for prod in products:
                saved_prod = self.product_repo.upsert_product(prod)
                products_saved += 1
                for img_url in saved_prod.image_urls:
                    product_image_map[img_url] = saved_prod.id
                self.evidence_repo.add_evidence(
                    make_evidence(
                        entity_type="product",
                        entity_id=saved_prod.id,
                        field_name="product_record",
                        value=f"{saved_prod.name} ({saved_prod.price or 'price n/a'} {saved_prod.currency or ''})".strip(),
                        source_url=prod.source_url,
                        extraction_method="product_extractor",
                        confidence=0.85 if prod.price is not None else 0.7,
                    )
                )
                evidence_count += 1

        # Discover & persist image references with permission status
        images_saved = 0
        for page, _ in parsed_pages:
            img_refs = discover_images_from_page(
                brand_id=brand.id,
                brand_name=extracted_fields.get("name") or brand.name,
                page=page,
                product_image_map=product_image_map,
            )
            for ref in img_refs:
                self.image_repo.upsert_image(ref)
                images_saved += 1

        return ResearchResult(
            brand_id=brand.id,
            brand_name=extracted_fields.get("name") or brand.name,
            official_website=brand.official_website,
            crawl_status=crawl_status,
            pages_fetched=pages_fetched,
            pages_cached_304=pages_cached,
            products_extracted=products_saved,
            images_discovered=images_saved,
            evidence_recorded=evidence_count,
            errors=errors,
        )
