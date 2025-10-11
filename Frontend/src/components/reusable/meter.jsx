import React from 'react';

function Meter({ meterate  }) {
  return (
    <>
    <div >
      <div className="h-[70%] w-10  bg-white absolute top-20 shadow right-10 rounded-xl overflow-hidden">
        <div
          className="absolute bottom-0 w-10 bg-green-300 transition-all duration-500"
          style={{ height: `${meterate}%` }}
        ></div>

       
      </div>
    </div>
        <h2 className="bbh-sans text-sm absolute bottom-20 right-3    whitespace-nowrap">
          D-value 
        </h2>
          <h2 className="bbh-sans text-sm absolute bottom-7 right-6   whitespace-nowrap">
           Score : {meterate}
        </h2>
    
    </>
  );
}

export default Meter;
