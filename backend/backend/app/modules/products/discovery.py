"""Server-side discovery shelf aggregates.

Mirrors the public shelf taxonomy so category counts come from the full
published catalogue instead of the first page of products the browser loaded.
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import PublicationStatus
from app.modules.brands.models import Brand
from app.modules.products.models import Product

EXCLUDED_BRAND_SLUGS = {"nicobar", "suhani-pittie", "ruby-s-organics"}
EXCLUDED_CATEGORIES = {"Jewellery & Accessories", "Beauty & Skincare", "Beauty", "Makeup"}
JEWELLERY_MAKEUP_TERMS = (
    "earring", "necklace", "bracelet", "bangle", "pendant", "jhumka", "mangalsutra",
    "lipstick", "mascara", "concealer", "kajal", "eyeshadow", "bronzer", "highlighter",
)
FRAGRANCE_BULK_RE = re.compile(r"discovery set|explorer|pack of|gift (box|set)|set of \d+|mini set|pods", re.I)

SHELVES: list[dict[str, Any]] = [
    {
        "slug": "clothing",
        "name": "Clothing",
        "brand_slugs": [
            "11-11-eleven-eleven-ind", "almost-gods", "bluorng", "codebrwn", "cord-studio",
            "doodlage", "ela-label", "huemn", "jaywalking", "kumawa", "mirchi-komachi",
            "norblack-norwhite", "raw-mango", "the-summer-house", "tribe-fiction",
        ],
        "backend_categories": ["Fashion & Apparel", "Streetwear", "Clothing"],
        "product_terms": [
            "pant", "trouser", "cargo", "shirt", "dress", "kurta", "kurti", "sherwani",
            "saree", "sari", "lehenga", "anarkali", "dupatta", "kaftan", "bandhgala",
            "blazer", "jacket", "coat", "skirt", "jeans", "denim", "hoodie", "sweatshirt",
            "t-shirt", "tee", "top", "trousers", "bottomwear",
        ],
        "text_terms": ["ethnic wear", "occasionwear"],
        "kind": "category_or_term",
    },
    {
        "slug": "art-objects",
        "name": "Art & Objects",
        "brand_slugs": ["claymen", "freedom-tree", "padmehum-studio-india", "claymistry", "aura-life", "alicia-souza"],
        "product_terms": [
            "sculpture", "clayhead", "glowhead", "glowbean", "glowdrop", "wall light",
            "ceramic", "stoneware", "chair", "table", "bed", "lamp", "lighting", "furniture", "teak", "acacia",
        ],
        "verified_all_brands": ["padmehum-studio-india", "claymistry", "aura-life", "alicia-souza"],
        "kind": "art",
    },
    {
        "slug": "footwear",
        "name": "Footwear",
        "brand_slugs": ["shutiq", "niira", "fizzy-goblet", "needledust", "pastels-and-pop"],
        "product_terms": ["kolhapuri", "jutti", "chappal", "mojari", "sandal", "slipper", "handcrafted shoe", "handmade shoe"],
        "kind": "footwear",
    },
    {
        "slug": "fragrance",
        "name": "Fragrance",
        "brand_slugs": ["olfa-originals", "bombay-perfumery", "naso-profumi", "amal-jain"],
        "product_terms": ["perfume", "parfum", "attar", "bakhoor", "oud", "fragrance", "eau de"],
        "kind": "title_or_text",
    },
    {
        "slug": "accessories",
        "name": "Accessories",
        "brand_slugs": ["nappa-dori"],
        "product_terms": ["bag", "backpack", "tote", "belt", "scarf", "sling", "wallet", "cardholder", "duffle", "pouch", "carry-on"],
        "kind": "title_only",
    },
    {
        "slug": "craft-textiles",
        "name": "Craft & Textiles",
        "brand_slugs": ["11-11-eleven-eleven-ind"],
        "product_terms": ["bandhani", "embroider", "block print", "block-print", "kalamkari", "handloom", "ikat", "kantha", "khadi", "woven", "weave", "zari"],
        "kind": "title_or_text",
    },
]

_FOOTWEAR_BRANDS = {"shutiq", "niira", "fizzy-goblet", "needledust", "pastels-and-pop"}


def _excluded(product_category: str | None, title: str, brand_slug: str) -> bool:
    if brand_slug in EXCLUDED_BRAND_SLUGS:
        return True
    if product_category in EXCLUDED_CATEGORIES:
        return True
    lower = (title or "").lower()
    return any(term in lower for term in JEWELLERY_MAKEUP_TERMS)


def _product_matches(shelf: dict[str, Any], product: dict[str, Any], brand_slug: str) -> bool:
    if _excluded(product["category"], product["name"], brand_slug):
        return False
    title = (product["name"] or "").lower()
    tags = " ".join(product["tags"] or []).lower()
    name_part = f"{title} {tags.replace((product['category'] or '').lower(), '')}"
    full = f"{name_part} {(product['description'] or '').lower()} {(product['category'] or '').lower()}"
    terms = shelf.get("product_terms") or []
    term_hit = any(term.lower() in name_part for term in terms)
    kind = shelf["kind"]
    if shelf["slug"] == "fragrance" and FRAGRANCE_BULK_RE.search(title):
        return False
    if kind == "category_or_term":
        return (product["category"] in (shelf.get("backend_categories") or [])) or term_hit
    if kind == "footwear":
        return brand_slug in _FOOTWEAR_BRANDS or term_hit
    if kind == "art":
        if brand_slug == "claymen":
            return term_hit or bool(re.search(r"clayhead|sculpture|glowhead|glowbean|glowdrop|wall light", title, re.I))
        if brand_slug == "freedom-tree":
            return term_hit
        if brand_slug in (shelf.get("verified_all_brands") or []):
            return True
        return term_hit
    if kind == "title_only":
        return term_hit
    return term_hit or any(term.lower() in full for term in (shelf.get("text_terms") or []))


async def compute_category_counts(session: AsyncSession) -> dict[str, Any]:
    brand_rows = (
        await session.execute(
            select(Brand.id, Brand.slug, Brand.name, Brand.categories).where(
                Brand.publication_status == PublicationStatus.PUBLISHED.value,
                Brand.archived_at.is_(None),
            )
        )
    ).all()
    published_brands = [b for b in brand_rows if b.slug not in EXCLUDED_BRAND_SLUGS]
    brand_slug_by_id = {b.id: b.slug for b in brand_rows}

    product_rows = (
        await session.execute(
            select(
                Product.id,
                Product.brand_id,
                Product.name,
                Product.category,
                Product.tags,
                Product.description,
            ).where(
                Product.publication_status == PublicationStatus.PUBLISHED.value,
                Product.archived_at.is_(None),
            )
        )
    ).all()
    products = [
        {
            "id": p.id,
            "brand_slug": brand_slug_by_id.get(p.brand_id, ""),
            "name": p.name,
            "category": p.category,
            "tags": p.tags,
            "description": p.description,
        }
        for p in product_rows
        if p.brand_id in brand_slug_by_id
    ]

    categories = []
    for shelf in SHELVES:
        brand_slugs = set(shelf["brand_slugs"])
        brand_count = sum(1 for b in published_brands if b.slug in brand_slugs)
        product_count = sum(
            1
            for p in products
            if p["brand_slug"] in brand_slug_by_id.values()
            and _product_matches(shelf, p, p["brand_slug"])
        )
        categories.append(
            {"slug": shelf["slug"], "name": shelf["name"], "brands": brand_count, "products": product_count}
        )
    return {
        "categories": categories,
        "total_brands": len(published_brands),
        "total_products": len(products),
    }
