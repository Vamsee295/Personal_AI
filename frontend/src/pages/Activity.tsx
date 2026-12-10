import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { RefreshCw } from "lucide-react";
import { plain, useApi, type RunRow } from "@/lib/api";
import { Empty, PageHead, Section } from "@/components/bits";

const DOT: Record<string, string> = {
  done: "bg-ok", running: "bg-warn", waiting: "bg-bad", error: "bg-bad", cancelled: "bg-mute", interrupted: "bg-mute",
};

export default function ActivityPage() {
  const { data, error, reload } = useApi<{ runs: RunRow[] }>("/api/agent/runs?limit=100");
  return (
    <>
      <PageHead title="Activity" sub="Every run, including background automations. Newest first.">
        <button className="btn" onClick={reload}><RefreshCw size={14} /> Refresh</button>
      </PageHead>
      <Section title="Runs">
        {error ? <Empty>{error}</Empty>
          : !data ? <Empty>Loading…</Empty>
          : data.runs.length === 0 ? <Empty>No runs yet.</Empty>
          : data.runs.map((r) => (
            <details key={r.id} className="row group py-3">
              <summary className="grid cursor-pointer list-none gap-1 sm:grid-cols-[10.5rem_1fr] sm:gap-4">
                <span className="flex items-center gap-2 font-mono text-xs text-mute">
                  <span className={`dot ${DOT[r.status] ?? "bg-mute"}`} title={r.status} />
                  {r.created.replace("T", " ")}
                </span>
                <span className="min-w-0">
                  <span className="flex items-center gap-2">
                    <span className="truncate text-sm font-medium">{r.prompt}</span>
                    {r.source !== "you" && <span className="pill shrink-0">{r.source}</span>}
                    {r.status !== "done" && <span className="pill shrink-0">{r.status}</span>}
                  </span>
                  {r.answer && <span className="mt-0.5 block truncate text-sm text-body group-open:hidden">{plain(r.answer)}</span>}
                </span>
              </summary>
              {r.answer && (
                <div className="prose-ultron mt-3 text-sm sm:ml-[11.5rem]"><ReactMarkdown remarkPlugins={[remarkGfm]}>{r.answer}</ReactMarkdown></div>
              )}
            </details>
          ))}
      </Section>
    </>
  );
}
