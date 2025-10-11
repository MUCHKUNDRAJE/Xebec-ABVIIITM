import { motion, AnimatePresence } from "framer-motion";
import React from "react";

function ScorePopup({ score, state, show ,comment }) {
  const getColor = () => {
    if (state === "positive") return "text-green-600";
    if (state === "negative") return "text-red-600";
    return "text-gray-600";
  };

  

  return (
    <AnimatePresence>
      {show && (
        <motion.div
          initial={{ opacity: 0, scale: 0.3, y: 60 }}
          animate={{ opacity: 1, scale: 1.1, y: -20 }}
          exit={{ opacity: 0, scale: 0.5, y: -80 }}
          transition={{
            duration: 0.6,
            type: "spring",
            stiffness: 250,
          }}
          className="h-40 w-40 flex flex-col items-center justify-center absolute right-40 top-60 -rotate-2 pointer-events-none"
        >
          <h1 className={`bbh-sans text-5xl ${getColor()}`}>
            {score > 0 ? `+${score}` : score}
          </h1>
          <h1 className={`bbh-sans-2 text-2xl font-medium ${getColor()}`}>
            {comment}
          </h1>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export default ScorePopup;
