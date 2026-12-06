"""Independent synthetic regression corpus. Never used for reported business quality."""

import asyncio
import os
from uuid import NAMESPACE_URL, uuid5
import httpx
from app.config import settings
from app.retrieval.pipeline import search_documents

ITEMS = [
    ("Warranty", "A replacement blender has a two year warranty.", "replacement blender warranty"),
    ("Rail", "The rail freight depot opens at sunrise.", "rail freight depot"),
    ("Returns", "Returns require the original packing slip.", "packing slip for returns"),
    ("Payment", "Boleto payment processing takes three business days.", "boleto payment processing"),
    ("Packing", "Fragile glass requires padded packaging.", "fragile glass packaging"),
    ("Pickup", "Collection lockers require a six digit pickup code.", "collection locker pickup code"),
    ("Address", "Address corrections must arrive before dispatch.", "address corrections before dispatch"),
    ("Insurance", "Freight insurance covers transit damage.", "freight insurance transit damage"),
    ("Invoice", "A duplicate invoice is available by email.", "duplicate invoice email"),
    ("Support", "Weekend support handles urgent delivery inquiries.", "weekend support delivery inquiries"),
]


async def main():
    hits = 0
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000", headers={"X-API-Key": settings().api_key}, timeout=120
    ) as http:
        content = "\n".join(["review_comment_message", *[body for _, body, _ in ITEMS]])
        name = "Synthetic CI retrieval corpus.csv"
        response = await http.post("/ingest", files={"file": (name, content)})
        response.raise_for_status()
        doc = response.json()["document_id"]
        for i, (_, _, q) in enumerate(ITEMS):
            rows = await search_documents(q, filters={"document_id": doc})
            expected = str(uuid5(NAMESPACE_URL, f"{doc}/{i}"))
            hits += int(any(r["ref_id"] == expected for r in rows))
    recall = hits / len(ITEMS)
    print(f"Synthetic recall@5: {recall:.2f} ({hits}/{len(ITEMS)})")
    assert recall >= float(os.environ["SMOKE_MIN_RECALL"])


if __name__ == "__main__":
    asyncio.run(main())
