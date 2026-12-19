"""Deterministic NL query parser — never produces SQL."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

CATEGORY_SYNONYMS = {"streetwear": "streetwear", "jewellery": "jewellery", "jewelry": "jewellery", "skincare": "skincare", "fashion": "fashion", "flea market": "flea_market", "flea markets": "flea_market", "pop-up": "pop_up", "exhibition": "exhibition", "workshop": "workshop"}

# Word groups that mean the same shopping intent. These are expanded into
# free-text token groups (OR inside a group, AND across groups) in
# SearchService — they deliberately do NOT become category filters, because
# the catalogue's product categories are brand-level and often wrong
# (e.g. perfume titles sit under "Jewellery & Accessories").
SYNONYM_GROUPS: dict[str, list[str]] = {
    "pant": ["pant", "pants", "trouser", "trousers", "cargo", "bottomwear"],
    "trouser": ["trouser", "trousers", "pant", "pants", "cargo", "bottomwear"],
    "cargo": ["cargo", "pant", "pants", "trouser", "trousers"],
    "kurta": ["kurta", "kurtas", "kurta set", "kurti"],
    "sherwani": ["sherwani", "sherwanis", "bandhgala", "occasionwear", "ethnic"],
    "saree": ["saree", "sari", "sarees"],
    "lehenga": ["lehenga", "lehengas", "chaniya"],
    "slipper": ["slipper", "slippers", "chappal", "kolhapuri", "sandal", "sandals", "jutti", "mojari"],
    "chappal": ["chappal", "kolhapuri", "slipper", "slippers", "sandal", "sandals", "jutti"],
    "sandal": ["sandal", "sandals", "chappal", "kolhapuri", "slipper", "slippers"],
    "perfume": ["perfume", "parfum", "attar", "fragrance", "bakhoor", "oud", "cologne", "eau de"],
    "attar": ["attar", "perfume", "parfum", "fragrance", "bakhoor", "oud"],
    "fragrance": ["fragrance", "perfume", "parfum", "attar", "bakhoor", "oud"],
    "dress": ["dress", "dresses", "gown"],
    "shirt": ["shirt", "shirts"],
    "bag": ["bag", "bags", "tote", "backpack", "sling", "duffle", "pouch"],
    "shoe": ["shoe", "shoes", "sneaker", "sneakers", "loafer", "footwear"],
    "sneaker": ["sneaker", "sneakers", "shoe", "shoes"],
}


def _singular_plural_variants(token: str) -> set[str]:
    """Small deterministic singular/plural normalisation (no stemming lib)."""
    t = token.lower()
    variants = {t}
    if t.endswith("ies") and len(t) > 3:
        variants.add(t[:-3] + "y")
    if t.endswith("sses"):
        variants.add(t[:-2])
    elif t.endswith("es") and len(t) > 3:
        variants.add(t[:-2])
    if t.endswith("s") and len(t) > 2:
        variants.add(t[:-1])
    for v in list(variants):
        if not v.endswith("s"):
            variants.add(v + "s")
            if v.endswith(("x", "ch", "sh")):
                variants.add(v + "es")
    return {v for v in variants if not v.endswith("es") or v.endswith(("sses", "shoes"))}


def expand_token_groups(tokens: list[str]) -> list[list[str]]:
    """Map each query token to the OR-group of terms it should match."""
    groups: list[list[str]] = []
    for token in tokens:
        terms: set[str] = _singular_plural_variants(token)
        for key, words in SYNONYM_GROUPS.items():
            if token.lower() in _singular_plural_variants(key) or key in terms:
                terms.update(words)
        # Drop the token itself duplicates and keep a stable order.
        ordered = [token.lower()] + sorted(w for w in terms if w != token.lower())
        groups.append(ordered)
    return groups
STYLE_TERMS = {"minimal", "minimalist", "indie", "independent", "handmade", "sustainable"}
CITY_ALIASES = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru", "mumbai": "Mumbai", "delhi": "Delhi", "chennai": "Chennai", "kolkata": "Kolkata", "hyderabad": "Hyderabad", "pune": "Pune", "jaipur": "Jaipur"}
_BUDGET_RE = re.compile(r"(?:under|below|less\s+than|<)\s*(?:₹|rs\.?|inr)?\s*([\d,]+)\s*(k)?", re.I)

@dataclass
class ParsedQuery:
    raw: str
    free_text: str = ""
    categories: List[str] = field(default_factory=list)
    styles: List[str] = field(default_factory=list)
    city: Optional[str] = None
    country: str = "IN"
    budget_max_minor: Optional[int] = None
    token_groups: List[List[str]] = field(default_factory=list)
    entity_types: List[str] = field(default_factory=list)
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    sort: str = "relevance"

def parse_query(q: str, *, now=None) -> ParsedQuery:
    original = (q or "").strip()
    text = original.lower()
    result = ParsedQuery(raw=original)
    if not text:
        return result
    m = _BUDGET_RE.search(text)
    if m:
        val = int(m.group(1).replace(",", ""))
        if m.group(2):
            val *= 1000
        result.budget_max_minor = val * 100
        text = text[:m.start()] + " " + text[m.end():]
    if re.search(r"\bthis\s+weekend\b", text):
        tz = ZoneInfo("Asia/Kolkata")
        n = now or datetime.now(tz)
        days = (5 - n.weekday()) % 7
        sat = (n + timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
        if n.weekday() == 6:
            sat = (n - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        elif n.weekday() == 5:
            sat = n.replace(hour=0, minute=0, second=0, microsecond=0)
        sun = (sat + timedelta(days=1)).replace(hour=23, minute=59, second=59)
        result.date_from, result.date_to = sat.astimezone(timezone.utc), sun.astimezone(timezone.utc)
        text = re.sub(r"\bthis\s+weekend\b", " ", text)
        result.entity_types.append("event")
    for alias in sorted(CITY_ALIASES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", text):
            result.city = CITY_ALIASES[alias]
            text = re.sub(rf"\b{re.escape(alias)}\b", " ", text)
            break
    for phrase in sorted(CATEGORY_SYNONYMS, key=len, reverse=True):
        if phrase in text:
            cat = CATEGORY_SYNONYMS[phrase]
            if cat not in result.categories:
                result.categories.append(cat)
            text = text.replace(phrase, " ")
            if cat in ("flea_market", "pop_up", "exhibition", "workshop"):
                if "event" not in result.entity_types:
                    result.entity_types.append("event")
    for style in sorted(STYLE_TERMS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(style)}\b", text):
            result.styles.append(style.replace(" ", "-"))
            text = re.sub(rf"\b{re.escape(style)}\b", " ", text)
    noise = {"in", "at", "the", "a", "an", "for", "and", "or", "of", "with", "indian", "india", "brands", "brand", "products", "product", "find", "show"}
    tokens = [t for t in re.split(r"\s+", text) if t and t not in noise and len(t) > 1]
    result.free_text = " ".join(tokens).strip()
    result.token_groups = expand_token_groups(tokens)
    return result
