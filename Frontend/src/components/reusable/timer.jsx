import React, { useState, useEffect } from 'react';

function Timer({topic}) {
    const [timeLeft, setTimeLeft] = useState(300); // 5 minutes in seconds

    useEffect(() => {
        if (timeLeft === 0) return;
        const interval = setInterval(() => {
            setTimeLeft((prev) => prev - 1);
        }, 1000);
        return () => clearInterval(interval);
    }, [timeLeft]);

    const minutes = Math.floor(timeLeft / 60);
    const seconds = timeLeft % 60;

    return (
        <div className='bg-white p-3 rounded-2xl'>
            <h1 className='inter text-xs font-semibold text-gray-600'>Time limit</h1> 
        <div className='bbh-sans text-2xl'>
            {minutes.toString().padStart(2, '0')}:
            {seconds.toString().padStart(2, '0')}
        </div>
        
        <h1 className='inter text-xs font-semibold text-gray-600'>Debate On <i class="ri-arrow-right-long-line"></i> Topic</h1> 
        
        <h1 className='inter'>
            {topic}
     </h1>

        </div>
    );
}

export default Timer;