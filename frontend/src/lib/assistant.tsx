/**
 * assistant.tsx – live view of Ultron's agent runs, shared by the Dock and Agent page.
 * Runs live on the backend: this only starts them and attaches to their event streams,
 * so reloading the page (or a scheduled run starting) just reattaches.
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, send as sendJson, sse, type AgentEvent, type Health, type Risk, type RunRow } from "./api";

export type Status = "idle" | "listening" | "working" | "waiting" | "offline";

export type Step = {
  id: string;
  name: string;
  args: Record<string, unknown>;
  risk: Risk;
  state: "running" | "awaiting" | "ok" | "failed";
  output?: string;
};

export type Turn = {
  runId: string;
  prompt: string;
  source: string;
  model?: string;
  reasoning: string[];
  steps: Step[];
  answer?: string;
  error?: string;
  done: boolean;
};

type Assistant = {
  turns: Turn[];
  status: Status;
  health: Health | null;
  run: (text: string) => void;
  stop: () => void;
  decide: (turn: Turn, stepId: string, approved: boolean) => void;
  listen: (() => void) | null;
  clear: () => void;
};

const Ctx = createContext<Assistant | null>(null);
export const useAssistant = () => useContext(Ctx)!;

const SpeechRec: (new () => SpeechRecognition) | undefined =
  typeof window !== "undefined" ? (window.SpeechRecognition || (window as any).webkitSpeechRecognition) : undefined;

/** Append turns for runs not already shown (the poll and run() can race). */
const addRuns = (ts: Turn[], rows: Pick<RunRow, "id" | "prompt" | "source">[]) =>
  [...ts, ...rows.filter((r) => !ts.some((t) => t.runId === r.id)).map((r) => blank(r))];

const blank = (r: Pick<RunRow, "id" | "prompt" | "source">): Turn =>
  ({ runId: r.id, prompt: r.prompt, source: r.source, reasoning: [], steps: [], done: false });

export function AssistantProvider({ children }: { children: ReactNode }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [listening, setListening] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const attached = useRef(new Set<string>());
  const turnsRef = useRef<Turn[]>([]);
  turnsRef.current = turns;

  const patch = (runId: string, fn: (t: Turn) => Turn) => setTurns((ts) => ts.map((t) => (t.runId === runId ? fn(t) : t)));
  const patchStep = (runId: string, stepId: string, fn: (s: Step) => Step) =>
    patch(runId, (t) => ({ ...t, steps: t.steps.map((s) => (s.id === stepId ? fn(s) : s)) }));

  /** Follow a run's event stream (replays history first, so attaching late is fine). */
  const attach = useCallback(async (runId: string) => {
    if (attached.current.has(runId)) return;
    attached.current.add(runId);
    try {
      for await (const e of sse<AgentEvent>(`/api/agent/runs/${runId}/stream`, new AbortController().signal)) {
        switch (e.type) {
          case "run": patch(runId, (t) => ({ ...t, model: e.model, source: e.source ?? t.source })); break;
          case "reasoning": patch(runId, (t) => ({ ...t, reasoning: [...t.reasoning, e.text] })); break;
          case "tool_call":
            patch(runId, (t) => t.steps.some((s) => s.id === e.id) ? t
              : { ...t, steps: [...t.steps, { id: e.id, name: e.name, args: e.args, risk: e.risk, state: "running" }] });
            break;
          case "approval": patchStep(runId, e.id, (s) => ({ ...s, state: "awaiting" })); break;
          case "tool_result": patchStep(runId, e.id, (s) => ({ ...s, state: e.ok ? "ok" : "failed", output: e.output })); break;
          case "message": patch(runId, (t) => ({ ...t, answer: e.content })); break;
          case "error": patch(runId, (t) => ({ ...t, error: e.message })); break;
        }
      }
    } catch (err: any) {
      patch(runId, (t) => ({ ...t, error: err.message === "Failed to fetch" ? "Lost connection to the backend." : err.message }));
    } finally {
      attached.current.delete(runId);
      patch(runId, (t) => ({ ...t, done: true, steps: t.steps.map((s) => (s.state === "running" || s.state === "awaiting" ? { ...s, state: "failed" } : s)) }));
    }
  }, []);

  // Health + pick up runs we aren't showing (page reload, scheduled automations).
  useEffect(() => {
    let alive = true;
    let first = true;
    const tick = async () => {
      api<Health>("/api/health").then((h) => alive && setHealth(h)).catch(() => alive && setHealth(null));
      try {
        // First load also restores the last 30 min of finished runs, so a reload keeps the conversation.
        const recentCutoff = Date.now() - 30 * 60_000;
        const { runs } = await api<{ runs: RunRow[] }>(first ? "/api/agent/runs?limit=10" : "/api/agent/runs?active=true");
        const keep = first
          ? runs.filter((r) => r.status === "running" || r.status === "waiting" || new Date(r.created).getTime() > recentCutoff).reverse()
          : runs;
        first = false;
        const known = new Set(turnsRef.current.map((t) => t.runId));
        const fresh = keep.filter((r) => !known.has(r.id));
        if (alive && fresh.length) {
          setTurns((ts) => addRuns(ts, fresh));
          fresh.forEach((r) => attach(r.id));
        }
      } catch { /* backend down: health shows it */ }
    };
    tick();
    const id = setInterval(tick, 10_000);
    return () => { alive = false; clearInterval(id); };
  }, [attach]);

  const live = turns.filter((t) => !t.done);
  const waiting = live.some((t) => t.steps.some((s) => s.state === "awaiting"));
  const status: Status = listening ? "listening" : waiting ? "waiting" : live.length ? "working"
    : !health?.ollama_running ? "offline" : "idle";

  const run = useCallback(async (text: string) => {
    text = text.trim();
    if (!text) return;
    const history = turnsRef.current.flatMap((t) =>
      t.answer && t.source === "you" ? [{ role: "user", content: t.prompt }, { role: "assistant", content: t.answer }] : []);
    try {
      const { run_id } = await sendJson<{ run_id: string }>("POST", "/api/agent/run", { message: text, history });
      setTurns((ts) => addRuns(ts, [{ id: run_id, prompt: text, source: "you" }]));
      attach(run_id);
    } catch (err: any) {
      const id = `local-${Date.now()}`;
      setTurns((ts) => [...ts, { ...blank({ id, prompt: text, source: "you" }), done: true,
        error: err.message === "Failed to fetch" ? "Backend unreachable. Is Ultron running?" : err.message }]);
    }
  }, [attach]);

  const decide = useCallback((turn: Turn, stepId: string, approved: boolean) => {
    patchStep(turn.runId, stepId, (s) => ({ ...s, state: approved ? "running" : "failed" }));
    sendJson("POST", "/api/agent/approve", { run_id: turn.runId, call_id: stepId, approved })
      .catch((e) => patch(turn.runId, (t) => ({ ...t, error: e.message })));
  }, []);

  const stop = useCallback(() => {
    for (const t of turnsRef.current) if (!t.done) sendJson("POST", `/api/agent/runs/${t.runId}/cancel`, {}).catch(() => {});
  }, []);
  const clear = useCallback(() => setTurns((ts) => ts.filter((t) => !t.done)), []);

  const listen = SpeechRec
    ? () => {
        const rec = new SpeechRec();
        rec.lang = "en-US";
        setListening(true);
        rec.onresult = (e) => run(e.results[0][0].transcript);
        rec.onend = () => setListening(false);
        rec.start();
      }
    : null;

  return (
    <Ctx.Provider value={{ turns, status, health, run, stop, decide, listen, clear }}>{children}</Ctx.Provider>
  );
}
