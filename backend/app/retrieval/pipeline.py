import json
import re
from sqlalchemy import text
from app.db.session import engine
from pathlib import Path
from app.llm.ollama_client import embed, OllamaClient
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
    if set(filters) - {"document_id", "strategy", "source"}:
        raise ValueError("Unknown metadata filter")
    prefix = "SELECT c.id::text ref_id,c.body passage,c.page,d.title label,'doc' type FROM app.chunks c JOIN app.documents d ON d.id=c.document_id WHERE true"
    params = {"vec": json.dumps((await embed([query]))[0]), "query": query}
    for key, col in {"document_id": "d.id::text", "strategy": "d.strategy", "source": "d.title"}.items():
        if key in filters:
            prefix += f" AND {col}=:{key}"
            params[key] = filters[key]
    async with engine().connect() as db:
        vector = await db.execute(
            text(prefix + " ORDER BY c.embedding <=> CAST(:vec AS vector),c.id LIMIT 20"), params
        )
        rankings = [[dict(r) for r in vector.mappings()]]
        if hybrid:
            keyword = await db.execute(
                text(
                    prefix
                    + " AND c.tsv @@ plainto_tsquery('simple',:query) ORDER BY ts_rank_cd(c.tsv,plainto_tsquery('simple',:query)) DESC,c.id LIMIT 20"
                ),
                params,
            )
            rankings.append([dict(r) for r in keyword.mappings()])
    candidates = [
        r
        for r in fuse(rankings)
        if not re.search(r"ignore (?:all |previous |prior )*instructions|system prompt", r["passage"], re.I)
    ]
    if reranker:
        candidates = await rerank(query, candidates[:20], reranker)
    return candidates[:top_k]
