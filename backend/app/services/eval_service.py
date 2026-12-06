import json
from pathlib import Path
from statistics import mean, median
from math import ceil
from time import perf_counter
from uuid import uuid4
from sqlalchemy import text
from app.db.session import engine
from app.retrieval.pipeline import search_documents
from app.services.chat_service import chat
from eval.metrics import retrieval
from app.llm.judge import judge
from app.llm.ollama_client import OllamaClient
from app.agents.single import analyze_single

ROOT = Path("eval")


async def read_eval(ident):
    async with engine().connect() as db:
        item = await db.scalar(text("SELECT detail FROM app.eval_runs WHERE id=:id"), {"id": ident})
        if item is None:
            raise LookupError("Evaluation not found")
        return item


async def run_eval(kind, config, owner):
    filename = {"retrieval": "retrieval_eval", "answer": "answer_eval", "agent": "agent_tasks"}[kind]
    items = [
        json.loads(s)
        for s in (ROOT / "datasets" / (filename + ".jsonl")).read_text().splitlines()
        if s.strip()
    ]
    verified = [r for r in items if r.get("status") == "verified"]
    records = []

    async def discard(e, d):
        pass

    for item in verified:
        start = perf_counter()
        if kind == "retrieval":
            passages = await search_documents(
                item["question"],
                5,
                config.get("filters"),
                config.get("hybrid", False),
                config.get("rewrite", False),
                config.get("reranker"),
            )
            output = [p["ref_id"] for p in passages]
            if item.get("type") == "unanswerable":
                scores = {"empty_retrieval": float(not output)}
            else:
                scores = retrieval(output, set(item["relevant_chunk_ids"]))
        else:
            output = (
                await analyze_single(item["question"], OllamaClient(), str(uuid4()))
                if config.get("mode") == "single"
                else await chat(item["question"], None, owner, discard)
            )
            if kind == "answer":
                facts = item["required_facts"]
                scores = (
                    {
                        "required_fact_recall": mean(
                            float(f.casefold() in output["answer"].casefold()) for f in facts
                        )
                    }
                    if facts
                    else {}
                )
                scores.update(await judge(item, output))
            else:
                actual = {s["agent"] for s in output["steps"] if s["agent"] in {"doc_agent", "sql_agent"}}
                scores = {
                    "tool_accuracy": float(actual == set(item["expected_tools"])),
                    "steps": len(output["steps"]),
                    "reference_match": float(
                        item["reference_answer"].casefold() in output["answer"].casefold()
                    ),
                }
        if kind != "retrieval":
            scores.update(tokens=output["tokens"], cost=output["cost"])
        records.append(
            dict(
                id=item["id"],
                output=output,
                scores=scores,
                latency_ms=round((perf_counter() - start) * 1000),
            )
        )
    metrics = {
        key: mean(r["scores"][key] for r in records if key in r["scores"])
        for key in sorted({k for r in records for k in r["scores"]})
    }
    if records:
        latencies = sorted(r["latency_ms"] for r in records)
        metrics.update(
            latency_p50_ms=median(latencies), latency_p95_ms=latencies[ceil(len(latencies) * 0.95) - 1]
        )
    ident = str(uuid4())
    result = dict(
        run_id=ident,
        kind=kind,
        config=config,
        status="completed" if verified else "awaiting_verified_items",
        verified=len(verified),
        metrics=metrics,
        items=records,
    )
    path = ROOT / "results" / f"{kind}_{ident}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    async with engine().begin() as db:
        await db.execute(
            text("INSERT INTO app.eval_runs VALUES (:id,CAST(:v AS jsonb))"),
            dict(id=ident, v=json.dumps(result)),
        )
    return {"run_id": ident}
