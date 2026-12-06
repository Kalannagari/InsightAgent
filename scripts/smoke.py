"""Run inside the API container. Exercise the public endpoints and both tool transports."""

import asyncio
import json
import os
import httpx
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from app.config import settings
from app.db.session import engine
from app.tools.client import call


async def main():
    c = settings()
    key = {"X-API-Key": c.api_key}
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", headers=key, timeout=240) as http:
        for attempt in range(60):
            try:
                if (await http.get("/ready")).status_code == 200:
                    break
            except httpx.ConnectError:
                pass
            await asyncio.sleep(1)
        else:
            raise RuntimeError("API readiness timed out")
        assert (await http.get("/documents", headers={"X-API-Key": "invalid"})).status_code == 401
        original = c.use_mcp
        text_file = b"The test returns policy allows a refund within fourteen days of receipt."
        kwargs = dict(files={"file": ("Acceptance test policy.txt", text_file)})
        first = await http.post("/ingest", **kwargs)
        first.raise_for_status()
        second = await http.post("/ingest", **kwargs)
        assert (
            first.json()["document_id"] == second.json()["document_id"]
            and second.json()["status"] == "already_exists"
        )
        assert (await http.post("/ingest", files={"file": ("broken.pdf", b"broken")})).status_code == 400
        outputs = []
        try:
            for mode in [False, True]:
                c.use_mcp = mode
                passages = await call(
                    "search_documents",
                    query="refund policy",
                    filters={"source": "Acceptance test policy.txt"},
                )
                schema = await call("describe_schema", table="orders")
                query = await call("run_sql", sql="SELECT count(*) AS total_orders FROM shop.orders")
                assert len(passages) == 1 and schema and query["rows"][0][0] > 0
                outputs.append([passages, schema, query["rows"]])
            assert outputs[0] == outputs[1]
        finally:
            c.use_mcp = original
        try:
            async with engine(True).begin() as db:
                await db.execute(text("DELETE FROM shop.orders WHERE FALSE"))
        except DBAPIError:
            pass
        else:
            raise AssertionError("reader accepted a write")
        print(
            "Readiness, auth, idempotent ingestion, invalid PDF rollback, MCP parity, and read-only role passed."
        )
        if os.getenv("RUN_MODEL_TEST", "1") == "1":
            events = []
            async with http.stream(
                "POST",
                "/chat",
                headers={"Accept": "text/event-stream"},
                json={"question": "How many orders are in the orders table?"},
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("event: "):
                        events.append(line[7:])
                    elif events and events[-1] == "final" and line.startswith("data: "):
                        answer = json.loads(line[6:])
            assert "step" in events and "token" in events and events[-1] == "final", events
            assert any(c["type"] == "sql" and c["rows"] == outputs[0][2] for c in answer["citations"]), (
                answer
            )
            assert (await http.get("/conversations/" + answer["conversation_id"])).json()["messages"]
            doc = await http.post(
                "/chat",
                json={
                    "question": "According to the acceptance test returns policy, within how many days of receipt can a customer get a refund?"
                },
            )
            doc.raise_for_status()
            cited = doc.json()
            assert "fourteen" in cited["answer"] and any(
                c["type"] == "doc" and c["page"] == 1 for c in cited["citations"]
            ), cited
            print("Live Ollama SQL answer, citations, streaming and conversation persistence passed.")


if __name__ == "__main__":
    asyncio.run(main())
