import asyncio
import json
import logging
from contextlib import suppress
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, UploadFile, File, Form, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from app.observability.metrics import snapshot
from app.services.chat_service import conversation, preferences
from app.services.health_service import check_ready
from app.services.chat_service import chat
from app.services.ingest_service import ingest, documents
from app.services.eval_service import run_eval, read_eval

from app.api.middleware import failure

router = APIRouter()
log = logging.getLogger("uvicorn.error")


@router.get("/metrics")
async def metrics():
    return snapshot()


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/ready")
async def ready(req: Request):
    try:
        await check_ready()
    except Exception:
        return failure(req, "not_ready", "Database or Ollama models unavailable", 503)
    return {"status": "ready"}


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None

    @field_validator("question")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter a question")
        return value.strip()


@router.post("/chat")
async def ask(body: Question, req: Request):
    args = (body.question, str(body.conversation_id) if body.conversation_id else None, req.state.owner)

    async def discard(event, data):
        pass

    if "text/event-stream" not in req.headers.get("accept", ""):
        return await chat(*args, discard, req.state.request_id)

    async def stream():
        queue: asyncio.Queue = asyncio.Queue()

        async def emit(event, data):
            await queue.put((event, data))

        async def run():
            try:
                await emit("final", await chat(*args, emit, req.state.request_id))
            except Exception:
                log.exception("stream failed %s", req.state.request_id)
                await emit(
                    "error",
                    {"message": "Unable to complete the request", "request_id": req.state.request_id},
                )

        task = asyncio.create_task(run())
        try:
            while True:
                event, data = await queue.get()
                yield f"event: {event}\ndata: {json.dumps(data)}\n\n"
                if event in {"final", "error"}:
                    break
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )


@router.get("/conversations/{ident}")
async def history(ident: UUID, req: Request):
    return await conversation(str(ident), req.state.owner)


@router.get("/preferences")
async def get_preferences(req: Request):
    return {"preference": await preferences(req.state.owner)}


@router.delete("/preferences")
async def clear_preferences(req: Request):
    return {"preference": await preferences(req.state.owner, delete=True)}


@router.post("/ingest")
async def upload(file: UploadFile = File(), strategy: Literal["fixed", "semantic"] = Form("fixed")):
    raw = await file.read(25 * 1024 * 1024 + 1)
    if len(raw) > 25 * 1024 * 1024:
        raise ValueError("File exceeds 25 MiB")
    return await ingest(file.filename or "upload", raw, strategy)


@router.get("/documents")
async def list_documents():
    return await documents()


class EvalRequest(BaseModel):
    kind: Literal["retrieval", "answer", "agent"]
    config: dict = Field(default_factory=dict)


@router.post("/eval/run")
async def evaluate(body: EvalRequest, req: Request):
    return await run_eval(body.kind, body.config, req.state.owner)


@router.get("/eval/runs/{ident}")
async def evaluation(ident: UUID):
    return await read_eval(str(ident))
