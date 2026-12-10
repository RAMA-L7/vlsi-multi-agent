type ButtonProps = {
  href?: string;
  children: React.ReactNode;
  variant?: "primary" | "secondary";
  className?: string;
};

/** Solid, theme-consistent link-button (no gradients). */
export const Button = ({ href = "#", children, variant = "primary", className = "" }: ButtonProps) => {
  const base =
    "inline-flex items-center justify-center rounded-full px-6 py-3 text-sm font-semibold transition";
  const styles =
    variant === "primary"
      ? "bg-teal-400 text-slate-950 hover:bg-teal-300"
      : "border border-slate-600 text-slate-100 hover:border-teal-300 hover:text-teal-200";
  return (
    <a href={href} className={`${base} ${styles} ${className}`}>
      {children}
    </a>
  );
};
