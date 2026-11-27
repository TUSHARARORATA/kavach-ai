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
  { file: "/samples/fake-cbi-notice.png", label: "Fake CBI arrest warrant" },
  { file: "/samples/upi-collect-request.png", label: "Fake UPI 'refund' request" },
];

/** "Screenshot Check" tab: input on the left, Gemini's verdict on the right. */
export function CheckPanel({ language }: { language: string }) {
  const [text, setText] = useState("");
  const [context, setContext] = useState("");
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
      // The optional "who sent this?" note is added in front so Gemini sees the full situation.
      const body = context.trim() ? `Context: ${context.trim()}\n\n${text}` : text;
      const r = await api.analyzeText(body, language);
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
    <div className="grid gap-5 lg:grid-cols-2">
      <Card title="Screenshot, QR & UPI request inspector" icon="📱">
        <p className="mb-4 text-sm text-gray-300">
          Upload a forwarded WhatsApp notice, payment QR code or UPI collect request. Gemini inspects seals, urgency demands and hidden debit traps before you tap Pay.
        </p>

        <label className="block text-xs text-gray-400" htmlFor="ctx">
          Optional context (who sent this?)
        </label>
        <input
          id="ctx"
          value={context}
          onChange={(e) => setContext(e.target.value)}
          maxLength={300}
          placeholder="e.g. Caller told me to scan this QR to receive an electricity refund…"
          className="mb-4 mt-1 w-full rounded-lg border border-white/10 bg-gray-800 px-3 py-2 text-sm outline-none focus:border-emerald-400"
        />

        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const f = e.dataTransfer.files?.[0];
            if (f && f.type.startsWith("image/")) checkImage(f);
          }}
          className="rounded-xl border border-dashed border-white/15 bg-gray-950/40 p-6 text-center"
        >
          <div className="text-3xl" aria-hidden>
            🖼
          </div>
          <p className="mt-2 text-sm font-semibold text-gray-200">Drop a screenshot or QR code here</p>
          <p className="mt-0.5 text-xs text-gray-500">PNG, JPEG, WebP · or press Ctrl/Cmd+V · processed once, never stored</p>
          <button onClick={() => fileRef.current?.click()} disabled={busy} className="mt-3 rounded-lg bg-blue-600 px-5 py-2 text-sm font-bold text-white hover:bg-blue-500 disabled:opacity-40">
            Choose image
          </button>
          <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => e.target.files?.[0] && checkImage(e.target.files[0])} />
        </div>

        <div className="mt-4">
          <div className="mb-1.5 text-xs text-gray-400">Or test immediately with sample evidence</div>
          <div className="grid gap-2 sm:grid-cols-2">
            {SAMPLES.map((s) => (
              <button key={s.file} onClick={() => loadSample(s.file)} disabled={busy} className="rounded-lg border border-white/10 px-3 py-2 text-left text-xs text-gray-200 hover:bg-gray-800 disabled:opacity-40">
                {s.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 border-t border-white/10 pt-4">
          <label className="block text-xs text-gray-400" htmlFor="msg">
            Or paste a suspicious SMS / WhatsApp message
          </label>
          <textarea
            id="msg"
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={3}
            maxLength={6000}
            placeholder="Paste the message here…"
            className="mt-1 w-full rounded-xl border border-white/10 bg-gray-800 p-3 text-sm outline-none focus:border-emerald-400"
          />
          <button onClick={checkText} disabled={busy || text.trim().length < 5} className="mt-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white hover:bg-emerald-500 disabled:opacity-40">
            Check message
          </button>
        </div>
      </Card>

      <Card title="Gemini verdict" icon="🛡" className="self-start">
        {busy && <p className="animate-pulse py-10 text-center text-sm text-gray-400">Gemini is examining it…</p>}
        {err && <p className="mb-3 text-sm text-red-400">{err}</p>}
        {!busy && !result && !err && (
          <div className="py-12 text-center">
            <div className="text-4xl text-gray-600" aria-hidden>
              🛡
            </div>
            <div className="mt-3 font-semibold text-gray-200">No item inspected yet</div>
            <p className="mx-auto mt-1 max-w-xs text-sm text-gray-500">Upload any suspicious WhatsApp notice or QR code on the left, or click one of the sample artifacts to inspect it with Gemini multimodal vision.</p>
          </div>
        )}
        {!busy && (preview || result) && (
          <div className="space-y-4">
            {preview && (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={preview} alt="Screenshot being checked" className="max-h-64 w-auto rounded-lg border border-white/10 object-contain" />
            )}
            {result && (
              <div className="min-w-0">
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
    </div>
  );
}
