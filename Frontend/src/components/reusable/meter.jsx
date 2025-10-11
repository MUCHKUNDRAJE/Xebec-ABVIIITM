import React from 'react';

function Meter({ meterate = 0 }) {
  return (
    <div>
      <div className="h-[70%] w-10 bg-white absolute top-20 shadow right-10 rounded-xl overflow-hidden">
        <div
          className="absolute bottom-0 w-10 bg-green-300 transition-all duration-500"
          style={{ height: `${meterate}%` }}
        ></div>
        <h2 className="bbh-sans text-sm absolute -bottom-10 -right-7 whitespace-nowrap">
          D-value
        </h2>
      </div>
    </div>
  );
}

export default Meter;
