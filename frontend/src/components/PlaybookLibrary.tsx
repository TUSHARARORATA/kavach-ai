"use client";

import { api } from "@/lib/api";
import { Card } from "./Panels";

/** The official scam guidance Kavach grounds its answers in (shown on the Complaint tab, like the reference app). */
export function PlaybookLibrary() {
  const items = api.playbookLibrary();
  if (!items.length) return null;
  return (
    <Card title="Scam-playbook grounding (official sources)" icon="📚">
      <p className="mb-4 text-sm text-gray-400">Kavach matches what the caller says to these playbooks, written from I4C, RBI and NPCI guidance.</p>
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {items.map((p) => (
          <div key={p.id} className="rounded-xl border border-white/10 bg-gray-950/40 p-4">
            <div className="text-xs font-semibold text-sky-300">{p.sources[0]?.name ?? "Advisory"}</div>
            <div className="mt-1 font-bold text-gray-100">
              {p.name} <span className="font-normal text-gray-500">· {p.name_hi}</span>
            </div>
            <p className="mt-1.5 text-sm leading-snug text-gray-400">{p.truth}</p>
          </div>
        ))}
      </div>
    </Card>
  );
}
