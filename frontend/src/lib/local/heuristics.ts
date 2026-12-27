/* The backend's instant keyword rules (backend/heuristics.py), running in the browser.
 * The patterns are exported from Python by tools/export_pages_data.py, never edited by hand. */
import type { Analysis, HeuristicFlag, Playbook, RiskLevel } from "../types";
import playbookData from "./playbooks.json";
import ruleData from "./rules.json";

export type LocalPlaybook = Playbook & { how_it_works: string; red_flags: string[]; what_to_do: string[] };
export const PLAYBOOKS: LocalPlaybook[] = playbookData;
export const PLAYBOOK_BY_ID = new Map(PLAYBOOKS.map((p) => [p.id, p]));

const RULES = ruleData.rules.map((r) => ({ ...r, rx: new RegExp(r.pattern, "isu") }));

export interface HeuristicResult {
  score: number;
  level: RiskLevel;
  flags: HeuristicFlag[];
  playbookIds: string[];
}

export function scan(text: string): HeuristicResult {
  const flags: HeuristicFlag[] = [];
  const playbooks = new Map<string, number>();
  let total = 0;
  for (const rule of RULES) {
    const m = rule.rx.exec(text);
    if (!m) continue;
    total += rule.weight;
    flags.push({ id: rule.id, label: rule.label, match: Array.from(m[0]).slice(0, 80).join("") });
    for (const pb of rule.playbooks) playbooks.set(pb, (playbooks.get(pb) ?? 0) + rule.weight);
  }
  const score = Math.min(100, total);
  return {
    score,
    level: score >= 70 ? "danger" : score >= 30 ? "caution" : "safe",
    flags,
    playbookIds: [...playbooks.entries()].sort((a, b) => b[1] - a[1]).map(([id]) => id),
  };
}

const INTERVENTIONS: Record<string, string> = ruleData.interventions;
export function offlineIntervention(language: string): string {
  return INTERVENTIONS[(language || "en").split("-")[0].toLowerCase()] ?? INTERVENTIONS.en;
}

/** Same as fallback_analysis() in backend/engine.py: a verdict built only from the keyword rules. */
export function rulesAnalysis(h: HeuristicResult, language: string): Analysis {
  const top = PLAYBOOK_BY_ID.get(h.playbookIds[0] ?? "");
  const suspicious = h.score >= 30;
  return {
    risk_score: h.score,
    risk_level: h.level,
    scam_type: top && suspicious ? top.name : "None",
    summary: suspicious ? "Keyword rules found scam signals here." : "Keyword rules found no strong scam signals.",
    red_flags: h.flags.slice(0, 4).map((f) => ({ quote: f.match, why: f.label })),
    intervention: h.level === "danger" ? offlineIntervention(language) : "",
    claims_to_verify: [],
    next_steps: suspicious ? ["Hang up now", "Do not send money or share any OTP/PIN", "Call 1930 to report"] : [],
  };
}
