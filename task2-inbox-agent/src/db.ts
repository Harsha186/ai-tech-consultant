import Database from "better-sqlite3";
import path from "path";
import fs from "fs";

const dataDir = path.resolve(__dirname, "..", "data");
if (!fs.existsSync(dataDir)) {
  fs.mkdirSync(dataDir, { recursive: true });
}

export const db = new Database(path.join(dataDir, "inbox_agent.db"));

export function initDb(): void {
  db.exec(`
    CREATE TABLE IF NOT EXISTS inbox_drafts (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      email_id TEXT NOT NULL,
      sender TEXT NOT NULL,
      subject TEXT NOT NULL,
      body TEXT NOT NULL,
      predicted_category TEXT NOT NULL,
      urgency TEXT NOT NULL,
      risk_level TEXT NOT NULL,
      summary TEXT NOT NULL,
      retrieved_sources TEXT NOT NULL,
      kb_status TEXT NOT NULL,
      generated_reply TEXT NOT NULL,
      final_sent_reply TEXT,
      status TEXT DEFAULT 'pending_review', -- pending_review | sent | auto_sent | rejected
      was_edited INTEGER DEFAULT 0,
      edit_reason TEXT,
      prompt_version TEXT NOT NULL,
      model_used TEXT NOT NULL,
      latency_ms INTEGER NOT NULL,
      tokens_used TEXT NOT NULL,
      created_at TEXT NOT NULL,
      reviewed_at TEXT
    );

    CREATE TABLE IF NOT EXISTS category_autonomy (
      category TEXT PRIMARY KEY,
      consecutive_unchanged INTEGER DEFAULT 0,
      auto_send_enabled INTEGER DEFAULT 0,
      total_approved INTEGER DEFAULT 0,
      total_edited INTEGER DEFAULT 0,
      last_updated TEXT
    );

    CREATE TABLE IF NOT EXISTS prompt_versions (
      version TEXT PRIMARY KEY,
      instructions TEXT NOT NULL,
      change_note TEXT NOT NULL,
      is_active INTEGER DEFAULT 0,
      created_at TEXT NOT NULL
    );
  `);

  // Seed v1.0 baseline drafting prompt if empty
  const existingPrompt = db.prepare("SELECT version FROM prompt_versions WHERE version = 'v1.0'").get();
  if (!existingPrompt) {
    db.prepare(
      `INSERT INTO prompt_versions (version, instructions, change_note, is_active, created_at)
       VALUES (?, ?, ?, 1, ?)`
    ).run(
      "v1.0",
      "Write a polite, concise, factual customer support reply grounded strictly in the retrieved Knowledge Brain evidence. Never promise refunds, custom feature timelines, or unverified pricing.",
      "Initial baseline drafting instructions",
      new Date().toISOString()
    );
  }
}