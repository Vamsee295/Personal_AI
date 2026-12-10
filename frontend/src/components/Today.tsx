import { Link } from "react-router-dom";
import { useApi } from "@/lib/api";
import { TodoRow, type Todo } from "@/pages/Tasks";
import { Empty, Section } from "./bits";

type CalEvent = { id: string; subject: string; start: string; end: string; all_day: boolean; location: string; online: boolean };
type Cal = { connected: boolean; needs_reconnect: boolean; events: CalEvent[] };

const time = (iso: string) => new Date(iso).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });

/** Today at a glance: calendar events + tasks due today/overdue. */
export function Today() {
  const todos = useApi<{ todos: Todo[] }>("/api/todos");
  const cal = useApi<Cal>("/api/calendar?days=0");
  const due = (todos.data?.todos ?? []).filter((t) => t.bucket === "today" || t.bucket === "overdue");

  return (
    <div className="mt-6 grid gap-6 lg:grid-cols-2">
      <Section title="Today's calendar" aside={<span className="text-xs text-mute">Outlook</span>}>
        {cal.error ? <Empty>{cal.error}</Empty>
          : !cal.data ? <Empty>Loading…</Empty>
          : !cal.data.connected
            ? <Empty>{cal.data.needs_reconnect
                ? <>Reconnect Outlook once in <Link className="underline" to="/settings">Settings</Link> to allow calendar access.</>
                : <>Connect Outlook in <Link className="underline" to="/settings">Settings</Link> to see your calendar here.</>}</Empty>
          : cal.data.events.length === 0 ? <Empty>Nothing on your calendar today.</Empty>
          : cal.data.events.map((e) => (
            <div key={e.id} className="row flex gap-3 py-2.5">
              <span className="w-24 shrink-0 font-mono text-xs text-mute">{e.all_day ? "All day" : `${time(e.start)}–${time(e.end)}`}</span>
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium">{e.subject}</span>
                {(e.location || e.online) && <span className="block truncate text-xs text-mute">{e.location || "Online meeting"}</span>}
              </span>
            </div>
          ))}
      </Section>

      <Section title="Due today" aside={<Link to="/tasks" className="text-xs text-mute hover:text-ink">All tasks</Link>}>
        {todos.error ? <Empty>{todos.error}</Empty>
          : !todos.data ? <Empty>Loading…</Empty>
          : due.length === 0 ? <Empty>Nothing due today.</Empty>
          : due.map((t) => <TodoRow key={t.id} t={t} onChange={todos.reload} />)}
      </Section>
    </div>
  );
}
