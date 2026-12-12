import { db } from "../db";
import { EmailCategory, RiskLevel } from "../types";

const HIGH_RISK_CATEGORIES: Set<EmailCategory> = new Set([
  "refund_cancellation",
  "complaint",
  "quote_request",
]);

function normalizeText(text: string): string {
  return text.replace(/\s+/g, " ").trim().toLowerCase();
}

export function getActivePrompt(): { version: string; instructions: string } {
  const row = db
    .prepare("SELECT version, instructions FROM prompt_versions WHERE is_active = 1 LIMIT 1")
    .get() as { version: string; instructions: string } | undefined;

  return (
    row ?? {
      version: "v1.0",
      instructions: "Write a helpful, accurate support reply grounded in retrieved evidence.",
    }
  );
}

export function isCategoryEligibleForAutoSend(
  category: EmailCategory,
  riskLevel: RiskLevel,
  kbStatus: string
): boolean {
  if (HIGH_RISK_CATEGORIES.has(category) || riskLevel !== "low" || kbStatus !== "answered") {
    return false;
  }
  const row = db
    .prepare("SELECT auto_send_enabled, consecutive_unchanged FROM category_autonomy WHERE category = ?")
    .get(category) as { auto_send_enabled: number; consecutive_unchanged: number } | undefined;

  return Boolean(row && row.auto_send_enabled === 1 && row.consecutive_unchanged >= 20);
}

export function recordReviewOutcome(params: {
  draftId: number;
  action: "approve" | "edit" | "reject";
  finalReply?: string;
  editReason?: string;
}): {
  draftId: number;
  wasEdited: boolean;
  consecutiveUnchanged: number;
  autoSendEnabled: boolean;
} {
  const draft = db
    .prepare("SELECT * FROM inbox_drafts WHERE id = ?")
    .get(params.draftId) as Record<string, any> | undefined;

  if (!draft) {
    throw new Error(`Draft ${params.draftId} not found`);
  }

  const category = draft.predicted_category as EmailCategory;
  const riskLevel = draft.risk_level as RiskLevel;
  const finalSent = (params.finalReply ?? draft.generated_reply).trim();
  const isIdentical =
    params.action !== "reject" &&
    normalizeText(finalSent) === normalizeText(draft.generated_reply);

  const now = new Date().toISOString();
  const status = params.action === "reject" ? "rejected" : "sent";
  const wasEdited = isIdentical ? 0 : 1;

  db.prepare(
    `UPDATE inbox_drafts
     SET final_sent_reply = ?, status = ?, was_edited = ?, edit_reason = ?, reviewed_at = ?
     WHERE id = ?`
  ).run(finalSent, status, wasEdited, params.editReason ?? null, now, params.draftId);

  const current = db
    .prepare("SELECT * FROM category_autonomy WHERE category = ?")
    .get(category) as
    | {
        consecutive_unchanged: number;
        auto_send_enabled: number;
        total_approved: number;
        total_edited: number;
      }
    | undefined;

  let streak = current?.consecutive_unchanged ?? 0;
  let totalApproved = current?.total_approved ?? 0;
  let totalEdited = current?.total_edited ?? 0;

  if (isIdentical) {
    streak += 1;
    totalApproved += 1;
  } else {
    // Any edit or rejection resets the streak immediately
    streak = 0;
    totalEdited += 1;
  }

  const autoEligible =
    !HIGH_RISK_CATEGORIES.has(category) && riskLevel === "low" && streak >= 20 ? 1 : 0;

  db.prepare(
    `INSERT INTO category_autonomy (category, consecutive_unchanged, auto_send_enabled, total_approved, total_edited, last_updated)
     VALUES (?, ?, ?, ?, ?, ?)
     ON CONFLICT(category) DO UPDATE SET
       consecutive_unchanged = excluded.consecutive_unchanged,
       auto_send_enabled = excluded.auto_send_enabled,
       total_approved = excluded.total_approved,
       total_edited = excluded.total_edited,
       last_updated = excluded.last_updated`
  ).run(category, streak, autoEligible, totalApproved, totalEdited, now);

  return {
    draftId: params.draftId,
    wasEdited: Boolean(wasEdited),
    consecutiveUnchanged: streak,
    autoSendEnabled: Boolean(autoEligible),
  };
}

export function createPromptVersion(version: string, instructions: string, changeNote: string): void {
  const now = new Date().toISOString();
  db.prepare("UPDATE prompt_versions SET is_active = 0").run();
  db.prepare(
    `INSERT OR REPLACE INTO prompt_versions (version, instructions, change_note, is_active, created_at)
     VALUES (?, ?, ?, 1, ?)`
  ).run(version, instructions, changeNote, now);
}

export function rollbackPromptVersion(version: string): boolean {
  const exists = db.prepare("SELECT version FROM prompt_versions WHERE version = ?").get(version);
  if (!exists) return false;
  db.prepare("UPDATE prompt_versions SET is_active = 0").run();
  db.prepare("UPDATE prompt_versions SET is_active = 1 WHERE version = ?").run(version);
  return true;
}