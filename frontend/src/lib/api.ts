import { draftComplaint, type ComplaintInput } from "./local/complaint";
import { PLAYBOOKS, rulesAnalysis, scan } from "./local/heuristics";
import { BASE_PATH } from "./site";
import type { Analysis, RiskLevel } from "./types";

/* Browser-only copy: what the full version asks its server for is answered here, in the page.
 * The only network requests are for this site's own static files. */

async function dataFile<T>(name: string): Promise<T> {
  const res = await fetch(`${BASE_PATH}/data/${name}`);
  if (!res.ok) throw new Error(`Could not load ${name}`);
  return res.json();
}

interface RecordedCall {
  id: string;
  label: "scam" | "genuine";
  language: string;
  category: string;
  in_playbooks: boolean | null;
  title: string;
  turns: string[];
  recorded: { fast_level: RiskLevel; p_scam: number | null; second_model: string | null; final_level: RiskLevel; rules_level: RiskLevel; rules_score: number };
}

function sample<T>(items: T[], n: number): T[] {
  const pool = [...items];
  return Array.from({ length: Math.min(n, pool.length) }, () => pool.splice(Math.floor(Math.random() * pool.length), 1)[0]);
}

export const api = {
  newGuardianCode: (): string => {
    const alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"; // no look-alike characters
    return Array.from(crypto.getRandomValues(new Uint32Array(6)), (n) => alphabet[n % alphabet.length]).join("");
  },
  analyzeText: (text: string, language: string): { source: string; analysis: Analysis } => ({ source: "offline-rules", analysis: rulesAnalysis(scan(text), language) }),
  complaint: (body: ComplaintInput) => draftComplaint(body),
  playbookLibrary: () => PLAYBOOKS,
  evalResults: () => dataFile<EvalResults>("eval-results.json"),

  /** Replays the verdicts Gemini gave these held-out calls in the saved evaluation, and runs the keyword rules on them now. */
  replayEval: async (n = 8): Promise<LiveEval> => {
    const calls = await dataFile<RecordedCall[]>("heldout-recorded.json");
    const chosen = sample([...sample(calls.filter((c) => c.label === "scam"), n / 2), ...sample(calls.filter((c) => c.label === "genuine"), n / 2)], n);
    const items = chosen.map(({ turns, recorded, ...c }): LiveEvalItem => {
      const flagged = recorded.rules_level === "danger" || recorded.final_level === "danger"; // same rule as run_eval.py
      const now = scan(turns.join("\n"));
      return { ...c, ...recorded, flagged, correct: flagged === (c.label === "scam"), first_line: (turns[0] ?? "").slice(0, 160), rules_now: { score: now.score, level: now.level } };
    });
    return { n: items.length, scored: items.length, correct: items.filter((i) => i.correct).length, items };
  },
};

export interface Score {
  n: number;
  confusion: { tp: number; fn: number; fp: number; tn: number };
  detection_rate: number | null;
  detection_ci: [number, number] | null;
  false_alarm_rate: number | null;
  false_alarm_ci: [number, number] | null;
  precision: number | null;
  f1: number | null;
  accuracy: number;
}

export interface EvalSet {
  set: string;
  mode: "call" | "stream";
  n: number;
  scams: number;
  genuine: number;
  systems: Record<string, Score | null>;
  slices: Record<string, Record<string, Score | null>>;
  latency?: {
    first_warning_s: { p50: number; p95: number; n: number } | null;
    gemini_confirm_s: { p50: number; p95: number; n: number } | null;
    gemini_share: number | null;
    analyses_total: number;
  };
}

export interface EvalResults {
  available: boolean;
  generated_at?: string;
  systems?: Record<string, string>;
  models?: { fast: string[]; decision: string; second_opinion: string[]; embeddings: string };
  sets?: Record<string, EvalSet>;
  noise_pairs?: { pairs: number; same_verdict_rate: number } | null;
}

export interface LiveEvalItem {
  id: string;
  label: "scam" | "genuine";
  language: string;
  category: string;
  in_playbooks: boolean | null;
  title: string;
  fast_level?: string;
  p_scam?: number | null;
  second_model?: string | null;
  final_level?: string;
  rules_level?: string;
  error?: string | null;
  flagged: boolean | null;
  correct: boolean | null;
  first_line: string;
  /** The keyword rules, run in this browser just now. */
  rules_now: { score: number; level: RiskLevel };
}

export interface LiveEval {
  n: number;
  scored: number;
  correct: number;
  items: LiveEvalItem[];
}
