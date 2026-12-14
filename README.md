# AI Tech Consultant — Multi-Service Consulting Platform

An integrated three-service AI platform built for a Brilliant Directories consultancy:
1. **Task 1 — Knowledge Brain (`task1-knowledge-brain`, Python/FastAPI, Port `8001`):** Hybrid vector (ChromaDB) + keyword (SQLite FTS5) RAG over Brilliant Directories support articles, screenshot indexing, confidence-gated abstention with human escalation, and live expert knowledge updates.
2. **Task 2 — Inbox Agent (`task2-inbox-agent`, TypeScript/Express, Port `8002`):** Classifies incoming customer emails across 7 categories, calls Task 1 over HTTP for grounded product answers, tracks human edits/approvals per category, enforces a 20-consecutive-unchanged-approval rule for low-risk auto-sending, and supports prompt versioning with rollback.
3. **Task 3 — Meeting to Scope (`task3-meeting-to-scope`, Python/FastAPI, Port `8003`):** Multi-agent scoping pipeline that extracts timestamped requirements from meeting transcripts, calls Task 1 to check built-in vs. custom feasibility, generates a 10-section Scope of Work + Low/Likely/High hour estimates + Markdown proposal, and diffs follow-up calls against the human-approved baseline to flag out-of-scope additions.

## Architecture Overview