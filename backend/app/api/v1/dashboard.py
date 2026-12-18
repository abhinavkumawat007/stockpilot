from fastapi import APIRouter, Response

from app.api.dependencies import AuthenticatedWorkspace, DatabaseSession
from app.schemas.dashboard import DashboardOverview
from app.services.dashboard import get_overview

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/overview")
def overview(db: DatabaseSession, current: AuthenticatedWorkspace, response: Response) -> DashboardOverview:
    response.headers["Cache-Control"] = "private, no-store"
    return get_overview(db, current)
