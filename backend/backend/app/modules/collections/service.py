import secrets
from typing import List, Optional, Sequence
from uuid import UUID
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.enums import CollectionVisibility
from app.core.errors import ForbiddenError, NotFoundError
from app.modules.collections.models import Collection, CollectionItem, Save
from app.modules.users.models import User

class SaveService:
    def __init__(self, session: AsyncSession):
        self.session = session
    async def save(self, user, entity_type, entity_id, note=None):
        existing = (await self.session.execute(select(Save).where(Save.user_id == user.id, Save.entity_type == entity_type, Save.entity_id == entity_id))).scalar_one_or_none()
        if existing:
            if note is not None:
                existing.note = note
            return existing
        row = Save(user_id=user.id, entity_type=entity_type, entity_id=entity_id, note=note)
        self.session.add(row)
        await self.session.flush()
        return row
    async def unsave(self, user, entity_type, entity_id):
        r = await self.session.execute(delete(Save).where(Save.user_id == user.id, Save.entity_type == entity_type, Save.entity_id == entity_id))
        return (r.rowcount or 0) > 0
    async def list_saves(self, user, entity_type=None):
        q = select(Save).where(Save.user_id == user.id)
        if entity_type:
            q = q.where(Save.entity_type == entity_type)
        return (await self.session.execute(q.order_by(Save.created_at.desc()))).scalars().all()

class CollectionService:
    def __init__(self, session: AsyncSession):
        self.session = session
    async def _owned(self, user, collection_id):
        col = (await self.session.execute(select(Collection).options(selectinload(Collection.items)).where(Collection.id == collection_id))).scalar_one_or_none()
        if not col:
            raise NotFoundError("Collection not found")
        if col.owner_id != user.id:
            raise ForbiddenError("Not the collection owner")
        return col
    async def create(self, user, *, title, slug, description=None, visibility="private"):
        vis = visibility if visibility in ("public", "private") else "private"
        col = Collection(owner_id=user.id, title=title.strip()[:200], slug=slug.strip()[:220], description=description, visibility=vis, share_slug=secrets.token_urlsafe(12) if vis == "public" else None)
        self.session.add(col)
        await self.session.flush()
        return (await self.session.execute(select(Collection).options(selectinload(Collection.items)).where(Collection.id == col.id))).scalar_one()
    async def update(self, user, collection_id, **fields):
        col = await self._owned(user, collection_id)
        for k in ("title", "description", "slug"):
            if k in fields and fields[k] is not None:
                setattr(col, k, fields[k])
        if fields.get("visibility") in ("public", "private"):
            col.visibility = fields["visibility"]
            if col.visibility == "public" and not col.share_slug:
                col.share_slug = secrets.token_urlsafe(12)
            if col.visibility == "private":
                col.share_slug = None
        await self.session.flush()
        return await self._owned(user, collection_id)
    async def delete(self, user, collection_id):
        col = await self._owned(user, collection_id)
        await self.session.delete(col)
        await self.session.flush()
    async def list_mine(self, user):
        return (await self.session.execute(select(Collection).options(selectinload(Collection.items)).where(Collection.owner_id == user.id).order_by(Collection.updated_at.desc()))).scalars().all()
    async def list_public(self):
        return (await self.session.execute(select(Collection).options(selectinload(Collection.items)).where(Collection.visibility == "public").order_by(Collection.updated_at.desc()))).scalars().all()
    async def get_public_by_share_slug(self, share_slug):
        col = (await self.session.execute(select(Collection).options(selectinload(Collection.items)).where(Collection.share_slug == share_slug, Collection.visibility == "public"))).scalar_one_or_none()
        if not col:
            raise NotFoundError("Collection not found")
        return col
    async def get_for_viewer(self, collection_id, user):
        col = (await self.session.execute(select(Collection).options(selectinload(Collection.items)).where(Collection.id == collection_id))).scalar_one_or_none()
        if not col:
            raise NotFoundError("Collection not found")
        if col.visibility == "public":
            return col
        if user and col.owner_id == user.id:
            return col
        raise ForbiddenError("Private collection")
    async def add_item(self, user, collection_id, *, entity_type, entity_id, note=None, position=None):
        col = await self._owned(user, collection_id)
        if position is None:
            position = len(col.items)
        item = CollectionItem(collection_id=col.id, entity_type=entity_type, entity_id=entity_id, position=position, note=note)
        self.session.add(item)
        await self.session.flush()
        return item
    async def remove_item(self, user, collection_id, item_id):
        await self._owned(user, collection_id)
        item = (await self.session.execute(select(CollectionItem).where(CollectionItem.id == item_id, CollectionItem.collection_id == collection_id))).scalar_one_or_none()
        if not item:
            raise NotFoundError("Item not found")
        await self.session.delete(item)
        await self.session.flush()
    async def reorder_items(self, user, collection_id, ordered_ids):
        col = await self._owned(user, collection_id)
        by_id = {i.id: i for i in col.items}
        for pos, iid in enumerate(ordered_ids):
            if iid in by_id:
                by_id[iid].position = pos
        await self.session.flush()
        return await self._owned(user, collection_id)
