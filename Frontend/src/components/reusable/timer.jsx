import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";

function Timer({ topic, startTimer }) {
  const [timeLeft, setTimeLeft] = useState(300); // 5 minutes = 300 sec
  const navigate = useNavigate();

  useEffect(() => {
    if (!startTimer || timeLeft === 0) return;

    const interval = setInterval(() => {
      setTimeLeft((prev) => {
        if (prev <= 1) {
          clearInterval(interval);
          navigate("/report"); 
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [startTimer, timeLeft, navigate]);

  const minutes = Math.floor(timeLeft / 60);
  const seconds = timeLeft % 60;

  return (
    <div className="bg-white p-3 rounded-2xl shadow-md">
      <h1 className="inter text-xs font-semibold text-gray-600">Time limit</h1>
      <div className="bbh-sans text-2xl text-blue-700">
        {minutes.toString().padStart(2, "0")}:
        {seconds.toString().padStart(2, "0")}
      </div>
      <h1 className="inter text-xs font-semibold text-gray-600 mt-2">
        Debate On <i className="ri-arrow-right-long-line"></i> Topic
      </h1>
      <h1 className="inter">{topic}</h1>
    </div>
  );
}

export default Timer;
