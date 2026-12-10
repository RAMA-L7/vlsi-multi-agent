const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";

export const DashboardCTA = () => (
  <section className="py-16">
    <div className="mx-auto max-w-6xl px-5">
      <div className="grid items-center gap-8 rounded-3xl border border-teal-400/30 bg-[#f5f5f7] dark:bg-[#161617] p-8 lg:grid-cols-2 lg:p-12">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#0066cc] dark:text-[#2997ff]">Live dashboard</p>
          <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-50">
            Watch the agents catch a real regression
          </h2>
          <p className="mt-4 leading-relaxed text-slate-500 dark:text-slate-400">
            The hosted page is a static snapshot of the AES‑128 proof — KPIs, charts,
            findings and signoff included. Run the dashboard server locally and the
            same page re-executes agents live on your own artifacts.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <a
              href={`${BASE}/dashboard.html`}
              className="rounded-full bg-[#0071e3] btn-push px-7 py-3 text-sm font-bold text-white transition hover:bg-[#0077ed]"
            >
              Open the dashboard demo
            </a>
            <a
              href="https://github.com/RAMA-L7/vlsi-multi-agent/blob/main/docs/AES128_PROOF.md"
              target="_blank"
              rel="noreferrer"
              className="rounded-full border border-slate-400 dark:border-slate-600 px-7 py-3 text-sm font-semibold text-slate-800 dark:text-slate-100 transition hover:border-[#0066cc] dark:hover:border-[#2997ff]"
            >
              Read the AES proof
            </a>
          </div>
          <p className="mt-6 text-sm text-slate-500 dark:text-slate-400">
            Live locally:{" "}
            <code className="rounded bg-[#f5f5f7] dark:bg-[#161617] px-2 py-1 text-[#0066cc] dark:text-[#2997ff]">py weft-dashboard/server.py</code>{" "}
            → http://localhost:8080
          </p>
        </div>
        <figure className="overflow-hidden rounded-2xl border card-lift border-slate-300 dark:border-white/15">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={`${BASE}/dashboard_screenshot.png`}
            alt="WEFT dashboard on the AES-128 proof artifacts"
            className="w-full"
          />
        </figure>
      </div>
    </div>
  </section>
);
