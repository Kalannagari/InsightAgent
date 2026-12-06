import re
import json
from sqlalchemy import text
from app.db.session import engine


async def ranked(query, vector, filters, hybrid):
    prefix = "SELECT c.id::text ref_id,c.body passage,c.page,d.title label,'doc' type FROM app.chunks c JOIN app.documents d ON d.id=c.document_id WHERE true"
    params = {"vec": json.dumps(vector), "query": query}
    for key, col in {"document_id": "d.id::text", "strategy": "d.strategy", "source": "d.title"}.items():
        if key in filters:
            prefix += f" AND {col}=:{key}"
            params[key] = filters[key]
    if "state" in filters:
        if not re.fullmatch("[A-Z]{2}", str(filters["state"])):
            raise ValueError("State must be a two-letter code")
        prefix += " AND starts_with(c.body,:review_prefix)"
        params["review_prefix"] = "Customer review from " + filters["state"] + ":"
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
    return rankings
