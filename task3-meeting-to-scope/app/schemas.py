from pydantic import BaseModel, Field

class RequirementItem(BaseModel):
    req_id: str
    description: str
    source_quote: str
    timestamp: str
    status: str
    priority: str
    feasibility: str = "pending"
    kb_evidence: str = ""
    kb_citations: list[str] = Field(default_factory=list)
    acceptance_criteria: str = ""

class TaskEstimate(BaseModel):
    req_id: str
    task_name: str
    category: str
    low_hours: float
    likely_hours: float
    high_hours: float
    assumptions: str

class ProcessTranscriptRequest(BaseModel):
    project_id: str = Field(..., min_length=2)
    client_name: str = Field(default="Sarah (Local Directory)")
    project_title: str = Field(default="Directory Search & Mobile Redesign")
    meeting_label: str = Field(default="Meeting A")
    transcript_text: str = Field(..., min_length=20)
    hourly_rate_usd: float = Field(default=85.0, gt=0)
    model: str = Field(default="gemini-flash-latest")

class ApproveRevisionRequest(BaseModel):
    approved_by: str = Field(default="Lead Solutions Architect")