import type { Analysis, ClaimCheck, HeuristicFlag, Playbook, TimelineEntry } from "@/lib/types";

export function Card({ title, icon, children, className = "" }: { title: string; icon?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={"rounded-2xl border border-white/10 bg-gray-900/70 p-5 backdrop-blur " + className}>
      <h2 className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-gray-400">
        {icon && <span aria-hidden>{icon}</span>}
        {title}
      </h2>
      {children}
    </section>
  );
}

export function WhyPanel({ analysis, flags, offline }: { analysis: Analysis | null; flags: HeuristicFlag[]; offline: boolean }) {
  return (
    <Card title="Why Kavach is worried" icon="🔍">
      {!analysis && !flags.length && <p className="text-sm text-gray-500">Nothing suspicious yet.</p>}
      {analysis && (
        <>
          {analysis.scam_type && analysis.scam_type !== "None" && (
            <div className="mb-2 inline-block rounded-full bg-red-500/15 px-3 py-1 text-xs font-bold text-red-300">{analysis.scam_type}</div>
          )}
          <p className="text-[15px] leading-relaxed text-gray-100">{analysis.summary}</p>
          {offline && <p className="mt-2 text-xs text-amber-400">Offline-rules mode: Gemini could not be reached, so only keyword rules are active.</p>}
          <ul className="mt-3 space-y-2">
            {analysis.red_flags.map((f, i) => (
              <li key={i} className="rounded-lg bg-gray-800/70 p-3 text-sm">
                <span className="font-semibold text-red-300">“{f.quote}”</span>
                <div className="mt-0.5 text-gray-300">{f.why}</div>
              </li>
            ))}
          </ul>
        </>
      )}
      {!analysis && flags.length > 0 && (
        <ul className="space-y-1.5 text-sm text-amber-300">
          {flags.map((f) => (
            <li key={f.id}>⚠ {f.label}</li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export function NextSteps({ steps }: { steps: string[] }) {
  if (!steps.length) return null;
  return (
    <Card title="What to do now" icon="✅">
      <ol className="space-y-2">
        {steps.map((s, i) => (
          <li key={i} className="flex gap-3 text-[15px] text-gray-100">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-500/20 text-xs font-bold text-emerald-300">{i + 1}</span>
            {s}
          </li>
        ))}
      </ol>
    </Card>
  );
}

const VERDICT_STYLE = {
  scam_pattern: { label: "Known scam pattern", cls: "bg-red-500/20 text-red-300" },
  legitimate: { label: "Legitimate", cls: "bg-emerald-500/20 text-emerald-300" },
  unclear: { label: "Unclear", cls: "bg-amber-500/20 text-amber-300" },
} as const;

export function Verifications({ checks }: { checks: ClaimCheck[] }) {
  if (!checks.length) return null;
  return (
    <Card title="Fact-checked with Google Search" icon="🌐">
      <div className="space-y-4">
        {checks.map((c, i) => (
          <div key={i}>
            <div className="text-sm font-semibold text-gray-200">Claim: “{c.claim}”</div>
            <span className={"mt-1 inline-block rounded-full px-2.5 py-0.5 text-xs font-bold " + VERDICT_STYLE[c.verdict].cls}>{VERDICT_STYLE[c.verdict].label}</span>
            <p className="mt-1.5 text-sm text-gray-300">{c.explanation}</p>
            {c.sources.length > 0 && (
              <ul className="mt-1.5 space-y-0.5 text-xs">
                {c.sources.map((s, j) => (
                  <li key={j}>
                    <a href={s.uri} target="_blank" rel="noreferrer" className="text-sky-400 hover:underline">
                      ↗ {s.title}
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </Card>
  );
}

export function Playbooks({ items }: { items: Playbook[] }) {
  if (!items.length) return null;
  return (
    <Card title="Matched scam playbooks (RAG)" icon="📚">
      <div className="space-y-4">
        {items.map((p) => (
          <div key={p.id}>
            <div className="text-sm font-bold text-gray-100">
              {p.name} <span className="font-normal text-gray-400">· {p.name_hi}</span>
            </div>
            <p className="mt-1 text-sm text-gray-300">
              <span className="font-semibold text-emerald-300">The truth: </span>
              {p.truth}
            </p>
            <div className="mt-1 flex flex-wrap gap-x-3 text-xs">
              {p.sources.map((s) => (
                <a key={s.url} href={s.url} target="_blank" rel="noreferrer" className="text-sky-400 hover:underline">
                  ↗ {s.name}
                </a>
              ))}
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}

const DOT = { info: "bg-sky-400", warn: "bg-amber-400", danger: "bg-red-500", ok: "bg-emerald-400" } as const;

export function Timeline({ items }: { items: TimelineEntry[] }) {
  if (!items.length) return null;
  return (
    <Card title="Live agent log" icon="⏱">
      <ul className="max-h-56 space-y-2 overflow-y-auto pr-1 text-sm">
        {items.map((e, i) => (
          <li key={i} className="flex items-start gap-2.5">
            <span className={"mt-1.5 h-2 w-2 shrink-0 rounded-full " + DOT[e.kind]} />
            <span className="w-11 shrink-0 font-mono text-xs text-gray-500">{(e.t / 1000).toFixed(1)}s</span>
            <span className="text-gray-200">{e.label}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
