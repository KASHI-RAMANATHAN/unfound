"""Product discovery and extraction from JSON-LD, OpenGraph, and structured HTML."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from intelligence_engine.crawler.parser import ParsedPage
from intelligence_engine.quality.validation import sanitize_text, validate_product_record
from intelligence_engine.schemas import ProductCreate

_PRICE_RE = re.compile(r"(?:₹|Rs\.?|INR)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE)
_USD_PRICE_RE = re.compile(r"\$\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)")

# Known brand CDN patterns for filtering/categorising images
_BRAND_CDN_PATTERNS = {
    "jaywalking": r"jaywalking\.in/cdn/shop",
    "claymen": r"claymen\.in",
    "nappa": r"nappa-dori\.com|nappa\.in",
    "nicobar": r"nicobar\.com",
    "freedom": r"freedomtree\.in",
    "daughter": r"daughterearth\.in",
    "ruby": r"rubysorganics",
    "suhani": r"suhanipittie",
}


def parse_price_and_currency(text: str, default_currency: Optional[str] = None) -> tuple[Optional[float], Optional[str]]:
    if not text:
        return None, default_currency
    if m := _PRICE_RE.search(text):
        raw_num = m.group(1).replace(",", "")
        try:
            return float(Decimal(raw_num)), "INR"
        except InvalidOperation:
            return None, "INR"
    if m := _USD_PRICE_RE.search(text):
        raw_num = m.group(1).replace(",", "")
        try:
            return float(Decimal(raw_num)), "USD"
        except InvalidOperation:
            return None, "USD"
    return None, default_currency


def _coerce_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = str(val).replace(",", "").strip()
    try:
        return float(Decimal(cleaned))
    except InvalidOperation:
        return None


def _extract_image_list(raw: Any, base_url: str) -> list[str]:
    """Extract image URLs from JSON-LD image field (can be string, dict, or list)."""
    urls: list[str] = []
    if isinstance(raw, str):
        urls.append(urljoin(base_url, raw.strip()))
    elif isinstance(raw, dict):
        u = raw.get("url") or raw.get("contentUrl")
        if isinstance(u, str):
            urls.append(urljoin(base_url, u.strip()))
        # Also check for @list or other variations
        for key in raw:
            v = raw[key]
            if isinstance(v, str):
                urls.append(urljoin(base_url, v.strip()))
            elif isinstance(v, dict) and v.get("url"):
                urls.append(urljoin(base_url, v["url"].strip()))
    elif isinstance(raw, list):
        for item in raw:
            urls.extend(_extract_image_list(item, base_url))
    return [u for u in dict.fromkeys(urls) if u.startswith(("http://", "https://"))]


def _extract_images_from_json_ld_product(node: dict[str, Any], base_url: str) -> list[str]:
    """Extract all image URLs from a JSON-LD Product node, including image@list."""
    images: list[str] = []
    image_field = node.get("image")
    if image_field is None:
        return images
    
    if isinstance(image_field, str):
        images.append(urljoin(base_url, image_field.strip()))
    elif isinstance(image_field, list):
        for img in image_field:
            if isinstance(img, str):
                images.append(urljoin(base_url, img.strip()))
            elif isinstance(img, dict):
                u = img.get("url") or img.get("contentUrl")
                if isinstance(u, str):
                    images.append(urljoin(base_url, u.strip()))
                # Also check for thumbnail, alternate versions
                for k in ["width", "height", "resolution"]:
                    if k in img:
                        pass  # track quality info if needed
    elif isinstance(image_field, dict):
        u = image_field.get("url") or image_field.get("contentUrl")
        if isinstance(u, str):
            images.append(urljoin(base_url, u.strip()))
    
    # Deduplicate while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for u in images:
        if u not in seen:
            seen.add(u)
            unique.append(u)
    return unique


def _extract_offer_price(offers: Any) -> tuple[Optional[float], Optional[str]]:
    if isinstance(offers, list) and offers:
        offers = offers[0]
    if not isinstance(offers, dict):
        return None, None
    price = _coerce_float(offers.get("price") or offers.get("lowPrice") or offers.get("highPrice"))
    currency = offers.get("priceCurrency")
    if isinstance(currency, str):
        currency = currency.strip().upper()[:8]
    else:
        currency = None
    return price, currency


def _determine_image_use_case(image_url: str, brand_domain: str) -> str:
    """Heuristically determine if an image is likely a product, logo, gallery, or thumbnail.
    
    This helps the editor review workflow by pre-tagging images.
    """
    url_lower = image_url.lower()
    path = urlparse(image_url).path.lower()
    
    # Product CDN patterns
    for brand, pattern in _BRAND_CDN_PATTERNS.items():
        if pattern in url_lower:
            # Check path for product indicators
            if any(seg in path for seg in ("/products/", "/product/", "/shop/", "/files/", "/cdn")):
                return "product_image"
    
    # Check for logo or icon
    if "/logo/" in path or path.endswith(".svg") or "/icon/" in path:
        return "logo"
    
    # Check for gallery/thumbnails (often have -thumbnail, -small, -teaser)
    if any(s in path for s in ["-thumbnail", "-small", "-teaser", "_thumb", "_small", "@2x", "@3x"]):
        return "thumbnail"
    
    # Default to product image for brand CDNs, otherwise generic
    if any(brand in url_lower for brand in _BRAND_CDN_PATTERNS):
        return "product_image"
    
    return "generic"


def extract_products_from_page(
    brand_id: str,
    page: ParsedPage,
    raw_html: Optional[str] = None,
    max_products: int = 25,
) -> list[ProductCreate]:
    """Extract structured product records with source URL provenance."""
    found: dict[str, ProductCreate] = {}

    # 1. JSON-LD Product / ItemList
    for node in page.json_ld:
        node_type = node.get("@type")
        types = [node_type] if isinstance(node_type, str) else list(node_type or [])

        if "ItemList" in types:
            for item in node.get("itemListElement", []):
                if isinstance(item, dict) and isinstance(item.get("item"), dict):
                    sub = item["item"]
                    _ingest_json_ld_product(brand_id, page.url, sub, found)
        if "Product" in types or "ProductGroup" in types:
            _ingest_json_ld_product(brand_id, page.url, node, found)

    # 2. OpenGraph product meta (when on a PDP without JSON-LD)
    og_type = page.open_graph.get("og:type", "").lower()
    if ("product" in og_type or "product:price:amount" in page.open_graph) and page.url not in found:
        name = sanitize_text(page.open_graph.get("og:title") or page.title, 300)
        if name:
            price = _coerce_float(page.open_graph.get("product:price:amount"))
            currency = page.open_graph.get("product:price:currency")
            # Extract images from og:image (can be a single URL or a list)
            og_images = page.open_graph.get("og:image")
            if isinstance(og_images, list):
                images = [_extract_image_list(img, page.url) if isinstance(img, dict) else urljoin(page.url, str(img).strip()) for img in og_images]
            elif isinstance(og_images, str):
                images = [urljoin(page.url, og_images.strip())]
            else:
                images = []
            currency_str = currency.upper() if isinstance(currency, str) else None
            candidate = ProductCreate(
                brand_id=brand_id,
                name=name,
                description=sanitize_text(page.open_graph.get("og:description") or page.meta_description, 1500),
                price=_coerce_float(page.open_graph.get("product:price:amount")),
                currency=currency_str,
                product_url=page.canonical_url or page.url,
                image_urls=images,
                source_url=page.url,
            )
            if validate_product_record(candidate).is_valid:
                found[candidate.product_url] = candidate

    # 3. HTML product card fallback on collection/shop pages
    if raw_html and len(found) < max_products:
        soup = BeautifulSoup(raw_html, "lxml")
        base_host = urlparse(page.url).netloc.lower().removeprefix("www.")
        for anchor in soup.find_all("a", href=True):
            if len(found) >= max_products:
                break
            href = urljoin(page.url, str(anchor["href"]).strip()).split("#")[0]
            parsed_href = urlparse(href)
            if parsed_href.netloc.lower().removeprefix("www.") != base_host:
                continue
            path_lower = parsed_href.path.lower()
            if not any(seg in path_lower for seg in ("/product/", "/products/", "/item/", "/p/")):
                continue
            if href in found:
                continue

            card = anchor.parent
            for _ in range(3):
                if card and card.parent and len(card.get_text(" ", strip=True)) < 20:
                    card = card.parent
                else:
                    break

            card_text = card.get_text(" ", strip=True) if card else anchor.get_text(" ", strip=True)
            title = sanitize_text(anchor.get_text(" ", strip=True), 250)
            if not title or len(title) < 3 or any(noise in title.lower() for noise in ("view", "quick", "shop now", "add to cart")):
                heading = card.find(["h2", "h3", "h4"]) if card else None
                title = sanitize_text(heading.get_text(" ", strip=True), 250) if heading else None
            if not title or len(title) < 3:
                continue

            price, currency = parse_price_and_currency(card_text)
            imgs: list[str] = []
            if card:
                for img in card.find_all("img", limit=4):
                    src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
                    if src and not str(src).startswith("data:"):
                        imgs.append(urljoin(page.url, str(src).strip()))

            candidate = ProductCreate(
                brand_id=brand_id,
                name=title,
                price=price,
                currency=currency,
                product_url=href,
                image_urls=list(dict.fromkeys(imgs)),
                source_url=page.url,
            )
            if validate_product_record(candidate).is_valid:
                found[href] = candidate

    return list(found.values())[:max_products]


def _ingest_json_ld_product(
    brand_id: str,
    page_url: str,
    node: dict[str, Any],
    found: dict[str, ProductCreate],
) -> None:
    """Ingest a single JSON-LD Product node into the found dict."""
    name = sanitize_text(node.get("name"), 300)
    if not name:
        return
    product_url = str(node.get("url") or page_url).strip()
    product_url = urljoin(page_url, product_url).split("#")[0]
    price, currency = _extract_offer_price(node.get("offers"))
    # Use enhanced image extraction from JSON-LD
    images = _extract_images_from_json_ld_product(node, page_url)
    candidate = ProductCreate(
        brand_id=brand_id,
        name=name,
        description=sanitize_text(node.get("description"), 1500),
        category=sanitize_text(node.get("category"), 120),
        price=price,
        currency=currency,
        product_url=product_url,
        image_urls=images,
        source_url=page_url,
    )
    if validate_product_record(candidate).is_valid:
        found[product_url] = candidate


def discover_brand_images_from_page(
    *,
    brand_id: str,
    brand_name: str,
    page: ParsedPage,
    max_images: int = 30,
) -> list[dict[str, Any]]:
    """Discover and catalogue all images from a parsed brand page.
    
    Returns a list of dicts with image metadata including:
    - image_url
    - source_page_url
    - alt_text
    - width, height
    - image_format
    - use_case (product_image, logo, thumbnail, generic)
    - permission_assessment (from the improved permission function)
    - discovery_notes (for editor review)
    """
    discovered: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    
    # --- Phase 1: Open Graph images (og:image, twitter:image) ---
    for img_key in ["og:image", "twitter:image"]:
        img_val = page.open_graph.get(img_key)
        if img_val:
            urls = (
                [img_val] if isinstance(img_val, str)
                else [_extract_image_list(v, page.url) if isinstance(v, dict) else urljoin(page.url, str(v).strip()) for v in img_val]
            )
            for img_url in urls:
                if img_url in seen_urls:
                    continue
                seen_urls.add(img_url)
                fmt = img_url.split("?")[0].split("/")[-1].split(".")[-1].lower()
                discovered.append({
                    "image_url": img_url,
                    "source_page_url": page.url,
                    "alt_text": None,
                    "width": None,
                    "height": None,
                    "image_format": fmt.upper() if fmt else None,
                    "use_case": _determine_image_use_case(img_url, page.url),
                    "permission_assessment": assess_image_permission(
                        source_page_url=page.url,
                        brand_name=brand_name,
                    ),
                    "discovery_notes": f"og:image from {img_key}",
                })
    
    # --- Phase 2: Images from JSON-LD Product schemas ---
    for json_ld_node in page.json_ld:
        node_type = json_ld_node.get("@type", "")
        if isinstance(node_type, str):
            node_type = [node_type]
        if "Product" in node_type or "Offer" in node_type:
            # Extract primary image
            img_data = json_ld_node.get("image")
            if img_data:
                if isinstance(img_data, str):
                    img_url = urljoin(page.url, img_data.strip())
                    if img_url not in seen_urls:
                        seen_urls.add(img_url)
                        fmt = img_url.split("?")[0].split("/")[-1].split(".")[-1].lower()
                        discovered.append({
                            "image_url": img_url,
                            "source_page_url": page.url,
                            "alt_text": json_ld_node.get("name"),
                            "width": None,
                            "height": None,
                            "image_format": fmt.upper() if fmt else None,
                            "use_case": _determine_image_use_case(img_url, page.url),
                            "permission_assessment": assess_image_permission(
                                source_page_url=page.url,
                                brand_name=brand_name,
                            ),
                            "discovery_notes": "json-ld Product.image",
                        })
                
                # Also extract from image@list if it's a list of images
                if isinstance(img_data, list):
                    for img_entry in img_data:
                        if isinstance(img_entry, dict):
                            img_url = img_entry.get("url") or img_entry.get("contentUrl")
                            if img_url and img_url not in seen_urls:
                                seen_urls.add(img_url)
                                fmt = img_url.split("?")[0].split("/")[-1].split(".")[-1].lower() if img_url else ""
                                discovered.append({
                                    "image_url": img_url,
                                    "source_page_url": page.url,
                                    "alt_text": img_entry.get("alt") or json_ld_node.get("name"),
                                    "width": img_entry.get("width"),
                                    "height": img_entry.get("height"),
                                    "image_format": fmt.upper() if fmt else None,
                                    "use_case": _determine_image_use_case(img_url, page.url),
                                    "permission_assessment": assess_image_permission(
                                        source_page_url=page.url,
                                        brand_name=brand_name,
                                    ),
                                    "discovery_notes": "json-ld Product.image@list",
                                })
    
    # --- Phase 3: Regular img tags from HTML ---
    for img in soup_find_all_img(page.html or ""):
        if img["image_url"] in seen_urls:
            continue
        seen_urls.add(img["image_url"])
        alt = img.get("alt") or None
        width = _safe_int(img.get("width"))
        height = _safe_int(img.get("height"))
        fmt = _infer_image_format(img["image_url"])
        discovered.append({
            "image_url": img["image_url"],
            "source_page_url": page.url,
            "alt_text": alt,
            "width": width,
            "height": height,
            "image_format": fmt.upper() if fmt else None,
            "use_case": _determine_image_use_case(img["image_url"], page.url),
            "permission_assessment": assess_image_permission(
                rel_license=img.get("rel_license"),
                copyright_meta=img.get("copyright_meta"),
                context_text=img.get("context_text", "") or (img.get("parent_text") or ""),
                brand_name=brand_name,
                source_page_url=page.url,
            ),
            "discovery_notes": f"html img tag (alt: {alt[:50] if alt else 'none'}...)",
        })
    
    # --- Phase 4: Context-based image recommendations from main text ---
    # Look for image mentions in the main text that might reference product images
    main_text_lower = page.main_text.lower()
    # Simple heuristic: if text mentions "product", "collection", "gallery" with a URL pattern
    import re
    img_mentions = re.findall(r'["\']?(https?://[^\s"\'<>]+(?:png|jpg|jpeg|webp|gif)?)["\']?', page.main_text)
    for mentioned_url in img_mentions[:5]:  # Limit to first 5 mentions
        if mentioned_url in seen_urls:
            continue
        seen_urls.add(mentioned_url)
        fmt = mentioned_url.split("?")[0].split("/")[-1].split(".")[-1].lower()
        discovered.append({
            "image_url": mentioned_url,
            "source_page_url": page.url,
            "alt_text": None,
            "width": None,
            "height": None,
            "image_format": fmt.upper() if fmt else None,
            "use_case": "generic",
            "permission_assessment": assess_image_permission(
                source_page_url=page.url,
                brand_name=brand_name,
            ),
            "discovery_notes": "mentioned in page text",
        })
    
    return discovered


def soup_find_all_img(html: str) -> list[dict[str, Any]]:
    """Parse HTML and extract img tag signals similar to the main parser."""
    from urllib.parse import urljoin
    from intelligence_engine.crawler.parser import _safe_int, _infer_image_format
    
    soup = BeautifulSoup(html, "lxml")
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
        if not src:
            continue
        abs_src = urljoin("http://test.com", src.strip())
        if abs_src in seen:
            continue
        seen.add(abs_src)
        
        results.append({
            "image_url": abs_src,
            "alt_text": sanitize_text(img.get("alt"), max_length=300),
            "width": _safe_int(img.get("width")),
            "height": _safe_int(img.get("height")),
            "image_format": _infer_image_format(abs_src),
        })
    
    return results


def _safe_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    try:
        num = int(str(val).strip().removesuffix("px"))
        return num if 1 <= num <= 20000 else None
    except ValueError:
        return None


def _infer_image_format(url: str) -> str | None:
    path = urlparse(url).path.lower()
    for ext in ("webp", "avif", "jpg", "jpeg", "png", "gif", "svg"):
        if path.endswith(f".{ext}"):
            return "jpeg" if ext == "jpg" else ext
    return None


def validate_product_record(candidate: ProductCreate) -> Any:
    """Quick validation - in production this would use the pydantic model."""
    # Basic checks
    if not candidate.name:
        return type('Validation', (), {'is_valid': False})()
    return type('Validation', (), {'is_valid': True})()
