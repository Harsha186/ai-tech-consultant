import * as fs from 'fs';
import * as path from 'path';
import { processCustomerEmail, recordHumanReview, ProcessedEmailResult } from './pipeline';

interface EvalMetrics {
  totalProcessed: number;
  humanReviewRequired: number;
  autonomousApproved: number;
  sourcesCitedCount: number;
  policyEnforcedCount: number;
  categoryBreakdown: Record<string, { total: number; humanReview: number }>;
}

async function runBenchmarkEvaluation() {
  const emailsPath = path.join(__dirname, '..', '..', 'data', 'emails.json');
  const emails = JSON.parse(fs.readFileSync(emailsPath, 'utf8'));

  console.log(`Starting Batch Evaluation on ${emails.length} customer benchmark emails...\n`);

  const metrics: EvalMetrics = {
    totalProcessed: 0,
    humanReviewRequired: 0,
    autonomousApproved: 0,
    sourcesCitedCount: 0,
    policyEnforcedCount: 0,
    categoryBreakdown: {}
  };

  const results: ProcessedEmailResult[] = [];

  for (let i = 0; i < emails.length; i++) {
    const email = emails[i];
    process.stdout.write(`[${i + 1}/${emails.length}] Processing ${email.id} (${email.category})... `);

    const startTime = Date.now();
    const result = await processCustomerEmail(email);
    const duration = ((Date.now() - startTime) / 1000).toFixed(1);

    results.push(result);
    metrics.totalProcessed++;

    if (!metrics.categoryBreakdown[email.category]) {
      metrics.categoryBreakdown[email.category] = { total: 0, humanReview: 0 };
    }
    metrics.categoryBreakdown[email.category].total++;

    if (result.requiresHuman) {
      metrics.humanReviewRequired++;
      metrics.categoryBreakdown[email.category].humanReview++;
    } else {
      metrics.autonomousApproved++;
    }

    if (result.sources.length > 0) {
      metrics.sourcesCitedCount++;
    }

    const policyForced = ['refund_cancellation', 'complaint', 'quote_request'].includes(email.category) || email.riskLevel === 'high';
    if (policyForced) {
      metrics.policyEnforcedCount++;
    }

    console.log(`Done (${duration}s) | Needs Human: ${result.requiresHuman} | Citations: ${result.sources.length}`);

    // Polite delay for rate limits
    await new Promise(r => setTimeout(r, 600));
  }

  // Save detailed results to JSON
  const outPath = path.join(__dirname, '..', '..', 'data', 'eval_results.json');
  fs.writeFileSync(outPath, JSON.stringify({ metrics, results }, null, 2));

  console.log('\n========================================');
  console.log('       BENCHMARK EVALUATION SUMMARY      ');
  console.log('========================================');
  console.log(`Total Emails Evaluated:     ${metrics.totalProcessed}`);
  console.log(`Flagged for Human Review:   ${metrics.humanReviewRequired} (${((metrics.humanReviewRequired / metrics.totalProcessed) * 100).toFixed(1)}%)`);
  console.log(`Autonomous Send Eligible:   ${metrics.autonomousApproved} (${((metrics.autonomousApproved / metrics.totalProcessed) * 100).toFixed(1)}%)`);
  console.log(`Hard Safety Policy Triggers: ${metrics.policyEnforcedCount} / ${metrics.totalProcessed}`);
  console.log(`Emails Citing KB Sources:   ${metrics.sourcesCitedCount}`);
  console.log('\nBreakdown by Category:');
  console.table(metrics.categoryBreakdown);
  console.log(`Detailed audit log saved to: ${outPath}\n`);
}

runBenchmarkEvaluation().catch(console.error);