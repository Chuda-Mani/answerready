"use client";

import { animate, motion, useMotionValue, useTransform } from "motion/react";
import { useEffect } from "react";

/** A number that counts up from 0, e.g. the score reveal. */
export function CountUp({ to, duration = 1.4 }: { to: number; duration?: number }) {
  const value = useMotionValue(0);
  const rounded = useTransform(value, (v) => Math.round(v));
  useEffect(() => {
    const controls = animate(value, to, { duration, ease: [0.16, 1, 0.3, 1] });
    return () => controls.stop();
  }, [to, duration, value]);
  return <motion.span>{rounded}</motion.span>;
}
