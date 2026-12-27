"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import type { Analysis, Complaint, TranscriptLine } from "@/lib/types";

interface Props {
  open: boolean;
  /** Render as a normal page section (the "1930 Complaint" tab) instead of a pop-up. */
  inline?: boolean;
  onClose: () => void;
  lines: TranscriptLine[];
  analysis: Analysis | null;
  userName: string;
}

function toText(c: Complaint, name: string, phone: string): string {
  return [
    c.title,
    `Category: ${c.incident_category}`,
    name || phone ? `Complainant: ${name} ${phone}`.trim() : "",
    "",
    "WHAT HAPPENED",
    c.summary,
    "",
    "TIMELINE",
    ...c.timeline.map((t, i) => `${i + 1}. ${t}`),
    "",
    "SUSPECT IDENTIFIERS",
    ...(c.suspect_identifiers.length ? c.suspect_identifiers.map((s) => `- ${s}`) : ["- None captured"]),
    "",
    `MONEY STATUS: ${c.money_status}`,
    "",
    "EVIDENCE TO ATTACH",
    ...c.evidence_to_attach.map((s) => `- ${s}`),
    "",
    "IMMEDIATE ACTIONS",
    ...c.immediate_actions.map((s, i) => `${i + 1}. ${s}`),
  ]
    .filter((l) => l !== undefined)
    .join("\n");
}

export function ComplaintModal({ open, inline = false, onClose, lines, analysis, userName }: Props) {
  // Follows the saved name until the user types their own.
  const [typedName, setName] = useState<string | null>(null);
  const name = typedName ?? userName;
  const [phone, setPhone] = useState("");
  const [lost, setLost] = useState("No money lost");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [c, setC] = useState<Complaint | null>(null);
  const [copied, setCopied] = useState(false);

  if (!open && !inline) return null;

  const generate = () => {
    setBusy(true);
    setErr(null);
    try {
      const transcript = lines.filter((l) => l.speaker !== "kavach").map((l) => l.text);
      setC(
        api.complaint({
          transcript,
          scam_type: analysis?.scam_type ?? "Unknown",
          red_flags: analysis?.red_flags.map((f) => f.quote) ?? [],
          victim_name: name,
          victim_phone: phone,
          money_lost: lost,
        }),
      );
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not draft the complaint");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className={inline ? "" : "fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/70 p-4 backdrop-blur-sm"}
      {...(inline ? {} : { role: "dialog", "aria-modal": true, "aria-label": "Complaint draft" })}
    >
      <div className={inline ? "w-full rounded-2xl border border-white/10 bg-gray-900/70 p-6" : "my-8 w-full max-w-2xl rounded-2xl border border-white/10 bg-gray-900 p-6 shadow-2xl"}>
        <div className="no-print mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold">📝 1930 / cybercrime.gov.in complaint</h2>
          {!inline && (
            <button onClick={onClose} className="rounded-lg px-3 py-1 text-gray-400 hover:bg-gray-800" aria-label="Close">
              ✕
            </button>
          )}
        </div>

        {!c && (
          <div className="no-print space-y-3">
            <p className="text-sm text-gray-300">Kavach fills a complaint template with what was said on this call. Add your details, then generate. (No AI here: the full version drafts it with Gemini.)</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" className="rounded-lg border border-white/10 bg-gray-800 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
              <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Your phone (optional)" className="rounded-lg border border-white/10 bg-gray-800 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
            </div>
            <select value={lost} onChange={(e) => setLost(e.target.value)} className="w-full rounded-lg border border-white/10 bg-gray-800 px-3 py-2 text-sm outline-none focus:border-emerald-400">
              <option>No money lost</option>
              <option>Yes - I transferred money (add details in the complaint)</option>
              <option>Yes - I shared OTP / PIN / card details</option>
            </select>
            {err && <p className="text-sm text-red-400">{err}</p>}
            <button onClick={generate} disabled={busy || !lines.length} className="w-full rounded-xl bg-emerald-600 py-3 font-bold text-white hover:bg-emerald-500 disabled:opacity-50">
              {busy ? "Drafting…" : "Generate complaint"}
            </button>
            {!lines.length && <p className="text-xs text-amber-400">Start a call or demo first so there is something to report.</p>}
          </div>
        )}

        {c && (
          <>
            <p className="no-print mb-4 rounded-lg bg-amber-950/50 p-3 text-xs text-amber-200">Template draft built from the call text, not written by AI. Check every line before you file it.</p>
            <div id="complaint-print" className="space-y-4 text-[15px] text-gray-100">
              <div>
                <div className="text-xs uppercase tracking-widest text-gray-400">{c.incident_category}</div>
                <h3 className="text-xl font-bold">{c.title}</h3>
                {(name || phone) && (
                  <div className="text-sm text-gray-400">
                    Complainant: {name} {phone}
                  </div>
                )}
              </div>
              <Section title="What happened">{c.summary}</Section>
              <Section title="Timeline">
                <ol className="list-decimal space-y-1 pl-5">
                  {c.timeline.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ol>
              </Section>
              <Section title="Suspect identifiers">
                {c.suspect_identifiers.length ? (
                  <ul className="list-disc space-y-1 pl-5">
                    {c.suspect_identifiers.map((t, i) => (
                      <li key={i}>{t}</li>
                    ))}
                  </ul>
                ) : (
                  "None captured in the conversation. Add the caller's number from your call log."
                )}
              </Section>
              <Section title="Money status">{c.money_status}</Section>
              <Section title="Evidence to attach">
                <ul className="list-disc space-y-1 pl-5">
                  {c.evidence_to_attach.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ul>
              </Section>
              <Section title="Do this now">
                <ol className="list-decimal space-y-1 pl-5 font-semibold">
                  {c.immediate_actions.map((t, i) => (
                    <li key={i}>{t}</li>
                  ))}
                </ol>
              </Section>
            </div>
            <div className="no-print mt-5 flex flex-wrap gap-2">
              <a href="tel:1930" className="rounded-xl bg-red-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-red-500">
                📞 Call 1930
              </a>
              <a href="https://cybercrime.gov.in" target="_blank" rel="noreferrer" className="rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-sky-500">
                File on cybercrime.gov.in ↗
              </a>
              <button onClick={() => window.print()} className="rounded-xl bg-gray-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-gray-600">
                🖨 Save as PDF
              </button>
              <button
                onClick={() => {
                  navigator.clipboard?.writeText(toText(c, name, phone));
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1500);
                }}
                className="rounded-xl bg-gray-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-gray-600"
              >
                {copied ? "Copied ✓" : "Copy text"}
              </button>
              <button onClick={() => setC(null)} className="rounded-xl px-4 py-2.5 text-sm text-gray-400 hover:bg-gray-800">
                Redo
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="mb-1 text-xs font-bold uppercase tracking-widest text-emerald-300">{title}</div>
      <div className="text-gray-100">{children}</div>
    </div>
  );
}
