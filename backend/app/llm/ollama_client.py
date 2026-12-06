import json
import httpx
from app.config import settings


class OllamaClient:
    async def complete(
        self, prompt: str, data: dict, *, json_mode: bool = False, limit: int = 1000
    ) -> tuple[str, int]:
        c = settings()
        body = {
            "model": c.llm_model,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(data, default=str, ensure_ascii=False)},
            ],
            "stream": False,
            "options": {"temperature": 0, "num_predict": limit},
        }
        claims_format = prompt.startswith("Answer the question using only")
        if claims_format:
            claim = {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "source": {"type": "integer", "minimum": 1, "maximum": len(data["evidence"])},
                },
                "required": ["text", "source"],
            }
            body["format"] = {
                "type": "object",
                "properties": {"claims": {"type": "array", "items": claim, "maxItems": 8}},
                "required": ["claims"],
            }
        if json_mode:
            schemas = {
                "Plan a business": (
                    {
                        "route": {"type": "string", "enum": ["sql", "docs", "both", "direct"]},
                        "query": {"type": "string"},
                        "preference": {"type": "string"},
                    },
                    ["route", "query"],
                ),
                "Generate a single": ({"sql": {"type": "string"}}, ["sql"]),
                "Check each": (
                    {
                        "verdict": {"type": "string", "enum": ["approve", "revise"]},
                        "issues": {"type": "array", "items": {"type": "string"}},
                    },
                    ["verdict", "issues"],
                ),
            }
            body["format"] = next(
                (
                    {"type": "object", "properties": props, "required": required}
                    for prefix, (props, required) in schemas.items()
                    if prompt.startswith(prefix)
                ),
                "json",
            )
        async with httpx.AsyncClient(timeout=c.request_timeout_s) as http:
            response = await http.post(c.ollama_url + "/api/chat", json=body)
            response.raise_for_status()
            result = response.json()
        content = result["message"]["content"]
        if claims_format:
            from app.domain.models import NOT_FOUND

            claims = json.loads(content).get("claims", [])
            content = "\n".join(f"{c['text'].rstrip('. ')} [{c['source']}]." for c in claims) or NOT_FOUND
        return content, result.get("prompt_eval_count", 0) + result.get("eval_count", 0)


async def embed(texts: list[str]) -> list[list[float]]:
    c = settings()
    async with httpx.AsyncClient(timeout=c.request_timeout_s) as http:
        response = await http.post(
            c.ollama_url + "/api/embed", json={"model": c.embedding_model, "input": texts}
        )
        response.raise_for_status()
        return response.json()["embeddings"]


async def models_ready() -> bool:
    c = settings()
    async with httpx.AsyncClient(timeout=4) as http:
        for name in (c.llm_model, c.embedding_model):
            response = await http.post(c.ollama_url + "/api/show", json={"model": name})
            response.raise_for_status()
    return True
