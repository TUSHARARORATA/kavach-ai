"use client";

import { useState } from "react";

// In dev the API runs on :8080; in production it's served from the same URL.
const API = process.env.NODE_ENV === "development" ? "http://localhost:8080" : "";

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [reply, setReply] = useState("");
  const [loading, setLoading] = useState(false);

  async function send() {
    setLoading(true);
    setReply("");
    try {
      const res = await fetch(`${API}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt }),
      });
      const data = await res.json();
      setReply(data.reply ?? data.detail ?? "No response");
    } catch (e) {
      setReply(`Error: ${e}`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-2xl p-8 space-y-4">
      <h1 className="text-3xl font-bold">Gemini Sprint App</h1>
      <textarea
        className="w-full rounded border p-3 text-black"
        rows={4}
        placeholder="Ask Gemini something..."
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
      />
      <button
        onClick={send}
        disabled={loading || !prompt}
        className="rounded bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
      >
        {loading ? "Thinking..." : "Send"}
      </button>
      {reply && <pre className="whitespace-pre-wrap rounded bg-gray-100 p-4 text-black">{reply}</pre>}
    </main>
  );
}
