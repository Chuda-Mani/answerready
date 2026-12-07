"use client";

/**
 * The AnswerReady robot in 3D (Three.js via React Three Fiber), built only from simple
 * shapes in code so it matches the logo exactly and needs no model file:
 *
 *   speech-bubble head (rounded box + tail) · dark screen · glowing mint eyes and smile
 *   · antenna with a glowing amber spark
 *
 * It floats, blinks, turns to follow the mouse, and the spark twinkles. This file is
 * loaded only in the browser, after the page is already visible (see HeroRobot.tsx).
 */

import { ContactShadows, RoundedBox } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

const ORANGE = "#ff7a45";
const ORANGE_DARK = "#e8582a";
const SCREEN = "#1a2130";
const MINT = "#7debd0";
const SPARK = "#ffb547";

/** Mouse position over the whole window, -1..1 on each axis (not just over the canvas). */
function useWindowPointer() {
  const pointer = useRef({ x: 0, y: 0 });
  useEffect(() => {
    const onMove = (event: PointerEvent) => {
      pointer.current.x = (event.clientX / window.innerWidth) * 2 - 1;
      pointer.current.y = (event.clientY / window.innerHeight) * 2 - 1;
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => window.removeEventListener("pointermove", onMove);
  }, []);
  return pointer;
}

function Robot() {
  const root = useRef<THREE.Group>(null);
  const eyes = useRef<THREE.Group>(null);
  const spark = useRef<THREE.Mesh>(null);
  const pointer = useWindowPointer();
  const nextBlink = useRef(2);

  // A 4-point star for the spark, extruded so it has a little depth.
  const sparkGeometry = useMemo(() => {
    const shape = new THREE.Shape();
    const outer = 0.2;
    const inner = 0.06;
    for (let i = 0; i < 8; i++) {
      const radius = i % 2 === 0 ? outer : inner;
      const angle = (i / 8) * Math.PI * 2 + Math.PI / 2;
      const x = Math.cos(angle) * radius;
      const y = Math.sin(angle) * radius;
      if (i === 0) shape.moveTo(x, y);
      else shape.lineTo(x, y);
    }
    shape.closePath();
    return new THREE.ExtrudeGeometry(shape, { depth: 0.06, bevelEnabled: true, bevelSize: 0.015, bevelThickness: 0.015, bevelSegments: 2 });
  }, []);

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (root.current) {
      // Gentle float, and turn towards the mouse (smoothed).
      root.current.position.y = Math.sin(t * 1.3) * 0.08;
      const targetY = pointer.current.x * 0.55;
      const targetX = pointer.current.y * 0.3;
      root.current.rotation.y = THREE.MathUtils.damp(root.current.rotation.y, targetY, 4, delta);
      root.current.rotation.x = THREE.MathUtils.damp(root.current.rotation.x, targetX, 4, delta);
    }
    if (eyes.current) {
      // Blink every 2.5-5.5 seconds: squash the eyes for a moment.
      const sinceBlink = t - nextBlink.current;
      const open = sinceBlink < 0 || sinceBlink > 0.16 ? 1 : 0.12;
      eyes.current.scale.y = THREE.MathUtils.damp(eyes.current.scale.y, open, 30, delta);
      if (sinceBlink > 0.16) nextBlink.current = t + 2.5 + Math.random() * 3;
    }
    if (spark.current) {
      spark.current.rotation.z = t * 0.8;
      const pulse = 1 + Math.sin(t * 3.2) * 0.12;
      spark.current.scale.setScalar(pulse);
    }
  });

  return (
    <group ref={root}>
      {/* Head: a rounded box with a speech-bubble tail at the bottom left */}
      <RoundedBox args={[2.3, 1.55, 1.05]} radius={0.4} smoothness={6}>
        <meshPhysicalMaterial color={ORANGE} roughness={0.38} clearcoat={0.6} clearcoatRoughness={0.3} />
      </RoundedBox>
      {/* Tail: a flattened cone tucked into the head so it reads as the bubble's tail */}
      <mesh position={[-0.6, -0.78, 0.12]} rotation={[0, 0, 0.62]} scale={[1, 1, 0.5]}>
        <coneGeometry args={[0.3, 0.62, 32]} />
        <meshPhysicalMaterial color={ORANGE} roughness={0.38} clearcoat={0.6} clearcoatRoughness={0.3} />
      </mesh>

      {/* Screen face */}
      <RoundedBox args={[1.72, 1.0, 0.08]} radius={0.04} smoothness={4} position={[0, 0.02, 0.51]}>
        <meshStandardMaterial color={SCREEN} roughness={0.25} metalness={0.2} />
      </RoundedBox>

      {/* Eyes and smile glow mint */}
      <group ref={eyes} position={[0, 0.12, 0.58]}>
        {[-0.36, 0.36].map((x) => (
          <mesh key={x} position={[x, 0, 0]}>
            <capsuleGeometry args={[0.11, 0.16, 8, 16]} />
            <meshStandardMaterial color={MINT} emissive={MINT} emissiveIntensity={1.4} toneMapped={false} />
          </mesh>
        ))}
      </group>
      <mesh position={[0, -0.16, 0.58]} rotation={[0, 0, Math.PI]}>
        <torusGeometry args={[0.2, 0.04, 12, 32, Math.PI]} />
        <meshStandardMaterial color={MINT} emissive={MINT} emissiveIntensity={1.4} toneMapped={false} />
      </mesh>

      {/* Antenna and spark */}
      <mesh position={[0, 0.98, 0]}>
        <cylinderGeometry args={[0.045, 0.06, 0.42, 16]} />
        <meshStandardMaterial color={ORANGE_DARK} roughness={0.4} />
      </mesh>
      <mesh ref={spark} geometry={sparkGeometry} position={[0, 1.32, -0.03]}>
        <meshStandardMaterial color={SPARK} emissive={SPARK} emissiveIntensity={1.2} toneMapped={false} />
      </mesh>
    </group>
  );
}

export default function Robot3D({ active, lowPower }: { active: boolean; lowPower: boolean }) {
  return (
    <Canvas
      // Pause drawing completely when the robot is off screen.
      frameloop={active ? "always" : "never"}
      dpr={lowPower ? [1, 1.25] : [1, 1.75]}
      camera={{ position: [0, 0.15, 5.6], fov: 34 }}
      gl={{ antialias: !lowPower, alpha: true, powerPreference: "low-power" }}
      aria-hidden="true"
    >
      <hemisphereLight args={["#ffffff", "#ffd9c7", 1.1]} />
      <directionalLight position={[2.5, 3, 4]} intensity={2.4} />
      <directionalLight position={[-3, 1.5, 3]} intensity={0.9} />
      <directionalLight position={[-3, 1, -2]} intensity={1.1} color="#ffb08f" />
      <pointLight position={[0, 0.2, 2]} intensity={0.6} color={MINT} distance={4} />
      <Robot />
      <ContactShadows position={[0, -1.35, 0]} opacity={0.35} scale={5} blur={2.6} far={2.5} resolution={lowPower ? 256 : 512} />
    </Canvas>
  );
}
