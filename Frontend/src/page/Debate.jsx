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

function Debate() {
  const [theme, setTheme] = useState("Standing Idle");
  const [showSimulation, setShowSimulation] = useState(false);
  const [prepTime, setPrepTime] = useState(0);
  const [timeLeft, setTimeLeft] = useState(0);
  const [aiSpeaking, setAiSpeaking] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [userTranscript, setUserTranscript] = useState("");
  const [isQueueActive, setIsQueueActive] = useState(false);


  const location = useLocation();
  const queryParams = new URLSearchParams(location.search);
  const topic = queryParams.get("topic");
  const prep = queryParams.get("prep");
  const stance = queryParams.get("stance");
  

  const audioQueue = useRef([]);
  const isPlayingAudio = useRef(false);
  const currentAudio = useRef(null);
  const socketRef = useRef(null);
  const recognitionRef = useRef(null);

  // --- Initialize Speech Recognition ---
  useEffect(() => {
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      const recognition = new SpeechRecognition();
      
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = 'en-US';

      recognition.onstart = () => {
        console.log("🎤 Speech recognition started");
        setIsListening(true);
      };

      recognition.onresult = (event) => {
        let interimTranscript = '';
        let finalTranscript = '';

        for (let i = event.resultIndex; i < event.results.length; i++) {
          const transcript = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalTranscript += transcript + ' ';
          } else {
            interimTranscript += transcript;
          }
        }

        if (finalTranscript) {
          console.log("📝 Final transcript:", finalTranscript);
          setUserTranscript(prev => prev + finalTranscript);
          
          // Emit to socket
          if (socketRef.current && socketRef.current.connected) {
            console.log("📤 Sending user speech to backend:", finalTranscript);
            socketRef.current.emit("listening_text", {
              text: finalTranscript.trim(),
              topic: topic,
              stance: stance
            });
          }
        }
      };

      recognition.onerror = (event) => {
        console.error("❌ Speech recognition error:", event.error);
        if (event.error === 'no-speech') {
          console.log("🔄 No speech detected, restarting...");
          setTimeout(() => {
            if (!isPlayingAudio.current && recognitionRef.current) {
              try {
                recognitionRef.current.start();
              } catch (e) {
                console.log("Recognition already started");
              }
            }
          }, 1000);
        }
      };

      recognition.onend = () => {
        console.log("🔴 Speech recognition ended");
        setIsListening(false);
        
        // Restart if AI is not speaking
        if (!isPlayingAudio.current) {
          console.log("🔄 Restarting speech recognition");
          setTimeout(() => {
            try {
              recognition.start();
            } catch (e) {
              console.log("Recognition already started");
            }
          }, 500);
        }
      };

      recognitionRef.current = recognition;
    } else {
      console.error("❌ Speech recognition not supported in this browser");
      alert("Speech recognition is not supported in your browser. Please use Chrome.");
    }

    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
    };
  }, [topic, stance]);

  // --- Start/Stop listening based on audio playback ---
  useEffect(() => {
    if (!recognitionRef.current) return;

    if (!isPlayingAudio.current && showSimulation) {
      // Start listening when AI is not speaking
      console.log("👂 Starting to listen (AI not speaking)");
      try {
        recognitionRef.current.start();
      } catch (e) {
        console.log("Recognition already started");
      }
    } else if (isPlayingAudio.current) {
      // Stop listening when AI is speaking
      console.log("🤐 Stopping listening (AI is speaking)");
      try {
        recognitionRef.current.stop();
      } catch (e) {
        console.log("Recognition already stopped");
      }
    }
  }, [aiSpeaking, showSimulation]);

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

  // --- Play Base64 Audio ---
  const playBase64Audio = (base64Audio) => {
    console.log("📥 Received audio chunk, length:", base64Audio?.length, "queue length:", audioQueue.current.length);
    
    if (!base64Audio || base64Audio.length === 0) {
      console.warn("⚠️ Empty audio chunk received");
      return;
    }
    
    audioQueue.current.push(base64Audio);
    setIsQueueActive(true);
    
    if (!isPlayingAudio.current) {
      console.log("▶️ Starting audio playback");
      playNextAudio();
    }
  };

  const playNextAudio = () => {
    if (audioQueue.current.length === 0) {
      console.log("⏹️ Queue empty, stopping playback and starting listening");
      setIsQueueActive(false)
      isPlayingAudio.current = false;
     
      
      // Start listening when queue is empty
      if (recognitionRef.current && showSimulation) {
        setTimeout(() => {
          try {
            recognitionRef.current.start();
            console.log("👂 Started listening after audio finished");
          } catch (e) {
            console.log("Recognition already started");
          }
        }, 500);
      }
      return;
    }

    console.log("🎵 Playing next audio, queue length:", audioQueue.current.length);
    isPlayingAudio.current = true;
    

    // Stop listening while AI is speaking
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch (e) {
        console.log("Recognition already stopped");
      }
    }




    const base64Audio = audioQueue.current.shift();
    console.log("🔍 Base64 chunk length:", base64Audio.length);
    
    try {
      const binary = atob(base64Audio);
      const len = binary.length;
      const bytes = new Uint8Array(len);
      for (let i = 0; i < len; i++) {
        bytes[i] = binary.charCodeAt(i);
      }
      
      const blob = new Blob([bytes], { type: "audio/wav" });
      const url = URL.createObjectURL(blob);
      
      const audio = new Audio(url);
      currentAudio.current = audio;

      audio.onended = () => {
        console.log("✅ Audio chunk finished");
        URL.revokeObjectURL(url);
        playNextAudio();
        
        
      };

      audio.onerror = (e) => {
        console.error("❌ Audio playback error:", audio.error);
        URL.revokeObjectURL(url);
        playNextAudio();
      };

      audio.play()
        .then(() => {
          console.log("✅ Audio playback started successfully");
        })
        .catch((err) => {
          console.error("❌ Failed to play audio:", err);
          URL.revokeObjectURL(url);
          playNextAudio();
        });

    } catch (error) {
      console.error("❌ Error processing audio chunk:", error);
      playNextAudio();
    }
  };

  // --- SOCKET.IO ---
  useEffect(() => {
    const socket = io("http://10.178.41.186:8000", {
      transports: ["websocket"],
    });
    
    socketRef.current = socket;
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
        stance: stance
      });
    });

    socket.on("initialize_response", (data) => {
      console.log("📋 Initialization:", data);
      if (data.status === "success") {
        socket.emit("user_message", {
          topic: topic,
          stance: stance,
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
    });

    socket.on("ai_status", (data) => {
      console.log("🤖 AI Status:", data.status);
    });

    socket.on("error", (err) => {
      console.error("❌ Socket Error:", err.message);
    });

    return () => {
      console.log("🔌 Cleaning up socket listeners");
      
      if (currentAudio.current) {
        currentAudio.current.pause();
        currentAudio.current = null;
      }
      
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      
      audioQueue.current = [];
      isPlayingAudio.current = false;
      
      socket.disconnect();
    };
  }, [topic, stance]);

  // --- Start AI Demo ---
  const startAIDemo = () => {
    console.log("AI Demo started");
  };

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

      {/* Listening Indicator */}
      {isListening && !aiSpeaking && (
        <div className="absolute top-20 left-1/2 transform -translate-x-1/2 bg-red-500 text-white px-6 py-3 rounded-full shadow-lg z-50 animate-pulse">
          🎤 Listening...
        </div>
      )}

      <div className="h-screen w-full bg-blue-50 flex flex-col items-center justify-center">
        <Canvas camera={{ position: [0, 1.3, 3], fov: 50 }}>
          <ambientLight intensity={0.8} />
          <directionalLight position={[3, 10, 5]} intensity={3} />
          <FbxModel url={`/model/${theme}.fbx`} />
          <OrbitControls target={[0, 1, 0]} enableZoom={false} enableRotate={false} enablePan={false} />
          <Environment preset="sunset" />
        </Canvas>
      </div>
    </>
  );
}

export default Debate;