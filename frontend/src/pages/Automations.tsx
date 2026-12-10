import { useState } from "react";
import { Play, Trash2 } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api, send, useApi, type Schedule } from "@/lib/api";
import { Alert, Empty, PageHead, Section } from "@/components/bits";

const IDEAS = [
  { task: "Email brief: check all my inboxes for the last 24 hours and group what matters into Urgent, Needs a reply, Jobs & recruiters, and Updates", when: "daily 09:00" },
  { task: "Check my inboxes for new recruiter or interview emails and tell me only if there are any", when: "every 2 hours" },
  { task: "Brief me on project activity: commits since yesterday and anything left uncommitted", when: "daily 21:30" },
  { task: "Find new remote AI/ML internships posted today", when: "daily 18:00" },
];

const describe = (s: Schedule) => (s.kind === "daily" ? `Daily at ${s.at}` : s.every_min! % 60 === 0 ? `Every ${s.every_min! / 60} h` : `Every ${s.every_min} min`);

export default function Automations() {
  const { data, error, reload } = useApi<{ schedules: Schedule[] }>("/api/agent/schedules");
  const [task, setTask] = useState("");
  const [kind, setKind] = useState<"daily" | "interval">("daily");
  const [at, setAt] = useState("09:00");
  const [hours, setHours] = useState("2");
  const [err, setErr] = useState<string | null>(null);
  const nav = useNavigate();

  const act = async (fn: () => Promise<unknown>) => {
    setErr(null);
    try { await fn(); reload(); } catch (e: any) { setErr(e.message); }
  };
  const create = (t: string, when: string) => act(() => send("POST", "/api/agent/schedules", { task: t, when }));

  return (
    <>
      <PageHead title="Automations" sub="Tasks Ultron runs on its own in the background. You get a notification when each one finishes." />
      {err && <div className="mb-6"><Alert>{err}</Alert></div>}

      <div className="grid gap-6 lg:grid-cols-5">
        <Section title="Scheduled" className="lg:col-span-3">
          {error ? <Empty>{error}</Empty>
            : !data ? <Empty>Loading…</Empty>
            : data.schedules.length === 0 ? <Empty>Nothing scheduled yet. Create one, or just tell Ultron "every morning at 9, …".</Empty>
            : data.schedules.map((s) => (
              <div key={s.id} className="row flex items-center gap-3 py-3">
                <input
                  type="checkbox"
                  checked={!!s.enabled}
                  onChange={(e) => act(() => api(`/api/agent/schedules/${s.id}?enabled=${e.target.checked}`, { method: "PATCH" }))}
                  className="h-4 w-4 accent-[var(--ink)]"
                  aria-label={s.enabled ? "Pause" : "Resume"}
                />
                <div className={`min-w-0 flex-1 ${s.enabled ? "" : "opacity-50"}`}>
                  <p className="text-sm font-medium">{s.task}</p>
                  <p className="font-mono text-xs text-mute">{describe(s)} · last {s.last_run?.replace("T", " ") ?? "never"}</p>
                </div>
                <button className="btn h-8 w-8 p-0" title="Run now" aria-label="Run now"
                  onClick={() => act(async () => { await send("POST", `/api/agent/schedules/${s.id}/run`, {}); nav("/command"); })}>
                  <Play size={14} />
                </button>
                <button className="btn h-8 w-8 p-0" title="Delete" aria-label="Delete"
                  onClick={() => act(() => api(`/api/agent/schedules/${s.id}`, { method: "DELETE" }))}>
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
        </Section>

        <Section title="New automation" className="lg:col-span-2">
          <form className="flex flex-col gap-3" onSubmit={(e) => {
            e.preventDefault();
            create(task, kind === "daily" ? `daily ${at}` : `every ${hours} hours`).then(() => setTask(""));
          }}>
            <textarea className="input h-24 resize-none py-2" placeholder="What should Ultron do?" value={task} onChange={(e) => setTask(e.target.value)} aria-label="Task" />
            <div className="flex gap-2">
              <select className="input w-auto" value={kind} onChange={(e) => setKind(e.target.value as any)} aria-label="Frequency">
                <option value="daily">Daily at</option>
                <option value="interval">Every</option>
              </select>
              {kind === "daily"
                ? <input type="time" className="input" value={at} onChange={(e) => setAt(e.target.value)} aria-label="Time" />
                : <><input type="number" min={1} max={48} className="input w-20" value={hours} onChange={(e) => setHours(e.target.value)} aria-label="Hours" /><span className="self-center text-sm text-mute">hours</span></>}
            </div>
            <button className="btn btn-primary" disabled={!task.trim()}>Create</button>
          </form>
          <p className="mb-2 mt-6 text-xs text-mute">Ideas</p>
          <div className="flex flex-col gap-2">
            {IDEAS.map((i) => (
              <button key={i.task} onClick={() => create(i.task, i.when)} className="rounded-lg border border-line px-3 py-2 text-left text-sm text-body hover:border-ink hover:text-ink">
                {i.task} <span className="font-mono text-xs text-mute">· {i.when}</span>
              </button>
            ))}
          </div>
        </Section>
      </div>
    </>
  );
}
