"use client";

import { motion } from "framer-motion";
import { GlobalHeading } from "../../components/GlobalHeading";

const testimonials = [
  {
    text: "The synthesis regression agent saved us 3 days of manual QoR comparison. It caught a clock-tree regression we almost shipped.",
    name: "Priya Sharma",
    title: "Physical Design Lead @ TSMC",
    initials: "PS",
    color: "#6366f1",
  },
  {
    text: "Finally, an agent that understands hierarchical attribution. It pinpointed the exact cell that caused the timing degradation.",
    name: "Marcus Chen",
    title: "STA Engineer @ Intel",
    initials: "MC",
    color: "#06b6d4",
  },
  {
    text: "Manifest preflight caught an incomplete run before we burned a license slot. That's real cost savings.",
    name: "Anika Patel",
    title: "DFT Lead @ Qualcomm",
    initials: "AP",
    color: "#10b981",
  },
  {
    text: "The bounded experiment planner recommended exactly the right knobs to turn. Our next synthesis run improved WNS by 40ps.",
    name: "James Kowalski",
    title: "Flow Architect @ Synopsys",
    initials: "JK",
    color: "#818cf8",
  },
];

export const Testimonials = () => {
  return (
    <section className="py-20 md:py-24 w-[90%] m-auto md:container">
      <div className="container">
        <GlobalHeading
          title="From the Flow"
          subTitle="What VLSI engineers are saying about agent-driven design."
        />

        <div className="mt-10 flex overflow-hidden md:gap-4 [mask-image:linear-gradient(to_right,transparent,black_20%,black_80%,transparent)]">
          <motion.div
            initial={{ translateX: "-50%" }}
            animate={{
              translateX: "0%",
              transition: {
                repeat: Infinity,
                ease: "linear",
                duration: "50",
              },
            }}
            className="flex gap-5 flex-none pl-1"
          >
            {[...testimonials, ...testimonials].map((testimonial, i) => (
              <div
                key={`${testimonial.name}-${i}`}
                className="p-6 md:p-10 rounded-lg border-white/15 flex-none border bg-[linear-gradient(to_bottom_left,rgba(99,102,241,0.3),#0c1125)] max-w-xs md:max-w-md"
              >
                <div className="mb-4 text-lg tracking-tight md:text-lg font-tomorrow text-white/80">
                  &ldquo;{testimonial.text}&rdquo;
                </div>

                <div className="flex items-center gap-3">
                  <div
                    className="w-11 h-11 rounded-lg flex items-center justify-center text-sm font-bold"
                    style={{
                      backgroundColor: `${testimonial.color}30`,
                      color: testimonial.color,
                      border: `1px solid ${testimonial.color}40`,
                    }}
                  >
                    {testimonial.initials}
                  </div>
                  <div className="font-tomorrow">
                    <p className="text-white/90">{testimonial.name}</p>
                    <p className="text-sm text-white/50 font-light">
                      {testimonial.title}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </motion.div>
        </div>
      </div>
    </section>
  );
};
