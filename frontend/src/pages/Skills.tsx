import { useApi, type Risk, type Tool } from "@/lib/api";
import { Empty, PageHead, RiskPill, Section } from "@/components/bits";

const GROUPS: { risk: Risk; title: string; blurb: string }[] = [
  { risk: "read", title: "Observe", blurb: "Reads the web, your screen and files. Runs automatically." },
  { risk: "act", title: "Act", blurb: "Opens, types and navigates. Runs automatically and shows every step." },
  { risk: "irreversible", title: "Change", blurb: "Runs commands and writes files. Always waits for your approval." },
];

export default function Skills() {
  const { data, error } = useApi<{ tools: Tool[] }>("/api/agent/tools");
  return (
    <>
      <PageHead title="Tools" sub="Everything Ultron can do, and how much freedom it has with each." />
      {error ? <Empty>{error}</Empty> : !data ? <Empty>Loading…</Empty> : (
        <div className="grid gap-6 lg:grid-cols-3">
          {GROUPS.map((g) => {
            const items = data.tools.filter((t) => t.risk === g.risk);
            return (
              <Section key={g.risk} title={`${g.title} · ${items.length}`} aside={<RiskPill risk={g.risk} />}>
                <p className="mb-2 text-sm text-mute">{g.blurb}</p>
                {items.map((t) => (
                  <div key={t.name} className="row py-2.5">
                    <p className="font-mono text-[13px] font-medium">{t.name}</p>
                    <p className="text-xs text-mute">{t.description}</p>
                  </div>
                ))}
              </Section>
            );
          })}
        </div>
      )}
    </>
  );
}
