import { Header } from "@/sections/Header";
import { Hero } from "@/sections/Hero";
import { Proof } from "@/sections/Proof";
import { WhereUse } from "@/sections/WhereUse";
import { Agents } from "@/sections/Agents";
import { Architecture } from "@/sections/Architecture";
import { Faq } from "@/sections/Faq";
import { DashboardCTA } from "@/sections/DashboardCTA";
import { Footer } from "@/sections/Footer";

const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";

const steps = [
  {
    title: "1 · Install",
    code: "pip install -r requirements.txt",
    text: "Python 3.10+. Optional: Yosys/OpenSTA/OpenROAD on Linux or WSL2 for real-tool runs.",
  },
  {
    title: "2 · Run a mission",
    code: "py weft.py run --goal goal.json",
    text: "Point agents at reports your flow already produces — no licenses needed to start.",
  },
  {
    title: "3 · Open the dashboard",
    code: "py weft-dashboard/server.py",
    text: "Live agent cards, findings and signoff over your artifacts at localhost:8080.",
  },
  {
    title: "4 · Verify",
    code: "python -m pytest -q",
    text: "100 tests: agents, parsers, sandbox guardrails, dashboard API and proof consistency.",
  },
];

export default function Home() {
  return (
    <>
      <Header />
      <main>
        <Hero />
        <Proof />
        <WhereUse />
        <Agents />
        <Architecture />

        <section className="border-b border-slate-200 dark:border-white/10 py-16">
          <div className="mx-auto max-w-6xl px-5">
            <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#0066cc] dark:text-[#2997ff]">Quick start</p>
            <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-50">
              From clone to first verdict in minutes
            </h2>
            <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {steps.map((s) => (
                <article data-reveal key={s.title} className="rounded-2xl border card-lift border-slate-200 dark:border-white/10 bg-[#f5f5f7] dark:bg-[#161617] p-5">
                  <h3 className="font-bold text-slate-900 dark:text-slate-50">{s.title}</h3>
                  <code className="mt-3 block overflow-x-auto rounded-lg bg-[#070d18] px-3 py-2 text-xs text-[#0066cc] dark:text-[#2997ff]">
                    {s.code}
                  </code>
                  <p className="mt-3 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{s.text}</p>
                </article>
              ))}
            </div>
            <p className="mt-6 text-sm text-slate-500 dark:text-slate-400">
              Prefer to click?{" "}
              <a href={`${BASE}/dashboard.html`} className="font-semibold text-[#0066cc] dark:text-[#2997ff] hover:text-[#0066cc] dark:hover:text-[#2997ff]">
                Open the dashboard demo →
              </a>{" "}
              (static snapshot; the local server above enables live agent re-runs.)
            </p>
          </div>
        </section>

        <Faq />
        <DashboardCTA />
      </main>
      <Footer />
    </>
  );
}
