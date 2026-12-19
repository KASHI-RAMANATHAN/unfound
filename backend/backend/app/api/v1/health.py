from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter()

class HealthResponse(BaseModel):
    status: str
    app: str
    env: str
    database: str

@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)):
    s = get_settings()
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unavailable"
    return HealthResponse(status="ok" if db_status == "ok" else "degraded", app=s.app_name, env=s.app_env, database=db_status)

@router.get("/health/live")
async def liveness():
    return {"status": "alive"}
