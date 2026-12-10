import { Link, useNavigate } from "react-router-dom";
import { motion } from "motion/react";
import { ArrowUpRight } from "lucide-react";
import { plain, useApi, type TaskRow } from "@/lib/api";
import { useAssistant, type Status } from "@/lib/assistant";
import { Core, Empty, Section, Tilt } from "@/components/bits";
import { SUGGESTIONS } from "./Command";
import { Today } from "@/components/Today";

function greeting() {
  const h = new Date().getHours();
  return h < 5 ? "Working late" : h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

const STATE_LINE: Record<Status, string> = {
  idle: "Standing by. Hand me a task.",
  listening: "Listening…",
  working: "Working on it right now.",
  waiting: "Waiting for your approval.",
  offline: "My model is unreachable. Check Settings.",
};

const rise = (i: number) => ({
  initial: { opacity: 0, y: 16 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.6, delay: 0.08 * i, ease: [0.22, 1, 0.36, 1] as const },
});

export default function Home() {
  const { health, run, turns, status } = useAssistant();
  const nav = useNavigate();
  const profile = useApi<{ profile: { name?: string } }>("/memory/profile");
  const recent = useApi<{ items: TaskRow[] }>("/memory/recent?limit=6");
  const stats = useApi<Record<string, number>>("/memory/stats");
  const schedules = useApi<{ schedules: { enabled: number }[] }>("/api/agent/schedules");
  const first = profile.data?.profile.name?.split(" ")[0];
  const ask = (q: string) => { run(q); nav("/command"); };
  const live = turns.filter((t) => !t.done).length;

  const stat = [
    { label: "Agent", value: health?.ollama_running ? "Online" : health ? "Model offline" : "Offline", dot: health?.ollama_running ? "bg-ok" : "bg-bad" },
    { label: "Model", value: health?.model ?? "—" },
    { label: "Automations", value: schedules.data ? `${schedules.data.schedules.filter((s) => s.enabled).length} active` : "—" },
    { label: "Tasks completed", value: String(stats.data?.task_history ?? "—") },
  ];

  return (
    <>
      {/* Hero: greeting beside the live 3D core */}
      <section className="card relative mb-6 overflow-hidden">
        <div className="hero-grid pointer-events-none absolute inset-0" aria-hidden />
        <div className="relative grid items-center gap-2 md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
          <div className="p-6 sm:p-8">
            <motion.p {...rise(0)} className="kicker mb-3 flex items-center gap-2">
              <span className={`dot ${status === "idle" ? "bg-ok" : status === "offline" ? "bg-bad" : "bg-warn"}`} />
              Ultron · {live ? `${live} task${live > 1 ? "s" : ""} running` : "personal agent"}
            </motion.p>
            <motion.h1 {...rise(1)} className="text-[34px] font-semibold leading-[1.05] tracking-tight sm:text-[44px]">
              {greeting()}{first ? `, ${first}` : ""}.
            </motion.h1>
            <motion.p {...rise(2)} className="mt-3 max-w-md text-[15px] text-mute">{STATE_LINE[status]}</motion.p>
            <motion.div {...rise(3)} className="mt-6 flex flex-wrap gap-2">
              <button className="btn btn-primary" onClick={() => ask("What's on my plate today? Calendar and tasks")}>Plan my day</button>
              <button className="btn" onClick={() => ask("Brief me on my emails from the last 24 hours, across all my inboxes")}>Email brief</button>
              <Link className="btn" to="/command">Open agent</Link>
            </motion.div>
          </div>
          <Core status={status} className="h-[280px] w-full sm:h-[340px]" />
        </div>
      </section>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stat.map((s, i) => (
          <Tilt key={s.label} className="p-4" delay={0.05 * i}>
            <p className="text-xs text-mute">{s.label}</p>
            <p className="mt-1.5 flex items-center gap-2 truncate text-lg font-semibold tracking-tight">
              {s.dot && <span className={`dot ${s.dot}`} />}{s.value}
            </p>
          </Tilt>
        ))}
      </div>

      <Today />

      <div className="mt-6 grid gap-6 lg:grid-cols-5">
        <Section title="Start a task" className="lg:col-span-3">
          <div className="grid gap-3 sm:grid-cols-2">
            {SUGGESTIONS.map((q, i) => (
              <Tilt key={q} as="button" onClick={() => ask(q)} delay={0.04 * i} className="group px-4 py-3 text-left shadow-none">
                <span className="flex items-start justify-between gap-3 text-sm text-body group-hover:text-ink">
                  <span className="min-w-0">{q}</span>
                  <ArrowUpRight size={15} className="mt-0.5 shrink-0 text-mute transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-ink" />
                </span>
              </Tilt>
            ))}
          </div>
        </Section>

        <Section title="Recent tasks" className="lg:col-span-2" aside={<Link to="/activity" className="text-xs text-mute hover:text-ink">View all</Link>}>
          {recent.error ? <Empty>{recent.error}</Empty>
            : !recent.data ? <Empty>Loading…</Empty>
            : recent.data.items.length === 0 ? <Empty>No tasks yet. Try one on the left.</Empty>
            : recent.data.items.map((t) => (
              <div key={t.id} className="row py-2.5">
                <p className="truncate text-sm font-medium">{t.task}</p>
                <p className="truncate text-xs text-mute">{plain(t.result)}</p>
              </div>
            ))}
        </Section>
      </div>
    </>
  );
}
