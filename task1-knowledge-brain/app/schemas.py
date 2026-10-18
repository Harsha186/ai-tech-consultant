from pydantic import BaseModel, HttpUrl
from typing import List, Optional, Dict, Any

class SourceCitation(BaseModel):
    title: str
    url: str
    section: str
    relevance_score: float
    screenshot_url: Optional[str] = None
    extracted_image_context: Optional[str] = None

class QueryRequest(BaseModel):
    question: str
    context: Optional[Dict[str, Any]] = None

class QueryResponse(BaseModel):
    status: str  # "answered" | "insufficient_evidence" | "escalated"
    answer: str
    confidence: float
    sources: List[SourceCitation]
    needs_human: bool
    escalation_id: Optional[str] = None

class IngestionStatusResponse(BaseModel):
    total_urls: int
    processed: int
    failed: int
    unchanged: int
    last_run: Optional[str] = None

class EscalationRequest(BaseModel):
    question: str
    retrieved_context: Optional[str] = None
    reason: str

class ResolveEscalationRequest(BaseModel):
    approved_answer: str
    source_url: Optional[str] = None