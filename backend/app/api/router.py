from fastapi import APIRouter

from app.api.routes import health, properties, cities

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
api_router.include_router(properties.router, tags=["properties"])
api_router.include_router(cities.router, prefix="/cities", tags=["cities"])
