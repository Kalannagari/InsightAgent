import pytest
from app.agents.graph import analyze
from app.config import settings
from app.guardrails.citation_check import NOT_FOUND


@pytest.fixture(autouse=True)
def config(monkeypatch):
    for k in ["API_KEY", "DATABASE_URL", "READONLY_DATABASE_URL"]:
        monkeypatch.setenv(k, "test")
    settings.cache_clear()
    yield
    settings.cache_clear()


class Fake:
    def __init__(self, *responses):
        self.responses = iter(responses)

    async def complete(self, *args, **kwargs):
        return next(self.responses), 2


async def emit(e, d):
    pass


async def tool(name, **kw):
    return [{"type": "doc", "ref_id": "abc", "label": "Policy", "passage": "Delivery takes 4 days."}]


async def test_citations():
    model = Fake('{"route":"docs"}', "Delivery takes 4 days [1].", '{"verdict":"approve"}')
    r = await analyze("When?", [], "", "run", model, emit, tool)
    assert r["answer"] == "Delivery takes 4 days [doc:abc]."
    assert [s["agent"] for s in r["steps"]] == ["planner", "doc_agent", "synthesizer", "critic"]


async def test_revision_cap():
    model = Fake('{"route":"docs"}', *(["Delivery takes 9 days [1]."] * 3))
    r = await analyze("When?", [], "", "run", model, emit, tool)
    assert r["answer"] == NOT_FOUND
    assert len(r["steps"]) == 8


async def test_step_cap(monkeypatch):
    monkeypatch.setenv("MAX_STEPS", "1")
    r = await analyze("When?", [], "", "run", Fake('{"route":"docs"}'), emit, tool)
    assert len(r["steps"]) == 1
    assert r["notes"] == ["Step or cost limit reached"]
