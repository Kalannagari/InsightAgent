import asyncio
from functools import lru_cache


@lru_cache(maxsize=1)
def model(name: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(name)


async def rerank(query: str, passages: list[dict], model_name: str) -> list[dict]:
    if not passages:
        return []

    def score():
        scores = model(model_name).predict([(query, p["passage"]) for p in passages])
        return sorted(
            [dict(p, score=float(s)) for p, s in zip(passages, scores, strict=True)],
            key=lambda p: -p["score"],
        )

    return await asyncio.to_thread(score)
