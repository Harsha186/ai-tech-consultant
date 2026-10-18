import { GoogleGenAI } from '@google/genai';
import * as dotenv from 'dotenv';
import * as fs from 'fs';
import * as path from 'path';
import * as levenshtein from 'fast-levenshtein';
import { queryKnowledgeBrain, SourceCitation } from '../knowledge-client/client';

dotenv.config();

const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });

export interface ProcessedEmailResult {
  emailId: string;
  category: string;
  riskLevel: string;
  draftReply: string;
  sources: SourceCitation[];
  requiresHuman: boolean;
  consecutiveUnchangedCount: number;
  autonomousEligible: boolean;
}

const consecutiveApprovalCounts: Record<string, number> = {
  how_to: 0,
  troubleshooting: 0,
  project_request: 0,
  refund_cancellation: 0,
  complaint: 0,
  quote_request: 0,
  follow_up: 0
};

export async function processCustomerEmail(email: {
  id: string;
  category: string;
  subject: string;
  body: string;
  riskLevel: string;
}): Promise<ProcessedEmailResult> {
  const policyForcesHuman =
    ['refund_cancellation', 'complaint', 'quote_request'].includes(email.category) ||
    email.riskLevel === 'high';

  const kbResult = await queryKnowledgeBrain(email.body);

  const prompt = `You are an AI support consultant responding to a customer email for a SaaS directory platform.
Email Category: ${email.category}
Subject: ${email.subject}
Customer Message: ${email.body}

Knowledge Documentation from Solution Center:
${kbResult.answer}

Draft a polite, professional, and clear response.
Rules:
1. Cite any specific settings, menu navigation paths, or article names provided by the knowledge documentation.
2. If this is a refund, complaint, or quote request, do NOT make unauthorized financial or timeline commitments. Acknowledge the request politely and indicate a team member will review it.
3. Keep the tone helpful, empathetic, and concise.`;

  let draftText = '';
  try {
    const response = await ai.models.generateContent({
      model: 'gemini-3.8-flash',
      contents: prompt,
    });
    draftText = response.text || '';
  } catch (err) {
    draftText = `Automated acknowledgment: We received your query regarding "${email.subject}". Our technical support team is reviewing it.`;
  }

  const currentCount = consecutiveApprovalCounts[email.category] || 0;
  const isAutonomous = currentCount >= 20 && !policyForcesHuman;

  return {
    emailId: email.id,
    category: email.category,
    riskLevel: email.riskLevel,
    draftReply: draftText,
    sources: kbResult.sources,
    requiresHuman: policyForcesHuman || kbResult.needs_human || !isAutonomous,
    consecutiveUnchangedCount: currentCount,
    autonomousEligible: isAutonomous
  };
}

export function recordHumanReview(
  category: string,
  originalDraft: string,
  finalSent: string,
  wasApprovedDirectly: boolean
): { category: string; newCount: number; autonomousUnlocked: boolean } {
  const distance = levenshtein.get(originalDraft.trim(), finalSent.trim());
  const maxLen = Math.max(originalDraft.length, finalSent.length);
  const similarity = maxLen === 0 ? 1.0 : 1.0 - distance / maxLen;

  if (wasApprovedDirectly && similarity >= 0.98) {
    consecutiveApprovalCounts[category] = (consecutiveApprovalCounts[category] || 0) + 1;
  } else {
    consecutiveApprovalCounts[category] = 0;
  }

  const newCount = consecutiveApprovalCounts[category];
  return {
    category,
    newCount,
    autonomousUnlocked: newCount >= 20
  };
}

async function main() {
  const emailsPath = path.join(__dirname, '..', '..', 'data', 'emails.json');
  const emails = JSON.parse(fs.readFileSync(emailsPath, 'utf8'));

  console.log(`Loaded ${emails.length} customer benchmark emails.`);
  console.log('Testing email EM-003 (How-to: Setting up email accounts) against Task 1 API...');

  const result = await processCustomerEmail(emails[2]);
  console.log('\n--- EMAIL DRAFT GENERATED ---');
  console.log('Email ID:', result.emailId);
  console.log('Category:', result.category);
  console.log('Requires Human Review:', result.requiresHuman);
  console.log('Task 1 Sources Cited:', result.sources.length);
  console.log('\nDraft Reply:\n' + result.draftReply);

  console.log('\n--- TESTING 20-CONSECUTIVE-APPROVAL COUNTER ---');
  let reviewState = recordHumanReview('how_to', result.draftReply, result.draftReply, true);
  console.log(`Approved draft unchanged: how_to streak = ${reviewState.newCount}`);

  reviewState = recordHumanReview('how_to', result.draftReply, 'Completely edited text', false);
  console.log(`Edited draft: how_to streak reset to = ${reviewState.newCount}`);
}

if (require.main === module) {
  main().catch(console.error);
}