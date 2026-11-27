import type { Analysis, Complaint, ImageVerdict, Playbook } from "./types";

/** In dev the Python API runs on :8080; in production it is served from the same URL as the page. */
export const API_BASE = process.env.NODE_ENV === "development" ? "http://localhost:8080" : "";

export function wsUrl(path: string): string {
  if (process.env.NODE_ENV === "development") return `ws://localhost:8080${path}`;
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${window.location.host}${path}`;
}

async function parse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => fetch(`${API_BASE}/api/health`).then((r) => parse<{ mode: string; model: string; gemini_configured: boolean }>(r)),
  newGuardianCode: () => fetch(`${API_BASE}/api/guardian/new`, { method: "POST" }).then((r) => parse<{ code: string }>(r)),
  analyzeText: (text: string, language: string) =>
    fetch(`${API_BASE}/api/analyze-text`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language }),
    }).then((r) => parse<{ source: string; analysis: Analysis }>(r)),
  analyzeImage: (file: File | Blob, language: string) => {
    const form = new FormData();
    form.append("file", file, (file as File).name || "screenshot.png");
    form.append("language", language);
    return fetch(`${API_BASE}/api/analyze-image`, { method: "POST", body: form }).then((r) => parse<ImageVerdict>(r));
  },
  complaint: (body: {
    transcript: string[];
    scam_type: string;
    red_flags: string[];
    victim_name: string;
    victim_phone: string;
    money_lost: string;
    language: string;
  }) =>
    fetch(`${API_BASE}/api/complaint`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then((r) => parse<Complaint>(r)),
  playbookLibrary: () => fetch(`${API_BASE}/api/playbooks`).then((r) => parse<Playbook[]>(r)),
  evalResults: () => fetch(`${API_BASE}/api/eval-results`).then((r) => parse<EvalResults>(r)),
  liveEval: (n = 8) => fetch(`${API_BASE}/api/eval/live?n=${n}`, { method: "POST" }).then((r) => parse<LiveEval>(r)),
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
}

export interface LiveEval {
  n: number;
  scored: number;
  correct: number;
  elapsed_s: number;
  items: LiveEvalItem[];
}
