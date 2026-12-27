"use client";

import { useEffect, useState } from "react";
import { BASE_PATH } from "@/lib/site";
import { Card } from "./Panels";

interface Props {
  code: string;
  userName: string;
  onUserName: (n: string) => void;
  connected: number;
  alert: { delivered: number; auto: boolean } | null;
  onAlert: () => void;
}

export function GuardianPanel({ code, userName, onUserName, connected, alert, onAlert }: Props) {
  const [origin, setOrigin] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    // window only exists in the browser, so this can't be computed during the static build.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setOrigin(window.location.origin);
  }, []);
  const link = code && origin ? `${origin}${BASE_PATH}/guardian/?code=${code}` : "";

  return (
    <Card title="Family guardian" icon="👨‍👩‍👧">
      <p className="mb-3 text-sm text-gray-300">
        Open the guardian screen in a <b>second tab of this browser</b> and tap Start watching. When a scam is detected here, that tab rings a loud alarm. In the full version this is a family member&apos;s own phone, paired by QR code.
      </p>
      <label className="mb-3 block text-xs text-gray-400">
        Your name (shown to your guardian)
        <input
          value={userName}
          onChange={(e) => onUserName(e.target.value)}
          placeholder="e.g. Asha"
          maxLength={40}
          className="mt-1 w-full rounded-lg border border-white/10 bg-gray-800 px-3 py-2 text-sm text-white outline-none focus:border-emerald-400"
        />
      </label>
      {link ? (
        <div>
          <div>
            <div className="text-xs text-gray-400">Pairing code</div>
            <div className="font-mono text-2xl font-extrabold tracking-[0.25em] text-white">{code}</div>
            <div className="mt-2 flex flex-wrap gap-2">
              <button
                onClick={() => {
                  navigator.clipboard?.writeText(link);
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1500);
                }}
                className="rounded-lg bg-gray-800 px-3 py-1.5 text-xs font-semibold text-gray-100 hover:bg-gray-700"
              >
                {copied ? "Copied ✓" : "Copy link"}
              </button>
              <a href={link} target="_blank" rel="noreferrer" className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500">
                Open guardian tab
              </a>
            </div>
          </div>
        </div>
      ) : (
        <div className="text-sm text-gray-500">Creating pairing code…</div>
      )}
      <div className="mt-4 flex items-center justify-between rounded-lg bg-gray-800/70 px-3 py-2 text-sm">
        <span className="flex items-center gap-2">
          <span className={"h-2.5 w-2.5 rounded-full " + (connected > 0 ? "bg-emerald-400 shadow-[0_0_8px_#34d399]" : "bg-gray-600")} />
          {connected > 0 ? `${connected} guardian tab${connected > 1 ? "s" : ""} connected` : "No guardian connected yet"}
        </span>
        <button onClick={onAlert} className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-red-500">
          Alert family now
        </button>
      </div>
      {alert && (
        <p className={"mt-2 text-xs " + (alert.delivered > 0 ? "text-emerald-300" : "text-amber-300")}>
          {alert.delivered > 0
            ? `${alert.auto ? "Automatically alerted" : "Alerted"} ${alert.delivered} guardian tab(s).`
            : "No guardian tab is open yet, so nothing rang. Open it with the button above."}
        </p>
      )}
    </Card>
  );
}
