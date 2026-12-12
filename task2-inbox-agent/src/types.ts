import { z } from "zod";

export const EmailCategorySchema = z.enum([
  "how_to",
  "troubleshooting",
  "project_request",
  "refund_cancellation",
  "complaint",
  "quote_request",
  "follow_up",
]);
export type EmailCategory = z.infer<typeof EmailCategorySchema>;

export const RiskLevelSchema = z.enum(["low", "medium", "high"]);
export type RiskLevel = z.infer<typeof RiskLevelSchema>;

export const KnowledgeResponseSchema = z.object({
  answer: z.string(),
  status: z.enum(["answered", "escalated", "unavailable"]),
  sources: z.array(
    z.object({
      title: z.string(),
      url: z.string(),
      section: z.string().optional().default(""),
      relevance: z.number(),
    })
  ),
  confidence: z.number(),
  needs_human: z.boolean(),
  escalation_id: z.number().nullable().optional(),
});
export type KnowledgeResponse = z.infer<typeof KnowledgeResponseSchema>;

export const DraftOutputSchema = z.object({
  category: EmailCategorySchema,
  urgency: z.enum(["low", "normal", "high"]),
  risk_level: RiskLevelSchema,
  summary: z.string(),
  suggested_reply: z.string(),
  requires_human_approval: z.boolean(),
  next_action: z.string(),
});
export type DraftOutput = z.infer<typeof DraftOutputSchema>;