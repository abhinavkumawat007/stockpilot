from fastapi import APIRouter

from app.api.v1.catalog import router as catalog_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.movements import router as movements_router
from app.api.v1.purchasing import router as purchasing_router
from app.api.v1.system import router as system_router


router = APIRouter(prefix="/api/v1")
router.include_router(system_router)
router.include_router(catalog_router)
router.include_router(movements_router)
router.include_router(purchasing_router)
router.include_router(dashboard_router)
