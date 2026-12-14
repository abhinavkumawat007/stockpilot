from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Workspace
from app.schemas.catalog import WorkspaceRead


def resolve_workspace(db: Session, subject: UUID, *, commit: bool = True) -> WorkspaceRead:
    owned_workspace = select(Workspace).where(Workspace.owner_subject == subject)
    existing = db.scalar(owned_workspace)
    if existing is not None:
        return WorkspaceRead.model_validate(existing)

    created = db.scalar(
        insert(Workspace)
        .values(owner_subject=subject)
        .on_conflict_do_nothing(constraint="uq_workspaces_owner_subject")
        .returning(Workspace)
    )
    if created is None:
        # At Read Committed a new statement sees the concurrent winner's committed row.
        return WorkspaceRead.model_validate(db.scalars(owned_workspace).one())

    result = WorkspaceRead.model_validate(created)
    if commit:
        db.commit()
    return result
