type Stage = {
  stage: string;
  when: string;
  agent: string;
  why: string;
};

const stages: Stage[] = [
  {
    stage: "After synthesis",
    when: "Every morning, before you plan your day",
    agent: "Synthesis Regression",
    why: "Yesterday's change quietly made timing, area or power worse. Get what got worse, by how much, and the likely cause — in minutes, not hours of spreadsheet diffing.",
  },
  {
    stage: "Before STA",
    when: "Right after you edit your SDC constraints",
    agent: "Constraint Intent",
    why: "One wrong clock period, a missing input delay, or an exception pointing at a clock that doesn’t exist silently invalidates all STA. Catch it now, when fixing it costs one line — not in tapeout week.",
  },
  {
    stage: "Timing closure",
    when: "Whenever WNS goes negative",
    agent: "STA Closure",
    why: "Thousands of failing paths, no priority. WEFT clusters them and tells you which fix closes the most violations first: fix this cluster, not path #4,317.",
  },
  {
    stage: "After place & route",
    when: "After every PnR run",
    agent: "PnR Mission Control",
    why: "Utilization creep and wirelength growth hide in long logs. WEFT flags them automatically against your last good run.",
  },
  {
    stage: "Physical checks",
    when: "In the final days before tapeout",
    agent: "Physical Verification",
    why: "DRC/LVS results scattered across tools and waivers lost in email. One clean list — and no violation is ever called “waived” without a reason and an owner (expired waivers are rejected).",
  },
  {
    stage: "A late change arrives",
    when: "Any late RTL, SDC or library ECO",
    agent: "ECO Revalidation",
    why: "Re-run everything (days) or guess the impact (risky)? WEFT computes the blast radius and gives you the minimum rerun set — no more, no less.",
  },
  {
    stage: "Power reviews",
    when: "At power / reliability signoff checks",
    agent: "Power Integrity",
    why: "Power growth, leakage dominance, IR-drop over budget and EM violations — flagged from the report you already have, before they become silicon failures.",
  },
  {
    stage: "Tapeout review",
    when: "The day of the signoff meeting",
    agent: "Signoff Evidence",
    why: "One checklist instead of five tools and three folders: every stage pass/fail linked to its evidence bundle — and an honest “not ready” if anything failed or is missing.",
  },
];

export const WhereUse = () => (
  <section id="where" className="border-b border-slate-200 dark:border-white/10 py-16">
    <div className="mx-auto max-w-6xl px-5">
      <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#0066cc] dark:text-[#2997ff]">Where exactly?</p>
      <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-50">
        You call the right agent at the right moment in your flow
      </h2>
      <p className="mt-3 max-w-2xl leading-relaxed text-slate-500 dark:text-slate-400">
        A chip journey runs RTL → Synthesis → Timing (STA) → Place &amp; Route →
        Physical checks → Tapeout. WEFT plugs into every stage. Wherever today a
        human manually compares two tool reports, hunts through thousands of
        paths, or assembles evidence by hand — that is exactly where WEFT sits.
      </p>

      <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stages.map((s, i) => (
          <article data-reveal key={s.stage} className="rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617] p-5">
            <p className="text-xs font-bold uppercase tracking-widest text-[#0066cc] dark:text-[#2997ff]">
              Step {i + 1} · {s.stage}
            </p>
            <p className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-100">{s.when}</p>
            <span className="mt-3 inline-block rounded-full border border-slate-300 dark:border-white/15 bg-slate-100 dark:bg-[#1d1d1f] px-3 py-1 text-xs font-semibold text-slate-700 dark:text-slate-200">
              {s.agent}
            </span>
            <p className="mt-3 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{s.why}</p>
          </article>
        ))}
      </div>

      <div className="mt-8 rounded-2xl border card-lift border-teal-400/30 bg-[#f5f5f7] dark:bg-[#161617] p-6 text-center">
        <p className="text-sm text-slate-600 dark:text-slate-300">
          <span className="font-bold text-slate-900 dark:text-slate-50">New to this?</span> You bring your
          design reports (or let WEFT run your tools in a sandbox) — WEFT returns a
          verdict with evidence. No code to write, no AI service to buy.
        </p>
      </div>
    </div>
  </section>
);
