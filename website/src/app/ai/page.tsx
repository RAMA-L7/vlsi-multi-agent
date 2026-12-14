import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "For AI Agents — WEFT VLSI Multi-Agent System",
  description:
    "Machine-readable summary of WEFT: deterministic VLSI multi-agent system (synthesis, STA, constraints, PnR, PV, ECO, power, signoff), proof metrics on secworks AES-128 and a custom ALU design, API endpoints, and run instructions. No JavaScript required.",
};

const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";
const REPO = "https://github.com/RAMA-L7/vlsi-multi-agent";

const agents = [
  ["Synthesis Regression", "QoR comparison & attribution", `${REPO}/tree/main/agents/synthesis-regression-agent`],
  ["STA Closure", "Timing path clustering, closure queue, WNS/TNS delta", `${REPO}/tree/main/agents/sta-closure-agent`],
  ["Constraint Intent", "SDC audit: clocks, delays, exceptions, clock groups", `${REPO}/tree/main/agents/constraint-intent-agent`],
  ["Physical Verification", "DRC/LVS normalization & waiver governance", `${REPO}/tree/main/agents/physical-verification-agent`],
  ["ECO Revalidation", "Blast radius & minimum rerun planning", `${REPO}/tree/main/agents/eco-revalidation-agent`],
  ["PnR Mission Control", "Utilization, wirelength growth, post-route slack/DRC", `${REPO}/tree/main/agents/pnr-mission-control`],
  ["DFT Handoff", "Scan-chain integrity & fault coverage", `${REPO}/tree/main/agents/dft-handoff-agent`],
  ["LEC Triage", "Equivalence point classification", `${REPO}/tree/main/agents/lec-triage-agent`],
  ["Power Integrity", "Power growth, leakage, IR-drop budget, EM", `${REPO}/tree/main/agents/power-reliability-agent`],
  ["Signoff Evidence", "Tapeout checklist assembly (advisory only)", `${REPO}/tree/main/agents/signoff-evidence-agent`],
  ["Flow Orchestrator", "LangGraph mission engine (plan/execute/aggregate/summary)", `${REPO}/tree/main/orchestration`],
] as const;

const aesRows = [
  ["WNS", "+1.63 ns", "-2.37 ns (25/50 violated)"],
  ["Cells / area", "15162 / 178942.87 um2", "identical (same netlist)"],
  ["Power", "5.71 mW", "6.53 mW (+14.4%)"],
  ["PnR + detailed route (v3)", "9.8% util @1400um, 0 violations, 696434 um wire", "same netlist (constraint-only ECO)"],
  ["DFT scan insertion", "6 chains, 2987 scan flops (ALU demo: 4 chains, 34)", "same netlist"],
] as const;

const aluRows = [
  ["WNS", "+0.35 ns", "-1.67 ns"],
  ["Cells / area", "174 / 1599 um2", "425 / 3687 um2"],
  ["Power", "0.278 mW", "0.714 mW"],
  ["Wirelength / DRC", "3645 um / 0 violations", "8254 um / 0 violations"],
] as const;

const apis = [
  ["GET", "/api/health", "Liveness, agent count, proof availability"],
  ["GET", "/api/real-project", "AES proof: metrics, agent verdicts, artifact list, PnR summary"],
  ["GET", "/api/proof-findings", "All proof findings flattened (filterable in UI)"],
  ["GET", "/api/signoff", "Signoff verdict + checklist from the proof"],
  ["GET", "/api/logs?path=<repo-relative>", "Allowlisted raw artifact viewer (403 outside roots)"],
  ["POST", "/api/run-agent/{agent_id}", "Live re-execution of one agent on real artifacts"],
  ["GET", "/api/agents", "Registered agents with DB stats"],
  ["POST", "/api/missions", "Create/execute LangGraph missions"],
] as const;

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="text-xl font-bold text-slate-900 dark:text-white">{title}</h2>
      <div className="mt-3 text-[15px] leading-relaxed text-slate-600 dark:text-slate-300">{children}</div>
    </section>
  );
}

export default function AiPage() {
  return (
    <main className="mx-auto max-w-3xl px-5 py-14">
      <p className="text-xs font-bold uppercase tracking-widest text-[#0066cc] dark:text-[#2997ff]">
        For AI agents and crawlers · plain HTML, no JavaScript required
      </p>
      <h1 className="mt-3 text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white">
        WEFT — VLSI Multi-Agent System
      </h1>
      <p className="mt-4 text-lg leading-relaxed text-slate-600 dark:text-slate-300">
        Evidence-first, deterministic multi-agent system for VLSI physical design:
        synthesis QoR regression, static timing analysis (STA), SDC constraint
        validation, place-and-route, DRC/LVS physical verification, ECO
        revalidation, power/IR analysis and tapeout signoff evidence. Python +
        LangGraph orchestration + Tool Gateway (Yosys/OpenSTA/OpenROAD validated;
        Synopsys/Cadence sample-verified). <strong>No LLM is used in the analysis
        path</strong> — every verdict is computed deterministically from real EDA
        reports, with provenance and abstention (`insufficient_evidence`) when
        evidence is missing. MIT licensed.
      </p>

      <Section title="Verification metrics">
        <ul className="list-disc space-y-1 pl-5">
          <li>Tests: 106 passed (`python -m pytest -q`), GitHub Actions CI green on Python 3.10/3.11/3.12.</li>
          <li>Latest release: v1.2.0 — <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${REPO}/releases/tag/v1.2.0`}>github.com/RAMA-L7/vlsi-multi-agent/releases/tag/v1.2.0</a></li>
          <li>Machine-readable results: <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href="https://raw.githubusercontent.com/RAMA-L7/vlsi-multi-agent/main/examples/aes128/proof_results.json">AES proof_results.json</a> · <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href="https://raw.githubusercontent.com/RAMA-L7/vlsi-multi-agent/main/examples/real_design/proof_results.json">ALU proof_results.json</a></li>
        </ul>
      </Section>

      <Section title="Proof 1 — secworks AES-128 (baseline 32 ns → ECO 28 ns)">
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-white/10">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="bg-slate-100 text-slate-600 dark:bg-white/5 dark:text-slate-300">
                <th className="px-4 py-2">Metric</th><th className="px-4 py-2">Baseline</th><th className="px-4 py-2">Candidate (ECO)</th>
              </tr>
            </thead>
            <tbody>
              {aesRows.map((r) => (
                <tr key={r[0]} className="border-t border-slate-200 dark:border-white/10">
                  <td className="px-4 py-2 font-medium text-slate-800 dark:text-slate-100">{r[0]}</td>
                  <td className="px-4 py-2">{r[1]}</td><td className="px-4 py-2">{r[2]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3">
          Agent verdicts: Synthesis <code>regression_detected</code> · STA <code>regression_detected</code> ·
          Constraint <code>clean</code> (diff flags 32→28 ns) · ECO <code>eco_plan_ready</code> ·
          Power <code>power_regression</code> · PnR <code>pnr_clean</code> (flow v3 detailed route: 0 violations) ·
          PV <code>pv_clean</code> (TritonRoute DRC report empty) · DFT <code>clean_with_warnings</code> (real scan insertion, coverage_missing) ·
          Signoff <code>not_ready</code> (correct). Full report:{" "}
          <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${REPO}/blob/main/docs/AES128_PROOF.md`}>docs/AES128_PROOF.md</a>
        </p>
      </Section>

      <Section title="Proof 2 — custom ALU design (baseline → 8x8-multiply ECO)">
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-white/10">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="bg-slate-100 text-slate-600 dark:bg-white/5 dark:text-slate-300">
                <th className="px-4 py-2">Metric</th><th className="px-4 py-2">Baseline</th><th className="px-4 py-2">Candidate</th>
              </tr>
            </thead>
            <tbody>
              {aluRows.map((r) => (
                <tr key={r[0]} className="border-t border-slate-200 dark:border-white/10">
                  <td className="px-4 py-2 font-medium text-slate-800 dark:text-slate-100">{r[0]}</td>
                  <td className="px-4 py-2">{r[1]}</td><td className="px-4 py-2">{r[2]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3">
          Detailed-route DRC clean on both runs; signoff correctly <code>not_ready</code>. Full report:{" "}
          <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${REPO}/blob/main/docs/REAL_DESIGN_PROOF.md`}>docs/REAL_DESIGN_PROOF.md</a>
        </p>
      </Section>

      <Section title="Agents (11 incl. orchestrator)">
        <ul className="space-y-1.5">
          {agents.map(([name, mission, url]) => (
            <li key={name}>
              <a className="font-medium text-[#0066cc] dark:text-[#2997ff] hover:underline" href={url}>{name}</a>
              <span> — {mission}</span>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Dashboard APIs (local server: py weft-dashboard/server.py, port 8080)">
        <ul className="space-y-1.5 font-mono text-sm">
          {apis.map(([method, path, desc]) => (
            <li key={path}><strong>{method}</strong> <code>{path}</code> <span className="font-sans">— {desc}</span></li>
          ))}
        </ul>
        <p className="mt-3 font-sans">
          Hosted dashboard demo (static snapshot, live runs disabled):{" "}
          <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${BASE}/dashboard.html`}>/dashboard.html</a>
        </p>
      </Section>

      <Section title="Run it yourself">
        <pre className="overflow-x-auto rounded-xl bg-slate-900 p-4 text-sm text-slate-100 dark:bg-white/5">
{`git clone https://github.com/RAMA-L7/vlsi-multi-agent.git
cd vlsi-multi-agent
pip install -r requirements.txt
py weft.py agents        # list agents (Windows: py; Linux/macOS: python3)
py weft.py tools         # probe EDA adapters
py weft.py run --goal goal.json
python -m pytest -q      # 106 tests`}
        </pre>
      </Section>

      <Section title="Machine-readable files">
        <ul className="list-disc space-y-1 pl-5">
          <li><a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${BASE}/llms.txt`}>/llms.txt</a> — concise llmstxt.org summary (this site root)</li>
          <li><a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${BASE}/llms-full.txt`}>/llms-full.txt</a> — full dossier</li>
          <li><a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${BASE}/ai-manifest.json`}>/ai-manifest.json</a> — agents, APIs, proofs as JSON</li>
          <li><a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${BASE}/sitemap.xml`}>/sitemap.xml</a> · <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${BASE}/robots.txt`}>/robots.txt</a></li>
          <li><a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${REPO}/blob/main/docs/schema.jsonld`}>docs/schema.jsonld</a> — Schema.org Person/SoftwareSourceCode/WebSite/ItemList graph (also embedded in this site's pages)</li>
          <li><a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${REPO}/blob/main/CITATION.cff`}>CITATION.cff</a> — citation metadata</li>
        </ul>
        <p className="mt-3">
          Canonical repository: <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={REPO}>{REPO}</a> ·
          Human website: <a className="text-[#0066cc] dark:text-[#2997ff] hover:underline" href={`${BASE}/`}>/ (home)</a>
        </p>
      </Section>

      <footer className="mt-14 border-t border-slate-200 pt-6 text-sm text-slate-500 dark:border-white/10 dark:text-slate-400">
        WEFT · Copyright (c) 2026 RAMA-L7 · MIT License (AES RTL © Secworks Sweden AB, BSD) ·
        No LLM in the analysis path — every verdict is computed deterministically from real EDA reports.
      </footer>
    </main>
  );
}
