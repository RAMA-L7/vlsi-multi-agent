type AgentCard = { name: string; mission: string; aes: string; tone: "fail" | "pass" | "warn" | "muted" };

const agents: AgentCard[] = [
  { name: "Synthesis Regression", mission: "QoR comparison & regression attribution between revisions", aes: "regression_detected", tone: "fail" },
  { name: "STA Closure", mission: "Path clustering, closure queue, WNS/TNS delta", aes: "regression_detected", tone: "fail" },
  { name: "Constraint Intent", mission: "SDC semantics, exception coverage, block/top consistency", aes: "clean · flags ECO", tone: "pass" },
  { name: "Physical Verification", mission: "DRC/LVS normalization & waiver governance", aes: "pv_clean · DRC 0", tone: "pass" },
  { name: "ECO Revalidation", mission: "Blast radius & minimum rerun planning", aes: "eco_plan_ready", tone: "warn" },
  { name: "PnR Mission Control", mission: "Utilization, wirelength growth, post-route slack/DRC", aes: "pnr_clean · route 0 viol.", tone: "pass" },
  { name: "DFT Handoff", mission: "Scan-chain integrity & fault coverage vs target", aes: "clean_with_warnings · real scan (ALU+AES)", tone: "warn" },
  { name: "LEC Triage", mission: "Equivalence failure classification", aes: "real Yosys demo · inconclusive", tone: "warn" },
  { name: "Power Integrity", mission: "Power growth, leakage share, IR-drop budget, EM", aes: "power_regression", tone: "fail" },
  { name: "Signoff Evidence", mission: "Cross-stage tapeout checklist (advisory — humans sign)", aes: "not_ready ✓ correct", tone: "warn" },
];

const toneCls = {
  fail: "border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-300",
  pass: "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  warn: "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  muted: "border-slate-300 dark:border-white/15 bg-slate-200 dark:bg-white/10 text-slate-500 dark:text-slate-400",
};

export const Agents = () => (
  <section id="agents" className="border-b border-slate-200 dark:border-white/10 py-16">
    <div className="mx-auto max-w-6xl px-5">
      <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#0066cc] dark:text-[#2997ff]">The team</p>
      <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-50">
        Ten specialists, one orchestrator, zero guessing
      </h2>
      <p className="mt-3 max-w-2xl text-slate-500 dark:text-slate-400">
        Each agent owns one bounded mission, consumes canonical evidence from the Tool
        Gateway, and returns findings with severity, evidence and confidence — badged
        below with its verdict on the real AES‑128 artifacts.
      </p>

      <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {agents.map((a) => (
          <article data-reveal key={a.name} className="rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617] p-5">
            <h3 className="font-bold text-slate-900 dark:text-slate-50">{a.name}</h3>
            <p className="mt-2 min-h-10 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{a.mission}</p>
            <span className={`mt-3 inline-block rounded-full border px-3 py-1 text-xs font-semibold ${toneCls[a.tone]}`}>
              AES: {a.aes}
            </span>
          </article>
        ))}
        <article data-reveal className="rounded-2xl border card-lift border-[#0066cc]/40 dark:border-[#2997ff]/40 bg-[#0066cc]/5 dark:bg-[#2997ff]/5 p-5">
          <h3 className="font-bold text-[#0066cc] dark:text-[#2997ff]">Flow Orchestrator</h3>
          <p className="mt-2 min-h-10 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            LangGraph mission engine: deterministic planning, task DAG execution,
            evidence aggregation and SQLite persistence.
          </p>
          <span className="mt-3 inline-block rounded-full border border-[#0066cc]/40 dark:border-[#2997ff]/40 bg-[#0066cc]/10 dark:bg-[#2997ff]/10 px-3 py-1 text-xs font-semibold text-[#0066cc] dark:text-[#2997ff]">
            47 orchestration tests
          </span>
        </article>
      </div>
    </div>
  </section>
);
