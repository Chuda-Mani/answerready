"use client";

import { useEffect, useRef, useState } from "react";

import { LogoMark } from "@/components/Logo";

import type { Mood } from "./Robot3D";
import { Robot3D, SpeechBubble, useRobotReady, useRobotSupport } from "./shared";

/**
 * The robot on the report: its mood follows the score (never sad, always on your side),
 * and its speech bubble gives the headline and the top tip.
 */

function moodFor(score: number): Mood {
  if (score >= 70) return "happy";
  if (score >= 45) return "neutral";
  return "encouraging";
}

function openingLine(score: number): string {
  if (score >= 70) return "Great job! AI tools can read you well. 🎉";
  if (score >= 45) return "Not bad! A few fixes and you'll shine. ✨";
  return "Lots of room to grow, and I've already written your fixes. 💪";
}

export function ReportRobot({ score, topTip }: { score: number; topTip?: { title: string; points: number } }) {
  const { use3D, lowPower } = useRobotSupport();
  const { ready, onLostChange } = useRobotReady(use3D);
  const box = useRef<HTMLDivElement>(null);
  const [onScreen, setOnScreen] = useState(true);
  const [line, setLine] = useState(0);

  const lines = [
    openingLine(score),
    ...(topTip ? [`My top tip: ${topTip.title.toLowerCase()} (+${topTip.points} points).`] : []),
    "Your fixes are ready to copy below. ✂️",
    "Share your score card with your team! 📣",
  ];

  useEffect(() => {
    const timer = setInterval(() => setLine((i) => i + 1), 5000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!use3D || !box.current) return;
    const observer = new IntersectionObserver(([entry]) => setOnScreen(entry.isIntersecting));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, [use3D]);

  return (
    <div className="relative w-[200px] pt-20 sm:w-[220px]">
      <SpeechBubble
        message={lines[line % lines.length]}
        className="absolute left-0 top-16 w-[14rem] max-w-[100%] -translate-x-2 -translate-y-full sm:-translate-x-6"
      />
      <div ref={box} className="relative aspect-[5/4] w-full">
        <div
          className={`absolute inset-0 grid place-items-center transition-opacity duration-500 ${use3D && ready ? "opacity-0" : "opacity-100"}`}
        >
          <LogoMark size={120} className="h-auto w-1/2 animate-float" />
        </div>
        {use3D && (
          <div className={`absolute inset-0 transition-opacity duration-700 ${ready ? "opacity-100" : "opacity-0"}`}>
            <Robot3D active={onScreen} lowPower={lowPower} mood={moodFor(score)} onLostChange={onLostChange} />
          </div>
        )}
      </div>
    </div>
  );
}
