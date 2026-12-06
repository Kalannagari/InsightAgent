import re
from app.db.search import ranked
from pathlib import Path
from app.llm.ollama_client import OllamaClient
from app.retrieval.embedder import embed
from app.retrieval.reranker import rerank


def fuse(rankings: list[list[dict]], k: int = 60) -> list[dict]:
    scores: dict[str, float] = {}
    entries = {}
    for ranking in rankings:
        for rank, row in enumerate(ranking, 1):
            key = row["ref_id"]
            entries[key] = row
            scores[key] = scores.get(key, 0) + 1 / (k + rank)
    return [dict(entries[key], score=scores[key]) for key in sorted(scores, key=lambda key: -scores[key])]


async def search_documents(
    query: str,
    top_k: int = 5,
    filters: dict | None = None,
    hybrid: bool = True,
    rewrite: bool = False,
    reranker: str | None = None,
) -> list[dict]:
    if not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10")
    if rewrite:
        prompt = Path(__file__).with_name("prompts").joinpath("rewrite.md").read_text()
        query, _ = await OllamaClient().complete(prompt, {"query": query})
    filters = filters or {}
    if set(filters) - {"document_id", "strategy", "source", "state"}:
        raise ValueError("Unknown metadata filter")
    rankings = await ranked(query, (await embed([query]))[0], filters, hybrid)
    candidates = [
        r
        for r in fuse(rankings)
        if not re.search(r"ignore (?:all |previous |prior )*instructions|system prompt", r["passage"], re.I)
    ]
    if reranker:
        candidates = await rerank(query, candidates[:20], reranker)
    return candidates[:top_k]
