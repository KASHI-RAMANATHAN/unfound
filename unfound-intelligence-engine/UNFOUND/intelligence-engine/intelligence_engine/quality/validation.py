"""Data quality and schema validation rules for brands and products."""

from __future__ import annotations

import html
import ipaddress
import re
import socket
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse

from intelligence_engine.schemas import BrandRead, ProductCreate


_WHITESPACE_RE = re.compile(r"\s+")
_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "metadata.google.internal"}


@dataclass
class ValidationReport:
    is_valid: bool
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    completeness_score: float = 0.0


def sanitize_text(value: Optional[str], max_length: int = 4000) -> Optional[str]:
    if not value:
        return None
    unescaped = html.unescape(value)
    cleaned = _WHITESPACE_RE.sub(" ", unescaped).strip()
    if not cleaned:
        return None
    return cleaned[:max_length]


def is_valid_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def is_safe_public_url(url: str, resolve_dns: bool = False) -> bool:
    """Validate URL scheme and block loopback, private, and link-local addresses (SSRF guard)."""
    if not is_valid_http_url(url):
        return False
    parsed = urlparse(url.strip())
    hostname = (parsed.hostname or "").lower()
    if not hostname or hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".local"):
        return False

    # Check literal IP addresses
    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
        return True
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, None)
            for info in infos:
                addr = info[4][0]
                ip = ipaddress.ip_address(addr)
                if (
                    ip.is_private
                    or ip.is_loopback
                    or ip.is_link_local
                    or ip.is_reserved
                    or ip.is_multicast
                ):
                    return False
        except OSError:
            # DNS lookup failed; allow httpx to report clean connection error without false security block
            return True

    return True


def validate_product_record(product: ProductCreate) -> ValidationReport:
    errors: list[str] = []
    warnings: list[str] = []

    if not product.name or len(product.name.strip()) < 2:
        errors.append("Product name is missing or too short.")
    if not is_valid_http_url(product.product_url):
        errors.append(f"Invalid product URL: {product.product_url}")
    if product.price is not None and (product.price <= 0 or product.price > 5_000_000):
        warnings.append(f"Unusual product price detected: {product.price}")
    if product.price is not None and not product.currency:
        warnings.append("Price extracted without currency.")
    if not product.image_urls:
        warnings.append("Product has no associated image references.")

    return ValidationReport(
        is_valid=len(errors) == 0,
        warnings=warnings,
        errors=errors,
    )


def validate_brand_readiness(
    brand: BrandRead,
    product_count: int = 0,
    image_count: int = 0,
) -> ValidationReport:
    """Evaluate data completeness and readiness for editorial evaluation/export."""
    errors: list[str] = []
    warnings: list[str] = []
    missing: list[str] = []

    if not brand.name or len(brand.name.strip()) < 2:
        errors.append("Brand name is missing.")
    if not is_valid_http_url(brand.official_website):
        errors.append("Official website URL is invalid.")

    checks = {
        "description": bool(brand.description and len(brand.description.strip()) >= 20),
        "brand_story": bool(brand.brand_story and len(brand.brand_story.strip()) >= 40),
        "category": bool(brand.category),
        "location": bool(brand.location),
        "products": product_count > 0,
        "images": image_count > 0,
        "social_or_contact": bool(brand.social_links or brand.contact_email),
    }

    for key, ok in checks.items():
        if not ok:
            missing.append(key)

    if product_count == 0:
        warnings.append("No products extracted yet.")
    if image_count == 0:
        warnings.append("No image references discovered yet.")

    completeness = round(sum(1 for ok in checks.values() if ok) / len(checks), 2)
    return ValidationReport(
        is_valid=len(errors) == 0,
        warnings=warnings,
        errors=errors,
        missing_fields=missing,
        completeness_score=completeness,
    )
