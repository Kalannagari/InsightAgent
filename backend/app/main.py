import asyncio
import hashlib
import json
import logging
import secrets
from contextlib import suppress
from typing import Literal
from uuid import UUID, uuid4
from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from app.config import settings
from app.db.repositories import conversation, preferences
from app.db.session import engine
from app.llm.ollama_client import models_ready
from app.services.chat_service import chat
from app.services.ingest_service import ingest, documents
from app.services.eval_service import run_eval, read_eval

app = FastAPI(title="InsightAgent")
log = logging.getLogger("uvicorn.error")


def failure(req, code, message, status):
    return JSONResponse(
        {"error": {"code": code, "message": message, "request_id": req.state.request_id}},
        status_code=status,
    )


@app.middleware("http")
async def authenticate(req: Request, call_next):
    req.state.request_id = str(uuid4())
    supplied = req.headers.get("X-API-Key", "")
    if not supplied or not secrets.compare_digest(supplied.encode(), settings().api_key.encode()):
        return failure(req, "unauthorized", "A valid API key is required", 401)
    req.state.owner = hashlib.sha256(supplied.encode()).hexdigest()
    try:
        response = await call_next(req)
    except Exception:
        log.exception("request failed %s", req.state.request_id)
        return failure(req, "service_error", "Service unavailable. See server logs.", 503)
    response.headers["X-Request-ID"] = req.state.request_id
    return response


@app.exception_handler(ValueError)
async def invalid(req: Request, exc: ValueError):
    return failure(req, "invalid_input", str(exc), 400)


@app.exception_handler(LookupError)
async def missing(req: Request, exc: LookupError):
    return failure(req, "not_found", str(exc), 404)


@app.exception_handler(RequestValidationError)
async def validation(req: Request, exc: RequestValidationError):
    return failure(req, "validation_error", "; ".join(x["msg"] for x in exc.errors()), 422)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready(req: Request):
    try:
        async with asyncio.timeout(10):
            for readonly in [False, True]:
                async with engine(readonly).connect() as db:
                    await db.execute(text("SELECT 1"))
            await models_ready()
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


@app.post("/chat")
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


@app.get("/conversations/{ident}")
async def history(ident: UUID, req: Request):
    return await conversation(str(ident), req.state.owner)


@app.get("/preferences")
async def get_preferences(req: Request):
    return {"preference": await preferences(req.state.owner)}


@app.delete("/preferences")
async def clear_preferences(req: Request):
    return {"preference": await preferences(req.state.owner, delete=True)}


@app.post("/ingest")
async def upload(file: UploadFile = File(), strategy: Literal["fixed", "semantic"] = Form("fixed")):
    raw = await file.read(25 * 1024 * 1024 + 1)
    if len(raw) > 25 * 1024 * 1024:
        raise ValueError("File exceeds 25 MiB")
    return await ingest(file.filename or "upload", raw, strategy)


@app.get("/documents")
async def list_documents():
    return await documents()


class EvalRequest(BaseModel):
    kind: Literal["retrieval", "answer", "agent"]
    config: dict = Field(default_factory=dict)


@app.post("/eval/run")
async def evaluate(body: EvalRequest, req: Request):
    return await run_eval(body.kind, body.config, req.state.owner)


@app.get("/eval/runs/{ident}")
async def evaluation(ident: UUID):
    return await read_eval(str(ident))
