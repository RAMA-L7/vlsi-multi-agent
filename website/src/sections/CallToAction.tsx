"use client";

import { Button } from "../../components/button";
import { useRef } from "react";
import {
  motion,
  useMotionTemplate,
  useMotionValue,
  useScroll,
  useTransform,
} from "framer-motion";
import { useEffect } from "react";

const useRelativeMousePosition = (to: React.RefObject<HTMLElement>) => {
  const mouseX = useMotionValue(0);
  const mouseY = useMotionValue(0);

  const updateMousePosition = (events: MouseEvent) => {
    if (!to.current) return;
    const { top, left } = to.current.getBoundingClientRect();
    mouseX.set(events.x - left);
    mouseY.set(events.y - top);
  };

  useEffect(() => {
    window.addEventListener("mousemove", updateMousePosition);
    return () => {
      window.removeEventListener("mousemove", updateMousePosition);
    };
  }, []);

  return [mouseX, mouseY];
};

export const CallToAction = () => {
  const sectionRef = useRef<HTMLElement>(null);
  const borderedDivRef = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ["start end", "end start"],
  });

  const backgroundPositionY = useTransform(
    scrollYProgress,
    [0, 1],
    [-300, 300]
  );

  const [mouseX, mouseY] = useRelativeMousePosition(borderedDivRef);
  const maskImage = useMotionTemplate`radial-gradient(50% 50% at ${mouseX}px ${mouseY}px, black, transparent)`;

  return (
    <section className="py-20 md:py-25" ref={sectionRef}>
      <div className="w-[90%] m-auto md:container">
        <motion.div
          ref={borderedDivRef}
          className="relative py-24 overflow-hidden border rounded-lg px-15 border-white/15 group"
          style={{
            backgroundPositionY,
            backgroundImage:
              "radial-gradient(rgba(99,102,241,0.1) 1px, transparent 1px)",
            backgroundSize: "40px 40px",
          }}
          animate={{
            backgroundPositionX: [0, 40],
          }}
          transition={{
            repeat: Infinity,
            duration: 60,
            ease: "linear",
          }}
        >
          <div
            className="absolute inset-0 bg-[rgba(99,102,241,0.15)] bg-blend-overlay [mask-image:radial-gradient(50%_50%_at_50%_35%,black,transparent)] group-hover:opacity-0 transition duration-1000"
            style={{
              backgroundImage:
                "linear-gradient(rgba(6,182,212,0.15) 1px, transparent 1px), linear-gradient(90deg, rgba(6,182,212,0.15) 1px, transparent 1px)",
              backgroundSize: "30px 30px",
            }}
          ></div>

          <motion.div
            className="absolute inset-0 bg-[rgba(99,102,241,0.15)] bg-blend-overlay group-hover:opacity-100 opacity-0 transition duration-1000"
            style={{ maskImage, backgroundImage: `linear-gradient(rgba(6,182,212,0.15) 1px, transparent 1px), linear-gradient(90deg, rgba(6,182,212,0.15) 1px, transparent 1px)`, backgroundSize: "30px 30px" }}
          ></motion.div>

          <div className="relative z-10">
            <div className="mb-8">
              <h2 className="w-[80%] m-auto text-2xl tracking-tighter text-center mb-7 md:text-6xl font-tomorrow">
                Ready to Automate Your VLSI Flow?
              </h2>
              <p className="max-w-2xl mx-auto text-sm font-normal tracking-tight text-center text-white/60 md:text-xl font-tomorrow">
                Explore the agent building guide, or launch the dashboard to see it in action.
              </p>
            </div>

            <div className="flex justify-center gap-4">
              <Button>Get Started</Button>
              <button className="relative px-3 py-2 font-tomorrow text-sm font-medium rounded-full border border-white/20 text-white/70 hover:bg-white/5 transition duration-500">
                <span>Read Docs</span>
              </button>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
};
