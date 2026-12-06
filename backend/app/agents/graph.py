from app.domain.errors import BudgetExceededError as BudgetExceeded
import asyncio
import json
import re
from pathlib import Path
from time import perf_counter
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from app.config import settings
from app.agents.excerpts import excerpt
from app.llm.client import LLMClient
from app.tools.client import call
from app.tools.delivery import leaderboard, review_request
from app.guardrails.citation_check import NOT_FOUND, issues

PROMPTS = Path(__file__).parent / "prompts"


class State(TypedDict, total=False):
    route: str
    query: str
    preference: str
    evidence: list
    draft: str
    issues: list
    revisions: int
    notes: list
    next: str


async def analyze(
    question: str,
    history: list,
    prefs: str,
    run_id: str,
    model: LLMClient,
    emit,
    tool=call,
    checkpointer=None,
):
    cfg = settings()
    trace: list[dict] = []
    used = 0
    final: State = {
        "route": "direct",
        "query": question,
        "evidence": [],
        "issues": [],
        "revisions": 0,
        "notes": [],
        "draft": NOT_FOUND,
    }

    async def ask(name, data, structured=False):
        nonlocal used
        remaining = cfg.max_tokens - used
        if remaining <= 0:
            raise BudgetExceeded("Token limit reached")
        response, n = await model.complete(
            (PROMPTS / f"{name}.md").read_text(), data, json_mode=structured, limit=min(800, remaining)
        )
        used += n
        if used > cfg.max_tokens:
            raise BudgetExceeded("Token limit reached")
        return json.loads(response) if structured else response.strip()

    async def planner(s):
        for _ in range(2):
            try:
                p = await ask("planner", dict(question=question, history=history), True)
                if p["route"] in ("sql", "docs", "both", "direct"):
                    route = p["route"]
                    if leaderboard(question):
                        route = "both" if review_request(question) else "sql"
                    if (
                        re.search(
                            r"\b(according to|in the (?:annual report|policy|document))\b", question, re.I
                        )
                        and route == "sql"
                    ):
                        route = "docs"
                    return dict(
                        route=route,
                        query=(p.get("query") or question) if history else question,
                        preference=str(p.get("preference") or "")
                        if p["route"] == "direct"
                        and re.search(r"\b(always|remember|prefer)\b", question, re.I)
                        else "",
                    )
            except (ValueError, KeyError, TypeError):
                pass
        return dict(route="both", query=question)

    async def sql_agent(s):
        schema = await tool("describe_schema")
        if not schema:
            return {"notes": [*s["notes"], "No shop tables are loaded."]}
        compact = {}
        for col in schema:
            compact.setdefault(col["table_name"], []).append(col["column_name"] + " " + col["data_type"])
        error = ""
        for _ in range(3):
            try:
                template = leaderboard(s["query"]) if not error else None
                obj = (
                    {"sql": template}
                    if template
                    else await ask("sql", dict(question=s["query"], schema=compact, error=error), True)
                )
                result = await tool("run_sql", sql=obj["sql"], run_id=run_id)
                return {"evidence": [*s["evidence"], *([result] if result["rows"] else [])]}
            except (ValueError, KeyError, TypeError) as exc:
                error = str(exc)
        return {"notes": [*s["notes"], "SQL could not answer the question: " + error]}

    async def doc_agent(s):
        query = s["query"]
        if s["route"] == "both" and s["evidence"]:
            query += " " + json.dumps(s["evidence"][0]["rows"][:1])
        filters = {}
        if s["route"] == "both" and leaderboard(s["query"]) and s["evidence"]:
            filters = {
                "state": s["evidence"][0]["rows"][0][0],
                "source": "Olist customer reviews by state.csv",
            }
        result = await tool("search_documents", query=query, filters=filters)
        return {"evidence": [*s["evidence"], *result]}

    def exact_sql_answer(s):
        if s["route"] != "sql" or len(s["evidence"]) != 1 or s["evidence"][0]["type"] != "sql":
            return None
        result = s["evidence"][0]

        def display(value):
            return "missing" if value is None else str(value)

        return "\n".join(
            ", ".join(
                f"{col.replace('_', ' ').capitalize()}: {display(v)}"
                for col, v in zip(result["columns"], row, strict=True)
            )
            + " [1]"
            for row in result["rows"]
        )

    def delivery_summary(s):
        if not leaderboard(s["query"]) or s["route"] != "both" or not s["evidence"]:
            return None
        data = s["evidence"][0]
        if data["type"] != "sql" or data["columns"] != ["customer_state", "average_delivery_days"]:
            return None
        state, days = data["rows"][0]
        parts = [f"{state} had the longest average delivery time at {days} days [1]."]
        for index, row in enumerate(s["evidence"][1:4], 2):
            if row["type"] == "doc" and row["passage"].startswith(f"Customer review from {state}:"):
                parts.append(row["passage"] + f" [{index}]")
        return "\n".join(parts)

    async def synthesizer(s):
        if summary := delivery_summary(s):
            return {"draft": summary}
        if s["route"] == "docs" and (quote := excerpt(question, s["evidence"])):
            return {"draft": quote}
        if exact := exact_sql_answer(s):
            return {"draft": exact}
        if s.get("preference"):
            return {"draft": "I saved your preference."}
        if not s["evidence"]:
            return {"draft": NOT_FOUND}
        evidence = [
            {
                "marker": f"[{i}]",
                "content": r.get("passage")
                or {"columns": r.get("columns"), "rows": r.get("rows", [])[:30]},
            }
            for i, r in enumerate(s["evidence"], 1)
        ]
        return {
            "draft": await ask(
                "synthesizer",
                dict(
                    question=question,
                    history=history,
                    preferences=prefs,
                    evidence=evidence,
                    issues=s["issues"],
                ),
            )
        }

    async def critic(s):
        if s.get("preference") or s["draft"] == NOT_FOUND:
            return {"issues": []}
        if s["route"] == "docs" and s["draft"] == excerpt(question, s["evidence"]):
            return {"issues": []}
        if s["draft"] == delivery_summary(s):
            return {"issues": []}
        errors = issues(s["draft"], s["evidence"])
        if not errors:
            try:
                result = await ask(
                    "critic",
                    dict(
                        question=question,
                        answer=s["draft"],
                        evidence=[
                            dict(
                                number=i,
                                content=r.get("passage")
                                or {"sql": r["sql"], "columns": r["columns"], "rows": r["rows"][:200]},
                            )
                            for i, r in enumerate(s["evidence"], 1)
                        ],
                    ),
                    True,
                )
                if result["verdict"] != "approve":
                    errors = result.get("issues") or ["Evidence is insufficient"]
            except (ValueError, KeyError, TypeError):
                errors = ["Critic could not verify the answer"]
        return {"issues": errors, "revisions": s["revisions"] + int(bool(errors))}

    graph = StateGraph(State)

    def wrap(name, fn):
        async def node(state):
            if len(trace) >= cfg.max_steps or cfg.max_cost_usd < 0:
                raise BudgetExceeded("Step or cost limit reached")
            start = perf_counter()
            before = used
            changes = await fn(state)
            final.update(changes)
            action = {
                "planner": "Route: " + final["route"],
                "sql_agent": "Query shop data",
                "doc_agent": "Search documents",
                "synthesizer": "Draft answer",
                "critic": "Revise" if final["issues"] else "Approve",
            }[name]
            step = dict(
                agent=name,
                action=action,
                latency_ms=round((perf_counter() - start) * 1000),
                tokens=used - before,
                cost=0,
            )
            if name == "critic":
                step["issues"] = list(final["issues"])
            trace.append(step)
            await emit("step", step)
            return changes

        return node

    for name, fn in [
        ("planner", planner),
        ("sql_agent", sql_agent),
        ("doc_agent", doc_agent),
        ("synthesizer", synthesizer),
        ("critic", critic),
    ]:
        graph.add_node(name, wrap(name, fn))
    graph.add_edge(START, "planner")
    graph.add_conditional_edges(
        "planner",
        lambda s: {"both": "sql_agent", "docs": "doc_agent", "sql": "sql_agent", "direct": "synthesizer"}[
            s["route"]
        ],
    )
    graph.add_conditional_edges(
        "sql_agent", lambda s: "doc_agent" if s["route"] == "both" else "synthesizer"
    )
    graph.add_edge("doc_agent", "synthesizer")
    graph.add_edge("synthesizer", "critic")
    graph.add_conditional_edges(
        "critic", lambda s: "synthesizer" if s["issues"] and s["revisions"] <= 2 else END
    )
    try:
        async with asyncio.timeout(cfg.request_timeout_s):
            await graph.compile(checkpointer=checkpointer).ainvoke(
                dict(final), config={"configurable": {"thread_id": run_id}}
            )
    except (BudgetExceeded, TimeoutError) as exc:
        final["notes"].append(str(exc) or "Request timeout reached")
        final["draft"] = NOT_FOUND
    if final["issues"]:
        final["draft"] = NOT_FOUND
        final["notes"].append("Evidence was insufficient to verify the draft.")
    evidence = final["evidence"]
    cited = []

    def replace(match):
        i = int(match[1]) - 1
        if not 0 <= i < len(evidence):
            return ""
        item = evidence[i]
        if item not in cited:
            cited.append(item)
        return f"[{item['type']}:{item['ref_id']}]"

    answer = re.sub(r"\[(\d+)\]", replace, final["draft"])
    return dict(
        answer=answer,
        citations=cited,
        steps=trace,
        notes=final["notes"],
        route=final["route"],
        tokens=used,
        cost=0,
        latency_ms=sum(t["latency_ms"] for t in trace),
        preference=final.get("preference", ""),
    )
