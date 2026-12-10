"use client";

import { motion } from "framer-motion";

export const LogoTicker = () => {
  const partners = [
    { name: "Synopsys", color: "#6366f1" },
    { name: "Cadence", color: "#06b6d4" },
    { name: "Siemens EDA", color: "#10b981" },
    { name: "TSMC", color: "#818cf8" },
    { name: "Intel", color: "#22d3ee" },
    { name: "ARM", color: "#34d399" },
  ];

  return (
    <section className="w-[90%] m-auto md:container h-[20vh] items-center flex">
      <div className="flex items-center gap-8 overflow-hidden w-full">
        <div className="flex flex-none">
          <h2 className="text-sm font-light md:text-lg text-white/60 font-tomorrow">
            Built for:
          </h2>
        </div>

        <div className="flex flex-1 [mask-image:linear-gradient(to_right,transparent,black_20%,black_80%,transparent)] overflow-hidden">
          <motion.div
            initial={{ translateX: "-50%" }}
            animate={{
              translateX: "0%",
              transition: {
                repeat: Infinity,
                ease: "linear",
                duration: "15",
              },
            }}
            className="flex flex-none gap-14 overflow-hidden pr-14"
          >
            {[...partners, ...partners, ...partners].map((partner, i) => (
              <div
                key={`${partner.name}-${i}`}
                className="flex items-center gap-2"
              >
                <div
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: partner.color }}
                ></div>
                <span className="text-sm md:text-base text-white/40 font-tomorrow tracking-wider uppercase">
                  {partner.name}
                </span>
              </div>
            ))}
          </motion.div>
        </div>
      </div>
    </section>
  );
};
