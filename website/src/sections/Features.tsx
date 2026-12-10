"use client";

import { motion, useMotionTemplate, useMotionValue, animate, ValueAnimationTransition } from "framer-motion";
import { useRef, useState, useEffect } from "react";
import { GlobalHeading } from "../../components/GlobalHeading";

const tabs = [
  {
    title: "Manifest Preflight",
    description: "Validate run manifests before analysis",
    isNew: true,
    backgroundPositionX: 0,
    backgroundPositionY: 0,
    backgroundSizeX: 150,
    color: "#6366f1",
  },
  {
    title: "QoR Delta Analysis",
    description: "Compare timing, area, power between revisions",
    isNew: false,
    backgroundPositionX: 98,
    backgroundPositionY: 100,
    backgroundSizeX: 135,
    color: "#818cf8",
  },
  {
    title: "Hierarchical Attribution",
    description: "Attribute regressions to specific design objects",
    isNew: false,
    backgroundPositionX: 100,
    backgroundPositionY: 27,
    backgroundSizeX: 177,
    color: "#06b6d4",
  },
  {
    title: "Bounded Experiment",
    description: "Recommend focused next-step experiments",
    isNew: false,
    backgroundPositionX: 50,
    backgroundPositionY: 50,
    backgroundSizeX: 160,
    color: "#10b981",
  },
  {
    title: "Log Normalization",
    description: "Normalize synthesis logs from different tools",
    isNew: false,
    backgroundPositionX: 25,
    backgroundPositionY: 75,
    backgroundSizeX: 140,
    color: "#34d399",
  },
];

const FeatureTab = (
  props: (typeof tabs)[number] & { selected: boolean; onClick: () => void }
) => {
  const tabRef = useRef<HTMLDivElement>(null);

  const xPercentage = useMotionValue(100);
  const yPercentage = useMotionValue(50);
  const maskImage = useMotionTemplate`radial-gradient(50% 50% at ${xPercentage}% ${yPercentage}%, black, transparent)`;

  useEffect(() => {
    if (!tabRef.current || !props.selected) return;
    xPercentage.set(0);
    yPercentage.set(0);
    const { height, width } = tabRef.current.getBoundingClientRect();
    const circumference = height * 2 + width * 2;
    const times = [
      0,
      width / circumference,
      (width + height) / circumference,
      (width * 2 + height) / circumference,
      1,
    ];

    const options: ValueAnimationTransition = {
      times,
      duration: 4,
      repeat: Infinity,
      ease: "linear",
      repeatType: "loop",
    };

    animate(xPercentage, [0, 100, 100, 0, 0], options);
    animate(yPercentage, [0, 0, 100, 100, 0], options);
  }, [props.selected]);

  return (
    <div
      ref={tabRef}
      onClick={props.onClick}
      className="relative flex items-center gap-2.5 px-2 p-2.5 border rounded-full border-white/15 lg:flex-1 cursor-pointer"
    >
      {props.selected && (
        <motion.div
          style={{ maskImage, borderColor: props.color }}
          className="absolute border inset-0 -m-px rounded-full"
        ></motion.div>
      )}

      <div className="flex items-center gap-2">
        <div
          className="flex items-center justify-center w-10 h-10 border rounded-full border-white/15"
          style={{ backgroundColor: `${props.color}20` }}
        >
          <div
            className="w-4 h-4 rounded-full"
            style={{ backgroundColor: props.color }}
          ></div>
        </div>

        <div className="flex flex-col">
          <h3
            className={`text-sm font-tomorrow ${
              props.selected ? "font-medium" : "text-white/70 font-light"
            }`}
            style={props.selected ? { color: props.color } : {}}
          >
            {props.title}
          </h3>
          <span className="text-[10px] text-white/40 font-tomorrow hidden md:block">
            {props.description}
          </span>
        </div>
      </div>

      {props.isNew && (
        <div
          className="px-2 py-0.5 text-xs text-white rounded-full font-semibold font-tomorrow"
          style={{ backgroundColor: props.color }}
        >
          new
        </div>
      )}
    </div>
  );
};

export const Features = () => {
  const [selectedTab, setSelectedTab] = useState(0);
  const backgroundPositionX = useMotionValue(tabs[0].backgroundPositionX);
  const backgroundPositionY = useMotionValue(tabs[0].backgroundPositionY);
  const backgroundSizeX = useMotionValue(tabs[0].backgroundSizeX);

  const backgroundPosition = useMotionTemplate`${backgroundPositionX}% ${backgroundPositionY}%`;
  const backgroundSize = useMotionTemplate`${backgroundSizeX}% auto`;

  const handleSelectedTab = (index: number) => {
    setSelectedTab(index);
    const options: ValueAnimationTransition = {
      duration: 1,
      ease: "easeInOut",
    };

    animate(backgroundSizeX, [backgroundSizeX.get(), 100, tabs[index].backgroundSizeX], options);
    animate(backgroundPositionX, [backgroundPositionX.get(), tabs[index].backgroundPositionX], options);
    animate(backgroundPositionY, [backgroundPositionY.get(), tabs[index].backgroundPositionY], options);
  };

  const tabContent = [
    {
      title: "Manifest Preflight",
      description: "Before any analysis begins, the agent validates both baseline and candidate run manifests are complete. It checks for required artifacts, content hashes, tool versions, and design metadata — preventing wasted computation on incomplete or mismatched inputs.",
      metrics: ["Schema validation", "Content hash checks", "Tool version matching", "Artifact completeness"],
    },
    {
      title: "QoR Delta Analysis",
      description: "The core regression engine. It compares timing (WNS/TNS), area, power, and cell count between two synthesis revisions. Every delta is quantified with exact metric values, not vague terms like 'improved' or 'degraded.'",
      metrics: ["Timing (WNS/TNS)", "Area comparison", "Power analysis", "Cell count deltas"],
    },
    {
      title: "Hierarchical Attribution",
      description: "Links every QoR delta to the most likely input change — which file changed, which design object was affected, and at what hierarchy level. Hypotheses are ranked by confidence with supporting evidence.",
      metrics: ["Root cause linking", "Confidence scoring", "Change attribution", "Hierarchy tracing"],
    },
    {
      title: "Bounded Experiment",
      description: "Recommends the smallest set of synthesis experiments that would confirm or refute each attribution. Each recommendation includes expected runtime, license requirements, and success criteria.",
      metrics: ["Experiment recommendations", "Runtime estimates", "License requirements", "Success criteria"],
    },
    {
      title: "Log Normalization",
      description: "Normalizes synthesis logs from different tools into a standard intermediate representation. This enables apples-to-apples comparison even when baseline and candidate use different synthesis engines or versions.",
      metrics: ["Multi-tool support", "Standard IR format", "Warning categorization", "Cross-version compatible"],
    },
  ];

  const current = tabContent[selectedTab];

  return (
    <section id="features" className="py-20 md:py-25">
      <div className="w-[90%] m-auto md:container">
        <GlobalHeading
          title="Agent Capabilities"
          subTitle="Five core skills powering the Synthesis Regression Agent."
        />

        <div className="flex flex-col gap-3 lg:flex-row mt-10">
          {tabs.map((tab, tabIndex) => (
            <FeatureTab
              {...tab}
              key={tab.title}
              selected={selectedTab === tabIndex}
              onClick={() => handleSelectedTab(tabIndex)}
            />
          ))}
        </div>

        <div className="p-2 mt-2 overflow-hidden border rounded-lg border-white/20">
          <motion.div
            className="overflow-hidden border rounded-lg border-white/15 aspect-video relative bg-[#12182b]"
            style={{
              backgroundPosition,
              backgroundSize,
            }}
          >
            <div className="absolute inset-0 flex flex-col items-center justify-center p-8 md:p-16">
              <h3 className="text-xl md:text-3xl font-tomorrow text-white mb-4 text-center">
                {current.title}
              </h3>
              <p className="text-sm md:text-base text-white/60 font-tomorrow text-center max-w-2xl mb-6">
                {current.description}
              </p>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 w-full max-w-2xl">
                {current.metrics.map((metric) => (
                  <div
                    key={metric}
                    className="border border-[#6366f1]/30 rounded-lg px-3 py-2 text-center bg-[#6366f1]/10"
                  >
                    <span className="text-xs text-[#818cf8] font-tomorrow">{metric}</span>
                  </div>
                ))}
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
};
