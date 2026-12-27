"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { BASE_PATH, FULL_VERSION_URL } from "@/lib/site";
import type { Analysis, RedFlag, RiskLevel } from "@/lib/types";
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
  recorded?: string;
}

function fromAnalysis(a: Analysis, kind = "Message"): Result {
  return { kind, score: a.risk_score, level: a.risk_level, scamType: a.scam_type, summary: a.summary, flags: a.red_flags, steps: a.next_steps };
}

interface Sample {
  file: string;
  label: string;
  kind: string;
  /** The words visible in the picture, typed in by hand, because this copy cannot read images. */
  text: string;
  /** A verdict the full version really gave, if one is saved in the repo. */
  recorded?: string;
}

const SAMPLES: Sample[] = [
  {
    file: "/samples/fake-cbi-notice.png",
    label: "Fake CBI arrest warrant",
    kind: "WhatsApp message",
    text: `CENTRAL BUREAU OF INVESTIGATION
FINAL NOTICE - ARREST WARRANT
Your Aadhaar is linked to a money-laundering case (FIR 4471/2026). You are under DIGITAL ARREST. Do not inform anyone. Join video call on Skype immediately.
To close the case, transfer Rs 1,20,000 to the RBI SAFE VERIFICATION ACCOUNT within 2 hours: A/c 5010xxxx7788 IFSC UTIB0001234
Failure will result in immediate arrest.`,
    // Copied from docs/img/screenshot-check.jpg, a screenshot of the deployed full version.
    recorded: "Scam in progress · 100. यह एक अत्यंत खतरनाक धोखाधड़ी का संदेश है जिसमें सीबीआई (CBI) के नाम पर फर्जी गिरफ्तारी वारंट और 'डिजिटल अरेस्ट' का डर दिखाकर पैसे ऐंठे जा रहे हैं।",
  },
  {
    file: "/samples/upi-collect-request.png",
    label: "Fake UPI 'refund' request",
    kind: "UPI collect request",
    text: `PhonePe - Payment request
REFUND-DESK-CARE@ybl is requesting money from you
Rs 4,999.00
Note: Approve to RECEIVE your refund
Enter UPI PIN to receive. Expires in 5 min`,
  },
];

/** "Screenshot Check" tab: input on the left, the verdict on the right. */
export function CheckPanel({ language }: { language: string }) {
  const [text, setText] = useState("");
  const [context, setContext] = useState("");
  const [unreadable, setUnreadable] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  // Reading a picture needs Gemini vision. Say so plainly instead of guessing.
  const checkImage = useCallback((blob: Blob) => {
    setResult(null);
    setPreview(URL.createObjectURL(blob));
    setUnreadable(true);
  }, []);

  const checkText = () => {
    setPreview(null);
    setUnreadable(false);
    // The optional "who sent this?" note is added in front so the rules see the full situation.
    const body = context.trim() ? `Context: ${context.trim()}\n\n${text}` : text;
    setResult(fromAnalysis(api.analyzeText(body, language).analysis));
  };

  const loadSample = (sample: Sample) => {
    setPreview(BASE_PATH + sample.file);
    setUnreadable(false);
    setResult({ ...fromAnalysis(api.analyzeText(sample.text, language).analysis, sample.kind), extracted: sample.text, recorded: sample.recorded });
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

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <Card title="Screenshot, QR & UPI request inspector" icon="📱">
        <p className="mb-4 text-sm text-gray-300">
          Try a sample below or paste a suspicious message. Reading your own screenshots and QR codes needs Gemini vision, which only the full version has.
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
          <p className="mt-0.5 text-xs text-gray-500">PNG, JPEG, WebP · or press Ctrl/Cmd+V · shown here only, never uploaded</p>
          <button onClick={() => fileRef.current?.click()} className="mt-3 rounded-lg bg-blue-600 px-5 py-2 text-sm font-bold text-white hover:bg-blue-500 disabled:opacity-40">
            Choose image
          </button>
          <input ref={fileRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => e.target.files?.[0] && checkImage(e.target.files[0])} />
        </div>

        <div className="mt-4">
          <div className="mb-1.5 text-xs text-gray-400">Or test immediately with sample evidence</div>
          <div className="grid gap-2 sm:grid-cols-2">
            {SAMPLES.map((s) => (
              <button key={s.file} onClick={() => loadSample(s)} className="rounded-lg border border-white/10 px-3 py-2 text-left text-xs text-gray-200 hover:bg-gray-800 disabled:opacity-40">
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
          <button onClick={checkText} disabled={text.trim().length < 5} className="mt-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white hover:bg-emerald-500 disabled:opacity-40">
            Check message
          </button>
        </div>
      </Card>

      <Card title="Verdict (keyword rules)" icon="🛡" className="self-start">
        {unreadable && (
          <p className="mb-3 rounded-lg bg-amber-950/50 p-3 text-sm text-amber-200">
            This browser-only copy cannot read images, so this one was not checked (and not uploaded). Type its text into the message box, or use the{" "}
            <a href={FULL_VERSION_URL} target="_blank" rel="noreferrer" className="underline">
              full version
            </a>
            .
          </p>
        )}
        {!result && !unreadable && (
          <div className="py-12 text-center">
            <div className="text-4xl text-gray-600" aria-hidden>
              🛡
            </div>
            <div className="mt-3 font-semibold text-gray-200">No item inspected yet</div>
            <p className="mx-auto mt-1 max-w-xs text-sm text-gray-500">Click a sample on the left, or paste a message and press Check message.</p>
          </div>
        )}
        {(preview || result) && (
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
                {result.extracted && <p className="mt-3 text-xs text-amber-300">The rules ran on this sample&apos;s text, which was typed in by hand. No image reading happened.</p>}
                {result.recorded && (
                  <div className="mt-3 rounded-lg border border-sky-400/30 bg-sky-950/40 p-3 text-sm text-gray-200">
                    <div className="mb-1 text-xs font-bold text-sky-300">Recorded earlier: Gemini&apos;s verdict on this image in the full version</div>
                    {result.recorded}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
