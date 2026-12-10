import { useState } from "react";
import { Trash2 } from "lucide-react";
import { api, send, useApi } from "@/lib/api";
import { Alert, Empty, PageHead, Section } from "@/components/bits";

export type Todo = {
  id: number; title: string; due: string | null; priority: "low" | "normal" | "high";
  done: number; ms_id: string | null; bucket: "overdue" | "today" | "upcoming" | "someday" | "done";
};

const GROUPS: { key: Todo["bucket"]; title: string }[] = [
  { key: "overdue", title: "Overdue" },
  { key: "today", title: "Today" },
  { key: "upcoming", title: "Upcoming" },
  { key: "someday", title: "No date" },
  { key: "done", title: "Done" },
];

export function fmtDue(due: string) {
  const d = new Date(due.length === 10 ? due + "T00:00" : due);
  const day = d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  return due.length === 10 ? day : `${day}, ${d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}`;
}

export function TodoRow({ t, onChange }: { t: Todo; onChange: () => void }) {
  const toggle = () => api(`/api/todos/${t.id}`, { method: "PATCH", body: JSON.stringify({ done: !t.done }) }).then(onChange);
  return (
    <div className="row group flex items-center gap-3 py-2.5">
      <input type="checkbox" checked={!!t.done} onChange={toggle} className="h-4 w-4 shrink-0 accent-[var(--ink)]" aria-label={`Complete ${t.title}`} />
      <div className={`min-w-0 flex-1 ${t.done ? "text-mute line-through" : ""}`}>
        <p className="truncate text-sm">{t.title}</p>
        {(t.due || t.priority === "high" || t.ms_id) && (
          <p className="flex flex-wrap gap-x-2 font-mono text-[11px] text-mute">
            {t.due && <span className={t.bucket === "overdue" ? "text-bad" : ""}>{fmtDue(t.due)}</span>}
            {t.priority === "high" && <span className="text-bad">high</span>}
            {t.ms_id && <span>Microsoft To Do</span>}
          </p>
        )}
      </div>
      <button className="opacity-0 transition-opacity group-hover:opacity-100 focus:opacity-100" aria-label="Delete task"
        onClick={() => api(`/api/todos/${t.id}`, { method: "DELETE" }).then(onChange)}>
        <Trash2 size={14} className="text-mute hover:text-ink" />
      </button>
    </div>
  );
}

export default function Tasks() {
  const { data, error, reload } = useApi<{ todos: Todo[] }>("/api/todos?include_done=true");
  const [title, setTitle] = useState("");
  const [due, setDue] = useState("");
  const [priority, setPriority] = useState("normal");
  const [err, setErr] = useState<string | null>(null);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await send("POST", "/api/todos", { title, due: due || null, priority });
      setTitle(""); setDue(""); setPriority("normal"); reload();
    } catch (e: any) { setErr(e.message); }
  };

  return (
    <>
      <PageHead title="Tasks" sub="Your to-do list. Ultron reminds you when things are due, and you can add tasks by just asking it." />
      <form onSubmit={add} className="card mb-6 flex flex-wrap gap-2 p-3">
        <input className="input min-w-[12rem] flex-1" placeholder="Add a task…" value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Task title" />
        <input type="datetime-local" className="input w-auto" value={due} onChange={(e) => setDue(e.target.value)} aria-label="Due" />
        <select className="input w-auto" value={priority} onChange={(e) => setPriority(e.target.value)} aria-label="Priority">
          <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option>
        </select>
        <button className="btn btn-primary" disabled={!title.trim()}>Add</button>
      </form>
      {err && <div className="mb-6"><Alert>{err}</Alert></div>}

      {error ? <Empty>{error}</Empty> : !data ? <Empty>Loading…</Empty> : data.todos.length === 0
        ? <Empty>No tasks yet. Add one above, or tell Ultron "remind me to submit the assignment Friday at 6 PM".</Empty>
        : (
          <div className="grid gap-6 lg:grid-cols-2">
            {GROUPS.map((g) => {
              const items = data.todos.filter((t) => t.bucket === g.key);
              if (!items.length) return null;
              return (
                <Section key={g.key} title={`${g.title} · ${items.length}`} className={g.key === "done" ? "opacity-80" : ""}>
                  {items.slice(0, g.key === "done" ? 15 : 100).map((t) => <TodoRow key={t.id} t={t} onChange={reload} />)}
                </Section>
              );
            })}
          </div>
        )}
    </>
  );
}
