"use client";

import { useEffect, useRef } from "react";
import type { TranscriptLine } from "@/lib/types";

function escapeRegex(s: string) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Wraps any suspicious phrases in <mark> so the user can SEE what triggered the alarm. */
function Highlighted({ text, phrases }: { text: string; phrases: string[] }) {
  const usable = phrases.map((p) => p.trim()).filter((p) => p.length > 2);
  if (!usable.length) return <>{text}</>;
  const rx = new RegExp(`(${usable.map(escapeRegex).join("|")})`, "gi");
  return (
    <>
      {text.split(rx).map((part, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded bg-red-500/30 px-0.5 text-red-100 underline decoration-red-400 decoration-wavy underline-offset-4">
            {part}
          </mark>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

export function Transcript({ lines, interim, phrases }: { lines: TranscriptLine[]; interim: string; phrases: string[] }) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [lines.length, interim]);

  if (!lines.length && !interim)
    return (
      <div className="flex h-full min-h-[160px] items-center justify-center text-center text-sm text-gray-500">
        The live conversation appears here.
        <br />
        Start listening, or play a demo call.
      </div>
    );

  return (
    <div className="max-h-[340px] space-y-3 overflow-y-auto pr-1" aria-live="polite">
      {lines.map((l) => (
        <div key={l.id} className={l.speaker === "kavach" ? "flex justify-end" : "flex justify-start"}>
          <div
            className={
              "max-w-[88%] rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed " +
              (l.speaker === "kavach"
                ? "border border-emerald-400/40 bg-emerald-500/15 text-emerald-100"
                : l.speaker === "caller"
                  ? "bg-gray-800 text-gray-100"
                  : "bg-gray-800/70 text-gray-100")
            }
          >
            <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-widest text-gray-400">
              {l.speaker === "kavach" ? "🛡 Kavach" : l.speaker === "caller" ? "Caller" : "Heard"}
            </div>
            {l.speaker === "kavach" ? l.text : <Highlighted text={l.text} phrases={phrases} />}
            {l.translation && <div className="mt-1 text-xs italic text-gray-400">{l.translation}</div>}
          </div>
        </div>
      ))}
      {interim && <div className="px-2 text-sm italic text-gray-500">{interim}…</div>}
      <div ref={endRef} />
    </div>
  );
}
