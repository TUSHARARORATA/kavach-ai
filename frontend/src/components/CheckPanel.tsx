"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { Analysis, ImageVerdict, RedFlag, RiskLevel } from "@/lib/types";
import { LEVEL_COLOR, LEVEL_WORDS } from "./Gauge";
import { Card } from "./Panels";

interface Result {
  kind: string;
  score: number;
  level: RiskLevel;
  scamType: string;
  summary: string;
  flags: RedFlag[];
  steps: string[];
  extracted?: string;
  source?: string;
}

function fromAnalysis(a: Analysis, source: string): Result {
  return { kind: "Message", score: a.risk_score, level: a.risk_level, scamType: a.scam_type, summary: a.summary, flags: a.red_flags, steps: a.next_steps, source };
}
function fromImage(v: ImageVerdict): Result {
  return { kind: v.content_kind, score: v.risk_score, level: v.risk_level, scamType: v.scam_type, summary: v.summary, flags: v.red_flags, steps: v.next_steps, extracted: v.extracted_text };
}

const SAMPLES = [
  { file: "/samples/upi-collect-request.png", label: "UPI 'refund' request" },
  { file: "/samples/fake-cbi-notice.png", label: "Fake CBI notice" },
];

export function CheckPanel({ language }: { language: string }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const checkImage = useCallback(
    async (blob: Blob) => {
      setBusy(true);
      setErr(null);
      setResult(null);
      setPreview(URL.createObjectURL(blob));
      try {
        setResult(fromImage(await api.analyzeImage(blob, language)));
      } catch (e) {
        setErr(e instanceof Error ? e.message : "Could not check the image");
      } finally {
        setBusy(false);
      }
    },
    [language],
  );

  const checkText = async () => {
    setBusy(true);
    setErr(null);
    setResult(null);
    setPreview(null);
    try {
      const r = await api.analyzeText(text, language);
      setResult(fromAnalysis(r.analysis, r.source));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not check the message");
    } finally {
      setBusy(false);
    }
  };

  // Let people paste a screenshot straight from the clipboard (Cmd/Ctrl+V).
  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      const file = Array.from(e.clipboardData?.files ?? []).find((f) => f.type.startsWith("image/"));
      if (file) {
        e.preventDefault();
        checkImage(file);
      }
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
  }, [checkImage]);

  const loadSample = async (file: string) => checkImage(await (await fetch(file)).blob());

  return (
    <Card title="Check a message or screenshot" icon="📱">
      <p className="mb-3 text-sm text-gray-300">Got a suspicious SMS, WhatsApp, QR code or UPI request? Paste the text, drop a screenshot, or press Ctrl/Cmd+V.</p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={3}
        maxLength={6000}
        placeholder="Paste the message here…"
        className="w-full rounded-xl border border-white/10 bg-gray-800 p-3 text-sm outline-none focus:border-emerald-400"
      />
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <button onClick={checkText} disabled={busy || text.trim().length < 5} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white hover:bg-emerald-500 disabled:opacity-40">
          Check message
        </button>
        <button onClick={() => fileRef.current?.click()} disabled={busy} className="rounded-lg bg-gray-700 px-4 py-2 text-sm font-bold text-white hover:bg-gray-600 disabled:opacity-40">
          Upload screenshot
        </button>
        <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => e.target.files?.[0] && checkImage(e.target.files[0])} />
        <span className="text-xs text-gray-500">or try:</span>
        {SAMPLES.map((s) => (
          <button key={s.file} onClick={() => loadSample(s.file)} disabled={busy} className="rounded-lg border border-white/10 px-3 py-1.5 text-xs text-gray-200 hover:bg-gray-800 disabled:opacity-40">
            {s.label}
          </button>
        ))}
      </div>
      {busy && <p className="mt-3 animate-pulse text-sm text-gray-400">Gemini is examining it…</p>}
      {err && <p className="mt-3 text-sm text-red-400">{err}</p>}
      {(preview || result) && !busy && (
        <div className="mt-4 flex flex-col gap-4 sm:flex-row">
          {preview && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={preview} alt="Screenshot being checked" className="max-h-56 w-auto rounded-lg border border-white/10 object-contain sm:max-w-[40%]" />
          )}
          {result && (
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full px-3 py-1 text-xs font-extrabold text-black" style={{ background: LEVEL_COLOR[result.level] }}>
                  {LEVEL_WORDS[result.level]} · {result.score}
                </span>
                <span className="text-xs text-gray-400">{result.kind}</span>
                {result.scamType && result.scamType !== "None" && <span className="text-xs font-semibold text-red-300">{result.scamType}</span>}
              </div>
              <p className="mt-2 text-sm text-gray-100">{result.summary}</p>
              {result.flags.length > 0 && (
                <ul className="mt-2 space-y-1.5 text-sm">
                  {result.flags.map((f, i) => (
                    <li key={i} className="rounded-lg bg-gray-800/70 p-2.5">
                      <span className="font-semibold text-red-300">“{f.quote}”</span> <span className="text-gray-300">- {f.why}</span>
                    </li>
                  ))}
                </ul>
              )}
              {result.steps.length > 0 && (
                <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm text-gray-200">
                  {result.steps.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              )}
              {result.source === "offline-rules" && <p className="mt-2 text-xs text-amber-400">Offline-rules mode (Gemini unreachable).</p>}
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
