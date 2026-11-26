"use client";

import { useEffect, useMemo, useState } from "react";
import { CheckPanel } from "@/components/CheckPanel";
import { ComplaintModal } from "@/components/ComplaintModal";
import { EvalCard } from "@/components/EvalCard";
import { Gauge } from "@/components/Gauge";
import { GuardianPanel } from "@/components/GuardianPanel";
import { Card, NextSteps, Playbooks, Timeline, Verifications, WhyPanel } from "@/components/Panels";
import { Transcript } from "@/components/Transcript";
import { api } from "@/lib/api";
import { DEMO_SCRIPTS } from "@/lib/demoScripts";
import { LANGUAGES, speechRecognitionSupported } from "@/lib/speech";
import type { RiskLevel } from "@/lib/types";
import { useKavach } from "@/lib/useKavach";

const levelOf = (score: number): RiskLevel => (score >= 70 ? "danger" : score >= 30 ? "caution" : "safe");

export default function Home() {
  const [language, setLanguage] = useState("hi");
  const [userName, setUserName] = useState("");
  const [guardianCode, setGuardianCode] = useState("");
  const [scriptId, setScriptId] = useState(DEMO_SCRIPTS[0].id);
  const [voiceOn, setVoiceOn] = useState(true);
  const [complaintOpen, setComplaintOpen] = useState(false);
  const [micOk, setMicOk] = useState(true);

  const k = useKavach({ guardianCode, userName });
  const s = k.state;

  useEffect(() => {
    // Browser-only values (mic support, saved name/code) are read once after the page loads.
    /* eslint-disable react-hooks/set-state-in-effect */
    setMicOk(speechRecognitionSupported());
    setUserName(localStorage.getItem("kavach.name") ?? "");
    /* eslint-enable react-hooks/set-state-in-effect */
    const saved = localStorage.getItem("kavach.code");
    if (saved) setGuardianCode(saved);
    else
      api
        .newGuardianCode()
        .then((r) => {
          localStorage.setItem("kavach.code", r.code);
          setGuardianCode(r.code);
        })
        .catch(() => {
          const code = Math.random().toString(36).slice(2, 8).toUpperCase();
          localStorage.setItem("kavach.code", code);
          setGuardianCode(code);
        });
  }, []);

  // Pick the score to display: Gemini's verdict wins; while Gemini is thinking, show the instant keyword signal (capped below "danger").
  const { score, level } = useMemo(() => {
    const instant = Math.min(s.heuristic.score, 59);
    const base = s.analysis?.risk_score ?? 0;
    const shown = s.analysis ? (s.pending ? Math.max(base, instant) : base) : instant;
    return { score: shown, level: s.analysis && !s.pending ? s.analysis.risk_level : levelOf(shown) };
  }, [s.analysis, s.heuristic.score, s.pending]);

  const phrases = useMemo(
    () => [...(s.analysis?.red_flags.map((f) => f.quote) ?? []), ...s.heuristic.flags.map((f) => f.match)],
    [s.analysis, s.heuristic.flags],
  );
  const script = DEMO_SCRIPTS.find((d) => d.id === scriptId)!;
  const busy = s.listening || s.demoRunning;
  const danger = level === "danger" && !!s.intervention;

  return (
    <div className={"min-h-screen transition-colors duration-500 " + (danger ? "bg-[radial-gradient(ellipse_at_top,#450a0a,#030712_60%)]" : "bg-[radial-gradient(ellipse_at_top,#052e2b,#030712_55%)]")}>
      <header className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 pt-6">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/20 text-2xl ring-1 ring-emerald-400/40">🛡</div>
          <div>
            <h1 className="text-xl font-extrabold leading-tight">
              Kavach AI <span className="text-emerald-300">कवच</span>
            </h1>
            <p className="text-xs text-gray-400">Your guardian during the call, not after the loss.</p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className={"rounded-full px-3 py-1 font-semibold " + (s.mode === "gemini" ? "bg-emerald-500/15 text-emerald-300" : s.mode === "offline-rules" ? "bg-amber-500/15 text-amber-300" : "bg-gray-800 text-gray-400")}>
            {s.mode === "gemini" ? `Gemini live · ${s.model}` : s.mode === "offline-rules" ? "Offline-rules mode" : "Ready"}
          </span>
          <a href="tel:1930" className="rounded-full bg-red-600 px-3 py-1 font-bold text-white hover:bg-red-500">
            📞 1930
          </a>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-5 px-4 py-6 lg:grid-cols-12">
        {/* ---------------- left: the live call ---------------- */}
        <div className="space-y-5 lg:col-span-7">
          {s.intervention && (
            <div role="alert" className="animate-pulse-border rounded-2xl border-2 border-red-500 bg-red-950/80 p-5 shadow-[0_0_40px_#ef444455]">
              <div className="flex items-center gap-2 text-sm font-extrabold uppercase tracking-widest text-red-300">
                <span className="animate-ping inline-block h-2.5 w-2.5 rounded-full bg-red-400" /> Kavach is speaking{s.speaking ? "…" : ""}
              </div>
              <p className="mt-2 text-2xl font-bold leading-snug text-white">{s.intervention.text}</p>
              {s.intervention.warnedAfterMs !== null && (
                <p className="mt-2 text-xs text-red-200/80">Warned {(s.intervention.warnedAfterMs / 1000).toFixed(1)} s after the last sentence.</p>
              )}
              <div className="mt-4 flex flex-wrap gap-2">
                <button onClick={k.alertFamily} className="rounded-xl bg-white px-4 py-2 text-sm font-bold text-red-700 hover:bg-red-50">
                  Alert family
                </button>
                <button onClick={() => setComplaintOpen(true)} className="rounded-xl bg-red-600 px-4 py-2 text-sm font-bold text-white hover:bg-red-500">
                  Draft 1930 complaint
                </button>
                <button onClick={k.dismissIntervention} className="rounded-xl px-4 py-2 text-sm font-semibold text-red-200 hover:bg-red-900/60">
                  {s.speaking ? "Stop voice" : "Dismiss"}
                </button>
              </div>
            </div>
          )}

          <Card title="Live call protection" icon="🎧">
            <Gauge score={score} level={level} pending={s.pending} />

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl bg-gray-800/60 p-3">
                <label className="text-xs text-gray-400" htmlFor="lang">
                  Language of the call
                </label>
                <select id="lang" value={language} onChange={(e) => setLanguage(e.target.value)} disabled={busy} className="mt-1 w-full rounded-lg border border-white/10 bg-gray-900 px-3 py-2 text-sm outline-none focus:border-emerald-400">
                  {LANGUAGES.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.label}
                    </option>
                  ))}
                </select>
                {s.listening ? (
                  <button onClick={k.stopListening} className="mt-3 w-full rounded-xl bg-gray-700 py-3 font-bold text-white hover:bg-gray-600">
                    ■ Stop listening <span className="ml-1 inline-block h-2 w-2 animate-pulse rounded-full bg-red-400" />
                  </button>
                ) : (
                  <button onClick={() => k.startListening(language)} disabled={s.demoRunning} className="mt-3 w-full rounded-xl bg-emerald-600 py-3 font-bold text-white hover:bg-emerald-500 disabled:opacity-40">
                    🎙 Start protecting my call
                  </button>
                )}
                <p className="mt-2 text-[11px] leading-snug text-gray-500">
                  Put the call on speaker. Audio stays on your device - only the text is analysed and nothing is stored.
                </p>
                {!micOk && <p className="mt-1 text-[11px] text-amber-400">Live mic needs Chrome, Edge or Safari. The demo works everywhere.</p>}
              </div>

              <div className="rounded-xl bg-gray-800/60 p-3">
                <label className="text-xs text-gray-400" htmlFor="demo">
                  Try a recorded scam script
                </label>
                <select id="demo" value={scriptId} onChange={(e) => setScriptId(e.target.value)} disabled={busy} className="mt-1 w-full rounded-lg border border-white/10 bg-gray-900 px-3 py-2 text-sm outline-none focus:border-emerald-400">
                  {DEMO_SCRIPTS.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.scam ? "⚠ " : "✓ "}
                      {d.title}
                    </option>
                  ))}
                </select>
                <p className="mt-1 text-[11px] text-gray-500">{script.subtitle}</p>
                {s.demoRunning ? (
                  <button onClick={k.stopDemo} className="mt-2 w-full rounded-xl bg-gray-700 py-3 font-bold text-white hover:bg-gray-600">
                    ■ Stop demo
                  </button>
                ) : (
                  <button onClick={() => k.playDemo(script, voiceOn)} disabled={s.listening} className="mt-2 w-full rounded-xl bg-indigo-600 py-3 font-bold text-white hover:bg-indigo-500 disabled:opacity-40">
                    ▶ Play demo call
                  </button>
                )}
                <label className="mt-2 flex items-center gap-2 text-xs text-gray-400">
                  <input type="checkbox" checked={voiceOn} onChange={(e) => setVoiceOn(e.target.checked)} /> Play the caller&apos;s voice aloud
                </label>
              </div>
            </div>
            {s.error && <p className="mt-3 rounded-lg bg-red-950/60 p-3 text-sm text-red-300">{s.error}</p>}
            {s.notice && <p className="mt-3 rounded-lg bg-amber-950/50 p-3 text-sm text-amber-300">{s.notice}</p>}
          </Card>

          <Card title="Conversation" icon="💬">
            <Transcript lines={s.transcript} interim={s.interim} phrases={phrases} />
            {s.transcript.length > 0 && (
              <div className="mt-3 text-right">
                <button onClick={() => setComplaintOpen(true)} className="text-sm font-semibold text-sky-400 hover:underline">
                  📝 Draft a 1930 complaint from this call →
                </button>
              </div>
            )}
          </Card>

          <CheckPanel language={language === "auto" ? "auto" : language} />
        </div>

        {/* ---------------- right: reasoning + actions ---------------- */}
        <div className="space-y-5 lg:col-span-5">
          <WhyPanel analysis={s.analysis} flags={s.heuristic.flags} offline={s.source === "offline-rules"} />
          <NextSteps steps={s.analysis?.next_steps ?? []} />
          <GuardianPanel
            code={guardianCode}
            userName={userName}
            onUserName={(n) => {
              setUserName(n);
              localStorage.setItem("kavach.name", n);
            }}
            connected={s.guardianConnected}
            alert={s.guardianAlert}
            onAlert={k.alertFamily}
          />
          <Verifications checks={s.checks} />
          <Playbooks items={s.playbooks} />
          <Timeline items={s.timeline} />
        </div>

        <div className="space-y-5 lg:col-span-12">
          <EvalCard />
          <Card title="How Kavach works" icon="⚙️">
            <div className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
              {[
                ["1 · Listen", "Mic → live transcript in Hindi, English, Hinglish and regional languages. Only text leaves your device."],
                ["2 · Reason", "Instant keyword rules, then Gemini structured analysis grounded in scam playbooks (embedding RAG)."],
                ["3 · Intervene", "Gemini speaks a calm warning in your language and fact-checks claims with Google Search."],
                ["4 · Act", "Alerts your family's phone instantly and drafts a 1930 / cybercrime.gov.in complaint."],
              ].map(([t, d]) => (
                <div key={t} className="rounded-xl bg-gray-800/60 p-4">
                  <div className="font-bold text-emerald-300">{t}</div>
                  <p className="mt-1 text-gray-300">{d}</p>
                </div>
              ))}
            </div>
            <p className="mt-4 text-xs text-gray-500">
              Built on Gemini API (structured output, search grounding, vision, embeddings, text-to-speech) + Google Cloud Run. Prototype tested on scripted calls only. Kavach assists you; it does not replace the 1930 helpline or your bank.
            </p>
          </Card>
        </div>
      </main>

      <ComplaintModal open={complaintOpen} onClose={() => setComplaintOpen(false)} lines={s.transcript} analysis={s.analysis} userName={userName} language={language} />
    </div>
  );
}
