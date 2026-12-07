"use client";

import { MotionConfig } from "motion/react";

/** People who set "reduce motion" on their device get no movement animations. */
export function MotionProvider({ children }: { children: React.ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}
