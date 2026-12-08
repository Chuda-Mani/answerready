"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { LogoMark } from "@/components/Logo";
import { robotSignal, serverRobotSignal } from "@/lib/robotSignal";

import type { Gaze } from "./Robot3D";
import { Robot3D, SpeechBubble, useRobotReady, useRobotSupport } from "./shared";

/**
 * The hero robot: the flat logo robot first (instant), then the 3D robot once Three.js has
 * loaded. It watches the URL box while you type, nods along, and talks in a speech bubble.
 * Visitors who ask for less motion, or without 3D support, keep the flat robot (the speech
 * bubble still works).
 */

const IDLE_MESSAGES = [
  "Hi there! 👋",
  "Paste your website and I'll read it like an AI does.",
  "I check what ChatGPT & co. can see on your site.",
  "It's free and takes about 15 seconds.",
  "Psst… I write the fixes for you too.",
];
const IDLE_EVERY_MS = 5500;

/** What the robot says, based on what's typed. */
function messageFor(focused: boolean, text: string, idleIndex: number): string {
  const typed = text.trim().replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0];
  if (focused && !typed) return "Type your website, like yourbusiness.com ✍️";
  if (typed && typed.includes(".") && !typed.endsWith(".")) {
    return `Ooh, ${typed.length > 28 ? `${typed.slice(0, 26)}…` : typed}! Press “Check my site” when you're ready.`;
  }
  if (typed) return "Keep going… 👀";
  return IDLE_MESSAGES[idleIndex % IDLE_MESSAGES.length];
}

export function HeroRobot() {
  const { use3D, lowPower } = useRobotSupport();
  const { ready, onLostChange } = useRobotReady(use3D);
  const signal = useSyncExternalStore(robotSignal.subscribe, robotSignal.get, serverRobotSignal);
  const box = useRef<HTMLDivElement>(null);
  const gaze = useRef<Gaze>({ active: false, x: 0, y: 0, lastKeyAt: 0 });
  const [onScreen, setOnScreen] = useState(true);
  const [idleIndex, setIdleIndex] = useState(0);

  // While the URL box is in use, aim the robot's gaze at it.
  useEffect(() => {
    const aim = () => {
      const input = robotSignal.input();
      const robot = box.current;
      if (!input || !robot) return;
      const a = robot.getBoundingClientRect();
      const b = input.getBoundingClientRect();
      const dx = b.left + b.width / 2 - (a.left + a.width / 2);
      const dy = b.top + b.height / 2 - (a.top + a.height / 2);
      gaze.current.x = Math.max(-1, Math.min(1, dx / (window.innerWidth / 2)));
      gaze.current.y = Math.max(-1, Math.min(1, dy / (window.innerHeight / 2)));
    };
    gaze.current.active = signal.focused;
    gaze.current.lastKeyAt = signal.lastKeyAt;
    if (!signal.focused) return;
    aim();
    window.addEventListener("scroll", aim, { passive: true });
    window.addEventListener("resize", aim);
    return () => {
      window.removeEventListener("scroll", aim);
      window.removeEventListener("resize", aim);
    };
  }, [signal.focused, signal.lastKeyAt]);

  // Cycle the friendly idle messages.
  useEffect(() => {
    const timer = setInterval(() => setIdleIndex((i) => i + 1), IDLE_EVERY_MS);
    return () => clearInterval(timer);
  }, []);

  // Pause the 3D when the hero is scrolled out of view.
  useEffect(() => {
    if (!use3D || !box.current) return;
    const observer = new IntersectionObserver(([entry]) => setOnScreen(entry.isIntersecting));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, [use3D]);

  return (
    // 210px wide on phones and tablets, 300px on laptops (CSS, so no jump while loading).
    <div className="relative w-[210px] pt-20 lg:w-[300px] lg:pt-24">
      {/* Anchored by its bottom edge, so a longer message grows upwards, never over the robot. */}
      <SpeechBubble
        message={messageFor(signal.focused, signal.text, idleIndex)}
        className="absolute left-0 top-16 w-[15rem] max-w-[95%] -translate-x-4 -translate-y-full sm:-translate-x-10 lg:top-20"
      />
      <div ref={box} className="relative aspect-[5/4] w-full">
        <div
          className={`absolute inset-0 grid place-items-center transition-opacity duration-500 ${use3D && ready ? "opacity-0" : "opacity-100"}`}
        >
          <LogoMark size={150} className="h-auto w-1/2 animate-float drop-shadow-[0_16px_28px_rgba(200,67,26,0.35)]" />
        </div>
        {use3D && (
          <div className={`absolute inset-0 transition-opacity duration-700 ${ready ? "opacity-100" : "opacity-0"}`}>
            <Robot3D active={onScreen} lowPower={lowPower} gaze={gaze} onLostChange={onLostChange} />
          </div>
        )}
      </div>
    </div>
  );
}
