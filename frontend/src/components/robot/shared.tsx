"use client";

import { AnimatePresence, motion } from "motion/react";
import dynamic from "next/dynamic";
import { useEffect, useState, useSyncExternalStore } from "react";

/**
 * Pieces shared by every robot on the site (home hero, report):
 * - Robot3D, loaded only in the browser after the page (never delays the first paint)
 * - useRobotSupport: can this device show the 3D robot, and should it go easy on power?
 * - useRobotReady: fade the 3D robot in once it has drawn its first frame
 * - SpeechBubble: the robot's speech bubble
 */

export const Robot3D = dynamic(() => import("./Robot3D"), { ssr: false, loading: () => null });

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

/** { use3D, lowPower }: 3D only with WebGL and without "reduce motion"; phones go easy. */
export function useRobotSupport() {
  const use3D = useSyncExternalStore(subscribeToMotion, canDo3D, () => false);
  const lowPower = useSyncExternalStore(
    () => () => {},
    () => window.matchMedia("(max-width: 768px), (pointer: coarse)").matches,
    () => true,
  );
  return { use3D, lowPower };
}

/** True a moment after the 3D robot mounts, so it can fade in over the flat one. */
export function useRobotReady(use3D: boolean) {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    if (!use3D) return;
    const timer = setTimeout(() => setReady(true), 400);
    return () => clearTimeout(timer);
  }, [use3D]);
  return ready;
}

/** The robot's speech bubble. The first message shows at once; later ones animate in. */
export function SpeechBubble({ message, className = "" }: { message: string; className?: string }) {
  return (
    <div aria-hidden="true" className={`pointer-events-none z-10 ${className}`}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={message}
          initial={{ opacity: 0, y: 6, scale: 0.96 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -4, scale: 0.98 }}
          transition={{ duration: 0.25 }}
          className="glass relative rounded-2xl px-3.5 py-2.5 text-left text-sm font-medium leading-snug text-ink"
        >
          {message}
          <span className="absolute -bottom-[7px] right-8 size-3.5 rotate-45 border-b border-r border-line bg-panel" />
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
