"""Catalogue quality rules shared by publishing and the cleanup script.

Rules are explicit and reviewable. They never invent values: a questionable
record is flagged or left unchanged, a missing price stays ``None``, and a
currency is never replaced with INR when a price exists in another currency.
"""
from __future__ import annotations

import math
import re
from typing import Any, Optional
from urllib.parse import urlsplit, urlunsplit

CANONICAL_CATEGORIES = (
    "Fashion & Apparel",
    "Footwear & Bags",
    "Streetwear",
    "Art & Design",
    "Jewellery & Accessories",
    "Home & Lifestyle",
    "Fragrance",
    "Beauty & Skincare",
)

# Explicit, reviewable category mapping. Keys are lower-case catalogue labels.
CATEGORY_RULES: dict[str, str] = {
    "t-shirts": "Fashion & Apparel",
    "shirt": "Fashion & Apparel",
    "shirts": "Fashion & Apparel",
    "clothing": "Fashion & Apparel",
    "trench coats": "Fashion & Apparel",
    "vests": "Fashion & Apparel",
    "jacket": "Fashion & Apparel",
    "dresses": "Fashion & Apparel",
    "heel": "Footwear & Bags",
    "shoes - loafers": "Footwear & Bags",
    "bags": "Footwear & Bags",
    "juttis": "Footwear & Bags",
    "home": "Home & Lifestyle",
    "incense holders": "Home & Lifestyle",
    "decorative trays": "Home & Lifestyle",
    "religious items": "Home & Lifestyle",
    "furniture > seating > dining chairs > dining chair": "Home & Lifestyle",
    "sculptures & statues": "Art & Design",
}

_CANONICAL_BY_LOWER = {c.lower(): c for c in CANONICAL_CATEGORIES}

_DIMENSIONS_RE = re.compile(
    r"^\s*\d+(?:\.\d+)?\s*(?:[x×]\s*\d+(?:\.\d+)?\s*)*(?:cm|mm|in|inch|inches|ft|m|kg|g|ml|l)\s*$",
    re.I,
)
_PROMO_RE = re.compile(
    r"\bregular price\b"
    r"|\bnow\s*(?:rs\.?|inr|₹|\$|€|£)\s*[\d,]"
    r"|^\s*\d+(?:\.\d+)?\s*%\s*off\b"
    r"|\bout of stock\b"
    r"|^\s*(?:add to cart|buy now|shop now|view cart|notify me|sold out)\s*$",
    re.I,
)
_GENERIC_RE = re.compile(
    r"^\s*(?:home|shop|shop all|menu|cart|login|log in|sign in|sign up|search|view more|load more|"
    r"next|previous|new arrivals?|best ?sellers?|all products?|products?|collections?|pages?|"
    r"contact|about(?: us)?|faq|wishlist|account|checkout|bestseller)\s*$",
    re.I,
)
_PRICE_ONLY_RE = re.compile(
    r"^\s*[₹$€£]?\s*[\d,]+(?:\.\d+)?\s*(?:inr|usd|eur|gbp|₹|\$|€|£)?\s*$",
    re.I,
)
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")

MIN_TITLE_LENGTH = 3
MAX_TITLE_LENGTH = 200


def junk_title_reason(name: Any) -> Optional[str]:
    """Return a reason code when *name* is obvious scraped junk, else None."""
    if not isinstance(name, str):
        return "missing_name"
    cleaned = re.sub(r"\s+", " ", name).strip()
    if len(cleaned) < MIN_TITLE_LENGTH:
        return "title_too_short"
    if len(cleaned) > MAX_TITLE_LENGTH:
        return "title_too_long"
    if _DIMENSIONS_RE.match(cleaned):
        return "dimensions_only"
    if _PROMO_RE.search(cleaned):
        return "promotional_text"
    if _GENERIC_RE.match(cleaned):
        return "generic_website_label"
    if _PRICE_ONLY_RE.match(cleaned):
        return "price_only_title"
    return None


def map_category(category: Optional[str]) -> Optional[str]:
    """Return the canonical category for an explicit rule, else None."""
    if not category or not isinstance(category, str):
        return None
    key = re.sub(r"\s+", " ", category).strip().lower()
    if key in _CANONICAL_BY_LOWER:
        return _CANONICAL_BY_LOWER[key]
    return CATEGORY_RULES.get(key)


def normalize_currency(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    code = value.strip().upper()
    return code if _CURRENCY_RE.match(code) else None


def normalize_price_minor(price: Any, currency: Any) -> tuple[Optional[int], str, list[str]]:
    """Validate price (major units from the engine) and currency separately.

    Returns ``(price_minor, currency, issues)``. A missing or invalid price is
    never turned into zero. A price with an unknown currency is not labelled as
    INR: the price is dropped instead of guessing.
    """
    issues: list[str] = []
    currency_code = normalize_currency(currency)
    if price is None or (isinstance(price, str) and not price.strip()):
        if currency_code is None:
            issues.append("missing_currency")
            currency_code = "INR"
        return None, currency_code, issues
    try:
        amount = float(str(price).replace(",", "").strip())
    except (TypeError, ValueError):
        issues.append("invalid_price")
        return None, currency_code or "INR", issues
    if not math.isfinite(amount) or amount < 0:
        issues.append("invalid_price")
        return None, currency_code or "INR", issues
    if currency_code is None:
        issues.append("missing_or_invalid_currency")
        return None, "INR", issues
    return int(round(amount * 100)), currency_code, issues


def canonical_product_url(url: Any) -> Optional[str]:
    """Normalise an official product URL for duplicate detection.

    Only HTTP(S) URLs are accepted. Tracking query strings and fragments are
    dropped, the host is lower-cased and a trailing slash is removed. Returns
    None when the URL is unusable.
    """
    if not isinstance(url, str) or not url.strip():
        return None
    raw = url.strip()
    if any(ch.isspace() for ch in raw):
        return None
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return None
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https") or not parsed.hostname:
        return None
    host = parsed.hostname.lower()
    if host.startswith("www."):
        host = host[4:]
    port = ""
    try:
        if parsed.port and not ((scheme == "http" and parsed.port == 80) or (scheme == "https" and parsed.port == 443)):
            port = f":{parsed.port}"
    except ValueError:
        return None
    path = re.sub(r"/+", "/", parsed.path or "/").rstrip("/") or "/"
    return urlunsplit((scheme, f"{host}{port}", path, "", ""))


def same_currency_prices(prices: list[tuple[Optional[int], str]]) -> bool:
    """True when all priced rows share one currency (used to guard sorting)."""
    currencies = {cur for value, cur in prices if value is not None}
    return len(currencies) <= 1
