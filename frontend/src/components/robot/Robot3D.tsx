"use client";

/**
 * The ReadMySite robot in 3D (Three.js via React Three Fiber), built only from simple
 * shapes in code so it matches the logo and needs no model file. Designed to be cute:
 *
 *   squishy rounded speech-bubble head · soft matte "toy" finish · dark screen face with
 *   big glowing mint eyes (with a little sparkle), pink blush cheeks and a smile ·
 *   rounded tail · antenna with a twinkling amber spark
 *
 * It floats with a happy head tilt, blinks, hops now and then, and turns to follow the
 * mouse. Loaded only in the browser, after the page is visible (see HeroRobot.tsx).
 */

import { ContactShadows, RoundedBox, Sparkles } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { type RefObject, useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

const ORANGE = "#ff7a45";
const ORANGE_SHEEN = "#ffd2bd";
const SCREEN = "#1a2130";
const MINT = "#7debd0";
const BLUSH = "#ff8fa3";
const SPARK = "#ffb547";

/** happy: big smile, hops often · neutral: as on the home page · encouraging: gentle smile. */
export type Mood = "happy" | "neutral" | "encouraging";
const SMILE_SCALE: Record<Mood, number> = { happy: 1.3, neutral: 1, encouraging: 0.8 };
const HOP_GAP: Record<Mood, [number, number]> = { happy: [2.2, 2], neutral: [5, 4], encouraging: [7, 4] }; // [min, extra random] seconds

/** Where to look instead of the mouse (e.g. the URL box while typing), -1..1 on each axis. */
export interface Gaze {
  active: boolean;
  x: number;
  y: number;
  lastKeyAt: number; // performance.now() of the last key press: the robot nods
}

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

/** A flat rectangle with round corners, given a little depth: the robot's screen. */
function useRoundedScreen(width: number, height: number, radius: number) {
  return useMemo(() => {
    const x = -width / 2;
    const y = -height / 2;
    const shape = new THREE.Shape();
    shape.moveTo(x + radius, y);
    shape.lineTo(x + width - radius, y);
    shape.quadraticCurveTo(x + width, y, x + width, y + radius);
    shape.lineTo(x + width, y + height - radius);
    shape.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
    shape.lineTo(x + radius, y + height);
    shape.quadraticCurveTo(x, y + height, x, y + height - radius);
    shape.lineTo(x, y + radius);
    shape.quadraticCurveTo(x, y, x + radius, y);
    return new THREE.ExtrudeGeometry(shape, {
      depth: 0.06,
      bevelEnabled: true,
      bevelSize: 0.03,
      bevelThickness: 0.03,
      bevelSegments: 6,
      curveSegments: 24,
    });
  }, [width, height, radius]);
}

/** A 4-point star for the spark, extruded with soft bevels. */
function useSpark() {
  return useMemo(() => {
    const shape = new THREE.Shape();
    for (let i = 0; i < 8; i++) {
      const radius = i % 2 === 0 ? 0.2 : 0.07;
      const angle = (i / 8) * Math.PI * 2 + Math.PI / 2;
      if (i === 0) shape.moveTo(Math.cos(angle) * radius, Math.sin(angle) * radius);
      else shape.lineTo(Math.cos(angle) * radius, Math.sin(angle) * radius);
    }
    shape.closePath();
    return new THREE.ExtrudeGeometry(shape, { depth: 0.05, bevelEnabled: true, bevelSize: 0.025, bevelThickness: 0.025, bevelSegments: 4 });
  }, []);
}

function Robot({ gaze, mood }: { gaze: RefObject<Gaze>; mood: Mood }) {
  const root = useRef<THREE.Group>(null);
  const eyes = useRef<THREE.Group>(null);
  const winkEye = useRef<THREE.Group>(null);
  const nextWink = useRef(6);
  const spark = useRef<THREE.Mesh>(null);
  const pointer = useWindowPointer();
  const nextBlink = useRef(2);
  const nextHop = useRef(4);
  const screen = useRoundedScreen(1.5, 1.02, 0.34);
  const sparkShape = useSpark();

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (root.current) {
      // Float, with a happy little hop every 5-9 seconds.
      let hop = 0;
      const sinceHop = t - nextHop.current;
      if (sinceHop > 0 && sinceHop < 0.55) hop = Math.sin((sinceHop / 0.55) * Math.PI) * 0.22;
      if (sinceHop >= 0.55) nextHop.current = t + HOP_GAP[mood][0] + Math.random() * HOP_GAP[mood][1];
      root.current.position.y = Math.sin(t * 1.3) * 0.07 + hop;
      // Look at the URL box while typing, otherwise follow the mouse (smoothed).
      const look = gaze.current.active ? gaze.current : pointer.current;
      // A small nod on each key press.
      const sinceKey = performance.now() - gaze.current.lastKeyAt;
      const nod = gaze.current.active && sinceKey < 260 ? Math.sin((sinceKey / 260) * Math.PI) * 0.12 : 0;
      root.current.rotation.y = THREE.MathUtils.damp(root.current.rotation.y, look.x * 0.55, 5, delta);
      root.current.rotation.x = THREE.MathUtils.damp(root.current.rotation.x, look.y * 0.32 + nod, 6, delta);
      root.current.rotation.z = Math.sin(t * 0.9) * 0.06;
    }
    if (eyes.current) {
      // Blink every 2.5-5.5 seconds: squash the eyes for a moment.
      const sinceBlink = t - nextBlink.current;
      const open = sinceBlink < 0 || sinceBlink > 0.15 ? 1 : 0.1;
      eyes.current.scale.y = THREE.MathUtils.damp(eyes.current.scale.y, open, 30, delta);
      if (sinceBlink > 0.15) nextBlink.current = t + 2.5 + Math.random() * 3;
    }
    if (winkEye.current) {
      // Wink one eye every 7-13 seconds, holding it a little longer than a blink.
      const sinceWink = t - nextWink.current;
      const closed = sinceWink > 0 && sinceWink < 0.45;
      winkEye.current.scale.y = THREE.MathUtils.damp(winkEye.current.scale.y, closed ? 0.12 : 1, 22, delta);
      if (sinceWink >= 0.45) nextWink.current = t + 7 + Math.random() * 6;
    }
    if (spark.current) {
      spark.current.rotation.z = t * 0.8;
      spark.current.scale.setScalar(1 + Math.sin(t * 3.2) * 0.12);
    }
  });

  const softToy = (
    <meshPhysicalMaterial
      color={ORANGE}
      roughness={0.55}
      clearcoat={0.15}
      clearcoatRoughness={0.6}
      sheen={0.6}
      sheenColor={ORANGE_SHEEN}
      sheenRoughness={0.6}
    />
  );
  const glow = (colour: string, intensity = 1.5) => (
    <meshStandardMaterial color={colour} emissive={colour} emissiveIntensity={intensity} toneMapped={false} />
  );

  return (
    <group ref={root}>
      {/* Squishy rounded head and a soft round tail (the speech bubble) */}
      <RoundedBox args={[2.2, 1.66, 1.2]} radius={0.5} smoothness={12}>
        {softToy}
      </RoundedBox>
      <mesh position={[-0.62, -0.8, 0.1]} rotation={[0, 0, 0.75]} scale={[1, 1, 0.7]}>
        <capsuleGeometry args={[0.17, 0.26, 12, 24]} />
        {softToy}
      </mesh>

      {/* Screen face with rounded corners */}
      <mesh geometry={screen} position={[0, 0.02, 0.54]}>
        <meshStandardMaterial color={SCREEN} roughness={0.35} metalness={0.1} />
      </mesh>

      {/* Big glowing eyes, each with a little white sparkle */}
      <group ref={eyes} position={[0, 0.1, 0.665]}>
        {[-0.34, 0.34].map((x) => (
          <group key={x} position={[x, 0, 0]} ref={x > 0 ? winkEye : undefined}>
            <mesh>
              <capsuleGeometry args={[0.145, 0.2, 10, 20]} />
              {glow(MINT)}
            </mesh>
            <mesh position={[-0.05, 0.1, 0.13]}>
              <sphereGeometry args={[0.045, 16, 16]} />
              {glow("#ffffff", 1.2)}
            </mesh>
          </group>
        ))}
      </group>

      {/* Pink blush cheeks and a wide, soft smile */}
      {[-0.56, 0.56].map((x) => (
        <mesh key={x} position={[x, -0.15, 0.645]}>
          <circleGeometry args={[0.11, 32]} />
          <meshBasicMaterial color={BLUSH} transparent opacity={0.75} toneMapped={false} />
        </mesh>
      ))}
      <mesh position={[0, -0.17, 0.66]} rotation={[0, 0, Math.PI]} scale={[SMILE_SCALE[mood], SMILE_SCALE[mood], 1]}>
        <torusGeometry args={[0.17, 0.05, 16, 40, Math.PI]} />
        {glow(MINT)}
      </mesh>

      {/* Antenna with a round tip and the twinkling spark */}
      <mesh position={[0, 0.98, 0]}>
        <cylinderGeometry args={[0.05, 0.065, 0.36, 20]} />
        {softToy}
      </mesh>
      <mesh ref={spark} geometry={sparkShape} position={[0, 1.3, -0.03]}>
        {glow(SPARK, 1.2)}
      </mesh>
    </group>
  );
}

/** Draws a new frame 30 times a second instead of the screen's 60+: looks just as smooth for
 * a gently floating robot, at half the work (it was making slower laptops stutter). */
const FPS = 30;
function FrameRateCap({ active }: { active: boolean }) {
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => invalidate(), 1000 / FPS);
    return () => clearInterval(timer);
  }, [active, invalidate]);
  return null;
}

const NO_GAZE: RefObject<Gaze> = { current: { active: false, x: 0, y: 0, lastKeyAt: 0 } };

export default function Robot3D({
  active,
  lowPower,
  gaze = NO_GAZE,
  mood = "neutral",
  onLostChange,
}: {
  active: boolean;
  lowPower: boolean;
  gaze?: RefObject<Gaze>;
  mood?: Mood;
  /** Told when the browser takes the 3D context away (true) or gives it back (false). */
  onLostChange?: (lost: boolean) => void;
}) {
  return (
    <Canvas
      // Frames are drawn on request (FrameRateCap, 30 a second), and not at all off screen.
      frameloop={active ? "demand" : "never"}
      dpr={lowPower ? [1, 1.25] : [1, 1.5]}
      camera={{ position: [0, 0.15, 5.8], fov: 34 }}
      gl={{ antialias: true, alpha: true, powerPreference: "low-power" }}
      aria-hidden="true"
      onCreated={({ gl }) => {
        gl.domElement.addEventListener("webglcontextlost", () => onLostChange?.(true));
        gl.domElement.addEventListener("webglcontextrestored", () => onLostChange?.(false));
      }}
    >
      {/* Soft, even light: a friendly toy, not a shiny machine */}
      <hemisphereLight args={["#ffffff", "#ffe2d4", 1.3]} />
      <directionalLight position={[2.5, 3, 4]} intensity={1.8} />
      <directionalLight position={[-3, 1.5, 3]} intensity={0.8} />
      <directionalLight position={[-3, 1, -2]} intensity={1.0} color="#ffb08f" />
      <pointLight position={[0, 0.1, 1.8]} intensity={0.5} color={MINT} distance={3} />
      <FrameRateCap active={active} />
      <Robot gaze={gaze} mood={mood} />
      {/* Little glowing sparkles floating around the robot (fewer on phones) */}
      <Sparkles count={lowPower ? 14 : 28} scale={[4.2, 3.2, 2]} size={3.2} speed={0.35} color="#ffb08f" opacity={0.9} />
      <Sparkles count={lowPower ? 8 : 16} scale={[4.6, 3.4, 2]} size={2.6} speed={0.25} color={MINT} opacity={0.8} />
      {/* The shadow is drawn once (frames=1): redrawing it every frame was the robot's most
          expensive part, and a soft blob under a gently floating robot doesn't need to move. */}
      <ContactShadows frames={1} position={[0, -1.4, 0]} opacity={0.3} scale={5} blur={3} far={2.6} resolution={256} />
    </Canvas>
  );
}
