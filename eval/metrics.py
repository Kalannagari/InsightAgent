import math


def retrieval(ranked: list, relevant: set, k: int = 5) -> dict:
    if not relevant:
        raise ValueError("A scored retrieval item needs relevance labels")
    hits = [i for i, r in enumerate(ranked[:k], 1) if r in relevant]
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return {
        "recall": len(set(ranked[:k]) & relevant) / len(relevant),
        "mrr": 1 / hits[0] if hits else 0,
        "ndcg": sum(1 / math.log2(i + 1) for i in hits) / ideal,
    }
