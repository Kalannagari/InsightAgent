import asyncio
from alembic import context
from app.db.session import engine


def migrate(connection):
    context.configure(connection=connection, version_table_schema="app")
    with context.begin_transaction():
        context.run_migrations()


async def main():
    async with engine().connect() as db:
        await db.run_sync(migrate)
    await engine().dispose()


asyncio.run(main())
