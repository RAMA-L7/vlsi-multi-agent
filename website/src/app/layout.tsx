import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "VLSI Multi-Agent System",
  description:
    "Modular multi-agent system for the VLSI design flow — from synthesis through final signoff.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="bg-[#0c1125] text-[#e8edf5] antialiased overflow-x-hidden">
        {children}
      </body>
    </html>
  );
}
