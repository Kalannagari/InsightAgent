import asyncio
from functools import lru_cache
from app.config import settings
from app.llm.ollama_client import embed as ollama_embed


@lru_cache(maxsize=1)
def encoder(name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name)


async def embed(texts: list[str]) -> list[list[float]]:
    c = settings()
    if c.embedding_backend == "ollama":
        return await ollama_embed(texts)
    if c.embedding_backend != "sentence-transformers":
        raise ValueError("Unknown embedding backend")

    def encode():
        vectors = encoder(c.sentence_model).encode(texts, batch_size=64, normalize_embeddings=True)
        if vectors.shape[1] != 384:
            raise ValueError("The active index requires a 384-dimensional embedding model")
        return vectors.tolist()

    return await asyncio.to_thread(encode)
