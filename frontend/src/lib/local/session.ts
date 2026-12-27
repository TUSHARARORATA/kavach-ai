/* The rules-only path of backend/engine.py, running in the browser instead of behind a WebSocket.
 * It takes the same messages and emits the same events, so the UI code stays the same. */
import type { Analysis, ServerEvent } from "../types";
import { GuardianHub } from "./guardian";
import { offlineIntervention, PLAYBOOK_BY_ID, rulesAnalysis, scan } from "./heuristics";

const REINTERVENE_SCORE_JUMP = 15;
const REINTERVENE_COOLDOWN_MS = 25_000;

export type ClientMessage =
  | { type: "start"; language: string; guardian_code: string; user_name: string }
  | { type: "transcript"; text: string; final: boolean }
  | { type: "set_guardian"; guardian_code: string }
  | { type: "alert_guardian" };

export class LocalSession {
  private hub: GuardianHub;
  private language = "auto";
  private userName = "";
  private code = "";
  private utterances: string[] = [];
  private lastSignal = "";
  private last: Analysis | null = null;
  private intervened: { score: number; at: number } | null = null;

  constructor(private emit: (e: ServerEvent) => void) {
    this.hub = new GuardianHub((connected) => emit({ type: "guardian_status", connected }));
  }

  send(m: ClientMessage) {
    if (m.type === "start") {
      this.language = m.language;
      this.userName = m.user_name;
      this.utterances = [];
      this.lastSignal = "";
      this.last = null;
      this.intervened = null;
      this.emit({ type: "ready", mode: "offline-rules", model: "" });
      this.setGuardian(m.guardian_code);
    } else if (m.type === "set_guardian") this.setGuardian(m.guardian_code);
    else if (m.type === "alert_guardian") void this.alertGuardian(false);
    else this.feed(m.text, m.final);
  }

  close() {
    this.hub.close();
  }

  private setGuardian(code: string) {
    this.code = code;
    if (code) this.hub.watch(code);
  }

  private feed(raw: string, final: boolean) {
    const text = raw.trim().slice(0, 2000);
    if (!text || this.utterances.length >= 300) return;
    const started = performance.now();
    if (final) this.utterances.push(text);
    const h = scan([...this.utterances, ...(final ? [] : [text])].join("\n"));

    const signal = `${h.score}/${h.flags.length}`;
    if (signal !== this.lastSignal) {
      this.lastSignal = signal;
      this.emit({ type: "heuristic", score: h.score, level: h.level, flags: h.flags });
    }
    if (!final) return;

    const analysis = rulesAnalysis(h, this.language);
    this.last = analysis;
    this.emit({
      type: "analysis",
      source: "offline-rules",
      latency_ms: performance.now() - started,
      analysis,
      playbooks: h.playbookIds.slice(0, 2).flatMap((id) => PLAYBOOK_BY_ID.get(id) ?? []),
      turns: this.utterances.length,
    });
    if (h.level !== "danger") return;

    const now = Date.now();
    const first = !this.intervened;
    const jumped = this.intervened && h.score - this.intervened.score >= REINTERVENE_SCORE_JUMP && now - this.intervened.at >= REINTERVENE_COOLDOWN_MS;
    if (first || jumped) {
      this.intervened = { score: h.score, at: now };
      this.emit({ type: "intervene", text: offlineIntervention(this.language), risk_score: h.score });
    }
    if (first) void this.alertGuardian(true);
  }

  private async alertGuardian(auto: boolean) {
    const a = this.last;
    const delivered = this.code
      ? await this.hub.alert({
          user_name: this.userName || "Your family member",
          scam_type: a?.scam_type ?? "Possible scam call",
          risk_score: a?.risk_score ?? 0,
          summary: a?.summary ?? "They pressed the alert button during a suspicious call.",
          quotes: a?.red_flags.slice(0, 3).map((f) => f.quote) ?? [],
          auto,
        })
      : 0;
    this.emit({ type: "guardian_alert", delivered, auto, has_code: Boolean(this.code) });
  }
}
