"use client";

import { Button } from "../../components/button";

export const Header = () => {
  return (
    <header className="sticky top-0 z-50 py-4 leading-none md:h-0">
      <div className="w-[90%] md:w-[80%] m-auto">
        <div className="flex items-center justify-between p-2.5 border border-white/15 rounded-full max-w-[100%] mx-auto backdrop-blur relative">
          <div className="bg-[#0c1125]/80 absolute inset-0 rounded-full -z-10 backdrop-blur"></div>
          <div>
            <div className="inline-flex items-center justify-center gap-1 p-1 border rounded-full w-auto px-2 border-white/15">
              <div className="w-[8px] h-[8px] bg-[#6366f1] rounded-full shadow-[0_0_8px_rgba(99,102,241,0.7)]"></div>
              <div className="mr-1 text-sm font-extrabold font-tomorrow tracking-tight">
                VLSI·OS
              </div>
            </div>
          </div>

          <div className="hidden md:block">
            <nav className="flex gap-8 text-sm font-tomorrow">
              <a className="transition text-white/50 hover:text-white" href="#architecture">
                Architecture
              </a>
              <a className="transition text-white/50 hover:text-white" href="#features">
                Agents
              </a>
              <a className="transition text-white/50 hover:text-white" href="#skills">
                Skills
              </a>
              <a className="transition text-white/50 hover:text-white" href="#docs">
                Docs
              </a>
            </nav>
          </div>

          <div className="flex items-center gap-4">
            <div className="sm:hidden md:block">
              <Button>Launch Dashboard</Button>
            </div>

            <button className="relative px-3 py-2 text-sm font-medium font-tomorrow hover:from-[#0c1125] hover:to-[#4f46e5] rounded-full bg-gradient-to-b from-[#1e293b] to-[#0c1125] shadow-[0px_0px_12px_rgba(99,102,241,0.4)]">
              <div className="absolute inset-0">
                <div className="rounded-full absolute inset-0 border border-white/20 [mask-image:linear-gradient(to_bottom,black,transparent)]"></div>
                <div className="rounded-full absolute inset-0 border border-white/40 [mask-image:linear-gradient(to_top,black,transparent)]"></div>
                <div className="absolute inset-0 shadow-[0_0_10px_rgba(99,102,241,0.4)_inset] rounded-full"></div>
              </div>
              <span>v0.1.0</span>
            </button>

            <button className="md:hidden text-white/70 hover:text-white">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
          </div>
        </div>
      </div>
    </header>
  );
};
