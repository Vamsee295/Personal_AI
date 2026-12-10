import { useEffect, useState } from "react";
import { ExternalLink, Mail } from "lucide-react";
import { api, send, useApi } from "@/lib/api";
import { Alert, Section } from "./bits";

type Status = {
  gmail: { connected: boolean; account: string | null; error: string | null };
  outlook: {
    configured: boolean;
    connected: boolean;
    calendar: boolean;
    account: string | null;
    pending: { user_code: string; verification_uri: string; error?: string } | null;
  };
};

function Row({ name, children }: { name: string; children: React.ReactNode }) {
  return (
    <div className="row flex flex-wrap items-start gap-3 py-4">
      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-line"><Mail size={16} /></span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{name}</p>
        {children}
      </div>
    </div>
  );
}

export function Inboxes() {
  const { data, error, reload } = useApi<Status>("/api/email/status");
  const [err, setErr] = useState<string | null>(null);
  const pending = data?.outlook.pending && !data.outlook.pending.error ? data.outlook.pending : null;

  // While a sign-in is pending, poll until it completes.
  useEffect(() => {
    if (!pending) return;
    const id = setInterval(reload, 3000);
    return () => clearInterval(id);
  }, [pending, reload]);

  const connect = async () => {
    setErr(null);
    try {
      const p = await send<{ verification_uri: string }>("POST", "/api/email/outlook/connect", {});
      window.open(p.verification_uri, "_blank", "noopener");
      reload();
    } catch (e: any) { setErr(e.message); }
  };
  const disconnect = async () => {
    await api("/api/email/outlook/disconnect", { method: "POST" }).catch((e) => setErr(e.message));
    reload();
  };

  return (
    <Section title="Microsoft & Google accounts" className="lg:col-span-2" aside={<span className="text-xs text-mute">read-only</span>}>
      {error && <Alert>{error}</Alert>}
      {err && <div className="mb-2"><Alert>{err}</Alert></div>}
      {data && (
        <>
          <Row name="Gmail">
            {data.gmail.connected ? (
              <p className="flex flex-wrap items-center gap-2 text-sm text-body">
                <span className={`dot ${data.gmail.error ? "bg-bad" : "bg-ok"}`} />{data.gmail.account}
                {data.gmail.error && <span className="w-full text-xs text-bad">{data.gmail.error}</span>}
              </p>
            ) : (
              <p className="text-sm text-mute">
                Create an App Password (Google Account → Security → 2-Step Verification → App passwords), add{" "}
                <code className="font-mono">EMAIL_ADDRESS</code> and <code className="font-mono">EMAIL_APP_PASSWORD</code> to{" "}
                <code className="font-mono">backend/.env</code>, then restart Ultron.
              </p>
            )}
          </Row>

          <Row name="Outlook / Hotmail / Microsoft 365">
            {data.outlook.connected ? (
              <div className="flex flex-wrap items-center gap-3">
                <p className="flex items-center gap-2 text-sm text-body"><span className="dot bg-ok" />{data.outlook.account}</p>
                <span className="pill">{data.outlook.calendar ? "mail · calendar · To Do" : "mail only"}</span>
                {!data.outlook.calendar && <button className="btn btn-primary h-8" onClick={connect}>Reconnect for calendar & To Do</button>}
                <button className="btn h-8" onClick={disconnect}>Disconnect</button>
              </div>
            ) : !data.outlook.configured ? (
              <p className="text-sm text-mute">
                One-time setup: register a free Azure app and put its client ID in{" "}
                <code className="font-mono">OUTLOOK_CLIENT_ID</code> in <code className="font-mono">backend/.env</code>.
                Steps are in <code className="font-mono">docs/OUTLOOK_SETUP.md</code>.
              </p>
            ) : pending ? (
              <div className="mt-1 rounded-xl border border-ink p-4">
                <p className="text-sm">Sign in with Microsoft and enter this code:</p>
                <p className="my-2 font-mono text-2xl font-semibold tracking-[0.2em]">{pending.user_code}</p>
                <a className="btn" href={pending.verification_uri} target="_blank" rel="noopener noreferrer">
                  Open {new URL(pending.verification_uri).host} <ExternalLink size={14} />
                </a>
                <p className="mt-2 text-xs text-mute">Waiting for you to finish signing in…</p>
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-3">
                <button className="btn btn-primary h-8" onClick={connect}>Connect Outlook</button>
                {data.outlook.pending?.error && <span className="text-sm text-bad">{data.outlook.pending.error}</span>}
              </div>
            )}
          </Row>
        </>
      )}
    </Section>
  );
}
