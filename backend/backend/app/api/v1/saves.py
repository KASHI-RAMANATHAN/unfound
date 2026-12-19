from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.modules.auth.deps import get_current_user
from app.modules.collections.service import SaveService
from app.modules.users.models import User

router = APIRouter(prefix="/saves", tags=["saves"])

class SaveIn(BaseModel):
    entity_type: str = Field(..., pattern="^(brand|product|event)$")
    entity_id: UUID
    note: Optional[str] = None

class SaveOut(BaseModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    note: Optional[str] = None
    class Config:
        from_attributes = True

@router.post("", response_model=SaveOut)
async def save_item(body: SaveIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return SaveOut.model_validate(await SaveService(db).save(user, body.entity_type, body.entity_id, body.note))

@router.delete("")
async def unsave_item(entity_type: str = Query(...), entity_id: UUID = Query(...), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return {"removed": await SaveService(db).unsave(user, entity_type, entity_id)}

@router.get("", response_model=List[SaveOut])
async def list_saves(entity_type: Optional[str] = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return [SaveOut.model_validate(r) for r in await SaveService(db).list_saves(user, entity_type)]
