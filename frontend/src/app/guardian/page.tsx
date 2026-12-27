"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { BrowserOnlyNotice } from "@/components/BrowserOnlyNotice";
import { watchAsGuardian } from "@/lib/local/guardian";
import type { GuardianAlert } from "@/lib/types";

/** The guardian's screen. In this browser-only copy it works in a second tab of the same browser. */
export default function GuardianPage() {
  const [code, setCode] = useState("");
  const [watching, setWatching] = useState(false);
  const [alert, setAlert] = useState<GuardianAlert | null>(null);
  const stopWatchingRef = useRef<(() => void) | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const beepRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    // Browser-only value (the ?code= in the link) - can only be read after the page has loaded.
    // Opened without ?code=, the last code used in this browser is filled in.
    const c = new URLSearchParams(window.location.search).get("code") ?? localStorage.getItem("kavach.guardianCode");
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (c) setCode(c.toUpperCase());
  }, []);

  const stopAlarm = useCallback(() => {
    if (beepRef.current) clearInterval(beepRef.current);
    beepRef.current = null;
    navigator.vibrate?.(0);
  }, []);

  const startAlarm = useCallback(() => {
    stopAlarm();
    const ctx = audioCtxRef.current;
    const beep = () => {
      navigator.vibrate?.([400, 150, 400]);
      if (!ctx) return;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "square";
      osc.frequency.value = 880;
      gain.gain.value = 0.25;
      osc.connect(gain).connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.35);
    };
    beep();
    beepRef.current = setInterval(beep, 800);
  }, [stopAlarm]);

  const connect = useCallback(
    (c: string) => {
      stopWatchingRef.current?.();
      stopWatchingRef.current = watchAsGuardian(c, (data) => {
        setAlert(data);
        if (!data.replay) startAlarm();
        if ("Notification" in window && Notification.permission === "granted") {
          try {
            new Notification(`🚨 ${data.user_name} may be getting scammed`, { body: data.summary, requireInteraction: true });
          } catch {
            // Android Chrome only allows notifications from a service worker. The on-page alarm still rings.
          }
        }
      });
    },
    [startAlarm],
  );

  const start = async () => {
    if (code.length < 4) return;
    localStorage.setItem("kavach.guardianCode", code);
    // These need a user tap: sound permission + notification permission.
    audioCtxRef.current = new AudioContext();
    await audioCtxRef.current.resume();
    if ("Notification" in window && Notification.permission === "default") void Notification.requestPermission();
    setWatching(true);
    connect(code);
  };

  useEffect(
    () => () => {
      stopWatchingRef.current?.();
      stopAlarm();
    },
    [stopAlarm],
  );

  if (alert) {
    return (
      <main className="flex min-h-screen flex-col items-center justify-center gap-5 bg-red-700 p-6 text-center text-white" style={{ animation: "flash 1s infinite" }}>
        <div className="text-7xl">🚨</div>
        <h1 className="text-3xl font-extrabold">{alert.user_name} may be getting scammed</h1>
        <p className="text-xl font-semibold">{alert.scam_type}</p>
        <p className="max-w-md text-lg">{alert.summary}</p>
        {alert.quotes.length > 0 && (
          <ul className="max-w-md space-y-1 rounded-xl bg-black/25 p-4 text-left text-base italic">
            {alert.quotes.map((q, i) => (
              <li key={i}>“{q}”</li>
            ))}
          </ul>
        )}
        <p className="max-w-md text-base font-bold">Call them right now and tell them to hang up. Do not let them send money or share an OTP.</p>
        <div className="flex flex-wrap justify-center gap-3">
          <button onClick={stopAlarm} className="rounded-2xl bg-white px-6 py-4 text-lg font-extrabold text-red-700">
            🔇 Silence alarm
          </button>
          <a href="tel:1930" className="rounded-2xl bg-black/40 px-6 py-4 text-lg font-extrabold">
            📞 1930
          </a>
          <button
            onClick={() => {
              stopAlarm();
              setAlert(null);
            }}
            className="rounded-2xl border-2 border-white px-6 py-4 text-lg font-bold"
          >
            I&apos;ve handled it
          </button>
        </div>
      </main>
    );
  }

  return (
    <>
    <BrowserOnlyNotice />
    <main className="mx-auto flex min-h-[85vh] max-w-md flex-col items-center justify-center gap-5 p-6 text-center">
      <div className="text-6xl">🛡</div>
      <h1 className="text-2xl font-extrabold">Kavach · Guardian</h1>
      {!watching ? (
        <>
          <p className="text-gray-300">This is what a trusted family member sees. Tap start and keep this tab open. When Kavach detects a scam call in the other tab, this one rings loudly.</p>
          <input
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            maxLength={8}
            placeholder="PAIRING CODE"
            className="w-full rounded-xl border border-white/20 bg-gray-900 px-4 py-4 text-center font-mono text-2xl tracking-[0.3em] outline-none focus:border-emerald-400"
          />
          <button onClick={start} disabled={code.length < 4} className="w-full rounded-xl bg-emerald-600 py-4 text-lg font-bold hover:bg-emerald-500 disabled:opacity-40">
            Start watching
          </button>
          <p className="text-xs text-gray-500">This copy has no server, so both tabs must be in the same browser. The full version rings a separate phone.</p>
        </>
      ) : (
        <>
          <div className="flex items-center gap-2 rounded-full bg-emerald-500/20 px-4 py-2 text-sm font-semibold text-emerald-300">
            <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-emerald-400" />
            Watching · code {code}
          </div>
          <p className="text-gray-400">All quiet. Keep this screen open and the volume up. You will be alerted the moment a scam is detected.</p>
        </>
      )}
    </main>
    </>
  );
}
