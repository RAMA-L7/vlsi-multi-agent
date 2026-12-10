import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { ScrollReveal } from "@/components/ScrollReveal";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "WEFT — VLSI Multi-Agent System | Deterministic Agents for Physical Design",
  description:
    "Evidence-first deterministic multi-agent system for VLSI design flows: synthesis QoR, STA timing closure, SDC constraints, PnR, DRC/LVS, ECO and signoff — proven on real Yosys/OpenSTA/OpenROAD outputs including secworks AES-128. No LLM in the analysis path.",
  keywords: [
    "VLSI", "physical design", "ASIC", "RTL-to-GDSII", "synthesis", "Yosys",
    "OpenROAD", "OpenSTA", "sky130", "static timing analysis", "SDC",
    "place-and-route", "DRC", "LVS", "signoff", "Synopsys", "Cadence",
    "LangGraph", "multi-agent", "open-source silicon", "AES-128",
  ],
  openGraph: {
    title: "WEFT — VLSI Multi-Agent System",
    description:
      "Deterministic agents for synthesis, STA, constraints, PnR, PV, ECO and signoff — proven on real Yosys/OpenSTA/OpenROAD outputs.",
    type: "website",
    url: "https://github.com/RAMA-L7/vlsi-multi-agent",
  },
};

// Schema.org structured data (Person + SoftwareSourceCode + WebSite + agent
// ItemList) — mirrors docs/schema.jsonld so AI search/agents can read the
// project identity graph without executing JavaScript.
const jsonLd = `{"@context":"https://schema.org","@graph":[{"@type":"Person","@id":"https://github.com/RAMA-L7#person","name":"RAMA-L7","url":"https://github.com/RAMA-L7","sameAs":["https://github.com/RAMA-L7","https://github.com/RAMA-L7/vlsi-multi-agent"]},{"@type":"SoftwareSourceCode","@id":"https://github.com/RAMA-L7/vlsi-multi-agent#software","name":"WEFT — VLSI Multi-Agent System","alternateName":"VLSI Multi-Agent System","codeRepository":"https://github.com/RAMA-L7/vlsi-multi-agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent","description":"Evidence-first deterministic multi-agent system for VLSI physical design flows: synthesis QoR regression, static timing analysis, SDC constraint validation, place-and-route, DRC/LVS physical verification, ECO revalidation, power/IR analysis and tapeout signoff evidence. Proven on real Yosys/OpenSTA/OpenROAD outputs (custom ALU design and secworks AES-128 on sky130hd). No LLM in the analysis path.","programmingLanguage":"Python","license":"https://opensource.org/licenses/MIT","applicationCategory":"Design automation","operatingSystem":"Linux, WSL2, Windows","softwareVersion":"1.0.0","releaseNotes":"https://github.com/RAMA-L7/vlsi-multi-agent/releases/tag/v1.0.0","author":{"@id":"https://github.com/RAMA-L7#person"},"creator":{"@id":"https://github.com/RAMA-L7#person"},"keywords":"vlsi, physical design, asic, rtl-to-gdsii, synthesis, yosys, openroad, opensta, sky130, static timing analysis, sdc, place-and-route, drc, lvs, signoff, synopsys, cadence, langgraph, multi-agent, open-source-silicon, aes-128","sameAs":["https://github.com/RAMA-L7/vlsi-multi-agent","https://github.com/RAMA-L7/vlsi-multi-agent/releases/tag/v1.0.0"]},{"@type":"WebSite","@id":"https://github.com/RAMA-L7/vlsi-multi-agent#website","url":"https://github.com/RAMA-L7/vlsi-multi-agent","name":"WEFT — VLSI Multi-Agent System","description":"Deterministic multi-agent system for VLSI design flows, proven on real Yosys/OpenSTA/OpenROAD outputs including the secworks AES-128 core.","author":{"@id":"https://github.com/RAMA-L7#person"},"publisher":{"@id":"https://github.com/RAMA-L7#person"}},{"@type":"ItemList","@id":"https://github.com/RAMA-L7/vlsi-multi-agent#agents","name":"WEFT specialist agents","description":"Ten deterministic specialist agents plus the LangGraph flow orchestrator.","itemListElement":[{"@type":"ListItem","position":1,"name":"Synthesis Regression Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/synthesis-regression-agent"},{"@type":"ListItem","position":2,"name":"STA Closure Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/sta-closure-agent"},{"@type":"ListItem","position":3,"name":"Constraint Intent Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/constraint-intent-agent"},{"@type":"ListItem","position":4,"name":"Physical Verification Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/physical-verification-agent"},{"@type":"ListItem","position":5,"name":"ECO Revalidation Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/eco-revalidation-agent"},{"@type":"ListItem","position":6,"name":"PnR Mission Control","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/pnr-mission-control"},{"@type":"ListItem","position":7,"name":"DFT Handoff Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/dft-handoff-agent"},{"@type":"ListItem","position":8,"name":"LEC Triage Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/lec-triage-agent"},{"@type":"ListItem","position":9,"name":"Power Integrity Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/power-reliability-agent"},{"@type":"ListItem","position":10,"name":"Signoff Evidence Agent","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/agents/signoff-evidence-agent"},{"@type":"ListItem","position":11,"name":"VLSI Flow Orchestrator","url":"https://github.com/RAMA-L7/vlsi-multi-agent/tree/main/orchestration"}]}]}`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={inter.variable} suppressHydrationWarning>
      <body className="bg-white text-slate-900 antialiased overflow-x-hidden dark:bg-black dark:text-[#f5f5f7]">
        <script
          dangerouslySetInnerHTML={{
            __html: `(function(){try{var t=localStorage.getItem('weft-theme');var d=t?t==='dark':window.matchMedia('(prefers-color-scheme: dark)').matches;if(d)document.documentElement.classList.add('dark');}catch(e){}})();`,
          }}
        />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: jsonLd }}
        />
        {children}
        <ScrollReveal />
      </body>
    </html>
  );
}
