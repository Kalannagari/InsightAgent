import asyncio
import json
import re
from pathlib import Path
from time import perf_counter
from app.config import settings
from app.guardrails.citation_check import issues, NOT_FOUND
from app.tools.client import call


async def analyze_single(question, model, run_id):
    cfg = settings()
    evidence = []
    steps = []
    observations = []
    tokens = 0
    answer = NOT_FOUND
    notes = []
    prompt = (Path(__file__).parent / "prompts" / "single.md").read_text()
    try:
        async with asyncio.timeout(cfg.request_timeout_s):
            for _ in range(cfg.max_steps):
                remaining = cfg.max_tokens - tokens
                if remaining <= 0:
                    break
                start = perf_counter()
                raw, n = await model.complete(
                    prompt,
                    dict(question=question, observations=observations, evidence=evidence),
                    json_mode=True,
                    limit=min(800, remaining),
                )
                tokens += n
                if tokens > cfg.max_tokens:
                    notes.append("Token limit reached")
                    break
                obj = json.loads(raw)
                tool = obj.get("tool")
                arg = obj.get("argument", "")
                if tool == "finish":
                    answer = arg if not issues(arg, evidence) else NOT_FOUND
                elif tool == "describe_schema":
                    observations.append(await call(tool, table=arg or None))
                elif tool == "run_sql":
                    try:
                        r = await call(tool, sql=arg, run_id=run_id)
                        if r["rows"]:
                            evidence.append(r)
                    except ValueError as exc:
                        observations.append(str(exc))
                elif tool == "search_documents":
                    evidence.extend(await call(tool, query=arg))
                else:
                    observations.append("Unknown tool")
                steps.append(
                    dict(
                        agent={"search_documents": "doc_agent", "run_sql": "sql_agent"}.get(
                            tool, "single_agent"
                        ),
                        action=tool,
                        tokens=n,
                        cost=0,
                        latency_ms=round((perf_counter() - start) * 1000),
                    )
                )
                if tool == "finish":
                    break
            else:
                notes.append("Step limit reached")
    except (TimeoutError, ValueError, TypeError, AttributeError):
        notes.append("Single agent could not complete the request")
    cited = []

    def resolve(match):
        item = evidence[int(match[1]) - 1]
        if item not in cited:
            cited.append(item)
        return f"[{item['type']}:{item['ref_id']}]"

    return dict(
        answer=re.sub(r"\[(\d+)\]", resolve, answer),
        citations=cited,
        steps=steps,
        notes=notes,
        tokens=tokens,
        cost=0,
        latency_ms=sum(s["latency_ms"] for s in steps),
    )
