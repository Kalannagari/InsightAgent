from typing import Literal
from pydantic import BaseModel, Field

NOT_FOUND = "I could not find this in the available documents or data."


class Citation(BaseModel):
    type: Literal["sql", "doc"]
    ref_id: str
    label: str
    passage: str | None = None
    page: int | None = None
    sql: str | None = None
    columns: list[str] | None = None
    rows: list[list] | None = None


class AgentStep(BaseModel):
    agent: str
    action: str
    latency_ms: int
    tokens: int
    cost: float
    issues: list[str] = Field(default_factory=list)


class Answer(BaseModel):
    conversation_id: str
    run_id: str
    route: Literal["docs", "sql", "both", "direct"]
    answer: str
    citations: list[Citation]
    steps: list[AgentStep]
    notes: list[str]
    tokens: int
    cost: float
    latency_ms: int
