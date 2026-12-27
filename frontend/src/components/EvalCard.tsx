"use client";

import { useEffect, useState } from "react";
import { api, type EvalResults, type LiveEval, type Score } from "@/lib/api";
import { Card } from "./Panels";

const REPORT_URL = "https://github.com/TUSHARARORATA/kavach-ai/blob/main/backend/eval/REPORT.md";

const LANG: Record<string, string> = {
  en: "English",
  hi: "Hindi",
  auto: "Hinglish",
  ta: "Tamil",
  te: "Telugu",
  bn: "Bengali",
  mr: "Marathi",
  kn: "Kannada",
};

const SETS: { key: string; label: string; note: string }[] = [
  { key: "heldout-call", label: "Held-out calls", note: "8 languages, 16 scam types, never tuned on" },
  { key: "external-call", label: "Public dataset", note: "written by other people (BothBosu/scam-dialogue)" },
  { key: "noisy-call", label: "Speech-noise copies", note: "held-out calls with transcription errors" },
  { key: "images-call", label: "Screenshots", note: "UPI collect, QR, SMS, chats + genuine look-alikes" },
  { key: "dev-call", label: "Dev scripts", note: "the 24 we tuned on - shown for honesty" },
];

const SLICE_TABS: { key: string; label: string }[] = [
  { key: "language", label: "By language" },
  { key: "category", label: "By call type" },
  { key: "in_playbooks", label: "Playbook vs unseen" },
];

const pct = (x?: number | null) => (x === undefined || x === null ? "-" : `${Math.round(x * 100)}%`);
const ci = (c?: [number, number] | null) => (c ? `${Math.round(c[0] * 100)}-${Math.round(c[1] * 100)}%` : "");

function sliceName(key: string, v: string) {
  if (key === "language") return LANG[v] ?? v;
  if (key === "in_playbooks") return v === "True" ? "Has a playbook" : v === "False" ? "No playbook (unseen type)" : "Genuine calls";
  return v.replaceAll("_", " ");
}

export function EvalCard() {
  const [r, setR] = useState<EvalResults | null>(null);
  const [slice, setSlice] = useState("language");
  useEffect(() => {
    api.evalResults().then(setR).catch(() => setR({ available: false }));
  }, []);
  if (!r?.available || !r.sets) return null;
  const held = r.sets["heldout-call"];
  const head = held?.systems.kavach;
  const ext = r.sets["external-call"]?.systems.kavach;
  const stream = r.sets["dev-stream"] ?? r.sets["heldout-stream"];
  const sliceRows = held?.slices[slice] ?? {};

  const rules = held?.systems.rules;

  return (
    <Card title="Saved results of the full version (with Gemini)" icon="📊">
      <p className="mb-4 text-sm text-gray-300">
        These numbers were measured on the full version, on data it was never tuned on. The keyword rules used by this browser-only copy caught only <b>{pct(rules?.detection_rate)}</b> of the held-out scam calls on their own.
      </p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat big={pct(head?.detection_rate)} small={`scams caught (${held?.scams ?? 0} held-out)`} sub={ci(head?.detection_ci)} />
        <Stat big={pct(head?.false_alarm_rate)} small={`false alarms (${held?.genuine ?? 0} genuine)`} sub={ci(head?.false_alarm_ci)} />
        <Stat big={pct(ext?.detection_rate)} small="caught on public dataset" sub={ext ? `false alarms ${pct(ext.false_alarm_rate)}` : ""} />
        <Stat
          big={stream?.latency?.first_warning_s ? `${stream.latency.first_warning_s.p50}s` : "-"}
          small="median time to first warning"
          sub={stream?.latency?.gemini_confirm_s ? `Gemini verdict ${stream.latency.gemini_confirm_s.p50}s` : ""}
        />
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <caption className="sr-only">Detection and false-alarm rate per dataset</caption>
          <thead className="text-gray-400">
            <tr>
              <th className="py-1 pr-2 font-semibold">Dataset</th>
              <th className="py-1 pr-2 font-semibold">Items</th>
              <th className="py-1 pr-2 font-semibold">Caught</th>
              <th className="py-1 font-semibold">False alarms</th>
            </tr>
          </thead>
          <tbody>
            {SETS.map(({ key, label, note }) => {
              const b = r.sets?.[key];
              const m = b?.systems.kavach;
              if (!b || !m) return null;
              return (
                <tr key={key} className="border-t border-white/5">
                  <td className="py-1.5 pr-2">
                    <div className="font-semibold text-gray-200">{label}</div>
                    <div className="text-[11px] text-gray-500">{note}</div>
                  </td>
                  <td className="py-1.5 pr-2 text-gray-300">{b.n}</td>
                  <td className="py-1.5 pr-2 text-emerald-300">{pct(m.detection_rate)}</td>
                  <td className="py-1.5 text-amber-300">{pct(m.false_alarm_rate)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {held && (
        <div className="mt-4">
          <div role="tablist" aria-label="Held-out breakdown" className="flex flex-wrap gap-1.5">
            {SLICE_TABS.map((t) => (
              <button
                key={t.key}
                role="tab"
                aria-selected={slice === t.key}
                onClick={() => setSlice(t.key)}
                className={`rounded-full px-3 py-1 text-xs font-semibold ${slice === t.key ? "bg-emerald-500/20 text-emerald-200" : "bg-gray-800 text-gray-400 hover:text-gray-200"}`}
              >
                {t.label}
              </button>
            ))}
          </div>
          <ul className="mt-2 space-y-1.5">
            {Object.entries(sliceRows).map(([v, m]) => (m ? <SliceRow key={v} name={sliceName(slice, v)} m={m} /> : null))}
          </ul>
        </div>
      )}

      <LiveEvalPanel />

      <p className="mt-3 text-xs text-gray-500">
        Kavach as shipped = instant keyword rules OR Gemini (Flash-Lite analyst + Decision&nbsp;1 gate + Gemini&nbsp;4 second opinion when they disagree).
        Ranges are 95% confidence intervals. All calls are synthetic or public; none were recorded from real people. Run {r.generated_at}.{" "}
        <a className="text-emerald-300 underline" href={REPORT_URL} target="_blank" rel="noreferrer">
          Full report
        </a>
      </p>
    </Card>
  );
}

function SliceRow({ name, m }: { name: string; m: Score }) {
  const scamOnly = m.confusion.tp + m.confusion.fn > 0 && m.confusion.fp + m.confusion.tn === 0;
  const genuineOnly = m.confusion.fp + m.confusion.tn > 0 && m.confusion.tp + m.confusion.fn === 0;
  const value = genuineOnly ? 1 - (m.false_alarm_rate ?? 0) : m.detection_rate ?? 0;
  const label = genuineOnly ? `${pct(m.false_alarm_rate)} false alarms` : scamOnly ? `${pct(m.detection_rate)} caught` : `${pct(m.detection_rate)} caught · ${pct(m.false_alarm_rate)} false alarms`;
  return (
    <li className="flex items-center gap-2 text-xs">
      <span className="w-20 shrink-0 truncate capitalize text-gray-300 sm:w-44" title={name}>
        {name}
      </span>
      <span className="relative h-2 min-w-10 flex-1 overflow-hidden rounded-full bg-gray-800" aria-hidden>
        <span className={`absolute inset-y-0 left-0 rounded-full ${genuineOnly ? "bg-sky-400" : "bg-emerald-400"}`} style={{ width: `${Math.round(value * 100)}%` }} />
      </span>
      <span className="w-32 text-right text-gray-400 sm:w-auto sm:whitespace-nowrap">
        {label} <span className="hidden text-gray-600 sm:inline">n={m.n}</span>
      </span>
    </li>
  );
}

function LiveEvalPanel() {
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<LiveEval | null>(null);
  const [err, setErr] = useState("");
  const run = async () => {
    setBusy(true);
    setErr("");
    try {
      setRes(await api.replayEval(8));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not load the recorded run");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mt-4 rounded-xl border border-white/10 bg-gray-950/50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="text-sm font-semibold text-gray-100">Look at the held-out calls</div>
          <div className="text-xs text-gray-400">Shows the recorded Gemini verdicts for 8 random held-out calls (4 scam, 4 genuine), and runs the keyword rules on them now.</div>
        </div>
        <button
          onClick={run}
          disabled={busy}
          className="rounded-lg bg-emerald-500 px-3 py-2 text-sm font-bold text-gray-950 hover:bg-emerald-400 disabled:opacity-60"
        >
          {busy ? "Loading…" : res ? "Show 8 more" : "Show 8 recorded calls"}
        </button>
      </div>
      {err && <p className="mt-2 text-xs text-red-300" role="alert">{err}</p>}
      {res && (
        <div className="mt-3" aria-live="polite">
          <div className="text-sm font-bold text-emerald-300">
            Recorded run of the full version: {res.correct}/{res.scored} correct
          </div>
          <ul className="mt-2 space-y-1.5">
            {res.items.map((it) => (
              <li key={it.id} className="rounded-lg bg-gray-900/80 p-2 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span aria-label={it.correct ? "correct" : it.correct === false ? "wrong" : "not scored"}>
                    {it.correct ? "✅" : it.correct === false ? "❌" : "⚠️"}
                  </span>
                  <span className={`rounded px-1.5 py-0.5 font-bold ${it.label === "scam" ? "bg-red-500/20 text-red-200" : "bg-sky-500/20 text-sky-200"}`}>{it.label}</span>
                  <span className="text-gray-400">{LANG[it.language] ?? it.language}</span>
                  <span className="truncate text-gray-200">{it.title}</span>
                  <span className="ml-auto shrink-0 text-gray-400">
                    {it.error ? "error" : it.flagged ? "WARNED" : "no warning"}
                    {typeof it.p_scam === "number" ? ` · gate ${Math.round(it.p_scam * 100)}%` : ""}
                    {it.second_model ? ` · 2nd: ${it.second_model}` : ""}
                  </span>
                </div>
                <div className="mt-1 truncate text-gray-500">&ldquo;{it.first_line}&rdquo;</div>
                <div className="mt-1 text-amber-200/80">
                  Keyword rules in your browser now: {it.rules_now.level} {it.rules_now.score}/100
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function Stat({ big, small, sub }: { big: string; small: string; sub?: string }) {
  return (
    <div className="rounded-xl bg-gray-800/70 p-3 text-center">
      <div className="text-2xl font-extrabold text-emerald-300">{big}</div>
      <div className="mt-0.5 text-[11px] leading-tight text-gray-400">{small}</div>
      {sub && <div className="mt-0.5 text-[10px] text-gray-500">{sub}</div>}
    </div>
  );
}
