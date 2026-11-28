"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE, wsUrl } from "./api";
import type { DemoScript } from "./demoScripts";
import { browserSpeak, cancelBrowserSpeech, createRecognizer, LANGUAGES, speechRecognitionSupported } from "./speech";
import type {
  Analysis,
  ClaimCheck,
  HeuristicFlag,
  Playbook,
  RiskLevel,
  ServerEvent,
  TimelineEntry,
  TranscriptLine,
} from "./types";

/* eslint-disable @typescript-eslint/no-explicit-any */

export interface KavachState {
  connected: boolean;
  mode: "gemini" | "offline-rules" | "unknown";
  model: string;
  listening: boolean;
  demoRunning: boolean;
  speaking: boolean;
  pending: boolean; // an analysis is in flight
  transcript: TranscriptLine[];
  interim: string;
  heuristic: { score: number; level: RiskLevel; flags: HeuristicFlag[] };
  analysis: Analysis | null;
  source: "gemini" | "offline-rules" | null;
  latencyMs: number | null;
  playbooks: Playbook[];
  checks: ClaimCheck[];
  intervention: { text: string; at: number; warnedAfterMs: number | null } | null;
  guardianConnected: number;
  guardianAlert: { delivered: number; auto: boolean } | null;
  timeline: TimelineEntry[];
  notice: string | null;
  error: string | null;
}

const initial: KavachState = {
  connected: false,
  mode: "unknown",
  model: "",
  listening: false,
  demoRunning: false,
  speaking: false,
  pending: false,
  transcript: [],
  interim: "",
  heuristic: { score: 0, level: "safe", flags: [] },
  analysis: null,
  source: null,
  latencyMs: null,
  playbooks: [],
  checks: [],
  intervention: null,
  guardianConnected: 0,
  guardianAlert: null,
  timeline: [],
  notice: null,
  error: null,
};

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export function useKavach(opts: { guardianCode: string; userName: string }) {
  const [s, setS] = useState<KavachState>(initial);
  const patch = useCallback((p: Partial<KavachState> | ((prev: KavachState) => Partial<KavachState>)) => {
    setS((prev) => ({ ...prev, ...(typeof p === "function" ? p(prev) : p) }));
  }, []);

  const wsRef = useRef<WebSocket | null>(null);
  const recRef = useRef<any>(null);
  const wantListenRef = useRef(false);
  const speakingRef = useRef(false);
  // The browser-voice sentence the demo caller is speaking right now (null when silent).
  const callerSpeechRef = useRef<Promise<void> | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const speakResolveRef = useRef<(() => void) | null>(null);
  const t0Ref = useRef(0);
  const idRef = useRef(0);
  const langRef = useRef("hi");
  const lastFinalAtRef = useRef(0);
  const lastInterimSentRef = useRef(0);
  const demoAbortRef = useRef(false);
  const typedSessionRef = useRef(false); // true while the user is typing caller sentences by hand
  const optsRef = useRef(opts);
  useEffect(() => {
    optsRef.current = opts; // keep the latest guardian code / name available to callbacks
  });

  const addTimeline = useCallback(
    (kind: TimelineEntry["kind"], label: string) => {
      const t = t0Ref.current ? Date.now() - t0Ref.current : 0;
      patch((p) => ({ timeline: [...p.timeline, { t, kind, label }] }));
    },
    [patch],
  );

  const addLine = useCallback(
    (text: string, speaker: TranscriptLine["speaker"], translation?: string) => {
      patch((p) => ({ transcript: [...p.transcript, { id: ++idRef.current, text, speaker, translation }] }));
    },
    [patch],
  );

  /* ---------------------------------------------------------------- speaking */
  const stopSpeaking = useCallback(() => {
    cancelBrowserSpeech();
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    speakResolveRef.current?.();
    speakResolveRef.current = null;
    speakingRef.current = false;
    patch({ speaking: false });
  }, [patch]);

  const startRecognition = useCallback(() => {
    if (!wantListenRef.current || speakingRef.current) return;
    try {
      recRef.current?.start();
    } catch {
      /* already started */
    }
  }, []);

  /** Kavach's voice: Gemini TTS first, browser voice as a fallback. Mic is paused so it does not hear itself. */
  const speakKavach = useCallback(
    async (text: string) => {
      stopSpeaking();
      speakingRef.current = true;
      patch({ speaking: true });
      try {
        recRef.current?.abort();
      } catch {}
      try {
        const res = await fetch(`${API_BASE}/api/tts`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text }),
        });
        if (!res.ok) throw new Error("tts unavailable");
        const url = URL.createObjectURL(await res.blob());
        const audio = new Audio(url);
        audioRef.current = audio;
        await new Promise<void>((resolve, reject) => {
          speakResolveRef.current = resolve;
          audio.onended = () => resolve();
          audio.onerror = () => reject(new Error("audio error"));
          audio.play().catch(reject);
        });
      } catch {
        if (speakingRef.current) {
          const langObj = LANGUAGES.find((l) => l.code === langRef.current);
          await new Promise<void>((resolve) => {
            speakResolveRef.current = resolve;
            browserSpeak(text, langObj?.speech ?? "en-IN", { pitch: 1.05 }).then(resolve);
          });
        }
      } finally {
        audioRef.current = null;
        speakResolveRef.current = null;
        speakingRef.current = false;
        patch({ speaking: false });
        startRecognition();
      }
    },
    [patch, startRecognition, stopSpeaking],
  );

  /* ---------------------------------------------------------------- websocket */
  const handleEvent = useCallback(
    (ev: ServerEvent) => {
      switch (ev.type) {
        case "ready":
          patch({ connected: true, mode: ev.mode, model: ev.model });
          break;
        case "heuristic":
          patch({ heuristic: { score: ev.score, level: ev.level, flags: ev.flags } });
          if (ev.level !== "safe") addTimeline("warn", `Instant signal: ${ev.flags[ev.flags.length - 1]?.label ?? "suspicious wording"}`);
          break;
        case "analysis":
          patch({
            analysis: ev.analysis,
            source: ev.source,
            latencyMs: ev.latency_ms,
            playbooks: ev.playbooks,
            pending: false,
          });
          addTimeline(
            ev.analysis.risk_level === "danger" ? "danger" : ev.analysis.risk_level === "caution" ? "warn" : "ok",
            `${ev.stage === "second_opinion" ? `Second opinion (${ev.model ?? "Gemini"})` : ev.source === "gemini" ? "Gemini" : "Offline rules"}: ${ev.analysis.risk_level.toUpperCase()} ${ev.analysis.risk_score}/100 (${(ev.latency_ms / 1000).toFixed(1)}s)${
              ev.decision ? ` · Decision gate ${Math.round(ev.decision.p_scam * 100)}% scam` : ""
            }`,
          );
          if (ev.held) addTimeline("info", "Signals disagree - holding the warning while Gemini 4 double-checks");
          break;
        case "second_opinion":
          addTimeline(
            ev.final_level === "danger" ? "danger" : "info",
            ev.model
              ? `Gemini second opinion (${ev.model}, ${(ev.latency_ms / 1000).toFixed(1)}s): ${ev.risk_level?.toUpperCase()} → final ${ev.final_level.toUpperCase()}`
              : "Second opinion unavailable - warning released to stay safe",
          );
          break;
        case "intervene": {
          const warnedAfterMs = lastFinalAtRef.current ? Date.now() - lastFinalAtRef.current : null;
          patch({ intervention: { text: ev.text, at: Date.now(), warnedAfterMs } });
          addLine(ev.text, "kavach");
          addTimeline("danger", "Kavach interrupted the call");
          // Let the caller finish the sentence already being spoken, then Kavach speaks.
          // The scripted call keeps going, so the demo plays to the end.
          // (Speaking over the caller would cancel their sentence after two words.)
          const pendingCaller = callerSpeechRef.current;
          if (pendingCaller) pendingCaller.then(() => speakKavach(ev.text));
          else speakKavach(ev.text);
          break;
        }
        case "verification":
          patch((p) => ({ checks: [...p.checks, ev.check] }));
          addTimeline("info", `Google Search checked: "${ev.check.claim}" → ${ev.check.verdict.replace("_", " ")}`);
          break;
        case "guardian_alert":
          patch({ guardianAlert: { delivered: ev.delivered, auto: ev.auto } });
          addTimeline(
            ev.delivered > 0 ? "ok" : "warn",
            ev.delivered > 0 ? `Family alerted (${ev.delivered} phone${ev.delivered > 1 ? "s" : ""})` : "No family phone connected yet",
          );
          break;
        case "guardian_status":
          patch({ guardianConnected: ev.connected });
          break;
        case "error":
          patch({ notice: ev.message, pending: false });
          break;
        case "reset_done":
          break;
      }
    },
    [addLine, addTimeline, patch, speakKavach],
  );

  const connect = useCallback(
    (language: string): Promise<WebSocket> =>
      new Promise((resolve, reject) => {
        if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
          wsRef.current.send(JSON.stringify({ type: "reset" }));
          wsRef.current.send(
            JSON.stringify({ type: "start", language, guardian_code: optsRef.current.guardianCode, user_name: optsRef.current.userName }),
          );
          return resolve(wsRef.current);
        }
        const ws = new WebSocket(wsUrl("/ws/session"));
        wsRef.current = ws;
        ws.onopen = () => {
          ws.send(
            JSON.stringify({ type: "start", language, guardian_code: optsRef.current.guardianCode, user_name: optsRef.current.userName }),
          );
          resolve(ws);
        };
        ws.onmessage = (m) => handleEvent(JSON.parse(m.data));
        ws.onerror = () => {
          patch({ error: "Could not reach the Kavach server." });
          reject(new Error("ws"));
        };
        ws.onclose = () => patch({ connected: false });
      }),
    [handleEvent, patch],
  );

  const send = useCallback((payload: object) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(JSON.stringify(payload));
  }, []);

  const sendFinal = useCallback(
    (text: string) => {
      lastFinalAtRef.current = Date.now();
      patch({ pending: true });
      send({ type: "transcript", text, final: true });
    },
    [patch, send],
  );

  /* -------------------------------------------------------------- session reset */
  const resetView = useCallback(() => {
    t0Ref.current = Date.now();
    lastFinalAtRef.current = 0;
    idRef.current = 0;
    setS((p) => ({
      ...initial,
      connected: p.connected,
      mode: p.mode,
      model: p.model,
      guardianConnected: p.guardianConnected,
    }));
  }, []);

  /* ---------------------------------------------------------------- microphone */
  const stopListening = useCallback(() => {
    wantListenRef.current = false;
    try {
      recRef.current?.abort();
    } catch {}
    recRef.current = null;
    patch({ listening: false, interim: "" });
  }, [patch]);

  const startListening = useCallback(
    async (language: string) => {
      if (!speechRecognitionSupported()) {
        patch({ error: "Live listening needs Chrome, Edge or Safari. You can still use the demo call and the message checker." });
        return;
      }
      stopSpeaking();
      demoAbortRef.current = true;
      typedSessionRef.current = false;
      langRef.current = language;
      resetView();
      patch({ error: null, listening: true });
      try {
        await connect(language);
      } catch {
        patch({ listening: false });
        return;
      }
      const lang = LANGUAGES.find((l) => l.code === language)?.speech ?? "hi-IN";
      wantListenRef.current = true;
      recRef.current = createRecognizer(lang, {
        onInterim: (text) => {
          patch({ interim: text });
          const now = Date.now();
          if (now - lastInterimSentRef.current > 500) {
            lastInterimSentRef.current = now;
            send({ type: "transcript", text, final: false });
          }
        },
        onFinal: (text) => {
          patch({ interim: "" });
          addLine(text, "heard");
          sendFinal(text);
        },
        onError: (message) => {
          patch({ error: message });
          wantListenRef.current = false;
          patch({ listening: false });
        },
        onEnd: () => {
          // The browser stops recognition every so often. Quietly restart while we are still protecting.
          if (wantListenRef.current && !speakingRef.current) setTimeout(startRecognition, 150);
        },
      });
      startRecognition();
      addTimeline("info", "Listening started (audio stays on this device; only text is analysed)");
    },
    [addLine, addTimeline, connect, patch, resetView, send, sendFinal, startRecognition, stopSpeaking],
  );

  /* ------------------------------------------------------------------ demo call */
  const stopDemo = useCallback(() => {
    demoAbortRef.current = true;
    cancelBrowserSpeech();
    patch({ demoRunning: false });
  }, [patch]);

  const playDemo = useCallback(
    async (script: DemoScript, voiceOn: boolean) => {
      stopListening();
      stopSpeaking();
      demoAbortRef.current = false;
      typedSessionRef.current = false;
      langRef.current = script.kavachLang;
      resetView();
      patch({ demoRunning: true, error: null, notice: null });
      try {
        await connect(script.kavachLang);
      } catch {
        patch({ demoRunning: false });
        return;
      }
      addTimeline("info", `Demo call started: ${script.title}`);
      for (const line of script.lines) {
        await sleep(line.pauseMs ?? 600);
        // Wait while Kavach is speaking, so the caller's next line does not talk over the warning.
        while (speakingRef.current && !demoAbortRef.current) await sleep(200);
        if (demoAbortRef.current) return;
        addLine(line.text, "caller", line.translation);
        sendFinal(line.text);
        if (voiceOn) {
          callerSpeechRef.current = browserSpeak(line.text, script.voiceLang, { pitch: 0.8, rate: 0.95 });
          await callerSpeechRef.current;
          callerSpeechRef.current = null;
        } else {
          await sleep(Math.min(3500, 900 + line.text.length * 35));
        }
        if (demoAbortRef.current) return;
      }
      await sleep(2500);
      if (!demoAbortRef.current) {
        patch({ demoRunning: false });
        addTimeline("ok", "Demo call ended");
      }
    },
    [addLine, addTimeline, connect, patch, resetView, sendFinal, stopListening, stopSpeaking],
  );

  /* ------------------------------------------------- typed caller sentences */
  // Lets you type what a caller says (no mic needed). Sentences keep adding to the same session,
  // so the risk score builds up exactly like on a real call.
  const sendTyped = useCallback(
    async (text: string, language: string) => {
      const clean = text.trim();
      if (!clean) return;
      if (!typedSessionRef.current) {
        stopListening();
        stopSpeaking();
        demoAbortRef.current = true;
        patch({ demoRunning: false });
        langRef.current = language;
        resetView();
        patch({ error: null, notice: null });
        try {
          await connect(language);
        } catch {
          return;
        }
        typedSessionRef.current = true;
        addTimeline("info", "Typed-text session started");
      }
      addLine(clean, "caller");
      sendFinal(clean);
    },
    [addLine, addTimeline, connect, patch, resetView, sendFinal, stopListening, stopSpeaking],
  );

  /* -------------------------------------------------------------------- actions */
  const alertFamily = useCallback(() => send({ type: "alert_guardian" }), [send]);
  const dismissIntervention = useCallback(() => {
    stopSpeaking();
    patch({ intervention: null });
  }, [patch, stopSpeaking]);

  const endSession = useCallback(() => {
    stopListening();
    stopDemo();
    stopSpeaking();
  }, [stopDemo, stopListening, stopSpeaking]);

  useEffect(
    () => () => {
      wantListenRef.current = false;
      demoAbortRef.current = true;
      try {
        recRef.current?.abort();
      } catch {}
      cancelBrowserSpeech();
      wsRef.current?.close();
    },
    [],
  );

  // Connect as soon as the page knows its guardian code, so "guardian connected" and the model name show up before any call starts.
  const guardianCode = opts.guardianCode;
  useEffect(() => {
    if (guardianCode && !wsRef.current) connect(langRef.current).catch(() => {});
  }, [guardianCode, connect]);

  // Tell the server about a newly chosen guardian code mid-session.
  useEffect(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN && opts.guardianCode) {
      wsRef.current.send(JSON.stringify({ type: "set_guardian", guardian_code: opts.guardianCode }));
    }
  }, [opts.guardianCode]);

  return { state: s, startListening, stopListening, playDemo, stopDemo, sendTyped, alertFamily, dismissIntervention, endSession, speakKavach };
}
