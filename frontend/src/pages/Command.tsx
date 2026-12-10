import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  AppWindow, Brain, CalendarClock, CalendarDays, CalendarPlus, Check, ListChecks, ListPlus, ListTodo, FolderGit2, Mail, MailOpen, Search, ChevronRight, ExternalLink, File, FilePen, Folder, Globe, Keyboard, Loader2,
  Monitor, ShieldAlert, SquareTerminal, X, type LucideIcon,
} from "lucide-react";
import { useAssistant, type Step, type Turn } from "@/lib/assistant";
import { motion } from "motion/react";
import { Alert, Core, Tilt } from "@/components/bits";

const APPROVAL_TEXT: Record<string, string> = {
  run_command: "run this command", write_file: "write this file",
  todo_delete: "delete this task", calendar_add_event: "add this calendar event",
};

export const SUGGESTIONS = [
  "Review all my projects: which are active, stale, or have uncommitted work?",
  "Brief me on my emails from the last 24 hours, across all my inboxes",
  "Find recruiter or interview emails from this week",
  "Every day at 09:00, brief me on new emails and project activity",
  "What's on my plate today? Calendar and tasks",
  "Remind me to submit the assignment Friday at 6 PM",
];

const TOOL: Record<string, { icon: LucideIcon; verb: string }> = {
  web_search: { icon: Globe, verb: "Searching the web" },
  web_fetch: { icon: Globe, verb: "Reading page" },
  open_url: { icon: ExternalLink, verb: "Opening in browser" },
  open_app: { icon: AppWindow, verb: "Opening app" },
  type_text: { icon: Keyboard, verb: "Typing" },
  press_key: { icon: Keyboard, verb: "Pressing" },
  read_screen: { icon: Monitor, verb: "Looking at your screen" },
  list_files: { icon: Folder, verb: "Listing folder" },
  read_file: { icon: File, verb: "Reading file" },
  write_file: { icon: FilePen, verb: "Writing file" },
  run_command: { icon: SquareTerminal, verb: "Running command" },
  remember: { icon: Brain, verb: "Remembering" },
  project_overview: { icon: FolderGit2, verb: "Analyzing project" },
  search_code: { icon: Search, verb: "Searching code" },
  email_search: { icon: Mail, verb: "Checking inbox" },
  email_read: { icon: MailOpen, verb: "Reading email" },
  schedule_task: { icon: CalendarClock, verb: "Scheduling" },
  todo_list: { icon: ListTodo, verb: "Checking tasks" },
  todo_add: { icon: ListPlus, verb: "Adding task" },
  todo_complete: { icon: ListChecks, verb: "Completing task" },
  todo_delete: { icon: ListTodo, verb: "Deleting task" },
  calendar_events: { icon: CalendarDays, verb: "Checking calendar" },
  calendar_add_event: { icon: CalendarPlus, verb: "Adding event" },
};

function summary(args: Record<string, unknown>) {
  const v = Object.values(args).find((x) => typeof x === "string") as string | undefined;
  return v ?? "";
}

function StepRow({ step, turn }: { step: Step; turn: Turn }) {
  const { decide } = useAssistant();
  const [open, setOpen] = useState(false);
  const t = TOOL[step.name] ?? { icon: SquareTerminal, verb: step.name };
  const Icon = t.icon;
  const State =
    step.state === "running" ? <Loader2 size={15} className="spin text-mute" />
    : step.state === "ok" ? <Check size={15} className="text-ok" />
    : step.state === "failed" ? <X size={15} className="text-bad" />
    : <ShieldAlert size={15} className="text-bad" />;

  return (
    <motion.li className="relative pl-9" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }}
      transition={{ type: "spring", stiffness: 300, damping: 28 }}>
      <span className="absolute left-0 top-0.5 grid h-7 w-7 place-items-center rounded-lg border border-line bg-card">
        <Icon size={14} />
      </span>
      <button
        className="flex w-full items-center gap-2 text-left"
        onClick={() => setOpen((o) => !o)}
        disabled={!step.output}
        aria-expanded={open}
      >
        <span className="shrink-0 text-sm font-medium">{t.verb}</span>
        <span className="min-w-0 truncate font-mono text-xs text-mute">{summary(step.args)}</span>
        <span className="ml-auto flex shrink-0 items-center gap-1">
          {State}
          {step.output && <ChevronRight size={14} className={`text-mute transition-transform ${open ? "rotate-90" : ""}`} />}
        </span>
      </button>

      {step.state === "awaiting" && (
        <div className="mt-3 rounded-xl border border-ink p-4">
          <p className="flex items-center gap-2 text-sm font-semibold"><ShieldAlert size={15} /> Approval needed</p>
          <p className="mt-1 text-sm text-body">Ultron wants to {APPROVAL_TEXT[step.name] ?? step.name.replace(/_/g, " ")}:</p>
          <pre className="mt-2 max-h-48 overflow-auto rounded-lg bg-surface p-3 font-mono text-xs">
            {step.name === "write_file" ? `${step.args.path}\n\n${String(step.args.content ?? "").slice(0, 2000)}`
              : step.name === "run_command" ? `${step.args.command}${step.args.cwd ? `\n(in ${step.args.cwd})` : ""}`
              : Object.entries(step.args).filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).join("\n")}
          </pre>
          <div className="mt-3 flex gap-2">
            <button className="btn btn-primary" onClick={() => decide(turn, step.id, true)}>Approve</button>
            <button className="btn" onClick={() => decide(turn, step.id, false)}>Deny</button>
          </div>
        </div>
      )}

      {open && step.output && (
        <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded-lg border border-line bg-surface p-3 font-mono text-xs text-body">
          {step.output}
        </pre>
      )}
    </motion.li>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  const thinking = !turn.done && !turn.answer && turn.steps.every((s) => s.state !== "running" && s.state !== "awaiting");
  return (
    <motion.article className="flex flex-col gap-4" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}>
      <div className="flex flex-col items-end gap-1">
        {turn.source !== "you" && <span className="pill"><CalendarClock size={12} /> {turn.source}</span>}
        <p className="max-w-[85%] whitespace-pre-wrap rounded-2xl bg-ink px-4 py-2.5 text-[15px] text-on-ink">{turn.prompt}</p>
      </div>

      <div className="flex gap-3">
        <span className={`orb mt-0.5 shrink-0 scale-75 ${turn.done ? "" : "working"}`} aria-hidden />
        <div className="min-w-0 flex-1">
          {turn.reasoning.length > 0 && (
            <details className="mb-3 text-sm">
              <summary className="cursor-pointer select-none text-mute hover:text-ink">Thought process</summary>
              <p className="mt-2 whitespace-pre-wrap border-l-2 border-line pl-3 text-[13px] text-mute">{turn.reasoning.join("\n\n")}</p>
            </details>
          )}

          {turn.steps.length > 0 && (
            <ol className="mb-4 flex flex-col gap-3">
              {turn.steps.map((s) => <StepRow key={s.id} step={s} turn={turn} />)}
            </ol>
          )}

          {thinking && <p className="flex items-center gap-2 text-sm text-mute"><Loader2 size={14} className="spin" /> Thinking…</p>}

          {turn.answer && (
            <div className="prose-ultron text-[15px] leading-relaxed">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{turn.answer}</ReactMarkdown>
            </div>
          )}
          {turn.error && <Alert>{turn.error}</Alert>}
          {turn.done && turn.model && (
            <p className="mt-3 font-mono text-[11px] text-mute">
              {turn.model} · {turn.steps.length} step{turn.steps.length === 1 ? "" : "s"}
            </p>
          )}
        </div>
      </div>
    </motion.article>
  );
}

export default function Command() {
  const { turns, run, health, clear, status } = useAssistant();
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [turns]);

  if (turns.length === 0) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
        <Core status={status} className="-mb-6 -mt-6 h-[300px] w-full max-w-xl" />
        <motion.h1 initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}
          className="text-[32px] font-semibold tracking-tight">What should I do?</motion.h1>
        <p className="mt-2 max-w-md text-[15px] text-mute">
          I can review your projects, read your email, search the web, work with your files and run tasks on a schedule.
          Tasks keep running in the background, and I'll ask before anything irreversible.
        </p>
        {health && !health.ollama_running && (
          <div className="mt-6 max-w-md"><Alert>The model is unreachable. Check <code className="font-mono">OLLAMA_API_KEY</code> in <code className="font-mono">backend/.env</code>.</Alert></div>
        )}
        <div className="mt-8 grid w-full max-w-2xl gap-3 sm:grid-cols-2">
          {SUGGESTIONS.map((s, i) => (
            <Tilt key={s} as="button" onClick={() => run(s)} delay={0.05 * i} className="px-4 py-3 text-left text-sm text-body hover:text-ink">
              {s}
            </Tilt>
          ))}
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="mb-8 flex items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight">Agent</h1>
        <button className="btn" onClick={clear} disabled={!turns.some((t) => t.done)}>Clear finished</button>
      </div>
      <div className="flex flex-col gap-10" aria-live="polite">
        {turns.map((t) => <TurnView key={t.runId} turn={t} />)}
      </div>
      <div ref={end} />
    </>
  );
}
