/* Browser speech helpers.
 *
 * - Speech-to-text uses the browser's SpeechRecognition (Chrome/Edge/Safari). It turns the
 *   microphone into text in the user's language. Raw audio never goes to OUR server - only text.
 * - Fallback voice uses speechSynthesis in case Gemini text-to-speech is unavailable.
 */

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyRecognition = any;

export const LANGUAGES = [
  { code: "hi", speech: "hi-IN", label: "हिन्दी · Hindi" },
  { code: "en", speech: "en-IN", label: "English (India)" },
  { code: "auto", speech: "hi-IN", label: "Hinglish / mixed" },
  { code: "kn", speech: "kn-IN", label: "ಕನ್ನಡ · Kannada" },
  { code: "ta", speech: "ta-IN", label: "தமிழ் · Tamil" },
  { code: "te", speech: "te-IN", label: "తెలుగు · Telugu" },
  { code: "mr", speech: "mr-IN", label: "मराठी · Marathi" },
  { code: "bn", speech: "bn-IN", label: "বাংলা · Bengali" },
  { code: "gu", speech: "gu-IN", label: "ગુજરાતી · Gujarati" },
  { code: "ml", speech: "ml-IN", label: "മലയാളം · Malayalam" },
];

export function speechRecognitionSupported(): boolean {
  if (typeof window === "undefined") return false;
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export interface RecognizerHandlers {
  onInterim: (text: string) => void;
  onFinal: (text: string) => void;
  onError: (message: string) => void;
  onEnd: () => void;
}

export function createRecognizer(lang: string, h: RecognizerHandlers): AnyRecognition {
  const w = window as unknown as Record<string, AnyRecognition>;
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  const rec = new Ctor();
  rec.lang = lang;
  rec.continuous = true;
  rec.interimResults = true;
  rec.maxAlternatives = 1;
  rec.onresult = (ev: AnyRecognition) => {
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const r = ev.results[i];
      const text: string = r[0].transcript.trim();
      if (!text) continue;
      if (r.isFinal) h.onFinal(text);
      else h.onInterim(text);
    }
  };
  rec.onerror = (ev: AnyRecognition) => {
    if (ev.error === "no-speech" || ev.error === "aborted") return;
    if (ev.error === "not-allowed" || ev.error === "service-not-allowed")
      h.onError("Microphone permission was blocked. Allow the mic in your browser's address bar and try again.");
    else if (ev.error === "network") h.onError("Speech recognition needs internet. Check your connection.");
    else h.onError(`Speech recognition error: ${ev.error}`);
  };
  rec.onend = h.onEnd;
  return rec;
}

function pickVoice(lang: string): SpeechSynthesisVoice | undefined {
  const voices = window.speechSynthesis.getVoices();
  const prefix = lang.split("-")[0].toLowerCase();
  return voices.find((v) => v.lang.toLowerCase() === lang.toLowerCase()) ?? voices.find((v) => v.lang.toLowerCase().startsWith(prefix));
}

/** Speaks text with the browser voice. Resolves when finished (or after a safety timeout). */
export function browserSpeak(text: string, lang: string, opts: { pitch?: number; rate?: number } = {}): Promise<void> {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return resolve();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang;
    const voice = pickVoice(lang);
    if (voice) u.voice = voice;
    u.pitch = opts.pitch ?? 1;
    u.rate = opts.rate ?? 1;
    const timeout = setTimeout(resolve, Math.max(3000, text.length * 110));
    const done = () => {
      clearTimeout(timeout);
      resolve();
    };
    u.onend = done;
    u.onerror = done;
    window.speechSynthesis.speak(u);
  });
}

export function cancelBrowserSpeech() {
  if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
}
