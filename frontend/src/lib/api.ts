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
};

export interface EvalResults {
  available: boolean;
  model?: string;
  generated_at?: string;
  scam_count?: number;
  genuine_count?: number;
  detection_rate?: number;
  false_alarm_rate?: number;
  caution_on_genuine_rate?: number;
  first_warning_p50_s?: number;
  first_warning_p95_s?: number;
  within_5s_rate?: number;
  gemini_confirm_p50_s?: number;
  gemini_share?: number;
  analyses_total?: number;
  analyses_from_gemini?: number;
  mode?: string;
}
