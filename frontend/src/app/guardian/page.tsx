"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { InstallButton } from "@/components/InstallButton";
import { wsUrl } from "@/lib/api";
import type { GuardianAlert } from "@/lib/types";

/** The family member's phone. Open this page, tap "Start watching" and keep it open. */
export default function GuardianPage() {
  const [code, setCode] = useState("");
  const [watching, setWatching] = useState(false);
  const [online, setOnline] = useState(false);
  const [alert, setAlert] = useState<GuardianAlert | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const beepRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const watchRef = useRef(false);

  useEffect(() => {
    // Browser-only value (the ?code= in the link) - can only be read after the page has loaded.
    // The installed app opens /guardian/ without ?code=, so the last code is remembered on this phone.
    const c = new URLSearchParams(window.location.search).get("code") ?? localStorage.getItem("kavach.guardianCode");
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
    function open(c: string) {
      const ws = new WebSocket(wsUrl(`/ws/guardian/${c}`));
      wsRef.current = ws;
      ws.onopen = () => setOnline(true);
      ws.onmessage = (m) => {
        const data = JSON.parse(m.data);
        if (data.type !== "alert") return;
        setAlert(data);
        if (!data.replay) startAlarm();
        if ("Notification" in window && Notification.permission === "granted") {
          new Notification(`🚨 ${data.user_name} may be getting scammed`, { body: data.summary, requireInteraction: true });
        }
      };
      ws.onclose = () => {
        setOnline(false);
        if (watchRef.current) setTimeout(() => open(c), 2000); // reconnect automatically
      };
    },
    [startAlarm],
  );

  const start = async () => {
    if (code.length < 4) return;
    localStorage.setItem("kavach.guardianCode", code);
    // These need a user tap: sound permission + notification permission.
    audioCtxRef.current = new AudioContext();
    await audioCtxRef.current.resume();
    if ("Notification" in window && Notification.permission === "default") await Notification.requestPermission();
    watchRef.current = true;
    setWatching(true);
    connect(code);
  };

  useEffect(() => {
    if (!watching) return;
    const ping = setInterval(() => wsRef.current?.readyState === WebSocket.OPEN && wsRef.current.send("ping"), 20000);
    return () => clearInterval(ping);
  }, [watching]);

  useEffect(
    () => () => {
      watchRef.current = false;
      wsRef.current?.close();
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
    <main className="mx-auto flex min-h-screen max-w-md flex-col items-center justify-center gap-5 p-6 text-center">
      <div className="text-6xl">🛡</div>
      <h1 className="text-2xl font-extrabold">Kavach · Guardian</h1>
      {!watching ? (
        <>
          <p className="text-gray-300">You are the trusted family guardian. Enter the pairing code, tap start, and keep this page open. If a scam call is detected, this phone will ring loudly.</p>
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
          <InstallButton appName="Kavach Guardian" />
          <p className="text-xs text-gray-500">Installing puts the guardian alarm on your home screen so it is one tap away.</p>
        </>
      ) : (
        <>
          <div className={"flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold " + (online ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-300")}>
            <span className={"h-2.5 w-2.5 rounded-full " + (online ? "animate-pulse bg-emerald-400" : "bg-amber-400")} />
            {online ? `Watching · code ${code}` : "Reconnecting…"}
          </div>
          <p className="text-gray-400">All quiet. Keep this screen open and the volume up. You will be alerted the moment a scam is detected.</p>
        </>
      )}
    </main>
  );
}
