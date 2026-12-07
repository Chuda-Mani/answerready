"use client";

import { AnimatePresence, motion } from "motion/react";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { LogoMark } from "@/components/Logo";
import { robotSignal, serverRobotSignal } from "@/lib/robotSignal";

import type { Gaze } from "./Robot3D";

/**
 * The hero robot: the flat logo robot first (instant), then the 3D robot once Three.js has
 * loaded in the background. It watches the URL box while you type, nods along, and talks in
 * a speech bubble. Visitors who ask for less motion, or without 3D support, keep the flat
 * robot (the speech bubble still works).
 */

// Loaded only in the browser, after the page: the 3D code never delays the first paint.
const Robot3D = dynamic(() => import("./Robot3D"), { ssr: false, loading: () => null });

const IDLE_MESSAGES = [
  "Hi there! 👋",
  "Paste your website and I'll read it like an AI does.",
  "I check what ChatGPT & co. can see on your site.",
  "It's free and takes about 15 seconds.",
  "Psst… I write the fixes for you too.",
];
const IDLE_EVERY_MS = 5500;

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
  const use3D = useSyncExternalStore(subscribeToMotion, canDo3D, () => false);
  const lowPower = useSyncExternalStore(
    () => () => {},
    () => window.matchMedia("(max-width: 768px), (pointer: coarse)").matches,
    () => true,
  );
  const signal = useSyncExternalStore(robotSignal.subscribe, robotSignal.get, serverRobotSignal);
  const box = useRef<HTMLDivElement>(null);
  const gaze = useRef<Gaze>({ active: false, x: 0, y: 0, lastKeyAt: 0 });
  const [onScreen, setOnScreen] = useState(true);
  const [ready, setReady] = useState(false);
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

  // Show the flat robot until the 3D one has had a moment to draw its first frame.
  useEffect(() => {
    if (!use3D) return;
    const timer = setTimeout(() => setReady(true), 400);
    return () => clearTimeout(timer);
  }, [use3D]);

  const message = messageFor(signal.focused, signal.text, idleIndex);

  return (
    // 210px wide on phones and tablets, 300px on laptops (CSS, so no jump while loading).
    <div className="relative w-[210px] pt-20 lg:w-[300px] lg:pt-24">
      {/* Speech bubble, up and to the left of the robot. Anchored by its bottom edge, so a
          longer message grows upwards instead of covering the robot. */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-0 top-16 z-10 w-[15rem] max-w-[95%] -translate-x-4 -translate-y-full sm:-translate-x-10 lg:top-20"
      >
        {/* initial={false}: the first message shows at once, without waiting for an animation. */}
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={message}
            initial={{ opacity: 0, y: 6, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -4, scale: 0.98 }}
            transition={{ duration: 0.25 }}
            className="relative rounded-2xl border border-line bg-panel px-3.5 py-2.5 text-left text-sm font-medium leading-snug text-ink shadow-[0_12px_30px_-14px_rgba(14,23,38,0.35)]"
          >
            {message}
            <span className="absolute -bottom-[7px] right-8 size-3.5 rotate-45 border-b border-r border-line bg-panel" />
          </motion.div>
        </AnimatePresence>
      </div>

      <div ref={box} className="relative aspect-[5/4] w-full">
        <div
          className={`absolute inset-0 grid place-items-center transition-opacity duration-500 ${use3D && ready ? "opacity-0" : "opacity-100"}`}
        >
          <LogoMark size={150} className="h-auto w-1/2 animate-float drop-shadow-[0_16px_28px_rgba(200,67,26,0.35)]" />
        </div>
        {use3D && (
          <div className={`absolute inset-0 transition-opacity duration-700 ${ready ? "opacity-100" : "opacity-0"}`}>
            <Robot3D active={onScreen} lowPower={lowPower} gaze={gaze} />
          </div>
        )}
      </div>
    </div>
  );
}
