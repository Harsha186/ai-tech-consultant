import axios from 'axios';
import * as dotenv from 'dotenv';
dotenv.config();

const KB_URL = process.env.KNOWLEDGE_BRAIN_URL || 'http://localhost:8000/api/v1/query';

export interface SourceCitation {
  title: string;
  url: string;
  section: string;
  relevance_score: number;
}

export interface KBResponse {
  status: 'answered' | 'insufficient_evidence' | 'escalated';
  answer: string;
  confidence: number;
  sources: SourceCitation[];
  needs_human: boolean;
  escalation_id?: string;
}

export async function queryKnowledgeBrain(question: string): Promise<KBResponse> {
  try {
    const res = await axios.post<KBResponse>(KB_URL, { question }, { timeout: 15000 });
    return res.data;
  } catch (error) {
    return {
      status: 'insufficient_evidence',
      answer: 'Task 1 Knowledge Brain API is unreachable or returned an error.',
      confidence: 0.0,
      sources: [],
      needs_human: true
    };
  }
}