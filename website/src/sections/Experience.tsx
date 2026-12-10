"use client";

import { motion } from "framer-motion";
import { GlobalHeading } from "../../components/GlobalHeading";

export const Experience = () => {
  const architectureImages = [
    { label: "Agent Topology", color: "#6366f1" },
    { label: "Regression Flow", color: "#818cf8" },
    { label: "QoR Analysis", color: "#06b6d4" },
    { label: "Attribution Tree", color: "#10b981" },
    { label: "Manifest Preflight", color: "#34d399" },
    { label: "Experiment Planner", color: "#22d3ee" },
    { label: "Task Routing", color: "#6366f1" },
    { label: "Shared Platform", color: "#818cf8" },
    { label: "Signoff Chain", color: "#06b6d4" },
  ];

  return (
    <section id="architecture" className="py-25 md:py-30">
      <div className="w-[90%] m-auto md:container">
        <GlobalHeading
          title="Intelligent by Design."
          subTitle="See how agents collaborate across the VLSI flow."
        />

        <div className="flex flex-col items-center gap-5 p-3 border rounded-xl border-white/20 mt-10">
          <div className="flex flex-col gap-5 md:flex-row w-full">
            <div className="relative border rounded-xl border-white/20 flex-[2]">
              <div className="absolute left-0 z-10 flex items-start justify-between w-full px-3 top-5 md:flex-col md:h-full">
                <div className="flex items-end gap-2">
                  <div className="bg-[#6366f1] h-[35px] w-[35px] md:h-[45px] md:w-[45px] flex items-center justify-center rounded-lg">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2">
                      <path d="M12 2L2 7l10 5 10-5-10-5z" />
                      <path d="M2 17l10 5 10-5" />
                      <path d="M2 12l10 5 10-5" />
                    </svg>
                  </div>
                  <div className="text-xs font-bold text-white/60 font-tomorrow">OS</div>
                </div>

                <div className="flex flex-col items-end justify-center mb-9 md:items-start">
                  <div className="text-xs md:text-sm text-white/50">設計自動化</div>
                  <div className="text-xs md:text-sm font-tomorrow text-white/80">Flow-in-Action</div>
                </div>
              </div>

              <div className="flex py-5 overflow-hidden bg-gradient-to-b from-[#6366f1]/30 to-[#06b6d4]/20 rounded-lg [mask-image:linear-gradient(to_right,transparent,black_20%,black_80%,transparent)]">
                <motion.div
                  className="flex flex-none gap-4 mt-16 md:m-0"
                  initial={{ translateX: "0%" }}
                  animate={{
                    translateX: "-50%",
                    transition: {
                      repeat: Infinity,
                      ease: "linear",
                      duration: "30",
                    },
                  }}
                >
                  {[...architectureImages, ...architectureImages].map((img, i) => (
                    <div
                      key={`${img.label}-${i}`}
                      className="p-4 rounded-lg border border-white/10 bg-[#12182b] w-[180px] md:w-[220px]"
                    >
                      <div
                        className="w-full h-24 rounded-md mb-3 flex items-center justify-center"
                        style={{ backgroundColor: `${img.color}20`, border: `1px solid ${img.color}40` }}
                      >
                        <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke={img.color} strokeWidth="1.5">
                          <rect x="3" y="3" width="7" height="7" rx="1" />
                          <rect x="14" y="3" width="7" height="7" rx="1" />
                          <rect x="3" y="14" width="7" height="7" rx="1" />
                          <rect x="14" y="14" width="7" height="7" rx="1" />
                        </svg>
                      </div>
                      <div className="text-xs font-tomorrow text-white/70 text-center">{img.label}</div>
                    </div>
                  ))}
                </motion.div>
              </div>
            </div>

            <div className="border rounded-lg border-white/20 flex-1">
              <div className="relative flex flex-col justify-between p-6 overflow-hidden rounded-lg h-[400px] md:h-full bg-gradient-to-b from-[#6366f1]/30 to-[#06b6d4]/20">
                <div className="flex flex-col gap-2">
                  <div className="text-2xl font-bold font-tomorrow">
                    VLSI
                    <br />
                    OS CORE
                  </div>
                  <div className="text-sm font-tomorrow text-white/60">
                    11 specialized agents working in concert across the entire VLSI design flow.
                  </div>
                </div>

                <div className="flex flex-col gap-2">
                  {["Synthesis", "STA", "DFT", "PnR", "ECO", "Signoff"].map((phase) => (
                    <div key={phase} className="flex items-center gap-2">
                      <div className="w-1.5 h-1.5 rounded-full bg-[#06b6d4]"></div>
                      <span className="text-xs text-white/50 font-tomorrow">{phase}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="relative p-2 border rounded-full border-white/20 w-[80%] bg-gradient-to-b from-[rgba(99,102,241,0.3)] to-[rgba(12,9,2,0.75)] shadow-[0px_0px_8px_rgba(99,102,241,0.3)]">
            <div className="border border-white/25 absolute inset-0 rounded-full -m-px"></div>
            <div className="flex flex-row items-center w-full gap-3 rounded-full">
              <div className="p-0.5 border border-white/15 rounded-full">
                <div className="relative flex items-center justify-center w-8 h-8 overflow-hidden border rounded-full border-white/10 bg-[#6366f1]/20">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#818cf8" strokeWidth="2">
                    <circle cx="12" cy="12" r="10" />
                    <path d="M12 6v6l4 2" />
                  </svg>
                </div>
              </div>

              <div className="flex gap-2">
                <div className="text-sm text-white/50 font-tomorrow">AGENTS ARE ACTIVE</div>
                <div className="text-sm text-[#6366f1] animate-pulse">|</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
