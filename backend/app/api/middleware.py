import hashlib
import logging
import secrets
from uuid import uuid4
from time import monotonic
from collections import deque
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.config import settings
from app.observability.metrics import measure

log = logging.getLogger("uvicorn.error")


def failure(req, code, message, status):
    return JSONResponse(
        {"error": {"code": code, "message": message, "request_id": req.state.request_id}},
        status_code=status,
    )


def configure(app):
    arrivals = deque()

    @app.middleware("http")
    async def authenticate(req: Request, call_next):
        req.state.request_id = str(uuid4())
        supplied = req.headers.get("X-API-Key", "")
        if not supplied or not secrets.compare_digest(supplied.encode(), settings().api_key.encode()):
            return failure(req, "unauthorized", "A valid API key is required", 401)
        req.state.owner = hashlib.sha256(supplied.encode()).hexdigest()
        now = monotonic()
        while arrivals and arrivals[0] <= now - 60:
            arrivals.popleft()
        if len(arrivals) >= settings().requests_per_minute:
            return failure(req, "rate_limit", "Request rate limit reached", 429)
        arrivals.append(now)
        try:
            with measure(req.method):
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
