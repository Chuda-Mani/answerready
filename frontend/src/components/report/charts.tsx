"use client";

/**
 * Report charts: bold and animated, but every value stays readable.
 *
 * - Chart forms follow the dataviz guidelines: a gauge for the one headline number, a meter
 *   list for the five areas, ranked bars for points per fix, a segmented bar for questions.
 * - Colours: validated status colours, always next to an icon or text (never colour alone).
 * - Charts animate when scrolled into view (useInView), so you see each one come alive.
 *   "Reduce motion" visitors see the final state (MotionConfig in the layout).
 */

import { animate, motion, useInView, useMotionValue, useTransform } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { CountUp } from "@/components/CountUp";
import type { AuditCategory, AuditIssue, Question } from "@/lib/api";

import { ON_STATUS, SEVERITY_STATUS, STATUS_FILL, StatusIcon, type Status, statusForPercent } from "./status";

const STATUS_HEX: Record<Status, string> = {
  good: "#0aac23",
  warning: "#fbb315",
  serious: "#f18a59",
  critical: "#dc3c3d",
};
const STATUS_LIGHT: Record<Status, string> = {
  good: "#5fd36f",
  warning: "#ffd36b",
  serious: "#ffb48f",
  critical: "#f07b7b",
};

/* ---------- Tooltip: on hover and keyboard focus (never the only way to read a value) ---------- */

export function Tip({ label, children, className = "" }: { label: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={`group/tip relative rounded-full outline-none focus-visible:ring-2 focus-visible:ring-accent ${className}`} tabIndex={0} aria-label={label}>
      {children}
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-20 mb-2 -translate-x-1/2 whitespace-nowrap rounded-lg bg-[#0e1726] px-2.5 py-1.5 text-xs font-medium text-white opacity-0 shadow-lg transition duration-150 group-hover/tip:opacity-100 group-focus/tip:opacity-100 dark:bg-white dark:text-[#0e1726]"
      >
        {label}
      </span>
    </div>
  );
}

/* ---------- The score: a bold 270° gauge ---------- */

const GAUGE_START = 135; // degrees, measured clockwise from "3 o'clock" (SVG y points down)
const GAUGE_SWEEP = 270;
const R = 80;

function gaugePoint(fraction: number, radius = R) {
  const angle = ((GAUGE_START + GAUGE_SWEEP * fraction) * Math.PI) / 180;
  return { x: 100 + radius * Math.cos(angle), y: 100 + radius * Math.sin(angle) };
}

function gaugeArc(from: number, to: number) {
  const a = gaugePoint(from);
  const b = gaugePoint(to);
  const large = (to - from) * GAUGE_SWEEP > 180 ? 1 : 0;
  return `M ${a.x} ${a.y} A ${R} ${R} 0 ${large} 1 ${b.x} ${b.y}`;
}

/** Hero gauge: a gradient arc sweeps to the score with a glowing tip; a ghost arc shows the potential. */
export function ScoreGauge({ score, potential, size = 240 }: { score: number; potential?: number; size?: number }) {
  const status = statusForPercent(score);
  const box = useRef<HTMLDivElement>(null);
  const inView = useInView(box, { once: true });
  const progress = useMotionValue(0);
  const tipX = useTransform(progress, (f) => gaugePoint(f).x);
  const tipY = useTransform(progress, (f) => gaugePoint(f).y);
  const gradientId = `gauge-${status}`;

  useEffect(() => {
    if (!inView) return;
    const controls = animate(progress, score / 100, { duration: 1.6, ease: [0.16, 1, 0.3, 1] });
    return () => controls.stop();
  }, [inView, score, progress]);

  return (
    <div ref={box} className="relative" style={{ width: size, height: size }}>
      <svg viewBox="0 0 200 200" className="absolute inset-0 overflow-visible" aria-hidden="true">
        <defs>
          <linearGradient id={gradientId} x1="0" y1="1" x2="1" y2="0">
            <stop offset="0" stopColor={STATUS_LIGHT[status]} />
            <stop offset="1" stopColor={STATUS_HEX[status]} />
          </linearGradient>
          <filter id="gauge-glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="3.5" />
          </filter>
        </defs>
        {/* Ticks every 10 points, longer at 0 / 50 / 100 */}
        {Array.from({ length: 11 }, (_, i) => {
          const inner = gaugePoint(i / 10, R + 12);
          const outer = gaugePoint(i / 10, R + (i % 5 === 0 ? 20 : 16));
          return <line key={i} x1={inner.x} y1={inner.y} x2={outer.x} y2={outer.y} strokeWidth={i % 5 === 0 ? 2 : 1.2} strokeLinecap="round" className="stroke-muted/50" />;
        })}
        {[0, 50, 100].map((n) => {
          const p = gaugePoint(n / 100, R + 30);
          return (
            <text key={n} x={p.x} y={p.y} textAnchor="middle" dominantBaseline="middle" className="fill-muted text-[9px] font-medium">
              {n}
            </text>
          );
        })}
        {/* Track, potential ghost arc, value arc (glow underneath), glowing tip */}
        <path d={gaugeArc(0, 1)} fill="none" strokeWidth="14" strokeLinecap="round" className="stroke-status-track" />
        {potential !== undefined && potential > score && (
          <motion.path
            d={gaugeArc(score / 100, potential / 100)}
            fill="none"
            strokeWidth="14"
            strokeLinecap="round"
            className="stroke-status-good"
            initial={{ pathLength: 0, opacity: 0 }}
            animate={inView ? { pathLength: 1, opacity: 0.28 } : {}}
            transition={{ duration: 1, delay: 1.5, ease: "easeOut" }}
          />
        )}
        <motion.path d={gaugeArc(0, 1)} fill="none" stroke={`url(#${gradientId})`} strokeWidth="14" strokeLinecap="round" filter="url(#gauge-glow)" opacity={0.55} style={{ pathLength: progress }} />
        <motion.path d={gaugeArc(0, 1)} fill="none" stroke={`url(#${gradientId})`} strokeWidth="14" strokeLinecap="round" style={{ pathLength: progress }} />
        <motion.circle cx={tipX} cy={tipY} r="10" fill={STATUS_HEX[status]} opacity={0.35} filter="url(#gauge-glow)" />
        <motion.circle cx={tipX} cy={tipY} r="7.5" className="fill-panel" stroke={STATUS_HEX[status]} strokeWidth="4" />
      </svg>
      {/* Hero figure: same sans as everything else, proportional digits */}
      <div className="absolute inset-0 flex flex-col items-center justify-center leading-none">
        <span className="font-sans font-bold text-ink" style={{ fontSize: size * 0.3 }}>
          <CountUp to={score} duration={1.6} />
        </span>
        <span className="mt-1 text-sm text-muted">out of 100</span>
        {potential !== undefined && potential > score && (
          <span className="mt-2 rounded-full bg-ok-soft px-2.5 py-0.5 text-xs font-semibold text-ok">↗ {potential} possible</span>
        )}
      </div>
    </div>
  );
}

/* ---------- The five areas: bold meter list ---------- */

const AREA_ICONS: Record<string, React.ReactNode> = {
  crawlers: <path d="M5 9h14v10H5zM12 5v4M9 13h.01M15 13h.01" />,
  structured_data: <path d="M8 6l-4 6 4 6M16 6l4 6-4 6" />,
  answer_first: <path d="M5 5h14v10H9l-4 4V5zM9 9h6M9 12h4" />,
  business: <path d="M4 10l2-5h12l2 5M5 10v9h14v-9M4 10h16M10 19v-5h4v5" />,
  questions: <path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.4v.8M12 17h.01M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z" />,
};

export function AreaMeters({ categories }: { categories: AuditCategory[] }) {
  const list = useRef<HTMLUListElement>(null);
  const inView = useInView(list, { once: true, margin: "-60px" });
  return (
    <ul ref={list} className="flex flex-col gap-5">
      {categories.map((category, index) => {
        const status = statusForPercent(category.percent);
        return (
          <li key={category.key} className="flex flex-col gap-2">
            <div className="flex items-center gap-3">
              <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-[#ff8a57] to-[#e0436f] text-white">
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  {AREA_ICONS[category.key]}
                </svg>
              </span>
              <span className="flex-1 text-sm font-semibold text-ink">{category.label}</span>
              <span className="font-mono text-sm tabular-nums text-ink">
                <span className="font-bold">{inView ? <CountUp to={category.points} duration={1} /> : 0}</span>
                <span className="text-muted">/{category.max_points}</span>
              </span>
            </div>
            <Tip label={`${category.label}: ${category.points} of ${category.max_points} points (${category.percent}%)`}>
              <div className="relative h-4 overflow-hidden rounded-full bg-status-track" role="meter" aria-label={category.label} aria-valuenow={category.points} aria-valuemin={0} aria-valuemax={category.max_points}>
                <motion.div
                  className="relative h-full overflow-hidden rounded-full"
                  style={{
                    background: `linear-gradient(90deg, ${STATUS_LIGHT[status]}, ${STATUS_HEX[status]})`,
                    boxShadow: category.percent > 0 ? `0 0 14px -2px ${STATUS_HEX[status]}` : undefined,
                  }}
                  initial={{ width: 0 }}
                  animate={inView ? { width: `${category.percent}%` } : {}}
                  transition={{ duration: 1.1, delay: index * 0.12, ease: [0.16, 1, 0.3, 1] }}
                >
                  {/* one light sweep as the bar finishes filling */}
                  {inView && category.percent > 0 && (
                    <span
                      className="absolute inset-y-0 w-1/3 bg-gradient-to-r from-transparent via-white/60 to-transparent"
                      style={{ animation: `shimmer 1.1s ease-out ${0.8 + index * 0.12}s 1 both` }}
                    />
                  )}
                </motion.div>
              </div>
            </Tip>
          </li>
        );
      })}
    </ul>
  );
}

/* ---------- Points per fix: bold ranked bars; hover one and the rest step back ---------- */

export function PointsChart({ issues }: { issues: AuditIssue[] }) {
  const ranked = [...issues].sort((a, b) => b.points - a.points);
  const max = Math.max(...ranked.map((i) => i.points), 1);
  const list = useRef<HTMLUListElement>(null);
  const inView = useInView(list, { once: true, margin: "-60px" });
  const [hovered, setHovered] = useState<string | null>(null);
  return (
    <ul ref={list} className="flex flex-col gap-3.5" aria-label="Points gained by fixing each issue" onMouseLeave={() => setHovered(null)}>
      {ranked.map((issue, index) => (
        <li
          key={issue.id}
          onMouseEnter={() => setHovered(issue.id)}
          className={`grid grid-cols-1 gap-1.5 transition-opacity duration-200 sm:grid-cols-[minmax(0,16rem)_minmax(0,1fr)] sm:items-center sm:gap-4 ${hovered && hovered !== issue.id ? "opacity-35" : "opacity-100"}`}
        >
          <span className="flex min-w-0 items-center gap-2 text-sm font-medium text-ink">
            <StatusIcon status={SEVERITY_STATUS[issue.severity]} size={16} />
            <span className="truncate">{issue.title}</span>
          </span>
          <div className="flex items-center gap-2.5">
            {/* Square at the baseline, 4px rounded data-end, 20px thick (under the 24px cap). */}
            <motion.div
              className="h-5 rounded-r-[4px] bg-gradient-to-r from-[#ff8a57] to-[#e0436f] shadow-[0_6px_18px_-6px_rgba(224,67,111,0.7)]"
              initial={{ width: 0 }}
              animate={inView ? { width: `${(issue.points / max) * 82}%` } : {}}
              transition={{ duration: 0.9, delay: index * 0.1, ease: [0.16, 1, 0.3, 1] }}
            />
            <motion.span
              className="shrink-0 rounded-full bg-ok-soft px-2 py-0.5 font-mono text-sm font-bold text-ok"
              initial={{ opacity: 0, scale: 0.6 }}
              animate={inView ? { opacity: 1, scale: 1 } : {}}
              transition={{ duration: 0.3, delay: 0.6 + index * 0.1 }}
            >
              +{issue.points}
            </motion.span>
          </div>
        </li>
      ))}
    </ul>
  );
}

/* ---------- Questions: a tall segmented bar that fills part by part + legend ---------- */

const QUESTION_PARTS: { key: Question["status"]; label: string; status: "good" | "warning" | "critical" }[] = [
  { key: "answered", label: "Answered", status: "good" },
  { key: "partly", label: "Partly", status: "warning" },
  { key: "not_answered", label: "Not answered", status: "critical" },
];

export function QuestionsBar({ counts }: { counts: Record<Question["status"], number> }) {
  const total = QUESTION_PARTS.reduce((sum, part) => sum + (counts[part.key] ?? 0), 0) || 1;
  const bar = useRef<HTMLDivElement>(null);
  const inView = useInView(bar, { once: true, margin: "-40px" });
  const parts = QUESTION_PARTS.filter((part) => (counts[part.key] ?? 0) > 0);
  return (
    <div className="flex flex-col gap-3">
      <div ref={bar} className="flex h-9 w-full gap-[3px]" role="img" aria-label={QUESTION_PARTS.map((p) => `${p.label}: ${counts[p.key] ?? 0}`).join(", ")}>
        {parts.map((part, index) => {
          const share = (counts[part.key] / total) * 100;
          return (
            <motion.div
              key={part.key}
              className={`flex items-center overflow-hidden rounded-[6px] px-3 text-sm font-bold ${STATUS_FILL[part.status]} ${ON_STATUS[part.status]}`}
              style={{ boxShadow: `0 8px 20px -10px ${STATUS_HEX[part.status]}` }}
              initial={{ width: 0 }}
              animate={inView ? { width: `${share}%` } : {}}
              transition={{ duration: 0.7, delay: index * 0.35, ease: [0.16, 1, 0.3, 1] }}
              title={`${part.label}: ${counts[part.key]} of ${total}`}
            >
              {share >= 12 ? counts[part.key] : ""}
            </motion.div>
          );
        })}
      </div>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
        {QUESTION_PARTS.map((part) => {
          const count = counts[part.key] ?? 0;
          const printedInBlock = (count / total) * 100 >= 12;
          return (
            <li key={part.key} className="inline-flex items-center gap-1.5">
              <StatusIcon status={part.status} size={14} />
              {part.label}
              {/* The count appears here only when its block is too narrow to print it. */}
              {!printedInBlock && <span className="font-semibold text-ink">{count}</span>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/* ---------- Your potential: today's score + what the top fixes would add ---------- */

export function PotentialBar({ score, after, fixes }: { score: number; after: number; fixes: number }) {
  const status = statusForPercent(score);
  const gain = Math.max(0, after - score);
  return (
    <div className="flex w-full flex-col gap-2">
      <div className="flex items-baseline justify-between text-sm">
        <span className="font-semibold text-ink">Your potential</span>
        <span className="text-muted">
          <span className="font-semibold text-ok">+{gain}</span> with the top {fixes} fix{fixes === 1 ? "" : "es"}
        </span>
      </div>
      <Tip label={`Now ${score} → ${after} after the top ${fixes} fix${fixes === 1 ? "" : "es"}`}>
        <div className="flex h-3.5 w-full gap-[2px] overflow-hidden rounded-full bg-status-track">
          <motion.div
            className={`h-full rounded-l-full ${STATUS_FILL[status]}`}
            initial={{ width: 0 }}
            animate={{ width: `${score}%` }}
            transition={{ duration: 1.1, ease: [0.16, 1, 0.3, 1] }}
          />
          <motion.div
            className="h-full rounded-r-full bg-status-good/45"
            initial={{ width: 0 }}
            animate={{ width: `${gain}%` }}
            transition={{ duration: 0.9, delay: 1.0, ease: "easeOut" }}
          />
        </div>
      </Tip>
      <div className="flex justify-between text-xs text-muted">
        <span>
          Now <span className="font-semibold text-ink">{score}</span>
        </span>
        <span>
          After fixes <span className="font-semibold text-ok">{after}</span>
        </span>
      </div>
    </div>
  );
}
