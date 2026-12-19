from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.modules.auth.deps import get_current_user, get_current_user_optional
from app.modules.collections.service import CollectionService
from app.modules.users.models import User

router = APIRouter(prefix="/collections", tags=["collections"])

class CollectionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    slug: str = Field(..., min_length=1, max_length=220)
    description: Optional[str] = None
    visibility: str = "private"

class CollectionUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    description: Optional[str] = None
    visibility: Optional[str] = None

class ItemIn(BaseModel):
    entity_type: str
    entity_id: UUID
    note: Optional[str] = None
    position: Optional[int] = None

class ReorderIn(BaseModel):
    ordered_ids: List[UUID]

class ItemOut(BaseModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    position: int
    note: Optional[str] = None
    class Config:
        from_attributes = True

class CollectionOut(BaseModel):
    id: UUID
    owner_id: UUID
    title: str
    slug: str
    description: Optional[str] = None
    visibility: str
    share_slug: Optional[str] = None
    items: List[ItemOut] = []
    class Config:
        from_attributes = True

@router.post("", response_model=CollectionOut)
async def create_collection(body: CollectionCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return CollectionOut.model_validate(await CollectionService(db).create(user, title=body.title, slug=body.slug, description=body.description, visibility=body.visibility))

@router.get("/mine", response_model=List[CollectionOut])
async def list_mine(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return [CollectionOut.model_validate(r) for r in await CollectionService(db).list_mine(user)]

@router.get("/public", response_model=List[CollectionOut])
async def list_public(db: AsyncSession = Depends(get_db)):
    return [CollectionOut.model_validate(r) for r in await CollectionService(db).list_public()]

@router.get("/share/{share_slug}", response_model=CollectionOut)
async def get_shared(share_slug: str, db: AsyncSession = Depends(get_db)):
    return CollectionOut.model_validate(await CollectionService(db).get_public_by_share_slug(share_slug))

@router.get("/{collection_id}", response_model=CollectionOut)
async def get_collection(collection_id: UUID, user: Optional[User] = Depends(get_current_user_optional), db: AsyncSession = Depends(get_db)):
    return CollectionOut.model_validate(await CollectionService(db).get_for_viewer(collection_id, user))

@router.patch("/{collection_id}", response_model=CollectionOut)
async def update_collection(collection_id: UUID, body: CollectionUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return CollectionOut.model_validate(await CollectionService(db).update(user, collection_id, **body.model_dump(exclude_unset=True)))

@router.delete("/{collection_id}")
async def delete_collection(collection_id: UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await CollectionService(db).delete(user, collection_id)
    return {"deleted": True}

@router.post("/{collection_id}/items", response_model=ItemOut)
async def add_item(collection_id: UUID, body: ItemIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return ItemOut.model_validate(await CollectionService(db).add_item(user, collection_id, entity_type=body.entity_type, entity_id=body.entity_id, note=body.note, position=body.position))

@router.delete("/{collection_id}/items/{item_id}")
async def remove_item(collection_id: UUID, item_id: UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await CollectionService(db).remove_item(user, collection_id, item_id)
    return {"removed": True}

@router.put("/{collection_id}/reorder", response_model=CollectionOut)
async def reorder(collection_id: UUID, body: ReorderIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return CollectionOut.model_validate(await CollectionService(db).reorder_items(user, collection_id, body.ordered_ids))
