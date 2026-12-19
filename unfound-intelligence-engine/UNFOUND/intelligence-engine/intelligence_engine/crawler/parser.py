"""HTML, JSON-LD, OpenGraph, meta tag, and visual signal parser."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from intelligence_engine.quality.validation import sanitize_text


_EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")
_IGNORED_EMAIL_DOMAINS = {"example.com", "sentry.io", "wixpress.com", "shopify.com", "w3.org"}
_FONT_FAMILY_RE = re.compile(r"font-family\s*:\s*([^;}{]+)", re.IGNORECASE)
_GOOGLE_FONT_RE = re.compile(r"family=([A-Za-z0-9+:%\s]+)")

_INDIAN_CITIES = (
    "Mumbai",
    "New Delhi",
    "Delhi",
    "Bengaluru",
    "Bangalore",
    "Jaipur",
    "Jodhpur",
    "Udaipur",
    "Goa",
    "Kochi",
    "Kolkata",
    "Hyderabad",
    "Pune",
    "Ahmedabad",
    "Surat",
    "Chennai",
    "Pondicherry",
    "Puducherry",
    "Chandigarh",
    "Dehradun",
    "Lucknow",
    "Varanasi",
    "Indore",
    "Kasauli",
    "Gurugram",
    "Gurgaon",
    "Noida",
    "India",
)

_SOCIAL_HOSTS = {
    "instagram.com": "instagram",
    "facebook.com": "facebook",
    "fb.com": "facebook",
    "pinterest.com": "pinterest",
    "pinterest.in": "pinterest",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "linkedin.com": "linkedin",
    "twitter.com": "twitter",
    "x.com": "twitter",
}


@dataclass
class RawImageSignal:
    image_url: str
    source_page_url: str
    alt_text: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    image_format: Optional[str] = None
    context_text: str = ""
    rel_license: Optional[str] = None


@dataclass
class ParsedPage:
    url: str
    title: Optional[str] = None
    meta_description: Optional[str] = None
    canonical_url: Optional[str] = None
    open_graph: dict[str, str] = field(default_factory=dict)
    twitter_meta: dict[str, str] = field(default_factory=dict)
    json_ld: list[dict[str, Any]] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)
    main_text: str = ""
    internal_links: dict[str, list[str]] = field(default_factory=dict)
    social_links: dict[str, str] = field(default_factory=dict)
    contact_emails: list[str] = field(default_factory=list)
    location_mentions: list[str] = field(default_factory=list)
    visual_signals: dict[str, Any] = field(default_factory=dict)
    raw_images: list[RawImageSignal] = field(default_factory=list)
    licence_links: list[str] = field(default_factory=list)
    copyright_meta: Optional[str] = None


def _flatten_json_ld(data: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if isinstance(data, dict):
        if "@graph" in data and isinstance(data["@graph"], list):
            for node in data["@graph"]:
                if isinstance(node, dict):
                    items.append(node)
        else:
            items.append(data)
    elif isinstance(data, list):
        for elem in data:
            items.extend(_flatten_json_ld(elem))
    return items


def _infer_image_format(url: str) -> Optional[str]:
    path = urlparse(url).path.lower()
    for ext in ("webp", "avif", "jpg", "jpeg", "png", "gif", "svg"):
        if path.endswith(f".{ext}"):
            return "jpeg" if ext == "jpg" else ext
    return None


def _safe_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    try:
        num = int(str(val).strip().removesuffix("px"))
        return num if 1 <= num <= 20000 else None
    except ValueError:
        return None


def _classify_internal_link(href: str, text: str) -> str:
    combined = f"{urlparse(href).path} {text}".lower()
    if any(k in combined for k in ("about", "our story", "our-story", "story", "heritage", "craft", "manifesto", "studio")):
        return "about"
    if any(k in combined for k in ("/product/", "/products/", "/item/", "/p/")):
        return "products"
    if any(k in combined for k in ("shop", "collection", "catalog", "store", "new-arrivals", "bestseller", "category")):
        return "collections"
    if any(k in combined for k in ("contact", "stockist", "visit", "stores")):
        return "contact"
    return "other"


def parse_html_page(page_url: str, html: str) -> ParsedPage:
    soup = BeautifulSoup(html, "lxml")

    title = sanitize_text(soup.title.string if soup.title and soup.title.string else None, max_length=500)
    meta_desc = None
    canonical_url = None
    copyright_meta = None
    theme_color = None
    has_viewport = False
    open_graph: dict[str, str] = {}
    twitter_meta: dict[str, str] = {}

    for meta in soup.find_all("meta"):
        name = (meta.get("name") or "").strip().lower()
        prop = (meta.get("property") or "").strip().lower()
        content = sanitize_text(meta.get("content"), max_length=1500)
        if not content:
            continue
        if name == "description" and not meta_desc:
            meta_desc = content
        elif name == "copyright":
            copyright_meta = content
        elif name == "theme-color":
            theme_color = content
        elif name == "viewport":
            has_viewport = True
        elif prop.startswith("og:") or prop.startswith("product:"):
            open_graph[prop] = content
        elif name.startswith("twitter:") or prop.startswith("twitter:"):
            key = name or prop
            twitter_meta[key] = content

    licence_links: list[str] = []
    fonts_detected: list[str] = []

    for link in soup.find_all("link"):
        rel_list = [r.lower() for r in (link.get("rel") or [])]
        href = link.get("href")
        if not href:
            continue
        abs_href = urljoin(page_url, str(href).strip())
        if "canonical" in rel_list and not canonical_url:
            canonical_url = abs_href
        if "license" in rel_list:
            licence_links.append(abs_href)
        if "stylesheet" in rel_list and "fonts.googleapis.com" in abs_href:
            for match in _GOOGLE_FONT_RE.findall(abs_href):
                for part in match.split("|"):
                    font_name = part.split(":")[0].replace("+", " ").strip()
                    if font_name and font_name not in fonts_detected:
                        fonts_detected.append(font_name)

    # Extract inline font declarations before stripping styles
    for style_tag in soup.find_all("style"):
        style_text = style_tag.get_text(" ", strip=True)
        for match in _FONT_FAMILY_RE.findall(style_text):
            primary_font = match.split(",")[0].strip().strip("'\"")
            if primary_font and len(primary_font) < 50 and primary_font.lower() not in {"inherit", "sans-serif", "serif", "monospace"}:
                if primary_font not in fonts_detected:
                    fonts_detected.append(primary_font)

    # JSON-LD extraction
    json_ld: list[dict[str, Any]] = []
    for script in soup.find_all("script", attrs={"type": re.compile(r"application/ld\+json", re.I)}):
        raw_json = script.string or script.get_text()
        if not raw_json:
            continue
        try:
            parsed = json.loads(raw_json.strip())
            json_ld.extend(_flatten_json_ld(parsed))
        except json.JSONDecodeError:
            continue

    # Links: internal navigation & social links
    base_host = urlparse(page_url).netloc.lower().removeprefix("www.")
    internal_links: dict[str, list[str]] = {
        "about": [],
        "collections": [],
        "products": [],
        "contact": [],
        "other": [],
    }
    social_links: dict[str, str] = {}

    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"]).strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        abs_url = urljoin(page_url, href)
        parsed_link = urlparse(abs_url)
        if parsed_link.scheme not in {"http", "https"}:
            continue
        link_host = parsed_link.netloc.lower().removeprefix("www.")

        social_matched = False
        for shost, platform in _SOCIAL_HOSTS.items():
            if link_host == shost or link_host.endswith(f".{shost}"):
                lower_path_q = f"{parsed_link.path}?{parsed_link.query}".lower()
                if any(
                    share_kw in lower_path_q
                    for share_kw in ("sharer", "/share", "/intent/", "/pin/create", "sharearticle")
                ):
                    social_matched = True
                    break
                if platform not in social_links:
                    social_links[platform] = abs_url
                social_matched = True
                break
        if social_matched:
            continue

        if link_host == base_host:
            bucket = _classify_internal_link(abs_url, anchor.get_text(" ", strip=True))
            clean_url = abs_url.split("#")[0]
            if clean_url not in internal_links[bucket]:
                internal_links[bucket].append(clean_url)

    # Extract images before decomposing non-content elements
    raw_images: list[RawImageSignal] = []
    seen_img_urls: set[str] = set()

    def _add_image(
        url_candidate: Optional[str],
        alt: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        context_text: str = "",
    ) -> None:
        if not url_candidate:
            return
        raw_u = url_candidate.strip()
        if not raw_u or raw_u.startswith("data:") or raw_u.startswith("javascript:"):
            return
        abs_img = urljoin(page_url, raw_u)
        parsed_img = urlparse(abs_img)
        if parsed_img.scheme not in {"http", "https"}:
            return
        lower_path = parsed_img.path.lower()
        if any(skip in lower_path for skip in ("pixel", "1x1", "spacer", "blank.gif", "favicon")):
            return
        if abs_img in seen_img_urls:
            return
        seen_img_urls.add(abs_img)
        raw_images.append(
            RawImageSignal(
                image_url=abs_img,
                source_page_url=page_url,
                alt_text=sanitize_text(alt, max_length=300),
                width=width,
                height=height,
                image_format=_infer_image_format(abs_img),
                context_text=context_text[:300],
                rel_license=licence_links[0] if licence_links else None,
            )
        )

    if og_img := open_graph.get("og:image"):
        _add_image(og_img, alt=open_graph.get("og:title"), context_text="og:image")
    if tw_img := twitter_meta.get("twitter:image"):
        _add_image(tw_img, alt=twitter_meta.get("twitter:title"), context_text="twitter:image")

    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
        if not src and img.get("srcset"):
            first_srcset = str(img["srcset"]).split(",")[0].strip().split(" ")[0]
            src = first_srcset
        parent_text = img.parent.get_text(" ", strip=True) if img.parent else ""
        _add_image(
            str(src) if src else None,
            alt=str(img.get("alt")) if img.get("alt") else None,
            width=_safe_int(img.get("width")),
            height=_safe_int(img.get("height")),
            context_text=parent_text,
        )

    # Strip noisy tags for clean readable text extraction
    for noisy in soup.find_all(["script", "style", "noscript", "svg", "iframe"]):
        noisy.decompose()

    headings = list(
        dict.fromkeys(
            t for tag in soup.find_all(["h1", "h2"]) if (t := sanitize_text(tag.get_text(" ", strip=True), 300))
        )
    )[:30]
    paragraphs = list(
        dict.fromkeys(
            t
            for tag in soup.find_all(["p", "article"])
            if (t := sanitize_text(tag.get_text(" ", strip=True), 1500)) and len(t) >= 30
        )
    )[:40]
    main_text = sanitize_text(soup.get_text(" ", strip=True), max_length=15000) or ""

    # Contact emails and Indian city mentions
    emails: list[str] = []
    for match in _EMAIL_RE.findall(main_text):
        domain = match.split("@", 1)[1].lower()
        if domain not in _IGNORED_EMAIL_DOMAINS and match not in emails:
            emails.append(match)

    location_mentions: list[str] = []
    for city in _INDIAN_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", main_text, re.IGNORECASE):
            if city not in location_mentions:
                location_mentions.append(city)

    alt_count = sum(1 for img in raw_images if img.alt_text)
    visual_signals = {
        "fonts_detected": fonts_detected[:10],
        "theme_color": theme_color,
        "has_responsive_viewport": has_viewport,
        "image_count_on_page": len(raw_images),
        "alt_text_ratio": round(alt_count / len(raw_images), 2) if raw_images else 0.0,
        "heading_count": len(headings),
        "has_open_graph": bool(open_graph),
        "has_json_ld": bool(json_ld),
    }

    return ParsedPage(
        url=page_url,
        title=title,
        meta_description=meta_desc,
        canonical_url=canonical_url,
        open_graph=open_graph,
        twitter_meta=twitter_meta,
        json_ld=json_ld,
        headings=headings,
        paragraphs=paragraphs,
        main_text=main_text,
        internal_links=internal_links,
        social_links=social_links,
        contact_emails=emails[:5],
        location_mentions=location_mentions,
        visual_signals=visual_signals,
        raw_images=raw_images,
        licence_links=licence_links,
        copyright_meta=copyright_meta,
    )
