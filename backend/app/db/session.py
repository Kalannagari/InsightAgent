from functools import lru_cache
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine
from app.config import settings


@lru_cache
def engine(readonly: bool = False) -> AsyncEngine:
    config = settings()
    return create_async_engine(
        config.readonly_database_url if readonly else config.database_url, pool_pre_ping=True
    )
