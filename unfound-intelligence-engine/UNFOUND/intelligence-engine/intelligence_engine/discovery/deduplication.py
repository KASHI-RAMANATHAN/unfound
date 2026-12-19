"""URL normalization, domain filtering, and brand candidate deduplication."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Iterable
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from intelligence_engine.schemas import BrandCandidate


_TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
    "mc_cid",
    "mc_eid",
}

_NON_BRAND_HOSTS = {
    "instagram.com",
    "facebook.com",
    "fb.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "youtube.com",
    "youtu.be",
    "pinterest.com",
    "pinterest.in",
    "tiktok.com",
    "whatsapp.com",
    "wa.me",
    "t.me",
    "amazon.in",
    "amazon.com",
    "flipkart.com",
    "myntra.com",
    "nykaa.com",
    "ajio.com",
    "meesho.com",
    "etsy.com",
    "google.com",
    "goo.gl",
    "bit.ly",
    "linktr.ee",
    "substack.com",
    "medium.com",
    "wikipedia.org",
}

_BRAND_SUFFIXES = re.compile(
    r"\b(india|official|store|shop|studio|label|co|inc|pvt|ltd|llp|online)\b",
    re.IGNORECASE,
)


def normalize_website_url(url: str, root_only: bool = False) -> str:
    raw = url.strip()
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    if root_only:
        return f"{scheme}://{netloc}/"
    filtered_query = [
        (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=False) if k.lower() not in _TRACKING_PARAMS
    ]
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((scheme, netloc, path, "", urlencode(filtered_query), ""))


def canonical_domain(url: str) -> str:
    parsed = urlparse(normalize_website_url(url))
    host = parsed.netloc.lower()
    if ":" in host:
        host = host.split(":", 1)[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def is_official_brand_domain(url: str) -> bool:
    """Return True if URL looks like a brand's own site rather than a social/marketplace profile."""
    domain = canonical_domain(url)
    if not domain or "." not in domain:
        return False
    for blocked in _NON_BRAND_HOSTS:
        if domain == blocked or domain.endswith(f".{blocked}"):
            return False
    return True


def normalize_brand_name(name: str) -> str:
    cleaned = _BRAND_SUFFIXES.sub(" ", name.lower())
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned).strip()
    return cleaned


def brand_similarity(name_a: str, name_b: str) -> float:
    norm_a = normalize_brand_name(name_a)
    norm_b = normalize_brand_name(name_b)
    if not norm_a or not norm_b:
        return 0.0
    if norm_a == norm_b:
        return 1.0
    return SequenceMatcher(None, norm_a, norm_b).ratio()


def deduplicate_candidates(
    candidates: Iterable[BrandCandidate],
    existing_domains: Optional[set[str]] = None,
    existing_names: Optional[list[str]] = None,
) -> tuple[list[BrandCandidate], int]:
    """Deduplicate candidate brands by canonical domain and high name similarity."""
    seen_domains = {d.lower() for d in (existing_domains or set())}
    seen_names = list(existing_names or [])
    unique: list[BrandCandidate] = []
    skipped = 0

    for cand in candidates:
        if not is_official_brand_domain(cand.official_website):
            skipped += 1
            continue
        domain = canonical_domain(cand.official_website)
        if domain in seen_domains:
            skipped += 1
            continue
        if any(brand_similarity(cand.name, prev) >= 0.92 for prev in seen_names):
            skipped += 1
            continue
        normalized_url = normalize_website_url(cand.official_website, root_only=True)
        unique.append(
            cand.model_copy(update={"official_website": normalized_url})
        )
        seen_domains.add(domain)
        seen_names.append(cand.name)

    return unique, skipped
