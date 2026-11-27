"use client";

import { useEffect, useMemo, useState } from "react";
import { CheckPanel } from "@/components/CheckPanel";
import { ComplaintModal } from "@/components/ComplaintModal";
import { EvalCard } from "@/components/EvalCard";
import { Gauge } from "@/components/Gauge";
import { GuardianPanel } from "@/components/GuardianPanel";
import { InstallButton } from "@/components/InstallButton";
import { Card, NextSteps, Playbooks, Timeline, Verifications, WhyPanel } from "@/components/Panels";
import { PlaybookLibrary } from "@/components/PlaybookLibrary";
import { Transcript } from "@/components/Transcript";
import { api } from "@/lib/api";
import { DEMO_SCRIPTS } from "@/lib/demoScripts";
import { LANGUAGES, speechRecognitionSupported } from "@/lib/speech";
import type { RiskLevel } from "@/lib/types";
import { useKavach } from "@/lib/useKavach";

const levelOf = (score: number): RiskLevel => (score >= 70 ? "danger" : score >= 30 ? "caution" : "safe");

type Tab = "shield" | "check" | "complaint" | "guardian";
const TABS: { id: Tab; label: string }[] = [
  { id: "shield", label: "Live Shield" },
  { id: "check", label: "Screenshot Check" },
  { id: "complaint", label: "1930 Complaint" },
  { id: "guardian", label: "Guardian View" },
];

const STEPS = [
  ["01. Listen", "Live audio & text", "text-sky-400"],
  ["02. Reason", "Playbooks & Search", "text-amber-400"],
  ["03. Intervene", "Calm voice alert", "text-red-400"],
  ["04. Act", "Guardian & 1930 report", "text-emerald-400"],
] as const;

export default function Home() {
  const [tab, setTab] = useState<Tab>("shield");
  const [source, setSource] = useState<"recorded" | "mic">("recorded");
  const [language, setLanguage] = useState("hi");
  const [userName, setUserName] = useState("");
  const [guardianCode, setGuardianCode] = useState("");
  const [scriptId, setScriptId] = useState(DEMO_SCRIPTS[0].id);
  const [voiceOn, setVoiceOn] = useState(true);
  const [typed, setTyped] = useState("");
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

  // The "60s Scam Demo" button in the header: jump to Live Shield and play the headline scam call.
  const runHeadlineDemo = () => {
    const first = DEMO_SCRIPTS[0];
    setTab("shield");
    setSource("recorded");
    setScriptId(first.id);
    k.playDemo(first, voiceOn);
  };

  const submitTyped = () => {
    if (!typed.trim() || s.listening || s.demoRunning) return;
    k.sendTyped(typed, language);
    setTyped("");
  };

  return (
    <div className={"min-h-screen transition-colors duration-500 " + (danger ? "bg-[radial-gradient(ellipse_at_top,#450a0a,#030712_60%)]" : "bg-[radial-gradient(ellipse_at_top,#0b1b3a,#030712_55%)]")}>
      {/* ------------------------------------------------------------ header + tabs */}
      <header className="no-print sticky top-0 z-40 border-b border-white/10 bg-gray-950/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <span className="text-xl" aria-hidden>
              🛡
            </span>
            <h1 className="text-lg font-extrabold leading-none">
              Kavach AI <span className="text-sm font-semibold text-emerald-300">कवच</span>
            </h1>
          </div>

          <nav role="tablist" aria-label="Kavach sections" className="order-last -mx-1 flex w-full gap-1 overflow-x-auto md:order-none md:mx-0 md:w-auto">
            {TABS.map((t) => (
              <button
                key={t.id}
                role="tab"
                aria-selected={tab === t.id}
                onClick={() => setTab(t.id)}
                className={"relative whitespace-nowrap border-b-2 px-3 py-2 text-sm font-semibold transition-colors " + (tab === t.id ? "border-blue-500 text-white" : "border-transparent text-gray-400 hover:text-gray-200")}
              >
                {t.label}
                {t.id === "shield" && danger && tab !== "shield" && <span className="absolute right-0.5 top-1.5 h-2 w-2 animate-ping rounded-full bg-red-500" />}
                {t.id === "guardian" && s.guardianConnected > 0 && <span className="ml-1.5 inline-block h-1.5 w-1.5 rounded-full bg-emerald-400" aria-label="guardian connected" />}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2 text-xs">
            <span className={"hidden rounded-full px-3 py-1 font-semibold sm:inline " + (s.mode === "gemini" ? "bg-emerald-500/15 text-emerald-300" : s.mode === "offline-rules" ? "bg-amber-500/15 text-amber-300" : "bg-gray-800 text-gray-400")}>
              {s.mode === "gemini" ? `Gemini live · ${s.model}` : s.mode === "offline-rules" ? "Offline-rules mode" : "Ready"}
            </span>
            <InstallButton compact />
            <a href="tel:1930" className="rounded-full bg-red-600 px-3 py-1.5 font-bold text-white hover:bg-red-500">
              📞 1930
            </a>
            <button onClick={runHeadlineDemo} className="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-bold text-white hover:bg-blue-500">
              60s Scam Demo
            </button>
          </div>
        </div>
      </header>

      {/* ------------------------------------------------------------------- hero */}
      <section className="no-print mx-auto flex max-w-6xl flex-wrap items-end justify-between gap-6 px-4 pb-2 pt-8">
        <div>
          <p className="text-xs text-gray-400">Multilingual call guardian · I4C, RBI &amp; NPCI playbooks · Ephemeral audio privacy</p>
          <h2 className="mt-2 text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl">
            Stops financial scam calls
            <br />
            while the call is still happening.
          </h2>
        </div>
        <ol className="grid grid-cols-2 gap-x-8 gap-y-3 text-xs sm:grid-cols-4">
          {STEPS.map(([t, d, c]) => (
            <li key={t}>
              <div className={"font-bold " + c}>{t}</div>
              <div className="text-gray-500">{d}</div>
            </li>
          ))}
        </ol>
      </section>

      <main className="mx-auto max-w-6xl px-4 py-6">
        {/* ================================================================ LIVE SHIELD */}
        {tab === "shield" && (
          <div className="grid gap-5 lg:grid-cols-12">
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
                    <button onClick={() => setTab("complaint")} className="rounded-xl bg-red-600 px-4 py-2 text-sm font-bold text-white hover:bg-red-500">
                      Draft 1930 complaint
                    </button>
                    <button onClick={k.dismissIntervention} className="rounded-xl px-4 py-2 text-sm font-semibold text-red-200 hover:bg-red-900/60">
                      {s.speaking ? "Stop voice" : "Dismiss"}
                    </button>
                  </div>
                </div>
              )}

              {/* ---- call source */}
              <Card title="Call source" icon="🎧">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div role="tablist" aria-label="Call source" className="inline-flex rounded-lg bg-gray-800 p-1 text-sm">
                    {(
                      [
                        ["recorded", "Recorded call scripts"],
                        ["mic", "Live microphone"],
                      ] as const
                    ).map(([id, label]) => (
                      <button
                        key={id}
                        role="tab"
                        aria-selected={source === id}
                        onClick={() => setSource(id)}
                        disabled={busy}
                        className={"rounded-md px-3 py-1.5 font-semibold transition-colors disabled:opacity-60 " + (source === id ? "bg-gray-950 text-white" : "text-gray-400 hover:text-gray-200")}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                  <div className="flex items-center gap-2">
                    <label className="sr-only" htmlFor="lang">
                      Language of the call
                    </label>
                    <select id="lang" value={language} onChange={(e) => setLanguage(e.target.value)} disabled={busy} className="rounded-lg border border-white/10 bg-gray-900 px-3 py-2 text-sm outline-none focus:border-emerald-400">
                      {LANGUAGES.map((l) => (
                        <option key={l.code} value={l.code}>
                          {l.label}
                        </option>
                      ))}
                    </select>
                    <button
                      onClick={() => setVoiceOn((v) => !v)}
                      aria-pressed={voiceOn}
                      className={"rounded-lg border px-3 py-2 text-sm font-semibold " + (voiceOn ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300" : "border-white/10 text-gray-400")}
                    >
                      {voiceOn ? "🔊 Voice on" : "🔇 Voice off"}
                    </button>
                  </div>
                </div>

                {source === "recorded" ? (
                  <div className="mt-4">
                    <label className="text-xs text-gray-400" htmlFor="demo">
                      Select a recorded scam or genuine baseline call
                    </label>
                    <select id="demo" value={scriptId} onChange={(e) => setScriptId(e.target.value)} disabled={busy} className="mt-1 w-full rounded-lg border border-white/10 bg-gray-900 px-3 py-2.5 text-sm outline-none focus:border-emerald-400">
                      {DEMO_SCRIPTS.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.scam ? "⚠ " : "✓ "}
                          {d.title}
                        </option>
                      ))}
                    </select>
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
                      <p className="min-w-0 flex-1 text-sm leading-snug text-gray-400">{script.subtitle}</p>
                      {s.demoRunning ? (
                        <button onClick={k.stopDemo} className="rounded-xl bg-gray-700 px-6 py-3 font-bold text-white hover:bg-gray-600">
                          ■ Stop demo
                        </button>
                      ) : (
                        <button onClick={() => k.playDemo(script, voiceOn)} disabled={s.listening} className="rounded-xl bg-blue-600 px-6 py-3 font-bold text-white hover:bg-blue-500 disabled:opacity-40">
                          ▶ Play call demo
                        </button>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="mt-4">
                    <p className="text-sm leading-snug text-gray-300">Put the call on speaker. Audio stays on your device - only the text is analysed and nothing is stored.</p>
                    {s.listening ? (
                      <button onClick={k.stopListening} className="mt-3 w-full rounded-xl bg-gray-700 py-3 font-bold text-white hover:bg-gray-600">
                        ■ Stop listening <span className="ml-1 inline-block h-2 w-2 animate-pulse rounded-full bg-red-400" />
                      </button>
                    ) : (
                      <button onClick={() => k.startListening(language)} disabled={s.demoRunning || !micOk} className="mt-3 w-full rounded-xl bg-emerald-600 py-3 font-bold text-white hover:bg-emerald-500 disabled:opacity-40">
                        🎙 Start protecting my call
                      </button>
                    )}
                    {!micOk && <p className="mt-2 text-xs text-amber-400">Live mic needs Chrome, Edge or Safari. The recorded scripts work everywhere.</p>}
                  </div>
                )}
                {s.error && <p className="mt-3 rounded-lg bg-red-950/60 p-3 text-sm text-red-300">{s.error}</p>}
                {s.notice && <p className="mt-3 rounded-lg bg-amber-950/50 p-3 text-sm text-amber-300">{s.notice}</p>}
              </Card>

              {/* ---- transcript */}
              <Card title="Live call transcript & interventions" icon="💬">
                <div className="-mt-1 mb-3 flex items-center justify-between text-xs text-gray-500">
                  <span>Private by design · ephemeral session memory only; audio is never stored</span>
                  <span>{s.transcript.length} turns</span>
                </div>
                <Transcript lines={s.transcript} interim={s.interim} phrases={phrases} />
                <form
                  className="mt-3 flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    submitTyped();
                  }}
                >
                  <label className="sr-only" htmlFor="typed">
                    Type what the caller says
                  </label>
                  <input
                    id="typed"
                    value={typed}
                    onChange={(e) => setTyped(e.target.value)}
                    disabled={busy}
                    maxLength={500}
                    placeholder="Type what the caller says (e.g. 'CBI officer: stay on video call, transfer ₹50,000')…"
                    className="min-w-0 flex-1 rounded-lg border border-white/10 bg-gray-800 px-3 py-2.5 text-sm outline-none focus:border-emerald-400 disabled:opacity-50"
                  />
                  <button type="submit" disabled={busy || !typed.trim()} className="rounded-lg bg-gray-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-gray-600 disabled:opacity-40">
                    Analyze
                  </button>
                </form>
              </Card>
            </div>

            {/* ---- right column: risk, reasoning, fact-check */}
            <div className="space-y-5 lg:col-span-5">
              <Card title="Live call risk assessment" icon="📈">
                <Gauge score={score} level={level} pending={s.pending} />
                <p className="mt-1 text-center text-sm text-gray-400">
                  {s.analysis ? "" : "Start a demo or type a caller sentence. Kavach stays silent on genuine calls and speaks only when scam pressure appears."}
                </p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  <button onClick={k.alertFamily} className="rounded-xl border border-white/10 bg-gray-800/70 px-3 py-3 text-sm font-bold text-gray-100 hover:bg-gray-800">
                    Alert family guardian
                  </button>
                  <button onClick={() => setTab("complaint")} className="rounded-xl border border-white/10 bg-gray-800/70 px-3 py-3 text-sm font-bold text-gray-100 hover:bg-gray-800">
                    Draft 1930 complaint
                  </button>
                </div>
                {s.guardianAlert && (
                  <p className={"mt-2 text-xs " + (s.guardianAlert.delivered > 0 ? "text-emerald-300" : "text-amber-300")}>
                    {s.guardianAlert.delivered > 0 ? `${s.guardianAlert.auto ? "Automatically alerted" : "Alerted"} ${s.guardianAlert.delivered} phone(s).` : "Alert sent, but no guardian phone is connected yet - open the Guardian View tab."}
                  </p>
                )}
              </Card>

              <WhyPanel analysis={s.analysis} flags={s.heuristic.flags} offline={s.source === "offline-rules"} />
              <NextSteps steps={s.analysis?.next_steps ?? []} />

              {s.checks.length ? (
                <Verifications checks={s.checks} />
              ) : (
                <Card title="Google Search fact-check" icon="🌐">
                  <p className="text-sm text-gray-400">When a caller makes an official claim (e.g. a CBI arrest warrant, an RBI &ldquo;safe account&rdquo; or a customs parcel), Kavach verifies it live against I4C, RBI and NPCI advisories using Google Search.</p>
                </Card>
              )}
              <Playbooks items={s.playbooks} />
              <Timeline items={s.timeline} />
            </div>
          </div>
        )}

        {/* ========================================================== SCREENSHOT CHECK */}
        {tab === "check" && <CheckPanel language={language === "auto" ? "auto" : language} />}

        {/* ============================================================ 1930 COMPLAINT */}
        {tab === "complaint" && (
          <div className="space-y-5">
            <ComplaintModal open inline onClose={() => setTab("shield")} lines={s.transcript} analysis={s.analysis} userName={userName} language={language} />
            <PlaybookLibrary />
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
                Built on Gemini API (structured output, search grounding, vision, embeddings) + Google Cloud Run. Prototype tested on scripted calls only. Kavach assists you; it does not replace the 1930 helpline or your bank.
              </p>
            </Card>
          </div>
        )}

        {/* ============================================================= GUARDIAN VIEW */}
        {tab === "guardian" && (
          <div className="grid gap-5 lg:grid-cols-2">
            <Card title="Family guardian · second-phone view" icon="📱">
              <div className="flex items-center justify-between text-xs">
                <span className="text-gray-400">{userName ? `Protecting ${userName}` : "Protecting you"}</span>
                <span className={"font-mono " + (s.guardianConnected > 0 ? "text-emerald-300" : "text-gray-500")}>{s.guardianConnected > 0 ? `Live sync connected · ${s.guardianConnected} device(s)` : "Waiting for a guardian phone"}</span>
              </div>
              {s.guardianAlert && s.guardianAlert.delivered > 0 ? (
                <div className="mt-6 rounded-xl border border-red-500/50 bg-red-950/50 p-6 text-center">
                  <div className="text-4xl" aria-hidden>
                    🚨
                  </div>
                  <div className="mt-2 text-lg font-bold text-red-200">Alert sent to {s.guardianAlert.delivered} phone(s)</div>
                  <p className="mt-1 text-sm text-red-200/80">Your guardian&apos;s phone is ringing a loud alarm right now.</p>
                </div>
              ) : (
                <div className="mt-6 rounded-xl border border-white/10 bg-gray-950/40 p-8 text-center">
                  <div className="text-4xl text-emerald-400" aria-hidden>
                    ✓
                  </div>
                  <div className="mt-2 text-lg font-bold">All clear · passive monitoring active</div>
                  <p className="mx-auto mt-1 max-w-sm text-sm text-gray-400">The paired phone buzzes and lights up the moment Kavach detects a high-risk scam call. Run the 60-second demo to see it happen live.</p>
                </div>
              )}
              <button onClick={runHeadlineDemo} className="mt-4 w-full rounded-xl bg-blue-600 py-3 font-bold text-white hover:bg-blue-500">
                Run the 60s scam demo and watch the guardian phone
              </button>
            </Card>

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
          </div>
        )}
      </main>

      <footer className="no-print mx-auto max-w-6xl border-t border-white/10 px-4 py-6 text-xs text-gray-500">
        <div className="flex flex-wrap justify-between gap-2">
          <span>Kavach AI (कवच) · National Cybercrime Helpline 1930 · cybercrime.gov.in</span>
          <span>Private by design · call audio is never stored on disk</span>
        </div>
      </footer>
    </div>
  );
}
