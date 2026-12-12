import { KnowledgeResponse, KnowledgeResponseSchema } from "../types";

const TASK1_URL = process.env.TASK1_API_URL || "http://localhost:8001";

export async function queryKnowledgeBrain(
  question: string,
  context?: string
): Promise<KnowledgeResponse> {
  const maxAttempts = 2;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      const res = await fetch(`${TASK1_URL}/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, context }),
        signal: AbortSignal.timeout(15000),
      });

      if (!res.ok) {
        throw new Error(`Task 1 HTTP ${res.status}`);
      }

      const raw = await res.json();
      return KnowledgeResponseSchema.parse(raw);
    } catch (err) {
      if (attempt === maxAttempts) {
        return {
          answer: "Knowledge Brain service is currently unreachable. Do not guess product behavior; escalate to human support.",
          status: "unavailable",
          sources: [],
          confidence: 0,
          needs_human: true,
          escalation_id: null,
        };
      }
      await new Promise((r) => setTimeout(r, 800 * attempt));
    }
  }

  throw new Error("Unreachable");
}