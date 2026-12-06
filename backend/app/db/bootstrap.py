"""Initialize an empty managed PostgreSQL database from a one-off administrator task."""

import asyncio
import os
from pathlib import Path
import asyncpg


async def bootstrap():
    db = await asyncpg.connect(
        host=os.environ["DB_HOST"],
        database="insight",
        user=os.environ["DB_ADMIN"],
        password=os.environ["DB_ADMIN_PASSWORD"],
        ssl="require",
    )
    try:
        async with db.transaction():
            await db.execute("SELECT pg_advisory_xact_lock(383112)")
            if await db.fetchval("SELECT to_regclass('app.documents') IS NOT NULL"):
                return
            await db.execute("CREATE EXTENSION IF NOT EXISTS vector")
            for role, key in [("app_rw", "APP_PASSWORD"), ("app_ro", "READER_PASSWORD")]:
                literal = await db.fetchval("SELECT quote_literal($1::text)", os.environ[key])
                await db.execute(f"CREATE ROLE {role} LOGIN PASSWORD {literal}")
            admin = await db.fetchval("SELECT quote_ident(current_user)")
            await db.execute(f"GRANT app_rw TO {admin}")
            await db.execute(
                "CREATE SCHEMA app AUTHORIZATION app_rw; CREATE SCHEMA shop; GRANT USAGE ON SCHEMA shop TO app_rw,app_ro; REVOKE CREATE ON SCHEMA public FROM PUBLIC; REVOKE TEMP ON DATABASE insight FROM PUBLIC; ALTER ROLE app_ro SET statement_timeout='5s'; ALTER ROLE app_ro SET default_transaction_read_only=on; ALTER DEFAULT PRIVILEGES IN SCHEMA shop GRANT SELECT ON TABLES TO app_ro,app_rw; SET LOCAL ROLE app_rw"
            )
            await db.execute(Path(__file__).with_name("schema.sql").read_text())
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(bootstrap())
