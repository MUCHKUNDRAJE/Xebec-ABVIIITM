import React, { useRef, useEffect } from "react";
import { useFrame } from "@react-three/fiber";
import { useFBX } from "@react-three/drei";
import { AnimationMixer, Box3, Vector3 } from "three";

export default function FbxModel({ url }) {
  const group = useRef();
  const fbx = useFBX(url);
  const mixer = useRef();

  useEffect(() => {
    // Optional: Auto-play animation if present
    if (fbx.animations.length > 0) {
      mixer.current = new AnimationMixer(fbx);
      const action = mixer.current.clipAction(fbx.animations[0]);
      action.play();
    }

    // ✅ Center model in scene
    const box = new Box3().setFromObject(fbx);
    const center = new Vector3();
    box.getCenter(center);
    fbx.position.sub(center); // move model so center is (0,0,0)

    // ✅ Scale down if it's too large
    fbx.scale.setScalar(0.025);

  }, [fbx]);

  useFrame((_, delta) => mixer.current?.update(delta));

  return <primitive ref={group} object={fbx} />;
}