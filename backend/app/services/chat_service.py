from uuid import uuid4
from app.observability.tracing import export_trace
from app.db.repositories import conversation, preferences, save
from app.agents.graph import analyze
from app.memory.checkpoints import checkpoint_store
from app.llm.ollama_client import OllamaClient


async def chat(question, ident, owner, emit, request_id=None):
    history = (await conversation(ident, owner))["messages"][-8:] if ident else []
    ident = ident or str(uuid4())
    run_id = str(uuid4())
    async with checkpoint_store() as saver:
        await saver.setup()
        result = await analyze(
            question, history, await preferences(owner), run_id, OllamaClient(), emit, checkpointer=saver
        )
    pref = result.pop("preference", "")
    if pref:
        await preferences(owner, pref)
    result.update(conversation_id=ident, run_id=run_id)
    await save(ident, owner, question, result)
    await export_trace(result, request_id or run_id)
    for word in result["answer"].split(" "):
        await emit("token", {"text": word + " "})
    return result
