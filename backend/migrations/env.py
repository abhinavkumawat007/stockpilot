from alembic import context
from sqlalchemy import create_engine

import app.models  # Register inventory models for Alembic.
from app.core.config import get_settings
from app.core.database import Base

target_metadata = Base.metadata


def run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    url = get_settings().database_url.get_secret_value()
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()
else:
    supplied_connection = context.config.attributes.get("connection")
    if supplied_connection is not None:
        run_migrations(supplied_connection)
    else:
        engine = create_engine(get_settings().database_url.get_secret_value())
        try:
            with engine.connect() as connection:
                run_migrations(connection)
        finally:
            engine.dispose()
