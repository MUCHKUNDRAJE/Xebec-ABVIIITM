import React, { useState, useEffect, useRef } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, Environment } from "@react-three/drei";
import FbxModel from "../3d/model";
import { useLocation } from "react-router-dom";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import TitleBar from "../components/reusable/TitleBar";
import Timer from "../components/reusable/timer";
import Meter from "../components/reusable/meter";
import { Button } from "@/components/ui/button";
import { io } from "socket.io-client";

// ---------------- SOCKET.IO ----------------
const socket = io("http://10.178.41.186:8000", {
  transports: ["websocket"],
});

function Debate() {
  const [theme, setTheme] = useState("Standing Idle");
  const [showSimulation, setShowSimulation] = useState(false);
  const [prepTime, setPrepTime] = useState(0);
  const [timeLeft, setTimeLeft] = useState(0);
  const [aiSpeaking, setAiSpeaking] = useState(false);
  const [transcript, setTranscript] = useState("");

  const location = useLocation();
  const queryParams = new URLSearchParams(location.search);
  const topic = queryParams.get("topic");
  const prep = queryParams.get("prep");
    const stance = queryParams.get("stance");
  

  const audioQueue = useRef([]);
  const isPlayingAudio = useRef(false);
  const currentAudio = useRef(null);

  // --- Convert prep to seconds ---
  useEffect(() => {
    if (prep === "5 min") setPrepTime(5 * 60);
    else if (prep === "10 min") setPrepTime(10 * 60);
    else if (prep === "3 min") setPrepTime(3 * 60);
    else setPrepTime(0);
  }, [prep]);

  // --- Countdown Timer ---
  useEffect(() => {
    if (prepTime > 0 && !showSimulation) {
      setTimeLeft(prepTime);
      const interval = setInterval(() => {
        setTimeLeft((prev) => {
          if (prev <= 1) {
            clearInterval(interval);
            setShowSimulation(true);
            startAIDemo();
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
      return () => clearInterval(interval);
    }
  }, [prepTime, showSimulation]);

  const formatTime = (seconds) => {
    const m = Math.floor(seconds / 60).toString().padStart(2, "0");
    const s = (seconds % 60).toString().padStart(2, "0");
    return `${m}:${s}`;
  };

  // --- Play Base64 Audio (FIXED) ---
  const playBase64Audio = (base64Audio) => {
    console.log("📥 Received audio chunk, length:", base64Audio?.length, "queue length:", audioQueue.current.length);
    
    if (!base64Audio || base64Audio.length === 0) {
      console.warn("⚠️ Empty audio chunk received");
      return;
    }
    
    // Add to queue
    audioQueue.current.push(base64Audio);
    
    // Start playing if not already playing
    if (!isPlayingAudio.current) {
      console.log("▶️ Starting audio playback");
      playNextAudio();
    }
  };

  const playNextAudio = () => {
    // Check if queue is empty
    if (audioQueue.current.length === 0) {
      console.log("⏹️ Queue empty, stopping playback");
      isPlayingAudio.current = false;
      setAiSpeaking(false);
      return;
    }

    console.log("🎵 Playing next audio, queue length:", audioQueue.current.length);
    isPlayingAudio.current = true;
    setAiSpeaking(true);

    const base64Audio = audioQueue.current.shift();
    console.log("🔍 Base64 chunk length:", base64Audio.length, "First chars:", base64Audio.substring(0, 50));
    
    try {
      // Decode base64
      const binary = atob(base64Audio);
      console.log("📦 Decoded binary length:", binary.length);
      
      const len = binary.length;
      const bytes = new Uint8Array(len);
      for (let i = 0; i < len; i++) {
        bytes[i] = binary.charCodeAt(i);
      }
      
      console.log("🔢 Bytes array created, length:", bytes.length);
      
      // Try different audio types
      const audioTypes = ["audio/wav", "audio/mpeg", "audio/mp3", "audio/webm"];
      const blob = new Blob([bytes], { type: audioTypes[0] });
      const url = URL.createObjectURL(blob);
      
      console.log("🔗 Blob URL created:", url);
      
      const audio = new Audio(url);
      currentAudio.current = audio;

      // Add more detailed event listeners
      audio.onloadstart = () => console.log("📂 Audio loading started");
      audio.onloadedmetadata = () => console.log("📊 Audio metadata loaded, duration:", audio.duration);
      audio.oncanplay = () => console.log("✅ Audio can play");
      audio.oncanplaythrough = () => console.log("✅ Audio can play through");
      audio.onplaying = () => console.log("▶️ Audio is now playing");
      
      // Handle audio end
      audio.onended = () => {
        console.log("✅ Audio chunk finished");
        URL.revokeObjectURL(url);
        playNextAudio();
      };

      // Handle audio errors with more details
      audio.onerror = (e) => {
        console.error("❌ Audio playback error:", {
          error: e,
          audioError: audio.error,
          code: audio.error?.code,
          message: audio.error?.message
        });
        URL.revokeObjectURL(url);
        playNextAudio();
      };

      // Start playback
      console.log("🚀 Attempting to play audio...");
      const playPromise = audio.play();
      
      if (playPromise !== undefined) {
        playPromise
          .then(() => {
            console.log("✅ Audio playback started successfully");
          })
          .catch((err) => {
            console.error("❌ Failed to play audio:", {
              name: err.name,
              message: err.message,
              stack: err.stack
            });
            URL.revokeObjectURL(url);
            playNextAudio();
          });
      }

    } catch (error) {
      console.error("❌ Error processing audio chunk:", {
        name: error.name,
        message: error.message,
        stack: error.stack
      });
      playNextAudio();
    }
  };

  // --- SOCKET.IO (FIXED) ---
  useEffect(() => {
    console.log("🔌 Setting up socket listeners");

    socket.on("connect", () => {
      console.log("✅ Connected to backend");
      socket.emit("initialize", {
        model_choice: "1",
        use_gpu: true,
        speaker: "alloy",
      });

        socket.emit("debate_topic", {
      topic: topic || "Unknown Topic",
      stance:stance 
  
    });

    });

    socket.on("initialize_response", (data) => {
      console.log("📋 Initialization:", data);
      if (data.status === "success") {
        socket.emit("user_message", {
          prompt: "Why Linx is better than window ?",
          model: "llama3.2:latest",
          speaker: "alloy",
        });
      }
    });

    socket.on("text_chunk", (data) => {
      console.log("📝 Text:", data.text);
      setTranscript((prev) => prev + data.text);
    });

    socket.on("audio_chunk", (data) => {
      console.log("🎵 Audio chunk received");
      if (data.audio) {
        playBase64Audio(data.audio);
      } else {
        console.warn("⚠️ Audio chunk missing audio data:", data);
      }
    });

    socket.on("audio_complete", (data) => {
      console.log("✅ All audio chunks sent:", data.message);
      console.log("📊 Final queue length:", audioQueue.current.length);
    });

    socket.on("ai_status", (data) => {
      console.log("🤖 AI Status:", data.status);
    });

    socket.on("error", (err) => {
      console.error("❌ Socket Error:", err.message);
    });

    return () => {
      console.log("🔌 Cleaning up socket listeners");
      
      // Stop current audio
      if (currentAudio.current) {
        currentAudio.current.pause();
        currentAudio.current = null;
      }
      
      // Clear queue
      audioQueue.current = [];
      isPlayingAudio.current = false;
      
      socket.off("connect");
      socket.off("initialize_response");
      socket.off("text_chunk");
      socket.off("audio_chunk");
      socket.off("audio_complete");
      socket.off("ai_status");
      socket.off("error");
    };
  }, []);

  // --- RENDER ---
  if (!showSimulation && prepTime > 0) {
    return (
      <div className="h-screen w-screen flex flex-col items-center justify-center bg-blue-100 text-center">
        <h1 className="inter text-4xl font-bold text-blue-700 mb-6">
          Preparation Time ⏳
        </h1>
        <p className="text-xl mb-2 inter">Topic: <b>{topic}</b></p>
        <p className="inter text-lg text-gray-700 mb-10">
          Get ready for your debate! You have{" "}
          {prep === "5 min"
            ? "5 minutes"
            : prep === "3 min"
            ? "3 minutes"
            : "10 minutes"}{" "}
          to prepare.
        </p>
        <div className="bbh-sans text-3xl font-mono text-blue-600 mb-8">
          {formatTime(timeLeft)}
        </div>
        <Button
          onClick={() => {
            setShowSimulation(true);
            startAIDemo();
          }}
          className="px-6 py-3 bg-green-500 hover:bg-green-600 text-white rounded-xl shadow-md"
        >
          I'm Ready →
        </Button>
      </div>
    );
  }

  return (
    <>
      <div className="absolute p-20">
        <Timer topic={topic} />
      </div>


     

      <Meter />

      <div className="absolute top-2 z-[999] right-3">
        <Select onValueChange={(value) => setTheme(value)}>
          <SelectTrigger className="w-[180px]">
            <SelectValue placeholder="Theme" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="Standing Idle">Standing</SelectItem>
            <SelectItem value="Talking">Talking</SelectItem>
            <SelectItem value="Angry Point">Angry Point</SelectItem>
            <SelectItem value="Acknowledging">Acknowledging</SelectItem>
            <SelectItem value="Standing Arguing">Standing Arguing</SelectItem>
            <SelectItem value="Hard Head Nod">Hard Head Nod</SelectItem>
            <SelectItem value="Sarcastic Head Nod">Sarcastic Head Nod</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div>
        <TitleBar aiSpeaking={aiSpeaking} transcript={transcript} />
      </div>

      <div className="h-screen w-full bg-blue-50 flex flex-col items-center justify-center">
        <Canvas camera={{ position: [0, 1.3, 3], fov: 50 }}>
          <ambientLight intensity={0.8} />
          <directionalLight position={[3, 10, 5]} intensity={3} />
          <FbxModel url={`/model/${theme}.fbx`} />
          <OrbitControls target={[0, 1, 0]} enableZoom={false} enableRotate={false} enablePan={false} />
          <Environment preset="sunset" />
        </Canvas>

        {/* <div className="absolute bottom-10 text-lg text-gray-700 bg-white/70 p-4 rounded-xl">
          {aiSpeaking ? "🤖 AI is speaking..." : transcript ? `🎙️ You said: "${transcript}"` : "Waiting for your turn..."}
        </div> */}
      </div>
    </>
  );
}

// Dummy AI start (you can integrate TTS via socket)
const startAIDemo = () => {
  console.log("AI Demo started");
};

export default Debate;