from contextlib import asynccontextmanager
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from app.config import settings


@asynccontextmanager
async def checkpoint_store():
    url = settings().database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    async with await AsyncConnection.connect(
        url, autocommit=True, prepare_threshold=0, row_factory=dict_row, options="-c search_path=app,public"
    ) as conn:
        yield AsyncPostgresSaver(conn)


async def initialize():
    async with checkpoint_store() as saver:
        await saver.setup()
