import { motion, AnimatePresence } from "framer-motion";
import React, { useState, useEffect } from "react";

function ScorePopup({score}) {
  const [show, setShow] = useState(true);

  useEffect(() => {
    const timer = setTimeout(() => setShow(false), 1500); // hides after 1.5s
    return () => clearTimeout(timer);
  }, []);

  return (
    <AnimatePresence>
      {show && (
        <motion.div
          initial={{ opacity: 0, scale: 0.5, y: 40 }}
          animate={{ opacity: 1, scale: 1.1, y: -20 }}
          exit={{ opacity: 0, scale: 0.6, y: -80 }}
          transition={{
            duration: 0.6,
            type: "spring",
            stiffness: 200,
          }}
          className="h-40 w-40 flex flex-col items-center justify-center absolute right-50 top-60 -rotate-2"
        >
          <h1 className="bbh-sans text-5xl text-green-700">+{score}</h1>
          <h1 className="bbh-sans-2 text-2xl font-medium text-green-700">
            Excellent
          </h1>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export default ScorePopup;
