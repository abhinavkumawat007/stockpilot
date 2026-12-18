from typing import Annotated
from uuid import UUID

from fastapi import Depends, Response
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.core.errors import PRIVATE_CACHE_CONTROL
from app.schemas.catalog import WorkspaceRead
from app.services.workspace import resolve_workspace

DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUserId = Annotated[UUID, Depends(get_current_user)]


def get_authenticated_workspace(subject: CurrentUserId, db: DatabaseSession) -> WorkspaceRead:
    return resolve_workspace(db, subject)


AuthenticatedWorkspace = Annotated[WorkspaceRead, Depends(get_authenticated_workspace)]


def private_cache_policy(response: Response) -> None:
    response.headers["Cache-Control"] = PRIVATE_CACHE_CONTROL
