import { API_URL, useApi } from "@/lib/api";
import { useAssistant } from "@/lib/assistant";
import { Empty, PageHead, Section } from "@/components/bits";
import { Inboxes } from "@/components/Inboxes";

function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="row flex items-center justify-between gap-3 py-2.5 text-sm">
      <span className="text-mute">{k}</span>
      <span className="truncate font-mono text-xs">{v}</span>
    </div>
  );
}

export default function Settings() {
  const { health, listen } = useAssistant();
  const models = useApi<{ models: string[] }>("/api/models");

  return (
    <>
      <PageHead title="Settings" sub="How Ultron connects and which brain it uses." />
      <div className="grid gap-6 lg:grid-cols-2">
        <Section title="Brain">
          <Row k="Active model" v={health?.model ?? "—"} />
          <Row k="Provider" v={health?.ollama_url ?? "—"} />
          <Row k="Status" v={health?.ollama_running ? "connected" : "unreachable"} />
          <p className="mt-3 text-xs text-mute">
            Change <code className="font-mono">DEFAULT_MODEL</code>, <code className="font-mono">OLLAMA_BASE_URL</code> and{" "}
            <code className="font-mono">OLLAMA_API_KEY</code> in <code className="font-mono">backend/.env</code>, then restart the backend.
          </p>
        </Section>

        <Section title="Connection">
          <Row k="Backend" v={API_URL || location.origin} />
          <Row k="Backend status" v={health ? "online" : "offline"} />
          <Row k="Inboxes" v={health?.inboxes?.length ? health.inboxes.join(", ") : "none connected"} />
          <Row k="Voice input" v={listen ? "browser speech" : "not supported"} />
          <Row k="Approvals" v="commands & file writes" />
        </Section>

        <Inboxes />

        <Section title={`Available models${models.data ? ` · ${models.data.models.length}` : ""}`} className="lg:col-span-2">
          {models.error ? <Empty>{models.error}</Empty>
            : !models.data || models.data.models.length === 0 ? <Empty>No models reported by the provider.</Empty>
            : (
              <div className="flex flex-wrap gap-2">
                {models.data.models.map((m) => (
                  <span key={m} className={`pill ${m === health?.model ? "border-ink text-ink" : ""}`}>{m}</span>
                ))}
              </div>
            )}
        </Section>
      </div>
    </>
  );
}
