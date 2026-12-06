import json
from sqlalchemy import text
from app.db.session import engine


async def conversation(ident: str, owner: str) -> dict:
    async with engine().connect() as db:
        exists = await db.scalar(
            text("SELECT id FROM app.conversations WHERE id=:id AND owner=:owner"),
            dict(id=ident, owner=owner),
        )
        if not exists:
            raise LookupError("Conversation not found")
        messages = await db.execute(
            text("SELECT role,content FROM app.messages WHERE conversation_id=:id ORDER BY id"),
            {"id": ident},
        )
        runs = await db.execute(
            text(
                "SELECT id::text,question,result FROM app.agent_runs WHERE conversation_id=:id ORDER BY created_at"
            ),
            {"id": ident},
        )
        return dict(
            messages=[dict(r) for r in messages.mappings()], runs=[dict(r) for r in runs.mappings()]
        )


async def preferences(owner: str, value: str | None = None, delete: bool = False) -> str:
    async with engine().begin() as db:
        if delete:
            await db.execute(text("DELETE FROM app.user_preferences WHERE owner=:owner"), {"owner": owner})
        elif value:
            await db.execute(
                text(
                    "INSERT INTO app.user_preferences VALUES (:owner,:value) ON CONFLICT(owner) DO UPDATE SET preference=excluded.preference"
                ),
                dict(owner=owner, value=value),
            )
        return (
            await db.scalar(
                text("SELECT preference FROM app.user_preferences WHERE owner=:owner"), {"owner": owner}
            )
            or ""
        )


async def save(ident: str, owner: str, question: str, result: dict):
    async with engine().begin() as db:
        await db.execute(
            text("INSERT INTO app.conversations VALUES (:id,:owner,now()) ON CONFLICT DO NOTHING"),
            dict(id=ident, owner=owner),
        )
        await db.execute(
            text(
                "INSERT INTO app.agent_runs(id,conversation_id,question,result) VALUES (:id,:cid,:q,CAST(:r AS jsonb))"
            ),
            dict(id=result["run_id"], cid=ident, q=question, r=json.dumps(result)),
        )
        for i, step in enumerate(result["steps"]):
            await db.execute(
                text("INSERT INTO app.agent_steps VALUES (:id,:i,CAST(:s AS jsonb))"),
                dict(id=result["run_id"], i=i, s=json.dumps(step)),
            )
        await db.execute(
            text("INSERT INTO app.messages(conversation_id,role,content) VALUES (:id,:role,:body)"),
            [
                dict(id=ident, role=r, body=b)
                for r, b in [("user", question), ("assistant", result["answer"])]
            ],
        )
