from typing import Optional
from uuid import UUID
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.enums import UserRole
from app.core.errors import ForbiddenError, UnauthorizedError
from app.modules.auth.security import safe_token_payload
from app.modules.users.models import User

_bearer = HTTPBearer(auto_error=False)

async def get_current_user_optional(creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer), db: AsyncSession = Depends(get_db)) -> Optional[User]:
    if not creds or not creds.credentials:
        return None
    payload = safe_token_payload(creds.credentials)
    if not payload or "sub" not in payload:
        return None
    try:
        user_id = UUID(payload["sub"])
    except (ValueError, TypeError):
        return None
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        return None
    # A logged-out token carries an older token_version and is rejected.
    presented_version = payload.get("ver", 0)
    if int(user.token_version or 0) != int(presented_version or 0):
        return None
    return user

async def get_current_user(user: Optional[User] = Depends(get_current_user_optional)) -> User:
    if user is None:
        raise UnauthorizedError("Authentication required")
    return user

async def get_admin_user(user: User = Depends(get_current_user)) -> User:
    if user.role not in (UserRole.ADMIN.value, UserRole.MODERATOR.value):
        raise ForbiddenError("Admin access required")
    return user
