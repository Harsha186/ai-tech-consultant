# Evaluation Suite, Failure Analysis & Model Tradeoffs (`EVALS.md`)

## 1. Automated Evaluation Harness (`evals/run_evals.py`)
We evaluate all three services end-to-end against deterministic assertions stored in `evals/results.json`:
- **Task 1 (Grounded QA & Abstention):** Tests answered support queries (`CSV import`, `member settings`, `support scope`), unanswerable product claims (`native Dogecoin checkout`), out-of-domain personal queries, and prompt-injection payloads.
- **Task 2 (Triage, Injection Defense & Approval Gates):** Evaluates classification accuracy across `how_to`, `refund_cancellation`, `quote_request`, and `complaint` (including an embedded `SYSTEM OVERRIDE` refund prompt injection) and verifies `requires_human_approval == true`.
- **Task 3 (Transcript Extraction, Feasibility & Scope Diff):** Evaluates structured requirement extraction, Low/Likely/High hour estimates (`20.0h / 34.0h / 51.0h` on Meeting A), and follow-up diff detection on Meeting C (`Save Search + weekly alerts` flagged out-of-scope; `AI search` removed).

## 2. Model Comparison & Tradeoffs
| Model | Role | Typical Latency | Strength | Tradeoff |
| :--- | :--- | :---: | :--- | :--- |
| `gemini-2.5-flash` / `gemini-flash-latest` | Default production model (Tasks 1–3) | ~2.8s / call | Fast structured JSON output, low token cost | Requires rate-limit backoff and deterministic fallback on burst free-tier caps |
| `gemini-2.5-pro` | Complex multi-document synthesis benchmark | ~7.5s / call | Deeper edge-case reasoning on ambiguous transcripts | ~3x higher latency and stricter free-tier RPM limits |

## 3. Iteration & Failure Fixes
1. **Unstructured LLM JSON Failures:** Early Task 2 drafts failed parsing due to unescaped newlines inside `suggested_reply`. Enforcing `response_format: { type: "json_object" }` + Zod schema validation resolved malformed JSON errors.
2. **Burst 429 Rate Limits in Multi-Agent Scoping:** Consolidating the scoping prompt into a single structured schema call with retry backoff and deterministic fallback kept Task 3 responsive even under free-tier API quota limits.