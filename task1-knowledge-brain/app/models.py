from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    context: str | None = Field(default=None, max_length=2000)
    model: str = Field(default="gemini-flash-latest")


class SourceCitation(BaseModel):
    title: str
    url: str
    section: str
    relevance: float


class QueryResponse(BaseModel):
    answer: str
    status: str  # "answered" | "escalated"
    sources: list[SourceCitation]
    image_refs: list[str]
    confidence: float
    needs_human: bool
    escalation_id: int | None = None
    model_used: str
    latency_ms: int
    tokens_used: dict


class EscalationResolveRequest(BaseModel):
    expert_answer: str = Field(..., min_length=5)
    resolved_by: str = Field(default="Senior Support Engineer")
    source_note: str | None = Field(default="Human Expert Verified")