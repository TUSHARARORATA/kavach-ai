"use client";

import { useEffect, useState } from "react";
import { api, type EvalResults } from "@/lib/api";
import { Card } from "./Panels";

const pct = (x?: number) => (x === undefined ? "-" : `${Math.round(x * 100)}%`);

export function EvalCard() {
  const [r, setR] = useState<EvalResults | null>(null);
  useEffect(() => {
    api.evalResults().then(setR).catch(() => setR({ available: false }));
  }, []);
  if (!r?.available) return null;
  return (
    <Card title="Measured results (scripted calls)" icon="📊">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat big={pct(r.detection_rate)} small={`scams caught (${r.scam_count})`} />
        <Stat big={pct(r.false_alarm_rate)} small={`false alarms (${r.genuine_count} genuine)`} />
        <Stat big={r.first_warning_p50_s !== undefined ? `${r.first_warning_p50_s}s` : "-"} small="median time to warning" />
        <Stat big={pct(r.within_5s_rate)} small="warned within 5 s" />
      </div>
      <p className="mt-3 text-xs text-gray-500">
        Model: {r.model} · run {r.generated_at}. Each script is fed sentence by sentence through the same engine as the live app. Scripted and synthetic only; no real calls were recorded.
      </p>
    </Card>
  );
}

function Stat({ big, small }: { big: string; small: string }) {
  return (
    <div className="rounded-xl bg-gray-800/70 p-3 text-center">
      <div className="text-2xl font-extrabold text-emerald-300">{big}</div>
      <div className="mt-0.5 text-[11px] leading-tight text-gray-400">{small}</div>
    </div>
  );
}
