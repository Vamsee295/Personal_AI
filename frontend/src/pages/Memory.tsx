import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { api, send, useApi, type TaskRow } from "@/lib/api";
import { Alert, Empty, PageHead, Section } from "@/components/bits";

type Profile = Record<string, string | string[]>;

function ProfileEditor() {
  const { data, error, reload } = useApi<{ profile: Profile }>("/memory/profile");
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (data) setDraft(Object.fromEntries(Object.entries(data.profile).map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : String(v ?? "")])));
  }, [data]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    const out: Profile = {};
    for (const [k, v] of Object.entries(draft)) {
      out[k] = Array.isArray(data?.profile[k]) ? v.split(",").map((s) => s.trim()).filter(Boolean) : v;
    }
    try { await send("PUT", "/memory/profile", out); setSaved(true); setTimeout(() => setSaved(false), 2000); reload(); }
    catch (e: any) { setErr(e.message); }
  };

  if (error) return <Empty>{error}</Empty>;
  if (!data) return <Empty>Loading…</Empty>;
  return (
    <form onSubmit={save} className="flex flex-col gap-3">
      {Object.keys(draft).map((k) => (
        <label key={k} className="grid gap-1 sm:grid-cols-[9rem_1fr] sm:items-center sm:gap-3">
          <span className="text-sm capitalize text-mute">{k.replace(/_/g, " ")}</span>
          <input className="input" value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />
        </label>
      ))}
      {err && <Alert>{err}</Alert>}
      <div className="flex items-center gap-3 pt-1">
        <button className="btn btn-primary">Save profile</button>
        {saved && <span className="text-sm text-ok">Saved. Ultron will use this from the next task.</span>}
      </div>
    </form>
  );
}

export default function Memory() {
  const prefs = useApi<{ preferences: Record<string, string> }>("/memory/preferences");
  const [key, setKey] = useState("");
  const [value, setValue] = useState("");
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<TaskRow[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try { await send("POST", "/memory/preference", { key, value }); setKey(""); setValue(""); prefs.reload(); }
    catch (e: any) { setErr(e.message); }
  };
  const search = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try { setHits((await api<{ items: TaskRow[] }>(`/memory/search?q=${encodeURIComponent(q)}`)).items); }
    catch (e: any) { setErr(e.message); }
  };

  return (
    <>
      <PageHead title="Memory" sub="What Ultron knows about you. It reads this before every task." />
      {err && <div className="mb-6"><Alert>{err}</Alert></div>}

      <div className="grid gap-6 lg:grid-cols-5">
        <Section title="Your profile" className="lg:col-span-3"><ProfileEditor /></Section>

        <Section title="Learned preferences" className="lg:col-span-2">
          {prefs.error ? <Empty>{prefs.error}</Empty>
            : !prefs.data || Object.keys(prefs.data.preferences).length === 0
              ? <Empty>Nothing yet. Tell Ultron things like "remember I prefer Python" and they'll appear here.</Empty>
              : Object.entries(prefs.data.preferences).map(([k, v]) => (
                <div key={k} className="row flex justify-between gap-3 py-2 text-sm">
                  <span className="font-mono text-xs text-mute">{k}</span><span className="text-right">{v}</span>
                </div>
              ))}
          <form onSubmit={add} className="mt-4 grid gap-2">
            <input className="input" placeholder="Key, e.g. editor" value={key} onChange={(e) => setKey(e.target.value)} aria-label="Preference key" />
            <input className="input" placeholder="Value, e.g. VS Code" value={value} onChange={(e) => setValue(e.target.value)} aria-label="Preference value" />
            <button className="btn" disabled={!key.trim() || !value.trim()}>Add preference</button>
          </form>
        </Section>
      </div>

      <Section title="Search past tasks" className="mt-6">
        <form onSubmit={search} className="mb-4 flex gap-2">
          <input className="input" placeholder="e.g. internship" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search memory" />
          <button className="btn btn-primary" disabled={q.trim().length < 2}><Search size={15} /> Search</button>
        </form>
        {hits === null ? <p className="text-sm text-mute">Keyword search across every finished task.</p>
          : hits.length === 0 ? <Empty>No matches for "{q}".</Empty>
          : hits.map((t) => (
            <div key={t.id} className="row py-2.5">
              <p className="text-sm font-medium">{t.task}</p>
              <p className="text-xs text-mute">{t.result} · {t.timestamp}</p>
            </div>
          ))}
      </Section>
    </>
  );
}
