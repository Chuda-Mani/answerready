"use client";

import { motion } from "motion/react";

import { CountUp } from "@/components/CountUp";
import type { AuditCategory, AuditIssue, Question } from "@/lib/api";

import { ON_STATUS, STATUS_FILL, STATUS_STROKE, StatusIcon, statusForPercent } from "./status";

/* ---------- The score: one hero number inside a ring meter ---------- */

const STATUS_GLOW = { good: "rgba(10,172,35,0.45)", warning: "rgba(251,179,21,0.5)", serious: "rgba(241,138,89,0.5)", critical: "rgba(220,60,61,0.45)" };

export function ScoreRing({ score, size = 176 }: { score: number; size?: number }) {
  const status = statusForPercent(score);
  const radius = 44;
  return (
    <div
      className="relative grid place-items-center"
      style={{ width: size, height: size, filter: `drop-shadow(0 0 22px ${STATUS_GLOW[status]})` }}
    >
      <svg viewBox="0 0 100 100" className="absolute inset-0 -rotate-90" aria-hidden="true">
        <circle cx="50" cy="50" r={radius} fill="none" strokeWidth="7" className="stroke-status-track" />
        <motion.circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          strokeWidth="7"
          strokeLinecap="round"
          className={STATUS_STROKE[status]}
          initial={{ pathLength: 0 }}
          animate={{ pathLength: score / 100 }}
          transition={{ duration: 1.4, ease: [0.16, 1, 0.3, 1] }}
        />
      </svg>
      {/* Hero figure: same sans as everything else, proportional digits. */}
      <div className="relative flex flex-col items-center leading-none">
        <span className="font-sans font-semibold text-ink" style={{ fontSize: size * 0.34 }}>
          <CountUp to={score} />
        </span>
        <span className="mt-1 text-sm text-muted">out of 100</span>
      </div>
    </div>
  );
}

/* ---------- The five areas: a meter list (name, bar, figure per row) ---------- */

export function AreaMeters({ categories }: { categories: AuditCategory[] }) {
  return (
    <ul className="flex flex-col gap-4">
      {categories.map((category, index) => {
        const status = statusForPercent(category.percent);
        return (
          <li
            key={category.key}
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 sm:grid-cols-[11rem_minmax(0,1fr)_3.5rem]"
            title={`${category.label}: ${category.points} of ${category.max_points} points`}
          >
            <span className="text-sm font-medium text-ink">{category.label}</span>
            <span className="text-right font-mono text-sm tabular-nums text-ink sm:order-last">
              {category.points}/{category.max_points}
            </span>
            <Tip
              className="col-span-2 sm:col-span-1"
              label={`${category.label}: ${category.points} of ${category.max_points} points (${category.percent}%)`}
            >
            <div
              className="h-2.5 overflow-hidden rounded-full bg-status-track transition-[height] duration-200 hover:h-3.5"
              role="meter"
              aria-label={category.label}
              aria-valuenow={category.points}
              aria-valuemin={0}
              aria-valuemax={category.max_points}
            >
              <motion.div
                className={`h-full rounded-full ${STATUS_FILL[status]}`}
                initial={{ width: 0 }}
                animate={{ width: `${category.percent}%` }}
                transition={{ duration: 0.9, delay: 0.15 + index * 0.08, ease: "easeOut" }}
              />
            </div>
            </Tip>
          </li>
        );
      })}
    </ul>
  );
}

/* ---------- Points per fix: ranked horizontal bars, one hue, largest first ---------- */

export function PointsChart({ issues }: { issues: AuditIssue[] }) {
  const ranked = [...issues].sort((a, b) => b.points - a.points);
  const max = Math.max(...ranked.map((i) => i.points), 1);
  return (
    <ul className="flex flex-col gap-3" aria-label="Points gained by fixing each issue">
      {ranked.map((issue, index) => (
        <li
          key={issue.id}
          className="grid grid-cols-1 gap-1.5 sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)] sm:items-center sm:gap-4"
          title={`${issue.title}: +${issue.points} points`}
        >
          <span className="truncate text-sm text-ink">{issue.title}</span>
          <div className="flex items-center gap-2">
            {/* Square at the baseline, 4px rounded data-end, max 24px thick. */}
            <motion.div
              className="h-3.5 rounded-r-[4px] bg-accent"
              initial={{ width: 0 }}
              animate={{ width: `${(issue.points / max) * 85}%` }}
              transition={{ duration: 0.8, delay: index * 0.06, ease: "easeOut" }}
            />
            <span className="shrink-0 text-sm font-semibold text-ink">+{issue.points}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}

/* ---------- Questions: a tall segmented bar (one whole, three parts) + legend ---------- */

const QUESTION_PARTS: { key: Question["status"]; label: string; status: "good" | "warning" | "critical" }[] = [
  { key: "answered", label: "Answered", status: "good" },
  { key: "partly", label: "Partly", status: "warning" },
  { key: "not_answered", label: "Not answered", status: "critical" },
];

export function QuestionsBar({ counts }: { counts: Record<Question["status"], number> }) {
  const total = QUESTION_PARTS.reduce((sum, part) => sum + (counts[part.key] ?? 0), 0) || 1;
  return (
    <div className="flex flex-col gap-3">
      {/* 2px surface gap between blocks; 28px tall; numbers inside only where they fit. */}
      <div className="flex h-7 w-full gap-[2px]" role="img" aria-label={QUESTION_PARTS.map((p) => `${p.label}: ${counts[p.key] ?? 0}`).join(", ")}>
        {QUESTION_PARTS.filter((part) => (counts[part.key] ?? 0) > 0).map((part) => {
          const share = (counts[part.key] / total) * 100;
          return (
            <div
              key={part.key}
              className={`flex items-center rounded-[4px] px-2 text-xs font-semibold ${STATUS_FILL[part.status]} ${ON_STATUS[part.status]}`}
              style={{ width: `${share}%` }}
              title={`${part.label}: ${counts[part.key]} of ${total}`}
            >
              {share >= 12 ? counts[part.key] : ""}
            </div>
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

/* ---------- Tooltip: shows on hover and on keyboard focus (never the only way to read a value) ---------- */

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
