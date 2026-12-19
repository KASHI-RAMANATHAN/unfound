"""Public catalogue + search endpoints."""
import re
from math import ceil
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.enums import PublicationStatus
from app.core.errors import AppError, NotFoundError
from app.modules.brands.models import Brand
from app.modules.events.models import Event
from app.modules.products.discovery import compute_category_counts
from app.modules.products.models import Product
from app.modules.search.service import SearchResponse, SearchService
from app.modules.security.urls import safe_external_url_or_none, safe_image_reference_or_none

router = APIRouter(tags=["catalogue"])

_CURRENCY_RE = re.compile(r"^[A-Za-z]{3}$")


def _clean_external(value):
    return safe_external_url_or_none(value)


def _clean_image(value):
    return safe_image_reference_or_none(value)


class BrandOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    domain: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None
    country: str
    categories: Optional[list] = None
    tags: Optional[list] = None
    styles: Optional[list] = None
    short_description: Optional[str] = None
    description: Optional[str] = None
    publication_status: str
    official_url: Optional[str] = None
    image_url: Optional[str] = None
    image_permission_status: str = "unknown"
    editorial_score: Optional[float] = None
    evidence_quality: Optional[float] = None
    last_checked_at: Optional[datetime] = None
    published_at: Optional[datetime] = None

    @field_validator("official_url", mode="before")
    @classmethod
    def _safe_official_url(cls, value):
        return _clean_external(value)

    @field_validator("image_url", mode="before")
    @classmethod
    def _safe_image_url(cls, value):
        return _clean_image(value)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    brand_id: UUID
    name: str
    slug: str
    category: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list] = None
    styles: Optional[list] = None
    price_minor: Optional[int] = None
    currency: str
    availability: str = "unknown"
    official_url: Optional[str] = None
    image_url: Optional[str] = None
    image_permission_status: str = "unknown"
    publication_status: str
    last_checked_at: Optional[datetime] = None
    published_at: Optional[datetime] = None

    @field_validator("official_url", mode="before")
    @classmethod
    def _safe_official_url(cls, value):
        return _clean_external(value)

    @field_validator("image_url", mode="before")
    @classmethod
    def _safe_image_url(cls, value):
        return _clean_image(value)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    slug: str
    description: Optional[str] = None
    organiser: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[list] = None
    venue: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None
    country: str
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    timezone: str
    price_minor: Optional[int] = None
    currency: str = "INR"
    ticket_url: Optional[str] = None
    source_url: Optional[str] = None
    source_attribution: Optional[str] = None
    image_url: Optional[str] = None
    image_permission_status: str = "unknown"
    is_cancelled: bool
    is_expired: bool
    publication_status: str
    last_checked_at: Optional[datetime] = None
    published_at: Optional[datetime] = None

    @field_validator("ticket_url", "source_url", mode="before")
    @classmethod
    def _safe_external_urls(cls, value):
        return _clean_external(value)

    @field_validator("image_url", mode="before")
    @classmethod
    def _safe_image_url(cls, value):
        return _clean_image(value)


class Page(BaseModel):
    items: list
    total: int
    page: int
    page_size: int
    pages: int


@router.get("/brands", response_model=Page)
async def list_brands(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), city: Optional[str] = None, category: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    filters = [Brand.publication_status == PublicationStatus.PUBLISHED.value, Brand.archived_at.is_(None)]
    if city:
        filters.append(func.lower(Brand.city) == city.lower())
    if category:
        filters.append(Brand.categories.any(category))
    total = (await db.execute(select(func.count()).select_from(Brand).where(*filters))).scalar_one()
    rows = (await db.execute(select(Brand).where(*filters).order_by(Brand.name).offset((page-1)*page_size).limit(page_size))).scalars().all()
    return Page(items=[BrandOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size, pages=ceil(total/page_size) if total else 0)

@router.get("/brands/{slug}", response_model=BrandOut)
async def get_brand(slug: str, db: AsyncSession = Depends(get_db)):
    b = (await db.execute(select(Brand).where(Brand.slug == slug))).scalar_one_or_none()
    if not b or b.publication_status != PublicationStatus.PUBLISHED.value:
        raise NotFoundError("Brand not found")
    return BrandOut.model_validate(b)


@router.get("/brands/id/{brand_id}", response_model=BrandOut)
async def get_brand_by_id(brand_id: UUID, db: AsyncSession = Depends(get_db)):
    b = (await db.execute(select(Brand).where(Brand.id == brand_id))).scalar_one_or_none()
    if not b or b.publication_status != PublicationStatus.PUBLISHED.value:
        raise NotFoundError("Brand not found")
    return BrandOut.model_validate(b)

@router.get("/brands/{slug}/products", response_model=Page)
async def brand_products(slug: str, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: AsyncSession = Depends(get_db)):
    b = (await db.execute(select(Brand).where(Brand.slug == slug))).scalar_one_or_none()
    if not b or b.publication_status != PublicationStatus.PUBLISHED.value:
        raise NotFoundError("Brand not found")
    filters = [Product.publication_status == PublicationStatus.PUBLISHED.value, Product.archived_at.is_(None), Product.brand_id == b.id]
    total = (await db.execute(select(func.count()).select_from(Product).where(*filters))).scalar_one()
    rows = (await db.execute(select(Product).where(*filters).order_by(Product.name).offset((page-1)*page_size).limit(page_size))).scalars().all()
    return Page(items=[ProductOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size, pages=ceil(total/page_size) if total else 0)

@router.get("/products", response_model=Page)
async def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    brand_id: Optional[UUID] = None,
    category: Optional[str] = None,
    currency: Optional[str] = None,
    price_min_minor: Optional[int] = Query(None, ge=0),
    price_max_minor: Optional[int] = Query(None, ge=0),
    sort: str = Query("name", pattern="^(name|price_asc|price_desc|newest)$"),
    db: AsyncSession = Depends(get_db),
):
    """Published products with full-catalogue filtering, sorting and pagination.

    Price filters only compare prices inside one currency. When a budget filter
    is supplied without an explicit currency, it applies to INR rows only and
    excludes unknown prices, so USD and INR are never compared directly.
    """
    if currency is not None:
        currency = currency.strip().upper()
        if not _CURRENCY_RE.match(currency):
            raise AppError("currency must be a three-letter code such as INR or USD", code="validation_error", status_code=422)
    if price_min_minor is not None and price_max_minor is not None and price_min_minor > price_max_minor:
        raise AppError("price_min_minor must not be greater than price_max_minor", code="validation_error", status_code=422)

    filters = [Product.publication_status == PublicationStatus.PUBLISHED.value, Product.archived_at.is_(None)]
    if brand_id:
        filters.append(Product.brand_id == brand_id)
    if category:
        filters.append(func.lower(Product.category) == category.lower())
    if price_min_minor is not None or price_max_minor is not None:
        # Unknown prices never match a budget filter.
        filters.append(Product.price_minor.isnot(None))
        filters.append(Product.currency == (currency or "INR"))
        if price_min_minor is not None:
            filters.append(Product.price_minor >= price_min_minor)
        if price_max_minor is not None:
            filters.append(Product.price_minor <= price_max_minor)
    elif currency:
        filters.append(Product.currency == currency)

    total = (await db.execute(select(func.count()).select_from(Product).where(*filters))).scalar_one()
    if sort == "price_asc":
        order = [Product.price_minor.is_(None).asc(), Product.currency.asc(), Product.price_minor.asc(), Product.name.asc()]
    elif sort == "price_desc":
        order = [Product.price_minor.is_(None).asc(), Product.currency.asc(), Product.price_minor.desc(), Product.name.asc()]
    elif sort == "newest":
        order = [Product.published_at.desc().nullslast(), Product.name.asc()]
    else:
        order = [Product.name.asc()]
    rows = (await db.execute(select(Product).where(*filters).order_by(*order).offset((page-1)*page_size).limit(page_size))).scalars().all()
    return Page(items=[ProductOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size, pages=ceil(total/page_size) if total else 0)

@router.get("/products/{product_id}", response_model=ProductOut)
async def get_product(product_id: UUID, db: AsyncSession = Depends(get_db)):
    p = (await db.execute(select(Product).where(Product.id == product_id))).scalar_one_or_none()
    if not p or p.publication_status != PublicationStatus.PUBLISHED.value or p.archived_at is not None:
        raise NotFoundError("Product not found")
    return ProductOut.model_validate(p)

@router.get("/category-counts")
async def category_counts(db: AsyncSession = Depends(get_db)):
    """Full-catalogue brand/product counts for each discovery shelf."""
    return await compute_category_counts(db)

@router.get("/events", response_model=Page)
async def list_events(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), city: Optional[str] = None, category: Optional[str] = None, date_from: Optional[datetime] = None, date_to: Optional[datetime] = None, include_expired: bool = False, db: AsyncSession = Depends(get_db)):
    filters = [Event.publication_status == PublicationStatus.PUBLISHED.value, Event.is_cancelled.is_(False)]
    if not include_expired:
        filters.append(Event.is_expired.is_(False))
    if city:
        filters.append(func.lower(Event.city) == city.lower())
    if category:
        filters.append(func.lower(Event.category) == category.lower())
    if date_from:
        filters.append(Event.starts_at >= date_from)
    if date_to:
        filters.append(Event.starts_at <= date_to)
    total = (await db.execute(select(func.count()).select_from(Event).where(and_(*filters)))).scalar_one()
    rows = (await db.execute(select(Event).where(and_(*filters)).order_by(Event.starts_at.asc().nullslast()).offset((page-1)*page_size).limit(page_size))).scalars().all()
    return Page(items=[EventOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size, pages=ceil(total/page_size) if total else 0)

@router.get("/events/{slug}", response_model=EventOut)
async def get_event(slug: str, db: AsyncSession = Depends(get_db)):
    e = (await db.execute(select(Event).where(Event.slug == slug))).scalar_one_or_none()
    if not e or e.publication_status != PublicationStatus.PUBLISHED.value:
        raise NotFoundError("Event not found")
    return EventOut.model_validate(e)


@router.get("/events/id/{event_id}", response_model=EventOut)
async def get_event_by_id(event_id: UUID, db: AsyncSession = Depends(get_db)):
    e = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not e or e.publication_status != PublicationStatus.PUBLISHED.value:
        raise NotFoundError("Event not found")
    return EventOut.model_validate(e)

@router.get("/search", response_model=SearchResponse)
async def search(q: str = Query(""), page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), entity_type: Optional[str] = None, city: Optional[str] = None, category: Optional[str] = None, budget_max_minor: Optional[int] = None, currency: Optional[str] = None, sort: str = Query("relevance", pattern="^(relevance|newest|price_asc|price_desc)$"), preferred_categories: Optional[List[str]] = Query(None), preferred_styles: Optional[List[str]] = Query(None), preferred_cities: Optional[List[str]] = Query(None), db: AsyncSession = Depends(get_db)):
    return await SearchService(db).search(q, page=page, page_size=page_size, entity_type=entity_type, city=city, category=category, budget_max_minor=budget_max_minor, currency=currency, sort=sort, preferred_categories=preferred_categories, preferred_styles=preferred_styles, preferred_cities=preferred_cities)

@router.get("/discover", response_model=SearchResponse)
async def discover(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), city: Optional[str] = None, category: Optional[str] = None, preferred_categories: Optional[List[str]] = Query(None), preferred_styles: Optional[List[str]] = Query(None), preferred_cities: Optional[List[str]] = Query(None), db: AsyncSession = Depends(get_db)):
    parts = []
    if category:
        parts.append(category)
    if city:
        parts.append(f"in {city}")
    return await SearchService(db).search(" ".join(parts), page=page, page_size=page_size, city=city, category=category, preferred_categories=preferred_categories, preferred_styles=preferred_styles, preferred_cities=preferred_cities)
