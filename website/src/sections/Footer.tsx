const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";

const cols = [
  {
    title: "Project",
    links: [
      { label: "GitHub repository", href: "https://github.com/RAMA-L7/vlsi-multi-agent" },
      { label: "v1.0.0 release", href: "https://github.com/RAMA-L7/vlsi-multi-agent/releases/tag/v1.0.0" },
      { label: "Dashboard demo", href: `${BASE}/dashboard.html` },
      { label: "llms.txt", href: "https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/llms.txt" },
    ],
  },
  {
    title: "Proofs & docs",
    links: [
      { label: "AES‑128 proof", href: "https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/docs/AES128_PROOF.md" },
      { label: "ALU design proof", href: "https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/docs/REAL_DESIGN_PROOF.md" },
      { label: "Blueprint", href: "https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/docs/FORWARD_DEPLOYED_BLUEPRINT.md" },
      { label: "Architecture spec", href: "https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/docs/WEFT_v2_Architecture_Specification.md" },
    ],
  },
];

export const Footer = () => (
  <footer className="border-t border-slate-200 dark:border-slate-800 py-12">
    <div className="mx-auto grid max-w-6xl gap-10 px-5 md:grid-cols-3">
      <div>
        <p className="text-lg font-bold text-slate-900 dark:text-slate-50">
          WEFT <span className="font-normal text-slate-500 dark:text-slate-400">· VLSI Multi-Agent System</span>
        </p>
        <p className="mt-3 max-w-sm text-sm leading-relaxed text-slate-500 dark:text-slate-400">
          Evidence-first, deterministic agents for synthesis, STA, constraints, PnR,
          physical verification, ECO and signoff — proven on real Yosys/OpenSTA/OpenROAD
          output. No LLM in the analysis path.
        </p>
      </div>
      {cols.map((c) => (
        <nav key={c.title} aria-label={c.title}>
          <p className="text-xs font-bold uppercase tracking-widest text-slate-500 dark:text-slate-500">{c.title}</p>
          <ul className="mt-4 space-y-2.5 text-sm">
            {c.links.map((l) => (
              <li key={l.label}>
                <a href={l.href} target={l.href.startsWith("http") ? "_blank" : undefined} rel="noreferrer" className="text-slate-600 dark:text-slate-300 transition hover:text-[#0066cc] dark:hover:text-[#2997ff]">
                  {l.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      ))}
    </div>
    <div className="mx-auto mt-10 max-w-6xl px-5 text-xs leading-relaxed text-slate-500 dark:text-slate-500">
      <p>
        Keywords: VLSI · physical design · ASIC · RTL-to-GDSII · synthesis · Yosys · OpenROAD ·
        OpenSTA · sky130 · static timing analysis · SDC · place-and-route · DRC · LVS · signoff ·
        Synopsys · Cadence · LangGraph · multi-agent · open-source silicon · AES‑128
      </p>
      <p className="mt-3">
        © 2026 RAMA-L7 · MIT License (AES RTL © Secworks Sweden AB, BSD) ·{" "}
        <a href="https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/CITATION.cff" target="_blank" rel="noreferrer" className="text-slate-500 dark:text-slate-400 hover:text-[#0066cc] dark:hover:text-[#2997ff]">
          Cite this project
        </a>
      </p>
    </div>
  </footer>
);
