const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";

const links = [
  { label: "Where", href: "#where" },
  { label: "Proof", href: "#proof" },
  { label: "Agents", href: "#agents" },
  { label: "Architecture", href: "#architecture" },
  { label: "FAQ", href: "#faq" },
];

export const Header = () => {
  return (
    <header className="sticky top-0 z-50 border-b border-slate-800 bg-[#0b1220]/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-6 px-5">
        <a href="#" className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-400 font-black text-slate-950">
            W
          </span>
          <span className="text-lg font-bold tracking-tight text-slate-50">
            WEFT <span className="hidden font-normal text-slate-400 sm:inline">· VLSI Multi-Agent</span>
          </span>
        </a>

        <nav className="ml-auto hidden items-center gap-6 text-sm text-slate-300 md:flex">
          {links.map((l) => (
            <a key={l.href} href={l.href} className="transition hover:text-teal-300">
              {l.label}
            </a>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-3 md:ml-0">
          <a
            href="https://github.com/RAMA-L7/vlsi-multi-agent"
            target="_blank"
            rel="noreferrer"
            className="text-sm text-slate-300 transition hover:text-white"
          >
            GitHub
          </a>
          <a
            href={`${BASE}/dashboard.html`}
            className="rounded-full bg-teal-400 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-teal-300"
          >
            Open Dashboard
          </a>
        </div>
      </div>
    </header>
  );
};
