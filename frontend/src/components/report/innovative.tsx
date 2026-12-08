"use client";

/**
 * Two charts made for AnswerReady:
 *
 * PointsGrid ("Your 100 points"): 100 squares, one per point. Earned points are filled teal;
 * missing points are hollow, grouped by issue. Hover/focus an issue and its squares light up
 * orange while everything else steps back ("emphasis"). Filled vs hollow is a shape
 * difference, so it works without colour; teal + orange are a validated pair.
 * Works because the score rules guarantee: earned + all issue points = exactly 100.
 *
 * BotMap ("AI access map"): the robot in the middle, AI bots on three rings (search,
 * training, user). Lines draw out to each bot: solid when allowed, broken when blocked,
 * with a ✓ / ✕ on every node (never colour alone). The full list stays below as the table view.
 */

import { motion, useInView } from "motion/react";
import { useRef, useState } from "react";

import { logoSvgString } from "@/components/Logo";
import type { AuditIssue, Crawler } from "@/lib/api";

import { SEVERITY_STATUS, StatusIcon } from "./status";

const SEVERITY_ORDER = { critical: 0, high: 1, medium: 2 };

/* ---------- Your 100 points ---------- */

export function PointsGrid({
  score,
  issues,
  onSelect,
}: {
  score: number;
  issues: AuditIssue[];
  onSelect?: (issueId: string) => void;
}) {
  const grid = useRef<HTMLDivElement>(null);
  const inView = useInView(grid, { once: true, margin: "-60px" });
  const [active, setActive] = useState<string | null>(null);

  const groups = [...issues].sort((a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity] || b.points - a.points);
  const cells: string[] = Array.from({ length: Math.max(0, Math.min(100, score)) }, () => "earned");
  for (const issue of groups) for (let i = 0; i < issue.points && cells.length < 100; i++) cells.push(issue.id);
  while (cells.length < 100) cells.push("earned"); // safety net; the score rules make this unreachable

  const summary = `${score} of 100 points earned. Missing: ${groups.map((g) => `${g.title} ${g.points}`).join(", ")}.`;

  return (
    <div className="grid items-start gap-6 md:grid-cols-[minmax(0,19rem)_minmax(0,1fr)]">
      <div ref={grid} role="img" aria-label={summary} className="grid grid-cols-10 gap-[5px]" onMouseLeave={() => setActive(null)}>
        {cells.map((group, index) => {
          const earned = group === "earned";
          const lit = active !== null && group === active;
          const dim = active !== null && group !== active;
          return (
            <motion.div
              key={index}
              onMouseEnter={() => setActive(earned ? "earned" : group)}
              className={`aspect-square rounded-[5px] transition-[opacity,background-color,box-shadow,border-color] duration-200 ${
                earned
                  ? "bg-gradient-to-br from-[#2dd4bf] to-viz-earned shadow-[0_3px_8px_-3px_rgba(13,148,136,0.7)]"
                  : lit
                    ? "border-2 border-viz-focus bg-viz-focus shadow-[0_0_12px_0_rgba(234,88,12,0.6)]"
                    : "border-2 border-muted/35 bg-transparent"
              } ${dim ? "opacity-25" : "opacity-100"}`}
              initial={{ scale: 0, opacity: 0 }}
              animate={inView ? { scale: 1, opacity: dim ? 0.25 : 1 } : {}}
              transition={{ duration: 0.25, delay: inView && active === null ? index * 0.009 : 0, ease: "backOut" }}
            />
          );
        })}
      </div>

      {/* Legend = the table view: every number written out; hover or focus to highlight */}
      <ul className="flex flex-col gap-2 text-sm" onMouseLeave={() => setActive(null)}>
        <li
          className={`flex items-center gap-3 rounded-xl border px-3 py-2.5 transition ${active === "earned" ? "border-viz-earned bg-viz-earned/10" : "border-line"}`}
          onMouseEnter={() => setActive("earned")}
        >
          <span className="size-4 shrink-0 rounded-[4px] bg-gradient-to-br from-[#2dd4bf] to-viz-earned" aria-hidden="true" />
          <span className="flex-1 font-semibold text-ink">Points you have</span>
          <span className="font-mono font-bold text-ink">{score}</span>
        </li>
        {groups.map((issue) => (
          <li key={issue.id}>
            <button
              type="button"
              onMouseEnter={() => setActive(issue.id)}
              onFocus={() => setActive(issue.id)}
              onBlur={() => setActive(null)}
              onClick={() => onSelect?.(issue.id)}
              className={`flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition ${
                active === issue.id ? "border-viz-focus bg-viz-focus/10" : "border-line hover:border-viz-focus/50"
              }`}
            >
              <span className={`size-4 shrink-0 rounded-[4px] border-2 ${active === issue.id ? "border-viz-focus bg-viz-focus" : "border-muted/50"}`} aria-hidden="true" />
              <StatusIcon status={SEVERITY_STATUS[issue.severity]} size={15} />
              <span className="min-w-0 flex-1 leading-snug text-ink">{issue.title}</span>
              <span className="shrink-0 font-mono font-bold text-ok">+{issue.points}</span>
            </button>
          </li>
        ))}
        {onSelect && <li className="px-1 pt-1 text-xs text-muted">Each square is one point. Click an issue to see its fix.</li>}
      </ul>
    </div>
  );
}

/* ---------- AI access map ---------- */

const RINGS: { group: Crawler["group"]; radius: number; label: string }[] = [
  { group: "search", radius: 72, label: "Search" },
  { group: "training", radius: 118, label: "Training" },
  { group: "user", radius: 158, label: "User" },
];

// Directions in degrees (0 = right, 90 = down), 11 slots 30 apart with the bottom left free.
// Inner (search) bots sit at the sides so their sideways labels never cross an outer line;
// outer bots take the top and bottom, where nothing lies beyond them.
const ANGLES: Record<Crawler["group"], number[]> = {
  search: [180, 0, 150, 30, 210],
  training: [240, 300, 330],
  user: [270, 120, 60],
};

export function BotMap({ crawlers }: { crawlers: Crawler[] }) {
  const svg = useRef<SVGSVGElement>(null);
  const inView = useInView(svg, { once: true, margin: "-60px" });
  const logo = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(logoSvgString())}`;
  let order = 0;

  return (
    <div className="flex flex-col items-center gap-4">
      <svg ref={svg} viewBox="-255 -200 510 400" className="w-full max-w-[36rem]" role="img" aria-label={crawlers.map((c) => `${c.bot}: ${c.allowed ? "allowed" : "blocked"}`).join(", ")}>
        {/* faint rings + labels */}
        {RINGS.map((ring) => (
          <g key={ring.group}>
            <circle r={ring.radius} fill="none" strokeWidth="1" className="stroke-line" />
            <text y={ring.radius + 14} textAnchor="middle" className="fill-muted text-[10px] font-semibold uppercase tracking-wider">
              {ring.label}
            </text>
          </g>
        ))}
        {/* glowing centre with the robot */}
        <circle r="34" className="fill-accent/15" />
        <circle r="26" className="fill-panel stroke-accent/40" strokeWidth="1.5" />
        <image href={logo} x="-20" y="-20" width="40" height="40" />

        {RINGS.map((ring) => {
          const bots = crawlers.filter((c) => c.group === ring.group);
          return bots.map((bot, i) => {
            // Every bot gets its own direction, 30 deg apart, with the rings taking turns so
            // no line ever runs through another bot. The bottom stays free for the ring labels.
            const deg = ANGLES[ring.group][i] ?? (i / bots.length) * 360;
            const angle = deg * (Math.PI / 180);
            const x = Math.cos(angle) * ring.radius;
            const y = Math.sin(angle) * ring.radius;
            const start = { x: Math.cos(angle) * 34, y: Math.sin(angle) * 34 };
            const n = order++;
            const colour = bot.allowed ? "#0aac23" : "#dc3c3d";
            const right = x >= 0;
            return (
              <g key={bot.bot}>
                <motion.line
                  x1={start.x}
                  y1={start.y}
                  x2={x}
                  y2={y}
                  stroke={colour}
                  strokeWidth={bot.allowed ? 2 : 1.6}
                  strokeDasharray={bot.allowed ? undefined : "4 5"}
                  strokeLinecap="round"
                  initial={{ pathLength: 0, opacity: 0 }}
                  animate={inView ? { pathLength: 1, opacity: bot.allowed ? 0.75 : 0.6 } : {}}
                  transition={{ duration: 0.6, delay: 0.2 + n * 0.08, ease: "easeOut" }}
                />
                {bot.allowed && inView && (
                  <motion.circle
                    cx={x}
                    cy={y}
                    r="10"
                    fill="none"
                    stroke={colour}
                    strokeWidth="2"
                    initial={{ scale: 1, opacity: 0.5 }}
                    animate={{ scale: 2, opacity: 0 }}
                    transition={{ duration: 2.2, repeat: Infinity, delay: 1 + n * 0.15, ease: "easeOut" }}
                    style={{ transformOrigin: `${x}px ${y}px`, transformBox: "fill-box" }}
                  />
                )}
                <motion.g
                  initial={{ scale: 0, opacity: 0 }}
                  animate={inView ? { scale: 1, opacity: 1 } : {}}
                  transition={{ duration: 0.35, delay: 0.55 + n * 0.08, ease: "backOut" }}
                  style={{ transformOrigin: `${x}px ${y}px`, transformBox: "fill-box" }}
                >
                  <circle cx={x} cy={y} r="11" fill={colour} />
                  <path
                    d={bot.allowed ? `M${x - 4.5} ${y + 0.5}l3 3 6-6.5` : `M${x - 4} ${y - 4}l8 8M${x + 4} ${y - 4}l-8 8`}
                    fill="none"
                    stroke="#fff"
                    strokeWidth="2.4"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <text
                    x={x + (right ? 16 : -16)}
                    y={y + 4}
                    textAnchor={right ? "start" : "end"}
                    className="fill-ink text-[10.5px] font-semibold"
                  >
                    {bot.bot}
                  </text>
                </motion.g>
              </g>
            );
          });
        })}
      </svg>
      <div className="flex flex-wrap justify-center gap-x-6 gap-y-1 text-sm text-muted">
        <span className="inline-flex items-center gap-2">
          <StatusIcon status="good" size={15} /> Allowed <span className="inline-block h-0.5 w-6 bg-status-good" aria-hidden="true" />
        </span>
        <span className="inline-flex items-center gap-2">
          <StatusIcon status="critical" size={15} /> Blocked{" "}
          <span className="inline-block h-0.5 w-6 bg-[repeating-linear-gradient(90deg,#dc3c3d_0_4px,transparent_4px_8px)]" aria-hidden="true" />
        </span>
      </div>
    </div>
  );
}
