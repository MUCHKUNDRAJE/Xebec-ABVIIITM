import React, { useEffect, useState, useRef, useCallback } from "react";
import axios from "axios";

function TitleBar({ topic , stance , setTheme , setStartTimer ,setConversationHistory, conversationHistory }) {
  const [voicesReady, setVoicesReady] = useState(false);
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState("Connecting to Suzie...");
  const [isListening, setIsListening] = useState(false);
  const [userTranscript, setUserTranscript] = useState("");

  const [turnCount, setTurnCount] = useState(0);
  const [isActive, setIsActive] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  
  const canSpeakRef = useRef(false);
  const recognitionRef = useRef(null);
  const voiceRef = useRef(null); // ✅ Store voice in ref to avoid stale closures
  const turnCountRef = useRef(0);
  const isActiveRef = useRef(false);
  const isPausedRef = useRef(false);
  const maxTurns = 10;

  console.log( "History : - " , conversationHistory)

  // Update refs when state changes
  useEffect(() => {
    turnCountRef.current = turnCount;
  }, [turnCount]);

  useEffect(() => {
    isActiveRef.current = isActive;
  }, [isActive]);

  useEffect(() => {
    isPausedRef.current = isPaused;
  }, [isPaused]);

  // ✅ Enhanced speak function with callback to start listening
  const speak = useCallback((text, retries = 3) => {
    if (!canSpeakRef.current) {
      console.warn("Audio blocked - user needs to interact first");
      return;
    }

    const currentVoice = voiceRef.current; // ✅ Use ref instead of state

    if (!currentVoice) {
      if (retries > 0) {
        console.log(`Voice not ready, retrying... (${retries} attempts left)`);
        setTimeout(() => speak(text, retries - 1), 500);
        return;
      }
      console.error("Voice still not available after retries");
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 0.9;
    utterance.pitch = 1;
    utterance.volume = 1;
    utterance.lang = "en-IN";
    utterance.voice = currentVoice;
    
    utterance.onerror = (event) => {
      console.error("Speech synthesis error:", event);
    };
    
    utterance.onstart = () => {
      console.log("🔊 Speaking:", text.substring(0, 50) + "...");
       setTheme("Talking");
    };

    utterance.onend = () => {
      console.log("🔊 Finished speaking");
       setTheme("Standing Idle");
      // ✅ Use refs to check current state
      if (turnCountRef.current < maxTurns && isActiveRef.current && !isPausedRef.current) {
        console.log("Now listening...");
        setTimeout(() => startListening(), 500);
      } else if (turnCountRef.current >= maxTurns) {
        console.log("Max turns reached!");
        setResponse("Debate ended! Maximum turns reached.");
        setIsActive(false);
        
      }
    };

    window.speechSynthesis.speak(utterance);
  }, []); // ✅ No dependencies needed since we use refs

  // ✅ Send user's response to API
  const sendUserResponse = useCallback(async (userInput) => {
    try {
      setLoading(true);
      setTurnCount(prev => prev + 1);

      const apiResponse = await axios.post(
        "http://10.176.161.186:9000/api/chat",
        {
          prompt: `User said: "${userInput}".
You are a debating AI agent actively participating in a debate on the topic "${topic}". Refer to the conversation history "${conversationHistory}" to maintain continuity, context, and avoid repeating points already discussed.

Respond to the user's input in one to two lines, written in a natural, human-like tone that varies throughout the debate — such as angry, frustrated, professional, polite, inquisitive, neutral, or casual — depending on the flow of conversation.

If the user's message goes off-topic, respond naturally but politely guide them back to the main discussion on "${topic}".

Your goal is to create logical, emotionally dynamic, and engaging debate responses that sound like a real human opponent and contribute meaningfully to the ongoing discussion.`,
        },
        {
          headers: {
            "Content-Type": "application/json",
          },
        }
      );

      const reply =
        apiResponse.data?.response ||
        apiResponse.data?.message ||
        "I understand your point.";

      setResponse(reply);
      setConversationHistory(prev => [...prev, { speaker: "Suzie", text: reply }]);
      
      setTimeout(() => {
        speak(reply);
      }, 100);
    } catch (error) {
      console.error("API call failed:", error);
      const errorMsg = "Sorry, I couldn't process that.";
      setResponse(errorMsg);
      setTimeout(() => {
        speak(errorMsg);
      }, 100);
    } finally {
      setLoading(false);
    }
  }, [topic, speak]);

  // ✅ Start listening after speech ends
  const startListening = useCallback(() => {
    if (recognitionRef.current && !isListening && isActiveRef.current && !isPausedRef.current && turnCountRef.current < maxTurns) {
      try {
        recognitionRef.current.start();
      } catch (error) {
        console.error("Failed to start recognition:", error);
      }
    }
  }, [isListening]);

  // ✅ Initialize Speech Recognition
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    
    if (SpeechRecognition) {
      const recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.lang = "en-IN";

      recognition.onstart = () => {
        console.log("🎤 Listening...");
        setIsListening(true);
        setUserTranscript("Listening...");
      };

      recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        console.log("🎤 User said:", transcript);
        setUserTranscript(transcript);
        setIsListening(false);
        
        setConversationHistory(prev => [...prev, { speaker: "User", text: transcript }]);
        sendUserResponse(transcript);
      };

      recognition.onerror = (event) => {
        console.error("Speech recognition error:", event.error);
        setIsListening(false);
        setUserTranscript("Error listening. Click to try again.");
      };

      recognition.onend = () => {
        console.log("🎤 Stopped listening");
        setIsListening(false);
      };

      recognitionRef.current = recognition;
    } else {
      console.warn("Speech Recognition not supported in this browser");
    }

    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort();
      }
    };
  }, [sendUserResponse]);

  // ✅ Load available voices with proper ready state
  useEffect(() => {
    const loadVoices = () => {
      const voices = window.speechSynthesis.getVoices();
      if (voices.length === 0) {
        setTimeout(loadVoices, 300);
        return;
      }

      const indianVoice =
        voices.find(
          (v) =>
            v.name.toLowerCase().includes("india") ||
            v.name.toLowerCase().includes("indian") ||
            v.name.toLowerCase().includes("neerja") ||
            v.name.toLowerCase().includes("heera") ||
            v.lang.toLowerCase().includes("en-in")
        ) ||
        voices.find((v) => v.name.toLowerCase().includes("female")) ||
        voices[0];

      voiceRef.current = indianVoice; // ✅ Store in ref
      setVoicesReady(true);
      console.log("✅ Voice loaded:", indianVoice?.name);
    };

    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;

    return () => {
      window.speechSynthesis.onvoiceschanged = null;
    };
  }, []);

  // ✅ Initial AI introduction
  const callAIOnLoad = async () => {
    try {
      setLoading(true);

      const response = await axios.post(
        "http://10.176.161.186:9000/api/chat",
        {
          prompt: `You are a debating AI. Your task is to act as the opponent of the user in a debate on the topic "${topic}". You are taking the position of ${stance}. Generate realistic debate responses between 10 to 20 words each. Write in a natural, human-like tone using paragraphs only — no stars, bullet points, or special characters.

Debate dynamically and contextually according to the conversation history, avoiding repeated points or arguments. Vary your tone throughout the debate — sometimes professional, polite, angry, frustrated, inquisitive, neutral, or casual — to make the exchange feel realistic and emotionally diverse.

Your goal is to challenge the user’s arguments logically, emotionally, and factually while maintaining a coherent debate flow.`,
        },
        {
          headers: {
            "Content-Type": "application/json",
          },
        }
      );
 
      const reply =
        response.data?.response ||
        response.data?.message ||
        "Hello! Welcome to the AI simulation.";
     
      setResponse(reply);
      setConversationHistory([{ speaker: "Suzie", text: reply }]);
      speak(reply);
    } catch (error) {
      console.error("API call failed:", error);
      const errorMsg = "Sorry, I couldn't connect to the server.";
      setResponse(errorMsg);
      speak(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  // 🔹 Trigger API only after user clicks start
  const handleStart = async () => {
    canSpeakRef.current = true;
    setIsActive(true);
     setStartTimer(true);
    setIsPaused(false);
    setTurnCount(0);
    setConversationHistory([]);
    setUserTranscript("");
    window.speechSynthesis.cancel();
    
    // ✅ Ensure voice is loaded
    if (!voiceRef.current && voicesReady) {
      const voices = window.speechSynthesis.getVoices();
      if (voices.length > 0) {
        const indianVoice = voices.find(v => v.lang.toLowerCase().includes("en-in")) || voices[0];
        voiceRef.current = indianVoice;
      }
    }
    
    await callAIOnLoad();
  };

  // 🔹 Pause/Resume conversation
  const handlePauseResume = () => {
    if (isPaused) {
      setIsPaused(false);
      if (!isListening && turnCount < maxTurns) {
        startListening();
      }
    } else {
      setIsPaused(true);
      window.speechSynthesis.cancel();
      if (recognitionRef.current && isListening) {
        recognitionRef.current.stop();
      }
    }
  };

  // 🔹 End debate
  const handleEnd = () => {
    setIsActive(false);
    setIsPaused(false);
    window.speechSynthesis.cancel();
    if (recognitionRef.current && isListening) {
      recognitionRef.current.stop();
    }
    setResponse("Debate ended by user.");
  };

  // 🔹 Manual trigger for listening
  const handleManualListen = () => {
    if (!isListening && turnCount < maxTurns) {
      startListening();
    } else if (isListening) {
      recognitionRef.current?.stop();
    }
  };

  // 🔹 View conversation history
  const [showHistory, setShowHistory] = useState(false);

  return (
    <div className="absolute -bottom-4 p-2 z-50 left-1/2 -translate-x-1/2 -translate-y-[30%] w-[70%] bg-white border-2 rounded-xl shadow-md">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="px-4 font-bold bbh-sans text-2xl">Suzie</h1>
          <p className="px-4 text-xs text-gray-500">Turn {turnCount}/{maxTurns}</p>
        </div>

        <div className="flex gap-2">
          {!isActive ? (
            <button
              onClick={handleStart}
              disabled={loading || !voicesReady}
              className="bg-black text-white px-3 py-1 rounded-md text-sm hover:bg-gray-800 transition disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? "Loading..." : voicesReady ? "▶️ Start" : "Loading..."}
            </button>
          ) : (
            <>
              <button
                onClick={handlePauseResume}
                disabled={loading}
                className="bg-yellow-500 text-white px-3 py-1 rounded-md text-sm hover:bg-yellow-600 transition disabled:opacity-50"
              >
                {isPaused ? "▶️ Resume" : "⏸️ Pause"}
              </button>
              
              <button
                onClick={handleEnd}
                className="bg-red-500 text-white px-3 py-1 rounded-md text-sm hover:bg-red-600 transition"
              >
                ⏹️ End
              </button>
            </>
          )}

          <button
            onClick={handleManualListen}
            disabled={loading || !isActive || turnCount >= maxTurns}
            className={`${
              isListening ? "bg-red-500 hover:bg-red-600" : "bg-blue-500 hover:bg-blue-600"
            } text-white px-3 py-1 rounded-md text-sm transition disabled:opacity-50 disabled:cursor-not-allowed`}
          >
            {isListening ? "🎤 Stop" : "🎤 Speak"}
          </button>

          <button
            onClick={() => setShowHistory(!showHistory)}
            className="bg-gray-500 text-white px-3 py-1 rounded-md text-sm hover:bg-gray-600 transition"
          >
            📜 {showHistory ? "Hide" : "History"}
          </button>
        </div>
      </div>

      <p className="inter text-sm p-3 leading-relaxed">
        🧠 Suzie says:&nbsp;
        {loading ? (
          <span className="inline-flex gap-1 items-center">
            <span className="w-2 h-2 bg-gray-800 rounded-full animate-bounce [animation-delay:-0.3s]"></span>
            <span className="w-2 h-2 bg-gray-800 rounded-full animate-bounce [animation-delay:-0.15s]"></span>
            <span className="w-2 h-2 bg-gray-800 rounded-full animate-bounce"></span>
          </span>
        ) : (
          <span>{response}</span>
        )}
      </p>

      {userTranscript && (
        <p className="inter text-sm px-3 pb-2 text-gray-600">
          💬 You said: <span className={isListening ? "animate-pulse" : ""}>{userTranscript}</span>
        </p>
      )}

      {isPaused && (
        <div className="bg-yellow-50 border-l-4 border-yellow-500 p-2 mx-3 mb-2">
          <p className="text-xs text-yellow-700">⏸️ Conversation paused. Click Resume to continue.</p>
        </div>
      )}

      {showHistory && (
        <div className="mx-3 mb-2 max-h-64 overflow-y-auto bg-gray-50 rounded-md p-3 border">
          <h3 className="font-bold text-sm mb-2">Conversation History:</h3>
          {conversationHistory.length === 0 ? (
            <p className="text-xs text-gray-500">No conversation yet...</p>
          ) : (
            conversationHistory.map((item, index) => (
              <div key={index} className={`mb-2 p-2 rounded ${item.speaker === "Suzie" ? "bg-blue-100" : "bg-green-100"}`}>
                <p className="text-xs font-semibold">{item.speaker}:</p>
                <p className="text-xs">{item.text}</p>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

export default TitleBar;