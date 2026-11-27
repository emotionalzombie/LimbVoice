import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings
from app.models import Base


def migrate(connection=None):
    options = {"target_metadata": Base.metadata}
    if connection is None:
        options.update(url=get_settings().database_url, literal_binds=True)
    else:
        options.update(connection=connection)
    context.configure(**options)
    with context.begin_transaction():
        context.run_migrations()


async def migrate_online():
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    migrate()
else:
    asyncio.run(migrate_online())
