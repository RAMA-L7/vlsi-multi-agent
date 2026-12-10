type ButtonProps = {
  href?: string;
  children: React.ReactNode;
  variant?: "primary" | "secondary";
  className?: string;
};

/** Apple-style pill button: solid blue primary, outline secondary. */
export const Button = ({ href = "#", children, variant = "primary", className = "" }: ButtonProps) => {
  const base =
    "inline-flex items-center justify-center rounded-full px-6 py-3 text-sm font-semibold transition";
  const styles =
    variant === "primary"
      ? "bg-[#0071e3] text-white hover:bg-[#0077ed]"
      : "border border-slate-400 text-slate-800 hover:border-[#0066cc] hover:text-[#0066cc] dark:border-slate-600 dark:text-slate-100 dark:hover:border-[#2997ff] dark:hover:text-[#2997ff]";
  return (
    <a href={href} className={`${base} ${styles} ${className}`}>
      {children}
    </a>
  );
};
