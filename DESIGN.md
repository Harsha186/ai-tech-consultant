# System Architecture & Engineering Design (`DESIGN.md`)

## 1. Shared Knowledge Brain & Service Boundaries
Instead of duplicating scraping, chunking, or vector indexes inside Task 2 or Task 3, **Task 1 exposes a single versioned REST contract (`POST /query`)**:
- **Hybrid Retrieval:** Combines semantic search (`ChromaDB` embeddings) with exact keyword matching (`SQLite FTS5` with Reciprocal Rank Fusion) so exact Brilliant Directories menu paths and error codes rank alongside conceptual queries.
- **Abstention & Human Escalation Loop:** When retrieval scores fall below threshold (`0.02`) or the LLM emits `INSUFFICIENT_EVIDENCE`, Task 1 persists an open ticket in `escalations` (`needs_human: true`). When an expert resolves the ticket via `POST /escalations/{id}/resolve`, the verified answer is immediately indexed into `expert_knowledge` and served on subsequent queries.

## 2. Inbox Agent Safety & Progressive Autonomy (TypeScript)
- **Strict Type Validation:** Built in strict TypeScript (`strict: true`) with `Zod` runtime validation on all LLM outputs and Task 1 responses.
- **20-Approval Rule & High-Risk Guardrails:** Every draft starts as `pending_review`. Reviewing a draft compares normalized `final_sent_reply` against `generated_reply`. Twenty consecutive unchanged approvals unlock `auto_send_enabled` **only** for low-risk categories (`how_to`, `follow_up`). High-risk categories (`refund_cancellation`, `complaint`, `quote_request`) remain blocked from autonomous sending, and any human edit or rejection resets the streak to `0`.

## 3. Multi-Agent Scoping & Scope-Creep Protection
- **Anti-Padding Feasibility Check:** Agent 2 queries Task 1 (`:8001/query`) for extracted requirements; items solvable via built-in Brilliant Directories settings (`existing_config`) are scoped at 1–2 hours rather than padded as custom backend development.
- **Baseline Lock & Follow-Up Diff:** Approving a revision locks `approved_baseline_json` on the project record. Any subsequent transcript for that `project_id` runs `scope-diff/differ.py` against the locked baseline, flagging new requirements as `Out of Scope - Requires Change Request Quote`.