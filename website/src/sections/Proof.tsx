const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";

type Row = { metric: string; baseline: string; candidate: string; bad?: boolean };
type ProofCard = {
  title: string;
  subtitle: string;
  rows: Row[];
  verdicts: { agent: string; verdict: string; tone: "fail" | "pass" | "warn" }[];
  docLabel: string;
  docHref: string;
};

const proofs: ProofCard[] = [
  {
    title: "Custom RTL design",
    subtitle: "8-bit ALU pipeline · sky130hd · baseline @5.0 ns, then an 8×8-multiply ECO",
    rows: [
      { metric: "WNS", baseline: "+0.35 ns", candidate: "−1.67 ns", bad: true },
      { metric: "Cells / area", baseline: "174 / 1599 µm²", candidate: "425 / 3687 µm²", bad: true },
      { metric: "Power", baseline: "0.278 mW", candidate: "0.714 mW", bad: true },
      { metric: "Wirelength / util.", baseline: "3645 µm / 9.6%", candidate: "8254 µm / 22.2%", bad: true },
      { metric: "Final DRC violations", baseline: "0", candidate: "0" },
    ],
    verdicts: [
      { agent: "Synthesis", verdict: "regression_detected", tone: "fail" },
      { agent: "STA", verdict: "regression_detected", tone: "fail" },
      { agent: "Power", verdict: "power_regression", tone: "fail" },
      { agent: "PV", verdict: "pv_clean", tone: "pass" },
      { agent: "Signoff", verdict: "not_ready ✓ correct", tone: "warn" },
    ],
    docLabel: "Read the ALU proof →",
    docHref: "https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/docs/REAL_DESIGN_PROOF.md",
  },
  {
    title: "secworks AES‑128 (real open-source core)",
    subtitle: "15,162 cells · sky130hd · baseline @32 ns, then a 28 ns clock ECO",
    rows: [
      { metric: "WNS", baseline: "+1.63 ns", candidate: "−2.37 ns", bad: true },
      { metric: "Violated paths", baseline: "0 / 50", candidate: "25 / 50", bad: true },
      { metric: "Cells / area", baseline: "15,162 / 178,943 µm²", candidate: "identical (same netlist)" },
      { metric: "Power", baseline: "5.71 mW", candidate: "6.53 mW (+14%)", bad: true },
      { metric: "PnR placement + route", baseline: "9.8% util · 0 violations", candidate: "696,434 µm wire (v3)" },
      { metric: "DFT scan chains", baseline: "6 chains · 2,987 flops", candidate: "ALU demo: 4 chains · 34" },
    ],
    verdicts: [
      { agent: "STA", verdict: "regression_detected", tone: "fail" },
      { agent: "Constraint", verdict: "clean → flags 32→28 ns", tone: "pass" },
      { agent: "ECO", verdict: "eco_plan_ready", tone: "warn" },
      { agent: "Power", verdict: "power_regression", tone: "fail" },
      { agent: "PnR", verdict: "pnr_clean", tone: "pass" },
      { agent: "PV", verdict: "pv_clean", tone: "pass" },
      { agent: "Signoff", verdict: "not_ready ✓ correct", tone: "warn" },
    ],
    docLabel: "Read the AES‑128 proof →",
    docHref: "https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/docs/AES128_PROOF.md",
  },
];

const toneCls = {
  fail: "border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-300",
  pass: "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  warn: "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300",
};

export const Proof = () => (
  <section id="proof" className="border-b border-slate-200 dark:border-white/10 py-16">
    <div className="mx-auto max-w-6xl px-5">
      <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#0066cc] dark:text-[#2997ff]">Proof, not promises</p>
      <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-50">
        Every verdict below was produced on genuine tool output
      </h2>
      <p className="mt-3 max-w-2xl text-slate-500 dark:text-slate-400">
        Real RTL was synthesized with Yosys, timed and power-analyzed with OpenSTA,
        and placed &amp; routed with OpenROAD on the open sky130hd PDK — then an ECO
        was applied and the agents re-run. Their verdicts match the known ground
        truth of each experiment, and every artifact is committed for audit.
      </p>

      <figure data-reveal className="mt-8 overflow-hidden rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617]">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={`${BASE}/demo.gif`}
          alt="Animated demo: WEFT agents on the real AES-128 artifacts, detailed route converging to 0 violations, DFT scan insertion on ALU and AES"
          className="w-full"
        />
        <figcaption className="border-t border-slate-200 dark:border-white/10 px-4 py-2.5 text-xs text-slate-500 dark:text-slate-400">
          Demo walkthrough (generated from the committed proof numbers): ECO verdicts, route convergence to 0 violations, dashboard, DFT scan insertion.
        </figcaption>
      </figure>

      <div className="mt-10 grid gap-6 lg:grid-cols-2">
        {proofs.map((p) => (
          <article data-reveal key={p.title} className="rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617] p-6">
            <h3 className="text-xl font-bold text-slate-900 dark:text-slate-50">{p.title}</h3>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{p.subtitle}</p>
            <div className="mt-5 overflow-hidden rounded-xl border border-slate-200 dark:border-white/10">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-slate-100 dark:bg-[#1d1d1f] text-left text-xs uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    <th className="px-4 py-2.5 font-semibold">Metric</th>
                    <th className="px-4 py-2.5 font-semibold">Baseline</th>
                    <th className="px-4 py-2.5 font-semibold">Candidate</th>
                  </tr>
                </thead>
                <tbody>
                  {p.rows.map((r) => (
                    <tr key={r.metric} className="border-t border-slate-200 dark:border-white/10">
                      <td className="px-4 py-2.5 text-slate-600 dark:text-slate-300">{r.metric}</td>
                      <td className="px-4 py-2.5 text-slate-800 dark:text-slate-100">{r.baseline}</td>
                      <td className={`px-4 py-2.5 font-semibold ${r.bad ? "text-red-700 dark:text-red-300" : "text-slate-800 dark:text-slate-100"}`}>
                        {r.candidate}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              {p.verdicts.map((v) => (
                <span key={v.agent} className={`rounded-full border px-3 py-1 text-xs font-semibold ${toneCls[v.tone]}`}>
                  {v.agent}: {v.verdict}
                </span>
              ))}
            </div>
            <a
              href={p.docHref}
              target="_blank"
              rel="noreferrer"
              className="mt-5 inline-block text-sm font-semibold text-[#0066cc] dark:text-[#2997ff] hover:text-[#0066cc] dark:hover:text-[#2997ff]"
            >
              {p.docLabel}
            </a>
          </article>
        ))}
      </div>

      <p className="mt-8 text-center text-sm text-slate-500 dark:text-slate-400">
        Want the interactive version?{" "}
        <a href={`${BASE}/dashboard.html`} className="font-semibold text-[#0066cc] dark:text-[#2997ff] hover:text-[#0066cc] dark:hover:text-[#2997ff]">
          Open the dashboard demo →
        </a>
      </p>
    </div>
  </section>
);
