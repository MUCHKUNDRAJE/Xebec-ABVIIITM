import React from 'react'

function BG() {
  return (
 <div className="  w-full h-screen z-10 overflow-hidden bg-gradient-to-br from-red-50 to-blue-50">
      {/* Red Blob */}
      <div className="absolute top-10 left-10 w-72 h-72 bg-red-500 rounded-full mix-blend-multiply filter blur-3xl opacity-70 animate-blob"></div>

      {/* Orange Blob */}
      <div className="absolute top-40 right-10 w-72 h-72 bg-orange-400 rounded-full mix-blend-multiply filter blur-3xl opacity-70 animate-blob animation-delay-2000"></div>

      {/* Blue Blob */}
      <div className="absolute bottom-10 left-1/3 w-72 h-72 bg-blue-500 rounded-full mix-blend-multiply filter blur-3xl opacity-70 animate-blob animation-delay-4000"></div>

      {/* Optional content */}
      
    </div>
  )
}

export default BG