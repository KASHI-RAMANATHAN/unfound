"""DEVELOPMENT-ONLY fictional fixtures. Never use in production."""
import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from app.core.database import AsyncSessionLocal
from app.core.enums import PublicationStatus, UserRole
from app.modules.auth.security import hash_password
from app.modules.brands.models import Brand
from app.modules.events.models import Event
from app.modules.products.models import Product
from app.modules.sources.models import Source
from app.modules.users.models import User, UserPreference
import app.modules.models  # noqa

async def seed():
    async with AsyncSessionLocal() as session:
        admin = User(email="admin@unfound.local", display_name="Dev Admin", hashed_password=hash_password("adminpass1"), role=UserRole.ADMIN.value, email_verified=False)
        user = User(email="user@unfound.local", display_name="Dev User", hashed_password=hash_password("userpass1"), role=UserRole.USER.value, email_verified=False)
        session.add_all([admin, user])
        await session.flush()
        session.add(UserPreference(user_id=user.id, preferred_cities=["Bengaluru"], preferred_categories=["streetwear"]))

        src = Source(name="Example Brand Site", domain="example-indie.in", allows_indexing=True, requires_attribution=True, attribution_text="Courtesy example-indie.in", is_active=True)
        session.add(src)

        brand = Brand(id=uuid4(), name="Loom & Lane", slug="loom-and-lane", city="Bengaluru", country="IN", categories=["streetwear", "fashion"], tags=["handmade"], styles=["minimal"], short_description="FICTIONAL DEV: indie apparel label", official_url="https://example-indie.in", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc), evidence_quality=0.8)
        session.add(brand)
        await session.flush()
        session.add(Product(brand_id=brand.id, name="Canvas Tote", slug="canvas-tote", category="streetwear", price_minor=149900, currency="INR", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc)))

        starts = datetime.now(timezone.utc) + timedelta(days=14)
        session.add(Event(title="Indie Design Market", slug="indie-design-market-dev", organiser="Local Collective", category="flea_market", city="Chennai", country="IN", starts_at=starts, ends_at=starts + timedelta(hours=8), timezone="Asia/Kolkata", publication_status=PublicationStatus.PUBLISHED.value, published_at=datetime.now(timezone.utc), fingerprint="dev-fp-indie-chennai"))

        await session.commit()
        print("Seeded DEV fixtures: admin@unfound.local / adminpass1, user@unfound.local / userpass1")
        print("WARNING: fictional data for development only.")

if __name__ == "__main__":
    asyncio.run(seed())
