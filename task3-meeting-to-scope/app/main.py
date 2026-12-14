import json
import importlib.util
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

ROOT_ENV = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(ROOT_ENV, override=True)

from app.db import get_conn, init_db, utc_now
from app.schemas import ApproveRevisionRequest, ProcessTranscriptRequest
from agents.orchestrator import run_scoping_pipeline

DIFFER_PATH = Path(__file__).resolve().parent.parent / "scope-diff" / "differ.py"
spec = importlib.util.spec_from_file_location("differ", DIFFER_PATH)
differ_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(differ_mod)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="Task 3 — Meeting to Scope API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/health")
async def health():
    conn = get_conn()
    projects = conn.execute("SELECT COUNT(*) AS c FROM projects").fetchone()["c"]
    revs = conn.execute("SELECT COUNT(*) AS c FROM scope_revisions").fetchone()["c"]
    conn.close()
    return {"status": "ok", "projects": projects, "revisions": revs}

@app.get("/transcripts/samples")
async def list_sample_transcripts():
    t_dir = Path(__file__).resolve().parent.parent / "transcripts"
    return {"transcripts": {f.name: f.read_text(encoding="utf-8") for f in sorted(t_dir.glob("*.txt"))}}

@app.post("/scope/process")
async def process_meeting_transcript(req: ProcessTranscriptRequest):
    try:
        output, latency_ms, tokens = await run_scoping_pipeline(
            req.project_id, req.client_name, req.project_title,
            req.meeting_label, req.transcript_text, req.hourly_rate_usd, req.model,
        )
        conn = get_conn()
        cur = conn.cursor()
        now = utc_now()
        proj = cur.execute("SELECT * FROM projects WHERE project_id=?", (req.project_id,)).fetchone()
        if not proj:
            cur.execute("INSERT INTO projects (project_id, client_name, title, created_at) VALUES (?, ?, ?, ?)",
                        (req.project_id, req.client_name, req.project_title, now))
            baseline = None
        else:
            baseline = json.loads(proj["approved_baseline_json"]) if proj["approved_baseline_json"] else None

        rev_count = cur.execute("SELECT COUNT(*) AS c FROM scope_revisions WHERE project_id=?", (req.project_id,)).fetchone()["c"]
        version_num = rev_count + 1
        diff_report = await differ_mod.compare_against_baseline(baseline, output, model=req.model) if baseline else None

        cur.execute(
            """INSERT INTO scope_revisions
               (project_id, version_num, meeting_label, transcript_text, output_json, diff_json, status, latency_ms, tokens_used, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'pending_approval', ?, ?, ?)""",
            (req.project_id, version_num, req.meeting_label, req.transcript_text,
             json.dumps(output), json.dumps(diff_report) if diff_report else None, latency_ms, json.dumps(tokens), now),
        )
        rev_id = cur.lastrowid
        conn.commit()
        conn.close()
        return {
            "revision_id": rev_id, "project_id": req.project_id, "version_num": version_num,
            "status": "pending_approval", "has_approved_baseline": baseline is not None,
            "diff_report": diff_report, "deliverable": output, "latency_ms": latency_ms, "tokens_used": tokens,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")

@app.post("/scope/revisions/{revision_id}/approve")
async def approve_revision(revision_id: int, body: ApproveRevisionRequest):
    conn = get_conn()
    cur = conn.cursor()
    rev = cur.execute("SELECT * FROM scope_revisions WHERE id=?", (revision_id,)).fetchone()
    if not rev:
        conn.close()
        raise HTTPException(status_code=404, detail="Revision not found")
    now = utc_now()
    cur.execute("UPDATE scope_revisions SET status='approved', approved_by=?, approved_at=? WHERE id=?",
                (body.approved_by, now, revision_id))
    cur.execute("UPDATE projects SET approved_baseline_json=?, approved_by=?, approved_at=? WHERE project_id=?",
                (rev["output_json"], body.approved_by, now, rev["project_id"]))
    conn.commit()
    conn.close()
    return {"message": "Revision approved and locked as baseline", "revision_id": revision_id, "project_id": rev["project_id"]}

@app.get("/scope/projects/{project_id}")
async def get_project_history(project_id: str):
    conn = get_conn()
    proj = conn.execute("SELECT * FROM projects WHERE project_id=?", (project_id,)).fetchone()
    if not proj:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found")
    revs = conn.execute(
        "SELECT id, version_num, meeting_label, status, approved_by, approved_at, latency_ms, created_at FROM scope_revisions WHERE project_id=? ORDER BY version_num ASC",
        (project_id,),
    ).fetchall()
    conn.close()
    return {"project": dict(proj), "revisions": [dict(r) for r in revs]}