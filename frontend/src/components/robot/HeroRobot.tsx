"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { LogoMark } from "@/components/Logo";

/**
 * The hero robot: the flat logo robot first (instant, no JavaScript needed), then the 3D
 * robot once Three.js has loaded in the background. Visitors who ask for less motion, or
 * whose browser can't do 3D (no WebGL), keep the flat robot.
 */

// Loaded only in the browser, after the page: the 3D code never delays the first paint.
const Robot3D = dynamic(() => import("./Robot3D"), { ssr: false, loading: () => null });

function subscribeToMotion(callback: () => void) {
  const query = window.matchMedia("(prefers-reduced-motion: reduce)");
  query.addEventListener("change", callback);
  return () => query.removeEventListener("change", callback);
}

function canDo3D(): boolean {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

export function HeroRobot({ size = 220 }: { size?: number }) {
  const use3D = useSyncExternalStore(subscribeToMotion, canDo3D, () => false);
  const lowPower = useSyncExternalStore(
    () => () => {},
    () => window.matchMedia("(max-width: 768px), (pointer: coarse)").matches,
    () => true,
  );
  const box = useRef<HTMLDivElement>(null);
  const [onScreen, setOnScreen] = useState(true);
  const [ready, setReady] = useState(false);

  // Pause the 3D when the hero is scrolled out of view.
  useEffect(() => {
    if (!use3D || !box.current) return;
    const observer = new IntersectionObserver(([entry]) => setOnScreen(entry.isIntersecting));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, [use3D]);

  // Show the flat robot until the 3D one has had a moment to draw its first frame.
  useEffect(() => {
    if (!use3D) return;
    const timer = setTimeout(() => setReady(true), 400);
    return () => clearTimeout(timer);
  }, [use3D]);

  return (
    <div ref={box} className="relative" style={{ width: size, height: size * 0.85 }}>
      <div
        className={`absolute inset-0 grid place-items-center transition-opacity duration-500 ${use3D && ready ? "opacity-0" : "opacity-100"}`}
      >
        <LogoMark size={size * 0.5} className="animate-float drop-shadow-[0_16px_28px_rgba(200,67,26,0.35)]" />
      </div>
      {use3D && (
        <div className={`absolute inset-0 transition-opacity duration-700 ${ready ? "opacity-100" : "opacity-0"}`}>
          <Robot3D active={onScreen} lowPower={lowPower} />
        </div>
      )}
    </div>
  );
}
