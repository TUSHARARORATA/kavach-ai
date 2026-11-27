export type RiskLevel = "safe" | "caution" | "danger";

export interface RedFlag {
  quote: string;
  why: string;
}

export interface Analysis {
  risk_score: number;
  risk_level: RiskLevel;
  scam_type: string;
  summary: string;
  red_flags: RedFlag[];
  intervention: string;
  claims_to_verify: string[];
  next_steps: string[];
}

export interface Playbook {
  id: string;
  name: string;
  name_hi: string;
  truth: string;
  sources: { name: string; url: string }[];
}

export interface ClaimCheck {
  claim: string;
  verdict: "scam_pattern" | "legitimate" | "unclear";
  explanation: string;
  sources: { title: string; uri: string }[];
}

export interface ImageVerdict {
  content_kind: string;
  extracted_text: string;
  risk_score: number;
  risk_level: RiskLevel;
  scam_type: string;
  summary: string;
  red_flags: RedFlag[];
  next_steps: string[];
}

export interface Complaint {
  title: string;
  incident_category: string;
  summary: string;
  timeline: string[];
  suspect_identifiers: string[];
  money_status: string;
  evidence_to_attach: string[];
  immediate_actions: string[];
}

export interface HeuristicFlag {
  id: string;
  label: string;
  match: string;
}

export interface TranscriptLine {
  id: number;
  text: string;
  translation?: string;
  speaker: "caller" | "heard" | "kavach";
}

export interface TimelineEntry {
  t: number; // ms since protection started
  kind: "info" | "warn" | "danger" | "ok";
  label: string;
}

/** Messages the server sends over the session WebSocket. */
export type ServerEvent =
  | { type: "ready"; mode: "gemini" | "offline-rules"; model: string }
  | { type: "heuristic"; score: number; level: RiskLevel; flags: HeuristicFlag[] }
  | {
      type: "analysis";
      source: "gemini" | "offline-rules";
      latency_ms: number;
      analysis: Analysis;
      playbooks: Playbook[];
      turns: number;
      stage?: "fast" | "second_opinion";
      model?: string | null;
      decision?: { p_scam: number; model: string } | null;
      held?: boolean;
    }
  | {
      type: "second_opinion";
      model: string | null;
      latency_ms: number;
      risk_level: RiskLevel | null;
      risk_score: number | null;
      final_level: RiskLevel;
    }
  | { type: "intervene"; text: string; risk_score: number }
  | { type: "verification"; check: ClaimCheck }
  | { type: "guardian_alert"; delivered: number; auto: boolean; has_code: boolean }
  | { type: "guardian_status"; connected: number }
  | { type: "error"; message: string; degraded?: boolean }
  | { type: "reset_done" };

export interface GuardianAlert {
  type: "alert";
  user_name: string;
  scam_type: string;
  risk_score: number;
  summary: string;
  quotes: string[];
  auto: boolean;
  sent_at: number;
  replay?: boolean;
}
