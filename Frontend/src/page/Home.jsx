import React from "react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Mic, Users, Brain } from "lucide-react";
import RollingText from "../components/reusable/Rolling";
import { Link } from "react-router-dom";

// Clerk imports
import {
  useUser,
  UserButton,
  SignInButton,
  SignUpButton,
} from "@clerk/clerk-react";

function Home() {
  const { isSignedIn, user } = useUser();

  return (
    <>
      {/* 🌐 Navbar */}
      <nav className="w-full flex justify-between items-center px-8 py-4 bg-white/80 backdrop-blur-md shadow-sm fixed top-0 z-50">
        <Link to="/" className="text-2xl font-bold text-blue-600">
          SkillSim
        </Link>


    <div className="relative h-screen w-full flex flex-col items-center justify-center overflow-hidden bg-gradient-to-b from-blue-50 to-indigo-100">
    
<nav className="w-full flex justify-between items-center px-8 py-4 bg-white/80 backdrop-blur-md shadow-sm fixed top-0 z-50">
        <Link to="/" className="text-2xl font-bold text-blue-600">
          SkillSim
        </Link>

        <div className="flex items-center gap-4">
          {!isSignedIn ? (
            <>
              <SignInButton mode="modal">
                <Button
                  variant="outline"
                  className="text-blue-600 border-blue-500 hover:bg-blue-50"
                >
                  Login
                </Button>
              </SignInButton>

              <SignUpButton mode="modal">
                <Button className="bg-blue-600 text-white rounded-xl px-5 py-2">
                  Sign Up
                </Button>
              </SignUpButton>
            </>
          ) : (
            <div className="flex items-center gap-3">
              <span className="font-medium text-gray-700">
                {user?.firstName}
              </span>
              <UserButton afterSignOutUrl="/" />
            </div>
          )}
        </div>
      </nav>

      {/* Main Hero Section */}
      <div className="relative h-screen w-full flex flex-col items-center justify-center overflow-hidden bg-gradient-to-b from-blue-50 to-indigo-100">
        <motion.div
          animate={{ y: [0, 10, 0] }}
          transition={{ repeat: Infinity, duration: 3 }}
          className="h-96 w-96 absolute bottom-0 left-0 z-50"
        >
          <img src="/image/bg-2.png" alt="" />
        </motion.div>

        <motion.div
          animate={{ y: [0, 10, 0] }}
          transition={{ repeat: Infinity, duration: 3 }}
          className="h-96 w-96 scale-70 absolute top-2 -right-20 z-30 rotate-12"
        >
          <img src="/image/bg-3.png" alt="" />
        </motion.div>

        {/* Background animation */}
        <motion.div
          initial={{ scale: 0 }}
          animate={{ scale: 2 }}
          transition={{ duration: 5, repeat: Infinity, repeatType: "mirror" }}
          className="absolute rounded-full mb-50 bg-blue-300 opacity-20 h-[400px] w-[400px] blur-3xl"
        ></motion.div>

        {/* Tagline */}
        <motion.p
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 1 }}
          className="text-gray-600 mb-6 font-medium tracking-wide mt-20"
        >
          “Step into the arena of ideas — Speak. Debate. Lead. Discuss.”
        </motion.p>

        <RollingText />

        {/* Subtitle */}
        <motion.h2
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 }}
          className="text-lg sm:text-xl text-gray-700 mb-10 text-center max-w-lg"
        >
          AI-powered Communication & Group Discussion Simulator. Practice,
          improve, and get real-time feedback on your speaking skills.
        </motion.h2>

        {/* Icons */}
        <div className="flex gap-6 mb-10 text-blue-500">
          <Mic size={36} />
          <Users size={36} />
          <Brain size={36} />
        </div>

        {/* CTA Button */}
        <Link to={"/choose"}>
          <Button className="px-8 py-5 text-lg bg-blue-500 text-white rounded-2xl shadow-lg hover:bg-blue-600">
            Start Simulation
          </Button>
        </Link>

        {/* Footer */}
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
