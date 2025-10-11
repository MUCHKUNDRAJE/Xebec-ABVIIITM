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
import ScorePopup from "../components/reusable/Popup";

function Debate() {
  const [theme, setTheme] = useState("Standing Idle");
  const [showSimulation, setShowSimulation] = useState(false);
  const [prepTime, setPrepTime] = useState(0);
  const [timeLeft, setTimeLeft] = useState(0);
  const [aiSpeaking, setAiSpeaking] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [userTranscript, setUserTranscript] = useState("");
   const [conversationHistory, setConversationHistory] = useState([]);
   const [userScore, setUserScore] = useState(null);
     const [userchange, setUsechange] = useState(null);
      const [totalChanges, setTotalChanges] = useState(0);
     
      useEffect(() => {
  if (userchange !== null) {
    setTotalChanges((prev) => prev + userchange);
  }
}, [userchange]);

   const [usercomment, setUsercomment] = useState('');
const [userState, setUserState] = useState("");
const [showScorePopup, setShowScorePopup] = useState(false);

   

  const [startTimer, setStartTimer] = useState(false);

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



  // --- Send conversationHistory to backend when it changes ---
useEffect(() => {
  if (conversationHistory.length === 0) return;

  const sendConversationData = async () => {
    try {
      const response = await fetch("http://10.176.161.83:6969/get-marking", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          data: conversationHistory,
          topic: topic,
        }),
      });

      if (!response.ok) {
        console.error("Failed to send conversation data:", response.statusText);
      } else {
        const result = await response.json();
        console.log("✅ API Response:", result);

        // Extract user score safely
        const userData = result?.data?.participants?.User;
        if (userData) {
          setUserScore(userData.final_value);
          setUsechange(userData.changes)
          setUserState(userData.state);
          setUsercomment(userData.comment);
          setShowScorePopup(true);

          // Hide popup after 1.8s
          setTimeout(() => setShowScorePopup(false), 1800);
        }
      }
    } catch (error) {
      console.error("❌ Error sending conversation data:", error);
    }
  };

  sendConversationData();
}, [conversationHistory]);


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
  <Timer topic={topic} startTimer={startTimer} />
</div>


      <Meter meterate = {totalChanges} />

      <div className="absolute top-2 z-[999] right-3">
        <Select onValueChange={(value) => setTheme(value)}>
          <SelectTrigger className="w-[180px]">
            <SelectValue placeholder="Theme" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="Talking">Talking</SelectItem>
            <SelectItem value="Standing Idle">Standing</SelectItem>
            <SelectItem value="Angry Point">Angry Point</SelectItem>
            <SelectItem value="Acknowledging">Acknowledging</SelectItem>
            <SelectItem value="Standing Arguing">Standing Arguing</SelectItem>
            <SelectItem value="Hard Head Nod">Hard Head Nod</SelectItem>
            <SelectItem value="Sarcastic Head Nod">Sarcastic Head Nod</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div>
        <TitleBar  setStartTimer={ setStartTimer} aiSpeaking={aiSpeaking} transcript={transcript} topic={topic}  stance={stance} setTheme={setTheme} 
        setConversationHistory={setConversationHistory}
        conversationHistory={conversationHistory}
        
        />
      </div>


{userScore !== null && (
  <ScorePopup score={userchange} state={userState} show={showScorePopup} comment={usercomment} />
)}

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