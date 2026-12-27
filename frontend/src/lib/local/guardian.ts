/* Guardian pairing without a server: tabs of the same browser talk over a BroadcastChannel.
 * (The full version pairs two separate phones through its server; a static site cannot do that.) */
import type { GuardianAlert } from "../types";

const CHANNEL = "kavach-guardian";
const ACK_WAIT_MS = 300;

type Message =
  | { t: "who"; code: string }
  | { t: "join" | "leave"; code: string; tab: string }
  | { t: "alert"; code: string; id: string; alert: GuardianAlert }
  | { t: "ack"; code: string; id: string; tab: string };

const uid = () => Math.random().toString(36).slice(2);

/** The protected user's side: knows which guardian tabs are open and rings them. */
export class GuardianHub {
  private ch = new BroadcastChannel(CHANNEL);
  private code = "";
  private tabs = new Set<string>();
  private acks = new Map<string, Set<string>>();
  private last: GuardianAlert | null = null;

  constructor(private onStatus: (connected: number) => void) {
    this.ch.onmessage = (e: MessageEvent<Message>) => {
      const m = e.data;
      if (m.code !== this.code) return;
      if (m.t === "join") {
        const isNew = !this.tabs.has(m.tab);
        this.tabs.add(m.tab);
        // A guardian who joins late still sees the latest alert.
        if (isNew && this.last) this.post({ t: "alert", code: this.code, id: uid(), alert: { ...this.last, replay: true } });
        this.onStatus(this.tabs.size);
      } else if (m.t === "leave") {
        this.tabs.delete(m.tab);
        this.onStatus(this.tabs.size);
      } else if (m.t === "ack") {
        this.acks.get(m.id)?.add(m.tab);
      }
    };
  }

  private post(m: Message) {
    this.ch.postMessage(m);
  }

  watch(code: string) {
    if (code !== this.code) {
      this.code = code;
      this.tabs.clear();
      this.last = null;
    }
    this.onStatus(this.tabs.size);
    this.post({ t: "who", code });
  }

  /** Rings every open guardian tab. Returns how many confirmed they got it. */
  async alert(payload: Omit<GuardianAlert, "type" | "sent_at">): Promise<number> {
    const id = uid();
    const acks = new Set<string>();
    this.acks.set(id, acks);
    this.last = { type: "alert", sent_at: Date.now() / 1000, ...payload };
    this.post({ t: "alert", code: this.code, id, alert: this.last });
    await new Promise((r) => setTimeout(r, ACK_WAIT_MS));
    this.acks.delete(id);
    return acks.size;
  }

  close() {
    this.ch.close();
  }
}

/** The guardian's side. Returns a function that stops watching. */
export function watchAsGuardian(code: string, onAlert: (a: GuardianAlert) => void): () => void {
  const ch = new BroadcastChannel(CHANNEL);
  const tab = uid();
  const post = (m: Message) => ch.postMessage(m);
  ch.onmessage = (e: MessageEvent<Message>) => {
    const m = e.data;
    if (m.code !== code) return;
    if (m.t === "who") post({ t: "join", code, tab });
    if (m.t === "alert") {
      post({ t: "ack", code, id: m.id, tab });
      onAlert(m.alert);
    }
  };
  const leave = () => post({ t: "leave", code, tab });
  window.addEventListener("pagehide", leave);
  post({ t: "join", code, tab });
  return () => {
    window.removeEventListener("pagehide", leave);
    leave();
    ch.close();
  };
}
