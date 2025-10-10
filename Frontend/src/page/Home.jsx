import React from "react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Mic, Users, Brain } from "lucide-react";
import RollingText from "../components/reusable/Rolling";

function Home() {
  return (

    <>


    <div className="relative h-screen w-full flex flex-col items-center justify-center overflow-hidden bg-gradient-to-b from-blue-50 to-indigo-100">
    

      <motion.div animate={{ y: [0, 10, 0] }}  transition={{ repeat: Infinity, duration: 3 }}  className="h-96 w-96 absolute  bottom-0 left-0 z-50">
       <img src="/image/bg-2.png"  alt="" />
    </motion.div>
        <motion.div    animate={{ y: [0, 10, 0] }}  transition={{ repeat: Infinity, duration: 3 }}  className="h-96 w-96 scale-70 absolute  top-2  -right-20 z-30 rotate-12 ">
       <img src="/image/bg-3.png"  alt="" />
    </motion.div>
      {/* Animated background circles */}
      <motion.div
        initial={{ scale: 0 }}
        animate={{ scale: 2 }}
        transition={{ duration: 5, repeat: Infinity, repeatType: "mirror" }}
        className="absolute rounded-full bg-blue-300 opacity-20 h-[400px] w-[400px] blur-3xl"
      ></motion.div>

      {/* Tagline */}
      <motion.p
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 1 }}
        className="text-gray-600 mb-6 font-medium tracking-wide"
      >
        “Step into the arena of ideas — Speak. Debate. Lead. Discussion”
      </motion.p>

      {/* Main title */}
      {/* <motion.h1
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 1 }}
        className="bbh-sans text-7xl sm:text-8xl font-bold text-blue-600 mb-4"
      >
        SkillSim
      </motion.h1> */}

      <RollingText/>

      {/* Subtitle */}
      <motion.h2
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.5 }}
        className="text-lg sm:text-xl text-gray-700 mb-10 text-center max-w-lg"
      >
        AI-powered Communication & Group Discussion Simulator. 
        Practice, improve, and get real-time feedback on your speaking skills.
      </motion.h2>

      {/* Icon row */}
      <div className="flex gap-6 mb-10 text-blue-500">
        <Mic size={36} />
        <Users size={36} />
        <Brain size={36} />
      </div>

      {/* CTA Button */}
      <motion.div
        whileHover={{ scale: 1.1 }}
        whileTap={{ scale: 0.95 }}
        transition={{ type: "spring", stiffness: 200 }}
      >
        <Button className="px-8 py-5 text-lg bg-blue-500 hover:bg-blue-600 text-white rounded-2xl shadow-lg">
          Start Simulation
        </Button>
      </motion.div>

      {/* Floating text animation */}
      <motion.div
        animate={{ y: [0, -10, 0] }}
        transition={{ repeat: Infinity, duration: 3 }}
        className="absolute bottom-10 text-gray-500 text-sm"
      >
        Powered by AI • Inspired by Human Expression
      </motion.div>
    </div>
    </>
  );
}

export default Home;
