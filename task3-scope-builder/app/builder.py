import os
import json
import requests
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

# Load environment
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
KB_URL = os.getenv("KNOWLEDGE_BRAIN_URL", "http://localhost:8000/api/v1/query")

ai_client = genai.Client(api_key=GEMINI_API_KEY)

class ScopeItem(BaseModel):
    title: str
    phase: str
    estimated_hours: int
    deliverables: list[str]
    feasibility_notes: str

class StatementOfWork(BaseModel):
    project_title: str
    client_name: str
    executive_summary: str
    budget_range: str
    total_estimated_hours: int
    estimated_cost_usd: float
    hourly_rate_usd: float = 120.0
    scope_items: list[ScopeItem]
    risk_assessment: list[str]
    out_of_scope: list[str]

def consult_kb(feature_query: str) -> str:
    try:
        res = requests.post(KB_URL, json={"question": feature_query}, timeout=10)
        if res.status_code == 200:
            data = res.json()
            return data.get("answer", "No documentation retrieved.")
    except Exception as e:
        return f"KB unreachable: {e}"
    return "No documentation retrieved."

def generate_sow_from_transcript(transcript_text: str) -> StatementOfWork:
    print("[1/3] Consulting Task 1 Knowledge Brain for platform feasibility...")
    signup_feasibility = consult_kb("How to customize member signup forms and fields?")
    stripe_feasibility = consult_kb("How to configure Stripe payment gateway and webhooks?")
    print(f"      KB Context Gathered.")

    print("[2/3] Analyzing requirements & generating Statement of Work with Gemini 3.8 Flash...")
    prompt = f"""You are an elite Senior AI Tech Consultant specializing in SaaS directory platforms and enterprise scoping.
Analyze the following client discovery call transcript and generate a comprehensive, highly professional Statement of Work (SOW).

Client Discovery Transcript:
{transcript_text}

Platform Technical Constraints from Knowledge Brain:
1. Signup/Custom Fields: {signup_feasibility[:500]}
2. Payments/Stripe: {stripe_feasibility[:500]}

Generate the output strictly formatted as a valid JSON object matching this schema:
{{
  "project_title": "Project Title",
  "client_name": "Client Name",
  "executive_summary": "High-level summary of engagement goals and strategy",
  "budget_range": "Client stated budget",
  "total_estimated_hours": 110,
  "estimated_cost_usd": 13200.0,
  "hourly_rate_usd": 120.0,
  "scope_items": [
    {{
      "title": "Module Name",
      "phase": "Phase 1 (Weeks 1-4)",
      "estimated_hours": 35,
      "deliverables": ["Deliverable 1", "Deliverable 2"],
      "feasibility_notes": "Technical implementation feasibility citing platform capabilities"
    }}
  ],
  "risk_assessment": ["Risk item 1", "Risk item 2"],
  "out_of_scope": ["Excluded item 1", "Excluded item 2"]
}}

Respond with raw JSON only. Do not wrap in markdown code blocks."""

    candidate_models = ["gemini-3.1-pro-preview", "gemini-3.8-flash"]
    response = None
    last_err = None

    for m in candidate_models:
        try:
            print(f"      Attempting generation with {m}...")
            response = ai_client.models.generate_content(
                model=m,
                contents=prompt
            )
            if response and response.text:
                break
        except Exception as err:
            last_err = err
            print(f"      Model {m} unavailable or rate-limited: {err}")

    if not response or not response.text:
        raise RuntimeError(f"All model endpoints exhausted. Last error: {last_err}")
    
    raw_text = response.text.strip()
    if raw_text.startswith("```json"):
        raw_text = raw_text[7:]
    if raw_text.startswith("```"):
        raw_text = raw_text[3:]
    if raw_text.endswith("```"):
        raw_text = raw_text[:-3]
    
    data = json.loads(raw_text.strip())
    return StatementOfWork(**data)

def render_markdown_sow(sow: StatementOfWork) -> str:
    md = f"""# STATEMENT OF WORK (SOW)
## {sow.project_title}

**Client:** {sow.client_name}  
**Lead Consultant:** Harsha Vardhan  
**Standard Consulting Rate:** ${sow.hourly_rate_usd:.2f}/hr  
**Total Estimated Investment:** ${sow.estimated_cost_usd:,.2f} USD ({sow.total_estimated_hours} Hours)  
**Client Target Budget:** {sow.budget_range}  

---

### Executive Summary
{sow.executive_summary}

---

### Scoped Modules & Phased Deliverables

"""
    for idx, item in enumerate(sow.scope_items, 1):
        md += f"#### {idx}. {item.title} ({item.phase})\n"
        md += f"* **Estimated Effort:** {item.estimated_hours} Hours\n"
        md += f"* **Technical Feasibility:** {item.feasibility_notes}\n"
        md += "* **Key Deliverables:**\n"
        for d in item.deliverables:
            md += f"  - {d}\n"
        md += "\n"

    md += "---\n\n### Risk Assessment & Mitigation\n"
    for r in sow.risk_assessment:
        md += f"* ⚠️ {r}\n"

    md += "\n---\n\n### Out of Scope / Exclusions\n"
    for o in sow.out_of_scope:
        md += f"* ✕ {o}\n"

    md += "\n---\n*Generated by Task 3 Meeting-to-Scope AI Engine*\n"
    return md

if __name__ == "__main__":
    transcript_file = Path(__file__).resolve().parent.parent / "transcripts" / "sample_call_01.txt"
    with open(transcript_file, "r") as f:
        transcript = f.read()

    sow = generate_sow_from_transcript(transcript)
    markdown_doc = render_markdown_sow(sow)

    output_path = Path(__file__).resolve().parent.parent / "output" / "SOW_Apex_Healthcare.md"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(markdown_doc)

    print(f"\n[3/3] SOW Successfully Generated and Saved to:\n      {output_path}\n")
    print(markdown_doc)