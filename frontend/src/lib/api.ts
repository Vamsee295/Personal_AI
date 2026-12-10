/** api.ts – tiny client for the Ultron backend. */
import { useCallback, useEffect, useState } from "react";

// Dev server (:3000) talks to the backend on :8000; the built UI is served by the backend itself (same origin).
export const API_URL: string = import.meta.env.VITE_API_URL || (location.port === "3000" ? "http://localhost:8000" : "");

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(API_URL + path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof err.detail === "string" ? err.detail : res.statusText);
  }
  return res.json();
}

export const send = <T>(method: "POST" | "PUT", path: string, body: unknown) =>
  api<T>(path, { method, body: JSON.stringify(body) });

export type Health = { status: string; ollama_running: boolean; model?: string; ollama_url?: string; inboxes?: string[] };
export type Risk = "read" | "act" | "irreversible";
export type Tool = { name: string; description: string; risk: Risk };
export type TaskRow = { id: number; task: string; result: string; timestamp: string };
export type RunRow = { id: string; prompt: string; source: string; status: string; answer: string | null; created: string; finished?: string | null };
export type Schedule = { id: number; task: string; kind: "daily" | "interval"; at: string | null; every_min: number | null; enabled: number; last_run: string | null };

/** Agent run events streamed from POST /api/agent/run. */
export type AgentEvent =
  | { type: "run"; run_id: string; model: string; source: string }
  | { type: "reasoning"; text: string }
  | { type: "tool_call"; id: string; name: string; args: Record<string, unknown>; risk: Risk }
  | { type: "approval"; id: string; name: string; args: Record<string, unknown> }
  | { type: "tool_result"; id: string; ok: boolean; output: string }
  | { type: "message"; content: string }
  | { type: "error"; message: string }
  | { type: "done" };

/** GET an SSE path and yield each `data:` line as parsed JSON (events may split across chunks). */
export async function* sse<T>(path: string, signal: AbortSignal): AsyncGenerator<T> {
  const res = await fetch(API_URL + path, { signal });
  if (!res.ok || !res.body) throw new Error(`Request failed (${res.status})`);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    buf += decoder.decode(value, { stream: true });
    const events = buf.split("\n\n");
    buf = events.pop() ?? "";
    for (const ev of events) if (ev.startsWith("data: ")) yield JSON.parse(ev.slice(6));
  }
}

/** GET a backend path; `reload` re-fetches. */
export function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(() => {
    setError(null);
    api<T>(path).then(setData, (e) => setError(e.message === "Failed to fetch" ? "Backend unreachable" : e.message));
  }, [path]);
  useEffect(reload, [reload]);
  return { data, error, reload };
}

/** Markdown answer -> one plain line for list previews. */
export const plain = (md: string) => md.replace(/[*_`#>|]/g, "").replace(/\s+/g, " ").trim();
