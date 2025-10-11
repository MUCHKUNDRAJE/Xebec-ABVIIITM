import React, { useState, useEffect, useRef } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, Environment } from "@react-three/drei";
import { useGLTF } from "@react-three/drei";
import { useLocation } from "react-router-dom";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { io } from "socket.io-client";
import { Mic, MicOff, Users, Clock, MessageSquare } from "lucide-react";

// ===== INDIVIDUAL PERSON MODEL COMPONENT =====
function PersonModel({ url, position, rotation, scale = 1 }) {
  const { scene } = useGLTF(url);
  return (
    <primitive 
      object={scene} 
      position={position} 
      rotation={rotation}
      scale={scale}
    />
  );
}

// ===== GROUP SCENE WITH 3 PEOPLE =====
function GroupScene({ person1Theme, person2Theme, person3Theme }) {
  return (
    <>
      {/* Person 1 - Left Side */}
      <PersonModel
        url={`/model/${person1Theme}.fbx`}
        position={[-2.5, 0, 0]}
        rotation={[0, Math.PI / 4, 0]}
        scale={0.9}
      />
      
      {/* Person 2 - Center (User's Avatar) */}
      <PersonModel
        url={`/model/${person2Theme}.fbx`}
        position={[0, 0, 0.5]}
        rotation={[0, 0, 0]}
        scale={1}
      />
      
      {/* Person 3 - Right Side */}
      <PersonModel
        url={`/model/${person3Theme}.fbx`}
        position={[2.5, 0, 0]}
        rotation={[0, -Math.PI / 4, 0]}
        scale={0.9}
      />
      
      {/* Conference Table/Platform */}
      <mesh position={[0, -0.5, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[10, 7]} />
        <meshStandardMaterial color="#8B7355" roughness={0.8} />
      </mesh>
      
      {/* Chairs (simple cylinders) */}
      <mesh position={[-2.5, 0.3, -1]} rotation={[0, 0, 0]}>
        <cylinderGeometry args={[0.4, 0.4, 0.6, 16]} />
        <meshStandardMaterial color="#2c3e50" />
      </mesh>
      <mesh position={[0, 0.3, -0.5]} rotation={[0, 0, 0]}>
        <cylinderGeometry args={[0.4, 0.4, 0.6, 16]} />
        <meshStandardMaterial color="#2c3e50" />
      </mesh>
      <mesh position={[2.5, 0.3, -1]} rotation={[0, 0, 0]}>
        <cylinderGeometry args={[0.4, 0.4, 0.6, 16]} />
        <meshStandardMaterial color="#2c3e50" />
      </mesh>
    </>
  );
}

// ===== PARTICIPANT CARD COMPONENT =====
function ParticipantCard({ name, isSpeaking, transcriptText, position }) {
  return (
    <div 
      className={`absolute ${position} bg-white/95 backdrop-blur-sm rounded-lg shadow-lg p-4 w-72 transition-all duration-300 ${
        isSpeaking ? 'ring-4 ring-green-500 scale-105' : 'ring-2 ring-gray-300'
      }`}
    >
      <div className="flex items-center gap-3 mb-2">
        <div className={`w-3 h-3 rounded-full ${isSpeaking ? 'bg-green-500 animate-pulse' : 'bg-gray-400'}`} />
        <h3 className="font-bold text-gray-800">{name}</h3>
        {isSpeaking && <span className="ml-auto text-xs bg-green-100 text-green-700 px-2 py-1 rounded-full">Speaking</span>}
      </div>
      {transcriptText && (
        <div className="mt-2 p-2 bg-gray-50 rounded text-sm text-gray-700 max-h-20 overflow-y-auto">
          {transcriptText}
        </div>
      )}
    </div>
  );
}

// ===== DISCUSSION TIMER COMPONENT =====
function DiscussionTimer({ topic, timeLeft }) {
  const formatTime = (seconds) => {
    const m = Math.floor(seconds / 60).toString().padStart(2, "0");
    const s = (seconds % 60).toString().padStart(2, "0");
    return `${m}:${s}`;
  };

  return (
    <div className="bg-white/95 backdrop-blur-sm rounded-xl shadow-lg p-6 max-w-md">
      <div className="flex items-center gap-3 mb-4">
        <Users className="w-6 h-6 text-blue-600" />
        <h2 className="text-xl font-bold text-gray-800">Group Discussion</h2>
      </div>
      <div className="bg-blue-50 rounded-lg p-3 mb-3">
        <p className="text-sm text-gray-700">
          <span className="font-semibold">Topic:</span> {topic}
        </p>
      </div>
      <div className="flex items-center gap-2 text-3xl font-mono text-blue-600 font-bold">
        <Clock className="w-6 h-6" />
        {formatTime(timeLeft)}
      </div>
    </div>
  );
}

// ===== PROGRESS METER COMPONENT =====
function ProgressMeter({ currentSpeaker, totalTime, elapsedTime }) {
  const progress = Math.min((elapsedTime / totalTime) * 100, 100);
  
  return (
    <div className="absolute bottom-8 left-1/2 transform -translate-x-1/2 bg-white/95 backdrop-blur-sm rounded-full shadow-lg px-6 py-4 flex items-center gap-4 min-w-[450px] z-10">
      <MessageSquare className="w-5 h-5 text-blue-600" />
      <div className="flex-1">
        <p className="text-xs text-gray-600 mb-1">
          Current Speaker: <span className="font-bold text-gray-800">{currentSpeaker || "Waiting..."}</span>
        </p>
        <div className="w-full bg-gray-200 rounded-full h-2.5">
          <div 
            className="bg-gradient-to-r from-blue-500 via-purple-500 to-pink-500 h-2.5 rounded-full transition-all duration-500"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>
      <span className="text-sm font-mono text-gray-700 font-bold">{Math.floor(progress)}%</span>
    </div>
  );
}

// ===== MAIN GROUP DISCUSSION COMPONENT =====
function GroupDiscussion() {
  // Theme states for each person
  const [person1Theme, setPerson1Theme] = useState("Standing Idle");
  const [person2Theme, setPerson2Theme] = useState("Standing Idle");
  const [person3Theme, setPerson3Theme] = useState("Standing Idle");
  
  // Simulation and timing states
  const [showSimulation, setShowSimulation] = useState(false);
  const [prepTime, setPrepTime] = useState(0);
  const [timeLeft, setTimeLeft] = useState(0);
  const [discussionTime] = useState(15 * 60); // 15 minutes
  const [elapsedTime, setElapsedTime] = useState(0);
  
  // Speaking states
  const [currentSpeaker, setCurrentSpeaker] = useState("");
  const [participant1Speaking, setParticipant1Speaking] = useState(false);
  const [participant2Speaking, setParticipant2Speaking] = useState(false);
  const [participant3Speaking, setParticipant3Speaking] = useState(false);
  
  // Transcript states
  const [transcript1, setTranscript1] = useState("");
  const [transcript2, setTranscript2] = useState("");
  const [transcript3, setTranscript3] = useState("");
  
  // User interaction states
  const [isListening, setIsListening] = useState(false);
  const [userTranscript, setUserTranscript] = useState("");

  // Get URL parameters
  const location = useLocation();
  const queryParams = new URLSearchParams(location.search);
  const topic = queryParams.get("topic") || "Effective Communication in Remote Teams";
  const prep = queryParams.get("prep") || "3 min";

  // Refs
  const socketRef = useRef(null);
  const recognitionRef = useRef(null);
  const audioQueue = useRef([]);
  const turnIntervalRef = useRef(null);

  // ===== EFFECTS =====
  
  // Convert prep time to seconds
  useEffect(() => {
    if (prep === "5 min") setPrepTime(5 * 60);
    else if (prep === "10 min") setPrepTime(10 * 60);
    else if (prep === "3 min") setPrepTime(3 * 60);
    else setPrepTime(0);
  }, [prep]);

  // Preparation countdown timer
  useEffect(() => {
    if (prepTime > 0 && !showSimulation) {
      setTimeLeft(prepTime);
      const interval = setInterval(() => {
        setTimeLeft((prev) => {
          if (prev <= 1) {
            clearInterval(interval);
            setShowSimulation(true);
            startDiscussion();
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
      return () => clearInterval(interval);
    }
  }, [prepTime, showSimulation]);

  // Discussion timer
  useEffect(() => {
    if (showSimulation) {
      const interval = setInterval(() => {
        setElapsedTime((prev) => {
          if (prev >= discussionTime) {
            clearInterval(interval);
            endDiscussion();
            return discussionTime;
          }
          return prev + 1;
        });
      }, 1000);
      return () => clearInterval(interval);
    }
  }, [showSimulation, discussionTime]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (socketRef.current) {
        socketRef.current.disconnect();
      }
      if (turnIntervalRef.current) {
        clearTimeout(turnIntervalRef.current);
      }
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
    };
  }, []);

  // ===== HELPER FUNCTIONS =====
  
  const formatTime = (seconds) => {
    const m = Math.floor(seconds / 60).toString().padStart(2, "0");
    const s = (seconds % 60).toString().padStart(2, "0");
    return `${m}:${s}`;
  };

  // ===== START DISCUSSION =====
  const startDiscussion = () => {
    console.log("Group Discussion started");
    
    // Initialize Socket.IO connection
    socketRef.current = io("http://localhost:8000");
    
    socketRef.current.on("connect", () => {
      console.log("Connected to server");
      socketRef.current.emit("initialize", {
        model_choice: "4",
        use_gpu: true
      });
    });

    socketRef.current.on("initialize_response", (data) => {
      console.log("Server initialized:", data);
    });

    // Listen for AI responses
    socketRef.current.on("text_chunk", (data) => {
      console.log("AI response chunk:", data.text);
    });

    socketRef.current.on("audio_chunk", (data) => {
      playAudioChunk(data.audio);
    });

    // Start turn-based discussion simulation
    simulateTurnBasedDiscussion();
  };

  // ===== SIMULATE TURN-BASED DISCUSSION =====
  const simulateTurnBasedDiscussion = () => {
    const participants = [
      { 
        id: 1, 
        name: "Alex (Participant 1)", 
        setTheme: setPerson1Theme, 
        setSpeaking: setParticipant1Speaking, 
        setTranscript: setTranscript1,
        sampleTexts: [
          "I believe effective communication is the foundation of any successful team.",
          "In my experience, regular check-ins help maintain team cohesion.",
          "Let me add to that point - transparency is crucial in remote settings."
        ]
      },
      { 
        id: 2, 
        name: "You", 
        setTheme: setPerson2Theme, 
        setSpeaking: setParticipant2Speaking, 
        setTranscript: setTranscript2,
        sampleTexts: []
      },
      { 
        id: 3, 
        name: "Sarah (Participant 3)", 
        setTheme: setPerson3Theme, 
        setSpeaking: setParticipant3Speaking, 
        setTranscript: setTranscript3,
        sampleTexts: [
          "I agree, but we also need to consider cultural differences in communication styles.",
          "Technology plays a vital role, but it's not a substitute for genuine connection.",
          "From my perspective, setting clear expectations is equally important."
        ]
      }
    ];

    let currentIndex = 0;
    let textIndex = 0;

    const nextSpeaker = () => {
      // Reset all participants
      participants.forEach(p => {
        p.setSpeaking(false);
        p.setTheme("Standing Idle");
      });

      const current = participants[currentIndex];
      
      // Skip user's turn in simulation (they speak manually)
      if (current.id === 2) {
        console.log("Your turn to speak - use the microphone button");
        setCurrentSpeaker(current.name);
        current.setSpeaking(true);
        current.setTheme("Standing Idle"); // User controls their own animation
        
        // Give user 30 seconds, then move to next
        turnIntervalRef.current = setTimeout(() => {
          current.setSpeaking(false);
          currentIndex = (currentIndex + 1) % participants.length;
          setTimeout(nextSpeaker, 2000);
        }, 30000);
        
        return;
      }

      // AI participants speak
      current.setSpeaking(true);
      current.setTheme("Talking");
      setCurrentSpeaker(current.name);

      // Get sample text
      const text = current.sampleTexts[textIndex % current.sampleTexts.length];
      current.setTranscript(text);

      // Send to AI for response (optional)
      if (socketRef.current) {
        socketRef.current.emit("user_message", {
          topic: text,
          stance: "for",
          model: "llama3.2:latest"
        });
      }

      // Simulate speaking duration (20-30 seconds)
      const speakDuration = 20000 + Math.random() * 10000;
      
      turnIntervalRef.current = setTimeout(() => {
        current.setSpeaking(false);
        current.setTheme("Acknowledging");
        
        // Brief acknowledgment gesture
        setTimeout(() => {
          current.setTheme("Standing Idle");
          currentIndex = (currentIndex + 1) % participants.length;
          textIndex++;
          
          // Pause before next speaker
          setTimeout(nextSpeaker, 2000);
        }, 1000);
      }, speakDuration);
    };

    // Start with first participant
    nextSpeaker();
  };

  // ===== END DISCUSSION =====
  const endDiscussion = () => {
    console.log("Discussion ended");
    
    if (socketRef.current) {
      socketRef.current.disconnect();
    }
    
    if (turnIntervalRef.current) {
      clearTimeout(turnIntervalRef.current);
    }
    
    // Show summary or results
    alert("Group Discussion has ended! Thank you for participating.");
  };

  // ===== AUDIO PLAYBACK =====
  const playAudioChunk = (base64Audio) => {
    try {
      const audioBlob = base64ToBlob(base64Audio, 'audio/wav');
      const audioUrl = URL.createObjectURL(audioBlob);
      const audio = new Audio(audioUrl);
      
      audio.play();
      
      audio.onended = () => {
        URL.revokeObjectURL(audioUrl);
      };
    } catch (error) {
      console.error("Error playing audio:", error);
    }
  };

  const base64ToBlob = (base64, mimeType) => {
    const byteCharacters = atob(base64);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++) {
      byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    return new Blob([byteArray], { type: mimeType });
  };

  // ===== SPEECH RECOGNITION =====
  const toggleListening = () => {
    if (isListening) {
      stopListening();
    } else {
      startListening();
    }
  };

  const startListening = () => {
    if (!('webkitSpeechRecognition' in window)) {
      alert("Speech recognition not supported in this browser");
      return;
    }

    const recognition = new window.webkitSpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = 'en-US';

    recognition.onresult = (event) => {
      let transcript = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript;
      }
      setUserTranscript(transcript);
      setTranscript2(transcript);
    };

    recognition.onerror = (event) => {
      console.error("Speech recognition error:", event.error);
      setIsListening(false);
    };

    recognition.onend = () => {
      console.log("Speech recognition ended");
      setIsListening(false);
    };

    recognition.start();
    recognitionRef.current = recognition;
    setIsListening(true);
    setPerson2Theme("Talking");
  };

  const stopListening = () => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
      setPerson2Theme("Standing Idle");
    }
  };

  // ===== PREPARATION SCREEN =====
  if (!showSimulation && prepTime > 0) {
    return (
      <div className="h-screen w-screen flex flex-col items-center justify-center bg-gradient-to-br from-blue-50 via-purple-50 to-pink-50 text-center px-4">
        <div className="bg-white rounded-2xl shadow-2xl p-12 max-w-2xl">
          <Users className="w-20 h-20 mx-auto mb-6 text-blue-600" />
          <h1 className="text-5xl font-bold text-gray-800 mb-4">
            Preparation Time ⏳
          </h1>
          <div className="bg-gradient-to-r from-blue-50 to-purple-50 rounded-lg p-6 mb-6">
            <p className="text-xl mb-3">
              <span className="font-semibold text-gray-700">Discussion Topic:</span>
            </p>
            <p className="text-2xl font-bold text-blue-700 mb-4">{topic}</p>
            <p className="text-gray-600">
              Get ready for your group discussion! You'll be discussing with 2 other participants.
              You have {prep === "5 min" ? "5 minutes" : prep === "3 min" ? "3 minutes" : "10 minutes"} to prepare your thoughts.
            </p>
          </div>
          
          <div className="text-6xl font-mono text-blue-600 mb-8 font-bold animate-pulse">
            {formatTime(timeLeft)}
          </div>
          
          <div className="bg-yellow-50 border-l-4 border-yellow-400 p-4 mb-6 text-left">
            <p className="text-sm text-yellow-800">
              <strong>Tip:</strong> Think about your main points, supporting arguments, and how you'll respond to different perspectives.
            </p>
          </div>
          
          <Button
            onClick={() => {
              setShowSimulation(true);
              startDiscussion();
            }}
            className="px-8 py-4 bg-gradient-to-r from-blue-500 to-purple-500 hover:from-blue-600 hover:to-purple-600 text-white rounded-xl shadow-lg text-lg font-semibold transition-all hover:scale-105"
          >
            I'm Ready to Join Discussion →
          </Button>
        </div>
      </div>
    );
  }

  // ===== MAIN DISCUSSION SCREEN =====
  return (
    <div className="relative h-screen w-screen bg-gradient-to-br from-blue-50 to-purple-50 overflow-hidden">
      {/* Discussion Timer */}
      <div className="absolute top-6 left-6 z-10">
        <DiscussionTimer topic={topic} timeLeft={discussionTime - elapsedTime} />
      </div>

      {/* Theme Selectors (for testing/debugging) */}
      <div className="absolute top-6 right-6 z-10 flex gap-2">
        <Select onValueChange={(value) => setPerson1Theme(value)}>
          <SelectTrigger className="w-[140px] bg-white/95 backdrop-blur-sm">
            <SelectValue placeholder="Alex" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="Standing Idle">Standing</SelectItem>
            <SelectItem value="Talking">Talking</SelectItem>
            <SelectItem value="Angry Point">Pointing</SelectItem>
            <SelectItem value="Acknowledging">Nodding</SelectItem>
          </SelectContent>
        </Select>

        <Select onValueChange={(value) => setPerson2Theme(value)}>
          <SelectTrigger className="w-[140px] bg-white/95 backdrop-blur-sm">
            <SelectValue placeholder="You" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="Standing Idle">Standing</SelectItem>
            <SelectItem value="Talking">Talking</SelectItem>
            <SelectItem value="Hard Head Nod">Agreeing</SelectItem>
            <SelectItem value="Sarcastic Head Nod">Thinking</SelectItem>
          </SelectContent>
        </Select>

        <Select onValueChange={(value) => setPerson3Theme(value)}>
          <SelectTrigger className="w-[140px] bg-white/95 backdrop-blur-sm">
            <SelectValue placeholder="Sarah" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="Standing Idle">Standing</SelectItem>
            <SelectItem value="Talking">Talking</SelectItem>
            <SelectItem value="Standing Arguing">Debating</SelectItem>
            <SelectItem value="Acknowledging">Nodding</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Participant Cards */}
      <ParticipantCard
        name="Alex (Participant 1)"
        isSpeaking={participant1Speaking}
        transcriptText={transcript1}
        position="top-40 left-6"
      />
      
      <ParticipantCard
        name="You (Your Turn)"
        isSpeaking={participant2Speaking || isListening}
        transcriptText={transcript2}
        position="top-40 left-1/2 transform -translate-x-1/2"
      />
      
      <ParticipantCard
        name="Sarah (Participant 3)"
        isSpeaking={participant3Speaking}
        transcriptText={transcript3}
        position="top-40 right-6"
      />

      {/* Listening Indicator */}
      {isListening && (
        <div className="absolute top-32 left-1/2 transform -translate-x-1/2 bg-red-500 text-white px-6 py-3 rounded-full shadow-lg z-50 flex items-center gap-2 animate-pulse">
          <Mic className="w-5 h-5" />
          <span className="font-semibold">Recording your response...</span>
        </div>
      )}

      {/* Microphone Toggle Button */}
      <Button
        onClick={toggleListening}
        disabled={!participant2Speaking}
        className={`absolute bottom-32 left-1/2 transform -translate-x-1/2 z-20 rounded-full w-16 h-16 shadow-2xl transition-all ${
          isListening 
            ? 'bg-red-500 hover:bg-red-600 scale-110' 
            : participant2Speaking
            ? 'bg-blue-500 hover:bg-blue-600'
            : 'bg-gray-400 cursor-not-allowed'
        }`}
        title={!participant2Speaking ? "Wait for your turn to speak" : "Click to speak"}
      >
        {isListening ? <MicOff className="w-6 h-6" /> : <Mic className="w-6 h-6" />}
      </Button>

      {/* Progress Meter */}
      <ProgressMeter
        currentSpeaker={currentSpeaker}
        totalTime={discussionTime}
        elapsedTime={elapsedTime}
      />

      {/* Instructions Overlay (shows briefly at start) */}
      {showSimulation && elapsedTime < 10 && (
        <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 bg-black/80 text-white px-8 py-6 rounded-2xl shadow-2xl z-30 max-w-lg text-center">
          <h2 className="text-2xl font-bold mb-4">Group Discussion Started!</h2>
          <p className="mb-4">
            Listen to other participants and share your thoughts when it's your turn.
          </p>
          <p className="text-sm text-gray-300">
            Click the microphone button when you're speaking to be heard.
          </p>
        </div>
      )}

      {/* 3D Canvas with 3 People */}
      <Canvas camera={{ position: [0, 2, 7], fov: 50 }} className="absolute inset-0">
        <ambientLight intensity={0.6} />
        <directionalLight position={[5, 10, 5]} intensity={2} castShadow />
        <directionalLight position={[-5, 10, -5]} intensity={1.5} />
        <pointLight position={[0, 5, 0]} intensity={0.5} />
        
        <GroupScene
          person1Theme={person1Theme}
          person2Theme={person2Theme}
          person3Theme={person3Theme}
        />
        
        <OrbitControls
          target={[0, 1, 0]}
          enableZoom={true}
          minDistance={5}
          maxDistance={12}
          enablePan={false}
          maxPolarAngle={Math.PI / 2}
          minPolarAngle={Math.PI / 6}
        />
        
        <Environment preset="sunset" />
        
        {/* Ground/Floor */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.5, 0]} receiveShadow>
          <planeGeometry args={[50, 50]} />
          <meshStandardMaterial color="#e8f4f8" />
        </mesh>
      </Canvas>
    </div>
  );
}

export default GroupDiscussion;