import React, { useEffect, useState, useRef } from 'react';

function TitleBar() {
  const [voice, setVoice] = useState(null);
  const [listening, setListening] = useState(false);
  const [transcript, setTranscript] = useState("Listening for your response...");
  const [emotion, setEmotion] = useState(null);

  const recognitionRef = useRef(null);
  let audioContextRef = useRef(null);
  let mediaStreamRef = useRef(null);

  const text = `They said I disappeared, but I was just becoming. While the world kept spinning, I was in the shadows crafting something they've never heard before. 
  This isn't a return—it's a revelation. I've shed every doubt, every fear, every version of myself that wasn't ready. 
  The silence wasn't empty; it was loaded. 
  And now, with every beat, every word, every note, I'm proving that the best comebacks aren't announced—they're undeniable. 
  So don't call this a comeback. Call it an arrival. Because the artist you thought you knew? That was just the rehearsal. This is the real debut.`;

  // Load available voices
  useEffect(() => {
    const loadVoices = () => {
      const voices = window.speechSynthesis.getVoices();
      const indianVoice =
        voices.find(v =>
          v.name.toLowerCase().includes('india') ||
          v.name.toLowerCase().includes('indian') ||
          v.name.toLowerCase().includes('neerja') ||
          v.name.toLowerCase().includes('heera') ||
          v.lang.toLowerCase().includes('en-in')
        ) ||
        voices.find(v => v.name.toLowerCase().includes('female')) ||
        voices[0];

      setVoice(indianVoice);
    };

    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;
  }, []);

  // Speak text (TTS)
  const speakText = () => {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 0.9;
    utterance.pitch = 1;
    utterance.volume = 1;
    utterance.lang = 'en-IN';
    if (voice) utterance.voice = voice;
    window.speechSynthesis.speak(utterance);
  };

  // Listen to speech (STT)
  const listentext = () => {
    // Stop existing recognition if running
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
    }

    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      alert("Speech Recognition not supported in this browser 😢");
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = 'en-IN';
    recognition.interimResults = true;
    recognition.continuous = false;

    recognition.onstart = () => {
      setListening(true);
      setTranscript("Listening...");
      startListeningEmotion(); // start capturing audio for emotion
    };

    recognition.onresult = (event) => {
      let resultText = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        resultText += event.results[i][0].transcript + " ";
      }
      setTranscript(resultText.trim());

      // Placeholder: Here you could analyze `mediaStreamRef.current` or `resultText` to detect emotion
      setEmotion("Analyzing..."); 
    };

    recognition.onerror = (event) => {
      console.error("Speech recognition error:", event.error);
      setTranscript("Error listening: " + event.error);
      setListening(false);
    };

    recognition.onend = () => {
      setListening(false);
      stopListeningEmotion(); // stop capturing mic
    };

    recognition.start();
    recognitionRef.current = recognition;
  };

  // Start capturing audio for emotion detection
  const startListeningEmotion = async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaStreamRef.current = stream;

    const audioContext = new (window.AudioContext || window.webkitAudioContext)();
    audioContextRef.current = audioContext;

    const source = audioContext.createMediaStreamSource(stream);
    const analyser = audioContext.createAnalyser();
    source.connect(analyser);

    // Placeholder: extract features from `analyser` for ML model
    console.log("Audio capturing started for emotion detection");
  };

  // Stop capturing audio
  const stopListeningEmotion = () => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach(track => track.stop());
      mediaStreamRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
    console.log("Audio capturing stopped");
  };

  return (
    <div className='absolute -bottom-4 p-2 z-50 left-1/2 -translate-x-1/2 -translate-y-[30%] w-[70%] bg-white border-2 rounded-xl shadow-md'>
      <div className="flex justify-between items-center">
        <h1 className='px-4 font-bold bbh-sans text-2xl'>Suzie</h1>
        <div className='flex items-center justify-center gap-2'>
          <button
            onClick={speakText}
            className='bg-black text-white px-3 py-1 rounded-md text-sm hover:bg-gray-800 transition'
          >
            🎤 Speak
          </button>

          <button
            onClick={listentext}
            disabled={listening}
            className={`px-3 py-1 rounded-md text-sm transition ${
              listening
                ? 'bg-gray-400 text-white'
                : 'bg-black text-white hover:bg-gray-800'
            }`}
          >
            👂 {listening ? 'Listening...' : 'Listen'}
          </button>
        </div>
      </div>

      <p className='inter text-sm p-3 leading-relaxed'>
        Transcript: {transcript} <br />
        Emotion: {emotion || "No emotion detected yet"}
      </p>
    </div>
  );
}

export default TitleBar;
