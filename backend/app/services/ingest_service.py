import hashlib
import json
from uuid import uuid5, NAMESPACE_URL
from sqlalchemy import text
from app.db.session import engine
from app.retrieval.loaders import pages, chunks
from app.retrieval.embedder import embed
from app.config import settings


async def documents() -> list[dict]:
    async with engine().connect() as db:
        rows = await db.execute(
            text(
                "SELECT d.id::text document_id,title,strategy,count(c.id) chunks,'ready' status FROM app.documents d LEFT JOIN app.chunks c ON c.document_id=d.id GROUP BY d.id ORDER BY d.created_at DESC"
            )
        )
        return [dict(r) for r in rows.mappings()]


async def ingest(name: str, raw: bytes, strategy: str) -> dict:
    digest = hashlib.sha256(raw).hexdigest()
    ident = str(uuid5(NAMESPACE_URL, digest))
    async with engine().begin() as db:
        inserted = await db.scalar(
            text(
                "INSERT INTO app.documents(id,title,file_hash,strategy) VALUES (:id,:name,:digest,:strategy) ON CONFLICT(file_hash) DO NOTHING RETURNING id"
            ),
            dict(id=ident, name=name, digest=digest, strategy=strategy),
        )
        if not inserted:
            count = await db.scalar(
                text("SELECT count(*) FROM app.chunks WHERE document_id=:id"), {"id": ident}
            )
            return dict(document_id=ident, chunks=count, status="already_exists")
        entries = [
            (page, chunk)
            for page, body in pages(name, raw)
            for chunk in chunks(body, strategy, settings().chunk_words, settings().chunk_overlap)
        ]
        if not entries:
            raise ValueError("Document has no readable text")
        for i in range(0, len(entries), 64):
            batch = entries[i : i + 64]
            vectors = await embed([chunk for _, chunk in batch])
            rows = [
                dict(
                    id=str(uuid5(NAMESPACE_URL, f"{ident}/{i + j}")),
                    doc=ident,
                    ord=i + j,
                    page=p,
                    body=body,
                    vec=json.dumps(v),
                )
                for j, ((p, body), v) in enumerate(zip(batch, vectors, strict=True))
            ]
            await db.execute(
                text(
                    "INSERT INTO app.chunks VALUES (:id,:doc,:ord,:page,:body,CAST(:vec AS vector),DEFAULT)"
                ),
                rows,
            )
    return dict(document_id=ident, chunks=len(entries), status="ready")
