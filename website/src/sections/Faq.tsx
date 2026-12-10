const faqs = [
  {
    q: "Is this LLM-based?",
    a: "No. There is no LLM anywhere in the analysis path. Every verdict is computed by deterministic parsers and calculators from real EDA reports, so results are reproducible and safe to run on proprietary designs offline.",
  },
  {
    q: "Which EDA tools are supported?",
    a: "Validated: Yosys (synthesis), OpenSTA (timing/power) and OpenROAD (floorplan, placement, routing) on the open sky130hd PDK. Synopsys (Design Compiler, PrimeTime) and Cadence (Genus, Tempus, Calibre, Pegasus) report formats are supported through sample-verified adapters — same agents, canonical evidence.",
  },
  {
    q: "Can it replace a signoff engineer?",
    a: "No — by design. Agents execute and analyze inside a sandbox and produce evidence; the final signoff verdict is always a human decision. The Signoff Agent's strongest output is ready_for_review, never an autonomous tapeout approval.",
  },
  {
    q: "How is it tested?",
    a: "100 automated tests locally and in GitHub Actions CI (Python 3.10–3.12), plus two real-tool proofs — a custom ALU design and the secworks AES-128 core — whose artifacts are committed and re-verified by the test suite.",
  },
  {
    q: "What does it cost to run?",
    a: "Nothing per seat: Python + open-source tools, MIT licensed. Commercial-tool flows only need the licenses you already have for your existing flow.",
  },
];

export const Faq = () => (
  <section id="faq" className="border-b border-slate-200 dark:border-white/10 py-16">
    <div className="mx-auto max-w-4xl px-5">
      <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#0066cc] dark:text-[#2997ff]">FAQ</p>
      <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-50">
        Questions, answered straight
      </h2>
      <div className="mt-8 space-y-3">
        {faqs.map((f) => (
          <details data-reveal key={f.q} className="group rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617] px-6 py-4">
            <summary className="cursor-pointer list-none font-semibold text-slate-900 dark:text-slate-50 marker:hidden">
              {f.q}
            </summary>
            <p className="mt-3 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{f.a}</p>
          </details>
        ))}
      </div>
    </div>
  </section>
);
