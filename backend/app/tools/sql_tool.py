import json
from uuid import uuid4
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.db.session import engine
from app.guardrails.sql_validator import validate


async def describe_schema(table: str | None = None) -> list[dict]:
    async with engine(True).connect() as db:
        rows = await db.execute(
            text(
                "SELECT table_name,column_name,data_type FROM information_schema.columns WHERE table_schema='shop' ORDER BY table_name,ordinal_position"
            )
        )
        return [dict(row) for row in rows.mappings() if table is None or row["table_name"] == table]


async def run_sql(sql: str, run_id: str | None = None) -> dict:
    ident = str(uuid4())
    executed = sql
    result = {}
    error = None
    try:
        executed = validate(sql)
        async with engine(True).begin() as db:
            await db.execute(text("SET TRANSACTION READ ONLY"))
            await db.execute(text("SET LOCAL search_path=pg_catalog,shop"))
            cursor = await db.exec_driver_sql(executed)
            rows = [list(row) for row in cursor]
            result = json.loads(
                json.dumps(
                    dict(
                        type="sql",
                        ref_id=ident,
                        label="Query results",
                        sql=executed,
                        columns=list(cursor.keys()),
                        rows=rows,
                        row_count=len(rows),
                    ),
                    default=str,
                )
            )
    except (SQLAlchemyError, ValueError) as exc:
        error = str(getattr(exc, "orig", exc)).splitlines()[0][:300]
    async with engine().begin() as db:
        await db.execute(
            text("INSERT INTO app.sql_queries VALUES (:id,:run,:sql,CAST(:result AS jsonb),:error,now())"),
            dict(id=ident, run=run_id, sql=executed, result=json.dumps(result), error=error),
        )
    if error:
        raise ValueError(error)
    return result
