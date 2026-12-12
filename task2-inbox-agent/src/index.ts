import express from "express";
import cors from "cors";
import dotenv from "dotenv";
import path from "path";
import fs from "fs";
import { db, initDb } from "./db";
import { processIncomingEmail } from "./drafting/pipeline";
import {
  createPromptVersion,
  recordReviewOutcome,
  rollbackPromptVersion,
} from "./feedback/learning";

dotenv.config({ path: path.resolve(__dirname, "..", "..", ".env") });
initDb();

const app = express();
app.use(cors());
app.use(express.json());

app.get("/health", (_req, res) => {
  const totalDrafts = (db.prepare("SELECT COUNT(*) as c FROM inbox_drafts").get() as { c: number }).c;
  const pending = (
    db.prepare("SELECT COUNT(*) as c FROM inbox_drafts WHERE status = 'pending_review'").get() as { c: number }
  ).c;
  res.json({ status: "ok", total_drafts: totalDrafts, pending_review: pending });
});

app.get("/emails/dataset", (_req, res) => {
  const filePath = path.resolve(__dirname, "..", "data", "emails.json");
  if (!fs.existsSync(filePath)) {
    return res.json({ emails: [] });
  }
  const raw = JSON.parse(fs.readFileSync(filePath, "utf-8"));
  res.json({ count: raw.length, emails: raw });
});

app.post("/emails/process", async (req, res) => {
  try {
    const { emailId, sender, subject, body, model } = req.body;
    if (!subject || !body) {
      return res.status(400).json({ error: "subject and body are required" });
    }
    const result = await processIncomingEmail({
      emailId: emailId || `EMAIL-${Date.now()}`,
      sender: sender || "customer@example.com",
      subject,
      body,
      model,
    });
    res.json(result);
  } catch (err: any) {
    res.status(500).json({ error: err?.message || "Failed to process email" });
  }
});

app.get("/drafts", (req, res) => {
  const status = req.query.status as string | undefined;
  const rows = status
    ? db.prepare("SELECT * FROM inbox_drafts WHERE status = ? ORDER BY id DESC").all(status)
    : db.prepare("SELECT * FROM inbox_drafts ORDER BY id DESC").all();

  const parsed = rows.map((r: any) => ({
    ...r,
    retrieved_sources: JSON.parse(r.retrieved_sources || "[]"),
    tokens_used: JSON.parse(r.tokens_used || "{}"),
  }));
  res.json({ drafts: parsed });
});

app.post("/drafts/:id/review", (req, res) => {
  try {
    const draftId = Number(req.params.id);
    const { action, finalReply, editReason } = req.body;
    if (!["approve", "edit", "reject"].includes(action)) {
      return res.status(400).json({ error: "action must be approve, edit, or reject" });
    }
    const outcome = recordReviewOutcome({ draftId, action, finalReply, editReason });
    res.json(outcome);
  } catch (err: any) {
    res.status(400).json({ error: err?.message || "Review failed" });
  }
});

app.get("/autonomy", (_req, res) => {
  const rows = db.prepare("SELECT * FROM category_autonomy ORDER BY category ASC").all();
  const prompts = db.prepare("SELECT * FROM prompt_versions ORDER BY created_at DESC").all();
  res.json({ categories: rows, prompt_versions: prompts });
});

app.post("/prompts", (req, res) => {
  const { version, instructions, changeNote } = req.body;
  if (!version || !instructions) {
    return res.status(400).json({ error: "version and instructions are required" });
  }
  createPromptVersion(version, instructions, changeNote || "Prompt refinement");
  res.json({ message: `Prompt ${version} activated` });
});

app.post("/prompts/:version/rollback", (req, res) => {
  const ok = rollbackPromptVersion(req.params.version);
  if (!ok) return res.status(404).json({ error: "Prompt version not found" });
  res.json({ message: `Rolled back to ${req.params.version}` });
});

const PORT = 8002;
app.listen(PORT, () => {
  console.log(`Task 2 — Inbox Agent running on http://localhost:${PORT}`);
});