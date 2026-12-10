const stages = [
  { title: "CLI & Dashboard", text: "weft.py missions and the reviewer dashboard drive everything." },
  { title: "Orchestrator", text: "LangGraph planning, DAG execution, evidence aggregation." },
  { title: "10 Agents", text: "Deterministic specialists with bounded missions." },
  { title: "Tool Gateway", text: "Canonical parsers + adapters; one evidence model for every tool." },
  { title: "EDA Tools", text: "Yosys · OpenSTA · OpenROAD — Synopsys/Cadence via adapters." },
];

const principles = [
  {
    title: "Tools calculate, humans decide",
    text: "No LLM anywhere in the analysis path. Every metric is parsed from a real report, so runs are reproducible and auditable on proprietary designs, offline.",
  },
  {
    title: "Abstain, don't fabricate",
    text: "Missing or unparseable evidence returns insufficient_evidence with a recommended next step — never a plausible-sounding guess.",
  },
  {
    title: "Autonomy with guardrails",
    text: "Agents execute allowlisted jobs only in sandbox copies, within budgets and a kill switch. Golden files are never touched; signoff stays human.",
  },
];

export const Architecture = () => (
  <section id="architecture" className="border-b border-slate-200 dark:border-white/10 py-16">
    <div className="mx-auto max-w-6xl px-5">
      <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#0066cc] dark:text-[#2997ff]">How it works</p>
      <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-50">
        One evidence model from RTL to signoff
      </h2>

      <div className="mt-10 flex flex-wrap items-stretch justify-center gap-3">
        {stages.map((s, i) => (
          <div key={s.title} className="flex items-center gap-3">
            <div className="w-44 rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617] p-4 text-center">
              <p className="font-bold text-slate-900 dark:text-slate-50">{s.title}</p>
              <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">{s.text}</p>
            </div>
            {i < stages.length - 1 && <span className="text-xl text-[#0066cc] dark:text-[#2997ff]" aria-hidden>→</span>}
          </div>
        ))}
      </div>

      <div className="mx-auto mt-6 max-w-3xl rounded-2xl border card-lift border-dashed border-slate-300 dark:border-white/15 bg-slate-50 dark:bg-[#161617] p-4 text-center text-sm text-slate-500 dark:text-slate-400">
        Evidence bundles flow back up: findings · confidence · provenance (tool, version, content hashes)
      </div>

      <div className="mt-10 grid gap-4 md:grid-cols-3">
        {principles.map((p) => (
          <article data-reveal key={p.title} className="rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617] p-6">
            <h3 className="font-bold text-slate-900 dark:text-slate-50">{p.title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{p.text}</p>
          </article>
        ))}
      </div>
    </div>
  </section>
);
