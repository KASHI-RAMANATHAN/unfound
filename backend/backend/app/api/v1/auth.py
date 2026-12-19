from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.modules.auth.deps import get_current_user
from app.modules.auth.service import AuthService
from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=120)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: UUID
    email: str
    display_name: str
    role: str
    email_verified: bool

class PreferencesIn(BaseModel):
    preferred_cities: Optional[List[str]] = None
    preferred_categories: Optional[List[str]] = None
    preferred_styles: Optional[List[str]] = None
    preferred_regions: Optional[List[str]] = None
    budget_max_minor: Optional[int] = Field(None, ge=0)
    locale: Optional[str] = None

class PreferencesOut(BaseModel):
    preferred_cities: Optional[List[str]] = None
    preferred_categories: Optional[List[str]] = None
    preferred_styles: Optional[List[str]] = None
    preferred_regions: Optional[List[str]] = None
    budget_max_minor: Optional[int] = None
    locale: str
    class Config:
        from_attributes = True

class MeOut(BaseModel):
    id: UUID
    email: str
    display_name: str
    role: str
    email_verified: bool
    class Config:
        from_attributes = True

@router.post("/register", response_model=TokenOut)
async def register(body: RegisterIn, request: Request, db: AsyncSession = Depends(get_db)):
    ip = request.client.host if request.client else None
    user, token = await AuthService(db).register(email=body.email, password=body.password, display_name=body.display_name, ip_address=ip)
    return TokenOut(access_token=token, user_id=user.id, email=user.email, display_name=user.display_name, role=user.role, email_verified=user.email_verified)

@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, request: Request, db: AsyncSession = Depends(get_db)):
    ip = request.client.host if request.client else None
    user, token = await AuthService(db).login(email=body.email, password=body.password, ip_address=ip)
    return TokenOut(access_token=token, user_id=user.id, email=user.email, display_name=user.display_name, role=user.role, email_verified=user.email_verified)

@router.post("/logout")
async def logout(request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ip = request.client.host if request.client else None
    await AuthService(db).logout(user, ip_address=ip)
    return {"status": "ok", "message": "Session invalidated. Earlier tokens no longer authorise requests."}

@router.get("/me", response_model=MeOut)
async def me(user: User = Depends(get_current_user)):
    return MeOut.model_validate(user)

@router.get("/preferences", response_model=PreferencesOut)
async def get_prefs(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return PreferencesOut.model_validate(await AuthService(db).get_preferences(user))

@router.put("/preferences", response_model=PreferencesOut)
async def put_prefs(body: PreferencesIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return PreferencesOut.model_validate(await AuthService(db).update_preferences(user, **body.model_dump(exclude_unset=True)))
