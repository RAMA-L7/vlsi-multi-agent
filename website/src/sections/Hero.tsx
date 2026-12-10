const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";

const stats = [
  { value: "100", label: "tests passing (CI green)" },
  { value: "10 + 1", label: "agents + orchestrator" },
  { value: "15,162", label: "AES cells parsed & timed" },
  { value: "0", label: "LLMs in the analysis path" },
];

const toolchain = ["Yosys", "OpenSTA", "OpenROAD", "sky130hd", "Synopsys", "Cadence", "LangGraph", "FastAPI"];

export const Hero = () => {
  return (
    <section className="border-b border-slate-800">
      <div className="mx-auto max-w-6xl px-5 pb-14 pt-16 text-center">
        <p className="mx-auto inline-flex rounded-full border border-teal-400/40 bg-teal-400/10 px-4 py-1.5 text-xs font-semibold uppercase tracking-widest text-teal-300">
          Deterministic multi-agent system · No LLM guessing
        </p>

        <h1 className="mx-auto mt-6 max-w-3xl text-4xl font-extrabold leading-tight tracking-tight text-slate-50 sm:text-5xl">
          VLSI agents that prove every verdict with{" "}
          <span className="text-teal-300">real tool data</span>
        </h1>

        <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-slate-400 sm:text-lg">
          From synthesis QoR and static timing to constraints, physical verification,
          ECO impact and tapeout signoff — ten specialist agents execute and analyze
          your flow in a sandbox, then return evidence a design review can defend.
          Every number is parsed from a real EDA report; when evidence is missing,
          agents abstain instead of guessing.
        </p>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <a
            href={`${BASE}/dashboard.html`}
            className="rounded-full bg-teal-400 px-7 py-3 text-sm font-bold text-slate-950 transition hover:bg-teal-300"
          >
            Open the live dashboard
          </a>
          <a
            href="#proof"
            className="rounded-full border border-slate-600 px-7 py-3 text-sm font-semibold text-slate-100 transition hover:border-teal-300 hover:text-teal-200"
          >
            See the AES‑128 proof
          </a>
          <a
            href="https://github.com/RAMA-L7/vlsi-multi-agent"
            target="_blank"
            rel="noreferrer"
            className="rounded-full border border-slate-700 px-7 py-3 text-sm font-semibold text-slate-300 transition hover:border-slate-400 hover:text-white"
          >
            View on GitHub
          </a>
        </div>

        <dl className="mx-auto mt-12 grid max-w-3xl grid-cols-2 gap-4 sm:grid-cols-4">
          {stats.map((s) => (
            <div key={s.label} className="rounded-xl border border-slate-800 bg-[#111a2b] px-4 py-4">
              <dt className="order-2 mt-1 block text-xs text-slate-400">{s.label}</dt>
              <dd className="text-2xl font-extrabold text-slate-50">{s.value}</dd>
            </div>
          ))}
        </dl>
      </div>

      <div className="mx-auto max-w-6xl px-5 pb-16">
        <figure className="overflow-hidden rounded-2xl border border-slate-700 bg-[#111a2b] shadow-2xl shadow-black/40">
          <div className="flex items-center gap-2 border-b border-slate-800 px-4 py-3">
            <span className="h-3 w-3 rounded-full bg-red-400" />
            <span className="h-3 w-3 rounded-full bg-amber-400" />
            <span className="h-3 w-3 rounded-full bg-emerald-400" />
            <span className="ml-3 text-xs text-slate-400">
              WEFT dashboard — live agent verdicts on the secworks AES‑128 artifacts
            </span>
          </div>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={`${BASE}/dashboard_screenshot.png`}
            alt="WEFT dashboard showing AES-128 baseline vs ECO candidate metrics, agent verdicts, findings and signoff checklist"
            className="w-full"
          />
        </figure>

        <p className="mt-8 text-center text-sm uppercase tracking-[0.25em] text-slate-500">
          {toolchain.join("  ·  ")}
        </p>
      </div>
    </section>
  );
};
