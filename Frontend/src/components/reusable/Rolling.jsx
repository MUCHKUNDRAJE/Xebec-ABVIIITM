import React from "react";
import { motion } from "framer-motion";

function RollingText() {
  const text = "SkillSim".split("");

  const container = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        delayChildren: 0.2,
        staggerChildren: 0.1,
      },
    },
  };

  const letter = {
    hidden: { opacity: 0, y: 50, rotateX: 90 },
    visible: {
      opacity: 1,
      y: 0,
      rotateX: 0,
      transition: { type: "spring", stiffness: 150, damping: 8 },
    },
  };

  return (
    <motion.h1
      className="bbh-sans z-50 text-7xl sm:text-8xl font-bold text-blue-600 mb-4 flex"
      variants={container}
      initial="hidden"
      animate="visible"
    >
      {text.map((char, i) => (
        <motion.span key={i} variants={letter} className="inline-block">
          {char}
        </motion.span>
      ))}
    </motion.h1>
  );
}

export default RollingText;
