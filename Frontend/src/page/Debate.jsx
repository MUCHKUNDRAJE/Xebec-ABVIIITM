import React ,{useState} from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, Environment } from "@react-three/drei";
import FbxModel from "../3d/model";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import TitleBar from "../components/reusable/TitleBar";
import Timer from "../components/reusable/timer";
import { Meta } from "react-router-dom";
import Meter from "../components/reusable/meter";


function Debate() {
     const [theme, setTheme] = useState("Standing Idle"); 
  return (

    <>

    <div className=" absolute p-20">
        <Timer />
    </div>

  

    <Meter/>

    <div className=" absolute top-2  z-[999] right-3">
        <Select onValueChange={(value) => setTheme(value)}>
  <SelectTrigger className="w-[180px]">
    <SelectValue placeholder="Theme" />
  </SelectTrigger>
  <SelectContent>
    <SelectItem value="Standing Idle">Standing</SelectItem>
    <SelectItem value="Talking">Talking</SelectItem>
   <SelectItem value="Angry Point">Angry Point</SelectItem>
 
  </SelectContent>
</Select>
    </div>

<div >
  <TitleBar/>
</div>

    <div className="h-screen w-full bg-blue-50 flex items-center justify-center">
      <Canvas camera={{ position: [0, 1.3, 3], fov: 50 }}>
        <ambientLight intensity={0.8} />
        <directionalLight position={[3, 10, 5]} intensity={3} />

        {/* Centered FBX */}
        <FbxModel url={`/model/${theme}.fbx`}  />

        <OrbitControls target={[0, 1, 0]} enableZoom={false}  enableRotate={false}  enablePan={false}
 />    
        <Environment preset="sunset" />
      </Canvas>
    </div>
    
    </>

  );
}

export default Debate;