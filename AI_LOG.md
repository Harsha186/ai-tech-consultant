# AI Development & Iteration Log (`AI_LOG.md`)

- **Tools Used:** AI coding assistant (Gemini) for architecture planning, boilerplate scaffolding, debugging PowerShell/Windows environment issues, and test case generation.
- **Key Architectural Decisions Made by Developer:**
  - Chose a clean microservice split (`:8001` Python RAG, `:8002` TypeScript Inbox Agent, `:8003` Python Scoping Pipeline) backed by SQLite + ChromaDB so each service runs locally with zero external cloud dependencies beyond `GEMINI_API_KEY`.
  - Implemented strict TypeScript + Zod schemas in Task 2 to guarantee runtime type safety on LLM JSON responses.
  - Enforced human-in-the-loop gates on both autonomous email sending (20-streak rule + permanent high-risk block) and Scope of Work baselines.
- **Bugs Caught & Fixed During Development:**
  1. `.env` resolution across nested working directories (`task1-knowledge-brain` vs root) fixed via explicit `Path(__file__).resolve().parent.parent.parent / ".env"` loading.
  2. PowerShell `Get-Content -Raw` metadata serialization (`PSPath`) resolved by reading raw UTF-8 strings via `[System.IO.File]::ReadAllText(...)`.
  3. Gemini API `429` burst limits during multi-agent scoping resolved by consolidating extraction/scoping into a single structured JSON call with retry and deterministic fallback.