from fastapi import APIRouter
from app.api.v1 import admin, admin_intelligence, auth, catalogue, collections, health, images, intelligence, sale_radar, saves, submissions

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router)
api_router.include_router(catalogue.router)
api_router.include_router(saves.router)
api_router.include_router(collections.router)
api_router.include_router(submissions.router)
api_router.include_router(admin.router)
api_router.include_router(admin_intelligence.router)
api_router.include_router(images.router)
api_router.include_router(images.admin_router)
api_router.include_router(intelligence.router)
api_router.include_router(sale_radar.router)
