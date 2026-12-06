import json
import logging
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import httpx

logger = logging.getLogger("uvicorn.error")


async def export_trace(result: dict, request_id: str):
    logger.info(
        json.dumps(
            {
                "event": "agent_run",
                "request_id": request_id,
                "run_id": result["run_id"],
                "latency_ms": result["latency_ms"],
                "tokens": result["tokens"],
                "route": result["route"],
            }
        )
    )
    url = os.getenv("LANGFUSE_HOST")
    if not url or not os.getenv("LANGFUSE_SECRET_KEY"):
        return
    now = datetime.now(timezone.utc)
    start = now - timedelta(milliseconds=result["latency_ms"])
    trace = result["run_id"]

    def event(kind, body):
        return dict(id=str(uuid4()), timestamp=now.isoformat(), type=kind, body=body)

    batch = [
        event(
            "trace-create",
            {
                "id": trace,
                "name": "InsightAgent chat",
                "timestamp": start.isoformat(),
                "metadata": {"request_id": request_id},
                "sessionId": result["conversation_id"],
            },
        )
    ]
    for s in result["steps"]:
        end = start + timedelta(milliseconds=s["latency_ms"])
        batch.append(
            event(
                "span-create",
                {
                    "id": str(uuid4()),
                    "traceId": trace,
                    "name": s["agent"],
                    "startTime": start.isoformat(),
                    "endTime": end.isoformat(),
                    "metadata": s,
                },
            )
        )
        start = end
    try:
        async with httpx.AsyncClient(timeout=3) as http:
            r = await http.post(
                url.rstrip("/") + "/api/public/ingestion",
                auth=(os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"]),
                json={"batch": batch},
            )
            r.raise_for_status()
    except (httpx.HTTPError, KeyError):
        logger.warning("Trace export failed for %s", trace)
