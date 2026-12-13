from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db

DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUserId = Annotated[UUID, Depends(get_current_user)]
