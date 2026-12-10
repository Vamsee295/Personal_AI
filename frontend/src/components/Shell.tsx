import { useEffect, useRef, useState } from "react";
import { NavLink, useLocation, useNavigate, useOutlet } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { Activity, ArrowUp, Brain, CalendarClock, ListTodo, LayoutGrid, Mic, Moon, Settings, Square, Sun, SunMoon, Terminal, Wrench } from "lucide-react";
import { useAssistant, type Status } from "@/lib/assistant";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutGrid },
  { to: "/command", label: "Agent", icon: Terminal },
  { to: "/memory", label: "Memory", icon: Brain },
  { to: "/tasks", label: "Tasks", icon: ListTodo },
  { to: "/automations", label: "Automations", icon: CalendarClock },
  { to: "/skills", label: "Tools", icon: Wrench },
  { to: "/activity", label: "Activity", icon: Activity },
];

const STATUS: Record<Status, { label: string; dot: string }> = {
  idle: { label: "Ready", dot: "bg-ok" },
  listening: { label: "Listening", dot: "bg-warn" },
  working: { label: "Working", dot: "bg-warn" },
  waiting: { label: "Needs your approval", dot: "bg-bad" },
  offline: { label: "Model offline", dot: "bg-bad" },
};

function Brand() {
  const { status } = useAssistant();
  return (
    <div className="flex items-center gap-3">
      <span className={`orb ${status === "working" || status === "listening" ? "working" : ""}`} aria-hidden />
      <div className="leading-tight">
        <p className="text-[15px] font-semibold tracking-tight">Ultron</p>
        <p className="text-xs text-mute">Personal AI agent</p>
      </div>
    </div>
  );
}

/** Sidebar link with an ink pill that glides between items. */
function SideLink({ to, label, icon: Icon }: { to: string; label: string; icon: typeof Settings }) {
  return (
    <NavLink to={to} end={to === "/"} className={({ isActive }) =>
      `relative flex items-center rounded-lg px-3 py-2 text-sm transition-colors ${isActive ? "font-medium text-on-ink" : "text-body hover:bg-hover"}`}>
      {({ isActive }) => (
        <>
          {isActive && <motion.span layoutId="nav-pill" className="absolute inset-0 rounded-lg bg-ink" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
          <span className="relative flex items-center gap-3"><Icon size={16} /> {label}</span>
        </>
      )}
    </NavLink>
  );
}

const navClass = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
    isActive ? "bg-ink font-medium text-on-ink" : "text-body hover:bg-hover"
  }`;

type Theme = "system" | "light" | "dark";
function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() => {
    try { return (localStorage.getItem("ultron-theme") as Theme) || "system"; } catch { return "system"; }
  });
  useEffect(() => {
    const el = document.documentElement;
    if (theme === "system") delete el.dataset.theme; else el.dataset.theme = theme;
    try { localStorage.setItem("ultron-theme", theme); } catch { /* private mode */ }
  }, [theme]);
  const next: Record<Theme, Theme> = { system: "light", light: "dark", dark: "system" };
  const Icon = theme === "light" ? Sun : theme === "dark" ? Moon : SunMoon;
  return (
    <button className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-body hover:bg-hover" onClick={() => setTheme(next[theme])}>
      <Icon size={16} /> <span className="capitalize">{theme} theme</span>
    </button>
  );
}

function StatusLine() {
  const { status, health } = useAssistant();
  const s = health ? STATUS[status] : { label: "Backend offline", dot: "bg-bad" };
  return (
    <div className="rounded-lg border border-line px-3 py-2.5">
      <p className="flex items-center gap-2 text-sm font-medium"><span className={`dot ${s.dot}`} />{s.label}</p>
      <p className="mt-0.5 truncate font-mono text-[11px] text-mute">{health?.model ?? "—"}</p>
    </div>
  );
}

/** Always-present command bar: hand Ultron a task from any page. */
function Dock() {
  const { status, run, stop, listen } = useAssistant();
  const [text, setText] = useState("");
  const input = useRef<HTMLTextAreaElement>(null);
  const nav = useNavigate();
  const { pathname } = useLocation();
  const busy = status === "working" || status === "waiting";

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); input.current?.focus(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const submit = () => {
    if (!text.trim() || busy) return;
    run(text);
    setText("");
    if (pathname !== "/command") nav("/command");
  };

  return (
    <motion.form
      initial={{ y: 40, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 260, damping: 26, delay: 0.15 }}
      onSubmit={(e) => { e.preventDefault(); submit(); }}
      className={`dock flex items-end gap-2 rounded-2xl border border-line-strong bg-card p-2 ${busy ? "dock-busy" : ""}`}
    >
      <button
        type="button"
        onClick={() => listen?.()}
        disabled={!listen || busy || status === "listening"}
        className="btn h-10 w-10 shrink-0 rounded-xl border-0 p-0"
        aria-label="Speak a task"
        title={listen ? "Speak" : "Voice input isn't supported in this browser"}
      >
        <Mic size={18} />
      </button>
      <textarea
        ref={input}
        rows={1}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
        placeholder={status === "listening" ? "Listening…" : "Give Ultron a task…"}
        className="max-h-40 min-h-10 flex-1 resize-none bg-transparent py-2.5 text-[15px] outline-none placeholder:text-mute"
        aria-label="Task"
      />
      <kbd className="pill mb-2.5 hidden text-mute lg:inline-flex">Ctrl K</kbd>
      {busy ? (
        <button type="button" onClick={stop} className="btn btn-primary h-10 shrink-0 rounded-xl" aria-label="Stop">
          <Square size={13} fill="currentColor" /> Stop
        </button>
      ) : (
        <button type="submit" className="btn btn-primary h-10 w-10 shrink-0 rounded-xl p-0" aria-label="Run task" disabled={!text.trim()}>
          <ArrowUp size={18} />
        </button>
      )}
    </motion.form>
  );
}

export function Shell() {
  const outlet = useOutlet();
  const { pathname } = useLocation();
  return (
    <div className="flex min-h-full">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-line bg-surface px-3 py-5 md:flex">
        <div className="px-2"><Brand /></div>
        <nav className="mt-8 flex flex-col gap-0.5">
          {NAV.map(({ to, label, icon: Icon }) => (
            <SideLink key={to} to={to} label={label} icon={Icon} />
          ))}
        </nav>
        <div className="mt-auto flex flex-col gap-1">
          <SideLink to="/settings" label="Settings" icon={Settings} />
          <ThemeToggle />
          <div className="mt-2"><StatusLine /></div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-line bg-bg px-4 py-3 md:hidden">
          <Brand />
          <nav className="mt-3 flex gap-1 overflow-x-auto">
            {[...NAV, { to: "/settings", label: "Settings", icon: Settings }].map(({ to, label }) => (
              <NavLink key={to} to={to} end={to === "/"} className={(a) => navClass(a) + " shrink-0 py-1.5"}>{label}</NavLink>
            ))}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-5xl flex-1 px-4 pb-40 pt-8 sm:px-8 sm:pt-12">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={pathname}
              initial={{ opacity: 0, y: 10, filter: "blur(4px)" }}
              animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
              exit={{ opacity: 0, y: -6, filter: "blur(4px)" }}
              transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
            >
              {outlet}
            </motion.div>
          </AnimatePresence>
        </main>

        <div className="pointer-events-none fixed bottom-0 left-0 right-0 z-30 bg-gradient-to-t from-bg from-60% to-transparent px-3 pb-4 pt-8 sm:px-8 md:left-60">
          <div className="pointer-events-auto mx-auto max-w-3xl"><Dock /></div>
        </div>
      </div>
    </div>
  );
}
