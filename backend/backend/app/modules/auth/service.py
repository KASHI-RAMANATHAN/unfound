from typing import Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.enums import AuditAction, UserRole
from app.core.errors import ConflictError, UnauthorizedError
from app.modules.analytics.models import AuditLog
from app.modules.auth.security import create_access_token, hash_password, verify_password
from app.modules.users.models import User, UserPreference

async def write_audit(session, *, action, actor_id=None, entity_type=None, entity_id=None, detail=None, ip_address=None, meta=None):
    session.add(AuditLog(actor_id=actor_id, action=action, entity_type=entity_type, entity_id=entity_id, detail=detail, ip_address=ip_address, meta=meta))

class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def register(self, *, email, password, display_name, ip_address=None):
        email_n = email.strip().lower()
        if (await self.session.execute(select(User).where(User.email == email_n))).scalar_one_or_none():
            raise ConflictError("Email already registered")
        if len(password) < 8:
            raise UnauthorizedError("Password must be at least 8 characters")
        user = User(email=email_n, display_name=display_name.strip()[:120], hashed_password=hash_password(password), role=UserRole.USER.value, email_verified=False)
        self.session.add(user)
        await self.session.flush()
        self.session.add(UserPreference(user_id=user.id))
        await write_audit(self.session, action=AuditAction.REGISTER.value, actor_id=user.id, entity_type="user", entity_id=user.id, ip_address=ip_address)
        return user, create_access_token(str(user.id), role=user.role, token_version=user.token_version)

    async def login(self, *, email, password, ip_address=None):
        email_n = email.strip().lower()
        user = (await self.session.execute(select(User).where(User.email == email_n))).scalar_one_or_none()
        if not user or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password")
        if not user.is_active:
            raise UnauthorizedError("Account disabled")
        await write_audit(self.session, action=AuditAction.LOGIN.value, actor_id=user.id, entity_type="user", entity_id=user.id, ip_address=ip_address)
        return user, create_access_token(str(user.id), role=user.role, token_version=user.token_version)

    async def logout(self, user: User, *, ip_address=None) -> int:
        """Invalidate every token issued to this user."""
        user.token_version = int(user.token_version or 0) + 1
        await write_audit(self.session, action=AuditAction.LOGOUT.value, actor_id=user.id, entity_type="user", entity_id=user.id, ip_address=ip_address)
        await self.session.flush()
        return user.token_version

    async def get_preferences(self, user: User) -> UserPreference:
        prefs = (await self.session.execute(select(UserPreference).where(UserPreference.user_id == user.id))).scalar_one_or_none()
        if not prefs:
            prefs = UserPreference(user_id=user.id)
            self.session.add(prefs)
            await self.session.flush()
        return prefs

    async def update_preferences(self, user: User, **fields) -> UserPreference:
        prefs = await self.get_preferences(user)
        for k, v in fields.items():
            if v is not None and hasattr(prefs, k):
                setattr(prefs, k, v)
        await self.session.flush()
        await self.session.refresh(prefs)
        return prefs
