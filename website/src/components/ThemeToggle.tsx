"use client";

import { useEffect, useState } from "react";

/**
 * Light/dark toggle. The initial theme is applied before first paint by the
 * inline script in app/layout.tsx (stored choice, else prefers-color-scheme);
 * this component syncs its icon with <html class="dark"> and persists choice.
 */
export const ThemeToggle = () => {
  const [dark, setDark] = useState<boolean | null>(null);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
  }, []);

  const toggle = () => {
    const next = !(document.documentElement.classList.contains("dark"));
    // Brief universal background/color fade so the switch feels smooth,
    // without permanently taxing every element's transitions.
    document.documentElement.classList.add("theme-anim");
    window.setTimeout(() => document.documentElement.classList.remove("theme-anim"), 480);
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("weft-theme", next ? "dark" : "light");
    } catch {
      /* storage unavailable (private mode) — theme still applies this visit */
    }
    setDark(next);
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
      title={dark ? "Switch to light mode" : "Switch to dark mode"}
      className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-300 text-slate-600 transition hover:border-[#0066cc] hover:text-[#0066cc] dark:border-slate-700 dark:text-slate-300 dark:hover:border-[#2997ff] dark:hover:text-[#2997ff]"
    >
      {dark ? (
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
        </svg>
      ) : (
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z" />
        </svg>
      )}
    </button>
  );
};
