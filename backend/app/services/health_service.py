import asyncio
from sqlalchemy import text
from app.db.session import engine
from app.llm.ollama_client import models_ready


async def check_ready():
    async with asyncio.timeout(10):
        for readonly in [False, True]:
            async with engine(readonly).connect() as db:
                await db.execute(text("SELECT 1"))
        await models_ready()
