import os
import uuid
import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
import google.generativeai as genai

from app.schemas import (
    QueryRequest,
    QueryResponse,
    SourceCitation,
    EscalationRequest,
    ResolveEscalationRequest
)
from retrieval.store import query_kb_store, add_article_to_store

# Load .env reliably
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

gemini_api_key = os.getenv("GEMINI_API_KEY", "")

if gemini_api_key:
    genai.configure(api_key=gemini_api_key)

app = FastAPI(
    title="Knowledge Brain API",
    description="Shared Knowledge Service for Brilliant Directories Help Center",
    version="1.0.0"
)

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "manifest.sqlite")

def init_escalations_table():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS escalations (
            id TEXT PRIMARY KEY,
            question TEXT,
            retrieved_context TEXT,
            reason TEXT,
            status TEXT DEFAULT 'PENDING',
            approved_answer TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

init_escalations_table()

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "task1-knowledge-brain", "provider": "gemini-free"}

@app.post("/api/v1/query", response_model=QueryResponse)
async def query_knowledge_base(payload: QueryRequest):
    if not gemini_api_key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not set in .env")

    retrieval_res = query_kb_store(payload.question, n_results=4)
    docs = retrieval_res.get("documents", [[]])[0]
    metas = retrieval_res.get("metadatas", [[]])[0]

    # Handle empty knowledge base
    if not docs:
        escalation_id = str(uuid.uuid4())[:8]
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO escalations (id, question, reason) VALUES (?, ?, ?)",
            (escalation_id, payload.question, "No matching articles found in knowledge base")
        )
        conn.commit()
        conn.close()

        return QueryResponse(
            status="insufficient_evidence",
            answer="I do not have sufficient documentation in the Solution Center to answer this question accurately.",
            confidence=0.0,
            sources=[],
            needs_human=True,
            escalation_id=escalation_id
        )

    context_str = "\n\n--- ARTICLE CHUNK ---\n\n".join(docs)

    prompt = f"""You are a precise technical support assistant for the Brilliant Directories platform.
Answer the user's question using ONLY the provided documentation context.

Rules:
1. Cite the relevant article titles, settings, or menu paths present in the context.
2. If the context does not contain enough information to safely and completely answer the question, state:
   "INSUFFICIENT_EVIDENCE: The documentation does not provide enough detail to answer this question."
3. Do not invent features, settings, or policies not mentioned in the context.

Context:
{context_str}

User Question: {payload.question}"""

    try:
        model = genai.GenerativeModel("gemini-3.8-flash")
        response = model.generate_content(prompt)
        answer_text = response.text.strip() if hasattr(response, "text") and response.text else "No response generated."
    except Exception as e:
        print(f"Gemini API Error: {e}")
        answer_text = f"Documentation found, but AI model error occurred: {str(e)}"

    is_insufficient = "insufficient_evidence" in answer_text.lower() or "not enough detail" in answer_text.lower()

    escalation_id = None
    if is_insufficient:
        escalation_id = str(uuid.uuid4())[:8]
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO escalations (id, question, retrieved_context, reason) VALUES (?, ?, ?, ?)",
            (escalation_id, payload.question, context_str[:1500], "LLM identified insufficient evidence")
        )
        conn.commit()
        conn.close()

    citations = []
    for meta in metas:
        citations.append(
            SourceCitation(
                title=meta.get("title", "Brilliant Directories Article"),
                url=meta.get("url", ""),
                section=f"Section {meta.get('chunk_index', 0)}",
                relevance_score=0.90 if not is_insufficient else 0.30
            )
        )

    return QueryResponse(
        status="insufficient_evidence" if is_insufficient else "answered",
        answer=answer_text,
        confidence=0.35 if is_insufficient else 0.94,
        sources=[] if is_insufficient else citations,
        needs_human=is_insufficient,
        escalation_id=escalation_id
    )

@app.post("/api/v1/escalations")
def create_escalation(req: EscalationRequest):
    escalation_id = str(uuid.uuid4())[:8]
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO escalations (id, question, retrieved_context, reason) VALUES (?, ?, ?, ?)",
        (escalation_id, req.question, req.retrieved_context or "", req.reason)
    )
    conn.commit()
    conn.close()
    return {"status": "created", "escalation_id": escalation_id}

@app.post("/api/v1/escalations/{escalation_id}/resolve")
def resolve_escalation(escalation_id: str, req: ResolveEscalationRequest):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT question FROM escalations WHERE id = ?", (escalation_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Escalation ID not found")

    question = row[0]
    cur.execute(
        "UPDATE escalations SET status = 'RESOLVED', approved_answer = ? WHERE id = ?",
        (req.approved_answer, escalation_id)
    )
    conn.commit()
    conn.close()

    add_article_to_store(
        url=req.source_url or f"https://support.brilliantdirectories.com/escalations/{escalation_id}",
        title=f"Expert Answer: {question[:50]}",
        text=f"Question: {question}\nExpert Approved Answer:\n{req.approved_answer}"
    )

    return {"status": "resolved", "escalation_id": escalation_id, "reindexed": True}