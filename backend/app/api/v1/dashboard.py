from fastapi import APIRouter, Depends

from app.api.dependencies import AuthenticatedWorkspace, DatabaseSession, private_cache_policy
from app.schemas.dashboard import DashboardOverview
from app.services.dashboard import get_overview

router = APIRouter(tags=["dashboard"], dependencies=[Depends(private_cache_policy)])


@router.get("/dashboard/overview")
def overview(db: DatabaseSession, current: AuthenticatedWorkspace) -> DashboardOverview:
    return get_overview(db, current)
