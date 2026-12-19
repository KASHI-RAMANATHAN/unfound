from datetime import datetime, timezone
from math import ceil
from typing import List, Optional
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import get_settings
from app.core.enums import PublicationStatus
from app.modules.brands.models import Brand
from app.modules.events.models import Event
from app.modules.products.models import Product
from app.modules.products.quality import canonical_product_url
from app.modules.search.query_parser import parse_query
from app.modules.security.urls import safe_external_url_or_none, safe_image_reference_or_none
from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID

class SearchHit(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    entity_type: str
    id: UUID
    title: str
    slug: str
    subtitle: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    categories: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    price_minor: Optional[int] = None
    currency: Optional[str] = None
    image_url: Optional[str] = None
    image_permission_status: str = "unknown"
    score: float = 0.0
    brand_id: Optional[UUID] = None
    official_url: Optional[str] = Field(default=None, exclude=True)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    published_at: Optional[datetime] = Field(default=None, exclude=True)

class SearchResponse(BaseModel):
    query: str
    items: List[SearchHit]
    total: int
    page: int
    page_size: int
    pages: int
    personalised: bool = False
    parsed: dict = {}

# Jewellery and Makeup are excluded from every discovery/search surface at
# the query level (records stay in the catalogue). The fragrance house filed
# under "Jewellery & Accessories" by brand-level categorisation keeps its
# perfume titles; products are matched by title evidence, not the label.
EXCLUDED_DISCOVERY_BRAND_SLUGS = {"suhani-pittie", "ruby-s-organics"}
EXCLUDED_PRODUCT_CATEGORIES = {"Jewellery & Accessories", "Beauty & Skincare", "Beauty", "Makeup"}
_JEWELLERY_MAKEUP_TITLE_TERMS = (
    "earring", "necklace", "bracelet", "bangle", "pendant", "jhumka", "mangalsutra",
    "lipstick", "mascara", "concealer", "kajal", "eyeshadow", "bronzer", "highlighter",
)
_FRAGRANCE_HOUSE_SLUG = "olfa-originals"


def _clean_url(value):
    return safe_external_url_or_none(value)


def _clean_image(value):
    return safe_image_reference_or_none(value)


class SearchService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.settings = get_settings()

    def _freshness(self, published_at):
        if not published_at:
            return 0.3
        days = max(0.0, (datetime.now(timezone.utc) - (published_at if published_at.tzinfo else published_at.replace(tzinfo=timezone.utc))).total_seconds() / 86400)
        return max(0.0, min(1.0, 1.0 - days / 90.0))

    def _score(self, intent, taste, budget, evidence, freshness):
        s = self.settings
        return round(s.rank_intent_weight*intent + s.rank_taste_weight*taste + s.rank_budget_weight*budget + s.rank_evidence_weight*evidence + s.rank_freshness_weight*freshness, 4)

    @staticmethod
    def _text_filter(text: str, columns):
        """All words must appear in at least one searchable column."""
        tokens = [t for t in (text or "").split() if t]
        if not tokens:
            return None
        return and_(*[or_(*[c.ilike(f"%{t}%") for c in columns]) for t in tokens])

    @staticmethod
    def _group_filter(groups, columns):
        """AND across token groups, OR inside each group (synonyms/plurals).

        ``pant`` expands to [pant, pants, trouser, cargo, ...], so one
        search word matches every way the catalogue spells the intent.
        """
        clean = [[t for t in group if t] for group in (groups or []) if group]
        if not clean:
            return None
        return and_(*[
            or_(*[c.ilike(f"%{term}%") for term in group for c in columns])
            for group in clean
        ])

    @staticmethod
    def _title_intent(groups, *texts) -> float:
        """0.9 when a title/brand text contains any term of any group."""
        haystacks = " ".join(t for t in texts if t).lower()
        if not haystacks:
            return 0.5
        for group in groups or []:
            for term in group:
                term = (term or "").lower()
                if not term:
                    continue
                if term in haystacks:
                    # A word-boundary hit near the start ranks slightly higher
                    # than a substring buried inside another word.
                    return 1.0 if haystacks.startswith(term) or f" {term}" in haystacks else 0.9
        return 0.5

    @staticmethod
    def _category_terms(categories):
        terms = []
        for c in categories or []:
            for value in {c, c.replace("_", " ")}:
                if value and value not in terms:
                    terms.append(value)
        return terms

    async def search(self, q, *, page=1, page_size=20, entity_type=None, city=None, category=None, budget_max_minor=None, currency=None, sort="relevance", preferred_categories=None, preferred_styles=None, preferred_cities=None):
        pq = parse_query(q)
        if entity_type and entity_type not in pq.entity_types:
            pq.entity_types.append(entity_type)
        if city:
            pq.city = city
        if category and category not in pq.categories:
            pq.categories.append(category)
        if budget_max_minor is not None:
            pq.budget_max_minor = budget_max_minor
        page, page_size = max(1, page), min(max(1, page_size), 100)
        budget_currency = (currency or "INR").strip().upper()
        types = pq.entity_types or ["brand", "product", "event"]
        hits: List[SearchHit] = []

        if "brand" in types:
            filters = [
                Brand.publication_status == PublicationStatus.PUBLISHED.value,
                Brand.archived_at.is_(None),
                Brand.slug.notin_(EXCLUDED_DISCOVERY_BRAND_SLUGS),
            ]
            if pq.city:
                filters.append(func.lower(Brand.city) == pq.city.lower())
            if pq.categories:
                filters.append(or_(*[
                    func.array_to_string(Brand.categories, " ").ilike(f"%{c}%")
                    for c in self._category_terms(pq.categories)
                ]))
            text_filter = self._group_filter(pq.token_groups, [
                Brand.name, Brand.short_description, Brand.description,
                func.array_to_string(Brand.categories, " "),
                func.array_to_string(Brand.tags, " "),
                func.array_to_string(Brand.styles, " "),
            ])
            if text_filter is None:
                text_filter = self._text_filter(pq.free_text, [
                    Brand.name, Brand.short_description, Brand.description,
                    func.array_to_string(Brand.categories, " "),
                    func.array_to_string(Brand.tags, " "),
                    func.array_to_string(Brand.styles, " "),
                ])
            if text_filter is not None:
                filters.append(text_filter)
            rows = (await self.session.execute(select(Brand).where(and_(*filters)))).scalars().all()
            for b in rows:
                intent = self._title_intent(pq.token_groups, b.name, b.short_description)
                taste = 0.7 if preferred_categories and b.categories and set(preferred_categories) & set(b.categories) else 0.5
                score = self._score(intent, taste, 0.5, float(b.evidence_quality or 0.5), self._freshness(b.published_at))
                hits.append(SearchHit(
                    entity_type="brand", id=b.id, title=b.name, slug=b.slug,
                    subtitle=b.short_description, city=b.city, country=b.country,
                    categories=b.categories, tags=b.tags,
                    image_url=_clean_image(b.image_url),
                    image_permission_status=b.image_permission_status, score=score,
                    official_url=_clean_url(b.official_url), published_at=b.published_at,
                ))

        if "product" in types:
            filters = [
                Product.publication_status == PublicationStatus.PUBLISHED.value,
                Product.archived_at.is_(None),
                Brand.archived_at.is_(None),
                Brand.slug.notin_(EXCLUDED_DISCOVERY_BRAND_SLUGS),
                or_(
                    Product.category.notin_(EXCLUDED_PRODUCT_CATEGORIES),
                    and_(
                        Product.category == "Jewellery & Accessories",
                        Brand.slug == _FRAGRANCE_HOUSE_SLUG,
                    ),
                ),
                *[Product.name.notilike(f"%{term}%") for term in _JEWELLERY_MAKEUP_TITLE_TERMS],
            ]
            if pq.budget_max_minor is not None:
                # Budgets are currency-aware: unknown prices are excluded and
                # INR budgets never match USD rows.
                filters.append(Product.price_minor.isnot(None))
                filters.append(Product.price_minor <= pq.budget_max_minor)
                filters.append(func.upper(Product.currency) == budget_currency)
            if pq.categories:
                filters.append(or_(*[
                    func.lower(Product.category).ilike(f"%{c.lower()}%")
                    for c in self._category_terms(pq.categories)
                ]))
            # Products are also searchable by their brand's name, and the
            # hit's subtitle carries the brand name (not the coarse
            # brand-level category) so results attribute correctly.
            text_filter = self._group_filter(pq.token_groups, [
                Product.name, Product.description, Product.category,
                func.array_to_string(Product.tags, " "),
                func.array_to_string(Product.styles, " "),
                Brand.name,
            ])
            if text_filter is None:
                text_filter = self._text_filter(pq.free_text, [
                    Product.name, Product.description, Product.category,
                    func.array_to_string(Product.tags, " "),
                    func.array_to_string(Product.styles, " "),
                    Brand.name,
                ])
            if text_filter is not None:
                filters.append(text_filter)
            product_rows = (await self.session.execute(
                select(Product, Brand.name)
                .join(Brand, Product.brand_id == Brand.id)
                .where(and_(*filters))
            )).all()
            for p, brand_name in product_rows:
                intent = max(
                    self._title_intent(pq.token_groups, p.name),
                    self._title_intent(pq.token_groups, brand_name) * 0.95,
                )
                budget = 0.9 if pq.budget_max_minor and p.price_minor and p.price_minor <= pq.budget_max_minor else 0.5
                score = self._score(intent, 0.5, budget, 0.5, self._freshness(p.published_at))
                hits.append(SearchHit(
                    entity_type="product", id=p.id, title=p.name, slug=p.slug,
                    subtitle=brand_name, categories=[p.category] if p.category else None,
                    tags=p.tags, price_minor=p.price_minor, currency=p.currency,
                    image_url=_clean_image(p.image_url),
                    image_permission_status=p.image_permission_status, score=score,
                    brand_id=p.brand_id, official_url=_clean_url(p.official_url),
                    published_at=p.published_at,
                ))

        if "event" in types:
            filters = [
                Event.publication_status == PublicationStatus.PUBLISHED.value,
                Event.archived_at.is_(None),
                Event.is_cancelled.is_(False),
                Event.is_expired.is_(False),
            ]
            if pq.city:
                filters.append(func.lower(Event.city) == pq.city.lower())
            if pq.date_from:
                filters.append(Event.starts_at >= pq.date_from)
            if pq.date_to:
                filters.append(Event.starts_at <= pq.date_to)
            if pq.categories:
                filters.append(or_(*[
                    Event.category.ilike(f"%{c}%")
                    for c in self._category_terms(pq.categories)
                ]))
            text_filter = self._group_filter(pq.token_groups, [
                Event.title, Event.description, Event.organiser, Event.category,
                Event.city, func.array_to_string(Event.tags, " "),
            ])
            if text_filter is None:
                text_filter = self._text_filter(pq.free_text, [
                    Event.title, Event.description, Event.organiser, Event.category,
                    Event.city, func.array_to_string(Event.tags, " "),
                ])
            if text_filter is not None:
                filters.append(text_filter)
            rows = (await self.session.execute(select(Event).where(and_(*filters)))).scalars().all()
            for e in rows:
                intent = self._title_intent(pq.token_groups, e.title)
                score = self._score(intent, 0.5, 0.5, 0.5, self._freshness(e.published_at))
                hits.append(SearchHit(
                    entity_type="event", id=e.id, title=e.title, slug=e.slug,
                    subtitle=e.organiser, city=e.city, country=e.country, tags=e.tags,
                    score=score, starts_at=e.starts_at, ends_at=e.ends_at,
                    price_minor=e.price_minor, currency=e.currency,
                    image_url=_clean_image(e.image_url),
                    image_permission_status=e.image_permission_status,
                    official_url=_clean_url(e.ticket_url or e.source_url),
                    published_at=e.published_at,
                ))

        # Rank first, then remove duplicates so the best-scored copy survives.
        hits.sort(key=lambda h: h.score, reverse=True)
        deduped: List[SearchHit] = []
        seen: set[tuple[str, str, str]] = set()
        for h in hits:
            if h.entity_type == "product":
                identity = (h.entity_type, str(h.brand_id or ""), canonical_product_url(h.official_url) or str(h.id))
            elif h.entity_type == "brand":
                identity = (h.entity_type, "", h.slug.lower())
            else:
                identity = (h.entity_type, "", str(h.id))
            if identity in seen:
                continue
            seen.add(identity)
            deduped.append(h)

        if sort == "newest":
            deduped.sort(key=lambda h: h.published_at or h.starts_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        elif sort == "price_asc":
            deduped.sort(key=lambda h: (h.price_minor is None, h.currency or "", h.price_minor or 0))
        elif sort == "price_desc":
            deduped.sort(key=lambda h: (h.price_minor is None, h.currency or "", -(h.price_minor or 0)))

        # Diversify mixed-type feeds so one label cannot fill the page.
        # An explicit product-only search is a shopping intent (e.g.
        # "perfume" -> one fragrance house), so the cap does not apply.
        if types == ["product"]:
            diversified = deduped
        else:
            seen_brands: dict[str, int] = {}
            diversified = []
            for h in deduped:
                key = str(h.brand_id or h.id)
                n = seen_brands.get(key, 0)
                if n >= self.settings.rank_max_per_brand:
                    continue
                seen_brands[key] = n + 1
                diversified.append(h)
        total = len(diversified)
        page_hits = diversified[(page-1)*page_size: page*page_size]
        return SearchResponse(
            query=q, items=page_hits, total=total, page=page, page_size=page_size,
            pages=ceil(total/page_size) if total else 0,
            personalised=bool(preferred_categories or preferred_styles or preferred_cities),
            parsed={"free_text": pq.free_text, "token_groups": pq.token_groups, "categories": pq.categories, "styles": pq.styles, "city": pq.city, "budget_max_minor": pq.budget_max_minor, "currency": budget_currency if pq.budget_max_minor is not None else None, "entity_types": pq.entity_types, "sort": sort},
        )
