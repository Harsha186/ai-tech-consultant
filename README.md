\# AI Tech Consultant Multi-Agent Framework



A complete, production-ready multi-agent AI system designed for tech consulting workflows on the Brilliant Directories platform.



\## Architecture Overview



\### Task 1: Knowledge Brain (`task1-knowledge-brain`)

\- \*\*Technology:\*\* FastAPI, ChromaDB, SQLite, `google-genai` SDK (`gemini-3.8-flash`).

\- \*\*Capabilities:\*\*

&#x20; - Automated web crawler and parser for Brilliant Directories support articles.

&#x20; - Semantic vector search with exact title, section, and URL citation generation.

&#x20; - Human-in-the-loop escalation endpoints: flags `insufficient\_evidence` when context is inadequate and updates the knowledge store when human experts resolve escalations.



\### Task 2: Autonomous Inbox Agent (`task2-inbox-agent`)

\- \*\*Technology:\*\* Node.js, TypeScript (`tsx`), `fast-levenshtein`, `@google/genai`.

\- \*\*Capabilities:\*\*

&#x20; - Direct HTTP integration querying the Task 1 Knowledge Brain.

&#x20; - Hard safety policies automatically routing high-risk emails (complaints, billing disputes, quote requests) to human review.

&#x20; - 20-consecutive-approval streak tracking using normalized Levenshtein similarity before granting autonomous reply status.

&#x20; - Evaluated on a 50-email operational benchmark with 100% policy enforcement.



\### Task 3: Meeting-to-Scope SOW Builder (`task3-scope-builder`)

\- \*\*Technology:\*\* Python 3.12, Pydantic, `google-genai`.

\- \*\*Capabilities:\*\*

&#x20; - Ingests raw client discovery transcripts.

&#x20; - Cross-references Task 1 Knowledge Brain endpoints to validate technical platform constraints and integration feasibility.

&#x20; - Automatically structures deliverables into phased modules, hour estimates, hourly rates ($120/hr), risk mitigations, and explicit scope exclusions.



\## Quickstart



\### 1. Launch Knowledge Brain

```cmd

cd task1-knowledge-brain

venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000

