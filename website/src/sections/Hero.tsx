"use client";

import { motion, useScroll, useTransform } from "framer-motion";
import { Button } from "../../components/button";
import { useRef } from "react";

export const Hero = () => {
  const sectionRef = useRef(null);

  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"],
  });

  const backgroundPositionY = useTransform(
    scrollYProgress,
    [0, 1],
    [-400, 400]
  );

  return (
    <section
      ref={sectionRef}
      className="flex flex-col items-center min-h-screen overflow-hidden relative py-32"
      style={{
        maskImage:
          "linear-gradient(to bottom, transparent, black 10%, black 90%, transparent)",
      }}
    >
      {/* Grid background */}
      <motion.div
        className="absolute inset-0 opacity-30"
        style={{
          backgroundImage: `
            linear-gradient(rgba(99,102,241,0.1) 1px, transparent 1px),
            linear-gradient(90deg, rgba(99,102,241,0.1) 1px, transparent 1px)
          `,
          backgroundSize: "60px 60px",
          backgroundPositionY,
          zIndex: -2,
        }}
        animate={{
          backgroundPositionX: ["0px", "60px"],
        }}
        transition={{
          repeat: Infinity,
          ease: "linear",
          duration: 20,
        }}
      ></motion.div>

      {/* Glow orbs */}
      <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-[#6366f1]/20 rounded-full blur-[120px] -z-10"></div>
      <div className="absolute bottom-1/4 right-1/4 w-80 h-80 bg-[#06b6d4]/15 rounded-full blur-[100px] -z-10"></div>

      {/* Agent Network Visualization */}
      <div className="absolute inset-0 flex items-center justify-center -z-5 opacity-40 pointer-events-none">
        <svg viewBox="0 0 800 600" className="w-full max-w-4xl h-auto">
          {/* Agent nodes */}
          <circle cx="400" cy="300" r="80" fill="none" stroke="#6366f1" strokeWidth="2" opacity="0.6" />
          <circle cx="400" cy="300" r="55" fill="none" stroke="#818cf8" strokeWidth="1.5" opacity="0.4" />

          {/* Connection lines */}
          <line x1="200" y1="150" x2="380" y2="270" stroke="#6366f1" strokeWidth="1" opacity="0.3" />
          <line x1="600" y1="150" x2="420" y2="270" stroke="#06b6d4" strokeWidth="1" opacity="0.3" />
          <line x1="200" y1="450" x2="380" y2="330" stroke="#06b6d4" strokeWidth="1" opacity="0.3" />
          <line x1="600" y1="450" x2="420" y2="330" stroke="#6366f1" strokeWidth="1" opacity="0.3" />
          <line x1="200" y1="150" x2="200" y2="450" stroke="#10b981" strokeWidth="0.8" opacity="0.2" />
          <line x1="600" y1="150" x2="600" y2="450" stroke="#10b981" strokeWidth="0.8" opacity="0.2" />

          {/* Outer nodes */}
          <circle cx="200" cy="150" r="12" fill="#6366f1" opacity="0.7" />
          <circle cx="600" cy="150" r="12" fill="#06b6d4" opacity="0.7" />
          <circle cx="200" cy="450" r="12" fill="#06b6d4" opacity="0.7" />
          <circle cx="600" cy="450" r="12" fill="#6366f1" opacity="0.7" />
          <circle cx="400" cy="300" r="18" fill="#6366f1" opacity="0.9" />

          {/* Animated pulse rings */}
          <circle cx="400" cy="300" r="30" fill="none" stroke="#818cf8" strokeWidth="1" opacity="0.5">
            <animate attributeName="r" values="30;80;30" dur="4s" repeatCount="indefinite" />
            <animate attributeName="opacity" values="0.5;0;0.5" dur="4s" repeatCount="indefinite" />
          </circle>

          {/* Data flow dots */}
          <circle r="3" fill="#818cf8" opacity="0.8">
            <animateMotion dur="3s" repeatCount="indefinite"
              path="M200,150 L380,270" />
          </circle>
          <circle r="3" fill="#22d3ee" opacity="0.8">
            <animateMotion dur="3s" repeatCount="indefinite"
              path="M600,150 L420,270" />
          </circle>
          <circle r="3" fill="#22d3ee" opacity="0.8">
            <animateMotion dur="3s" repeatCount="indefinite"
              path="M200,450 L380,330" />
          </circle>
          <circle r="3" fill="#818cf8" opacity="0.8">
            <animateMotion dur="3s" repeatCount="indefinite"
              path="M600,450 L420,330" />
          </circle>
        </svg>
      </div>

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 1 }}
        className="z-10 mt-14 md:mt-20"
      >
        <div className="mb-5">
          <h1 className="font-tomorrow text-4xl md:text-7xl font-semibold text-center tracking-tighter bg-[radial-gradient(100%_100%_at_top_left,_#e8edf5,_#818cf8,_rgba(99,102,241,0.5))] text-transparent bg-clip-text">
            Orchestrate
            <div className="mt-3">
              <span className="inline-block bg-white/10 px-4 py-2 rounded-lg border border-[#6366f1]/30 shadow-[0_0_20px_rgba(99,102,241,0.3)]">
                Silicon Intelligence
              </span>
            </div>
          </h1>
        </div>
        <p className="max-w-2xl mx-auto mb-5 text-base font-light text-center font-tomorrow md:text-xl text-[#94a3b8] w-[90%]">
          Modular multi-agent system for the VLSI design flow — from synthesis through final signoff.
        </p>

        <div className="flex justify-center gap-4 m-5">
          <Button>Explore Agents</Button>
          <button className="relative px-3 py-2 font-tomorrow text-sm font-medium rounded-full border border-white/20 text-white/80 hover:bg-white/5 transition duration-500">
            <span>Read Docs</span>
          </button>
        </div>
      </motion.div>

      {/* Stats bar */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 1, delay: 0.5 }}
        className="z-10 mt-16 w-[90%] max-w-3xl mx-auto"
      >
        <div className="grid grid-cols-3 gap-4 p-6 rounded-xl border border-white/10 bg-[#12182b]/60 backdrop-blur">
          {[
            { value: "11", label: "Specialist Agents" },
            { value: "5+", label: "Core Skills per Agent" },
            { value: "6", label: "Design Principles" },
          ].map((stat) => (
            <div key={stat.label} className="text-center">
              <div className="text-2xl font-bold font-tomorrow text-[#818cf8]">{stat.value}</div>
              <div className="text-xs font-tomorrow text-white/50 mt-1">{stat.label}</div>
            </div>
          ))}
        </div>
      </motion.div>
    </section>
  );
};
