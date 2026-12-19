"""Service endpoints for the Intelligence Engine contract.

Sale Radar calls ``GET /api/v1/verified-catalog``; with a base URL of
``http://127.0.0.1:8000/api`` this matches the documented
``{UNFOUND_INTELLIGENCE_API_URL}/v1/verified-catalog`` path.
"""
from __future__ import annotations

import hmac
from typing import Optional

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, UnauthorizedError
from app.modules.intelligence.verified_catalog import build_verified_catalog

router = APIRouter(tags=["intelligence"])


def _check_service_token(authorization: Optional[str]) -> None:
    """Fail closed: export is unavailable until a service token is configured."""
    expected = (get_settings().intelligence_service_token or "").strip()
    if not expected:
        raise AppError(
            "Verified-catalog service token is not configured. Set INTELLIGENCE_SERVICE_TOKEN to enable this export.",
            code="service_token_not_configured",
            status_code=503,
        )
    presented = ""
    if authorization and authorization.lower().startswith("bearer "):
        presented = authorization[7:].strip()
    if not presented or not hmac.compare_digest(presented, expected):
        raise UnauthorizedError("Invalid or missing service token", code="invalid_service_token")


@router.get("/verified-catalog")
async def verified_catalog(
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Published, verified brands and products in Sale Radar's catalogue schema."""
    _check_service_token(authorization)
    return await build_verified_catalog(db)
