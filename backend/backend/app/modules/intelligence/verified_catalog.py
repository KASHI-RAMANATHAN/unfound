"""Export the verified catalogue for Sale Radar.

Sale Radar never discovers brands itself. It reads the brands and products that
the Intelligence Engine already researched, a human already approved, and the
publisher already copied into this backend. The export keeps the backend UUIDs
as the stable IDs, so Sale Radar offers point back at the same records and no
duplicate brands or products are created.

The payload follows ``unfound-sale-radar/docs/INTEGRATION.md`` exactly.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import PublicationStatus
from app.modules.brands.models import Brand
from app.modules.products.models import Product

# Safety cap for one export. Sale Radar fetches the whole verified catalogue.
MAX_CATALOG_PRODUCTS = 5000


def _first_category(categories: list[str] | None) -> str:
    if not categories:
        return ""
    return str(categories[0])[:80]


def _brand_payload(brand: Brand) -> dict[str, Any]:
    return {
        "brand_id": str(brand.id),
        "name": brand.name,
        "slug": brand.slug,
        "official_website": brand.official_url or "",
        "category": _first_category(brand.categories),
        "city": brand.city or "",
        "state": brand.region or "",
        # Coordinates stay empty unless the backend actually stores verified
        # ones. Sale Radar treats missing coordinates as "not on the map".
        "craft_heritage": "",
        "verified_by_unfound": True,
    }


def _product_payload(product: Product, brand: Brand) -> dict[str, Any]:
    return {
        "product_id": str(product.id),
        "brand_id": str(product.brand_id),
        "title": product.name,
        "category": (product.category or _first_category(brand.categories))[:80],
        "official_product_url": product.official_url or "",
        "official_image_url": product.image_url or "",
        "currency": (product.currency or "INR").upper()[:3],
        # The backend does not store merchant SKUs, so the field stays empty.
        "sku": "",
    }


async def build_verified_catalog(session: AsyncSession) -> dict[str, Any]:
    """Return published brands/products in the Sale Radar catalogue schema."""
    brands = (
        await session.execute(
            select(Brand)
            .where(
                Brand.publication_status == PublicationStatus.PUBLISHED.value,
                Brand.archived_at.is_(None),
            )
            .order_by(Brand.name)
        )
    ).scalars().all()
    brand_ids = [b.id for b in brands]

    products: list[Product] = []
    if brand_ids:
        products = (
            await session.execute(
                select(Product)
                .where(
                    Product.brand_id.in_(brand_ids),
                    Product.publication_status == PublicationStatus.PUBLISHED.value,
                    Product.official_url.is_not(None),
                    Product.archived_at.is_(None),
                )
                .order_by(Product.name)
                .limit(MAX_CATALOG_PRODUCTS + 1)
            )
        ).scalars().all()

    truncated = len(products) > MAX_CATALOG_PRODUCTS
    if truncated:
        products = products[:MAX_CATALOG_PRODUCTS]

    brand_by_id = {b.id: b for b in brands}
    return {
        "brands": [_brand_payload(b) for b in brands],
        "products": [_product_payload(p, brand_by_id[p.brand_id]) for p in products],
        "counts": {"brands": len(brands), "products": len(products)},
        "truncated": truncated,
    }
