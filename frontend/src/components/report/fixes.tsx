"use client";

/**
 * The Fixes tab: a "fix pack" the visitor works through step by step.
 *
 * - Banner: how many fixes, the points they are worth, "Copy all", and a score-climb bar that rises
 *   as fixes are ticked "done" (an estimate: the real score changes after the fixes are live and
 *   the site is checked again, and the banner says so).
 * - Steps: numbered, joined by a line, ordered by points (same order as "Biggest wins").
 * - Each fix: icon, points, severity, "where to paste" box, and an editor-style code window with
 *   line numbers, light syntax colours, glowing [placeholders] and a fold for long code.
 */

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { CountUp } from "@/components/CountUp";
import type { AuditIssue, Fix } from "@/lib/api";

import { SEVERITY_STATUS, StatusBadge } from "./status";

const SEVERITY_ORDER = { critical: 0, high: 1, medium: 2 };
const FOLD_AFTER = 14; // lines shown before "Show all"

/* ---------- the tab ---------- */

export function FixesTab({
  fixes,
  issues,
  score,
  highlightId,
}: {
  fixes: Fix[];
  issues: AuditIssue[];
  score: number;
  highlightId?: string | null;
}) {
  const [done, setDone] = useState<Set<string>>(new Set());

  if (!fixes.length) {
    return (
      <p className="rounded-2xl border border-dashed border-line bg-panel/60 p-6 text-center text-muted">No fixes needed.</p>
    );
  }

  const issueById = new Map(issues.map((issue) => [issue.id, issue]));
  const pointsOf = (fix: Fix) => fix.issue_ids.reduce((sum, id) => sum + (issueById.get(id)?.points ?? 0), 0);
  const ordered = fixes
    .map((fix, index) => ({ fix, index, points: pointsOf(fix) }))
    .sort((a, b) => b.points - a.points || a.index - b.index);

  // Count each issue once, even if two fixes touch it.
  const gain = (only?: Set<string>) => {
    const covered = new Set(fixes.filter((f) => !only || only.has(f.id)).flatMap((f) => f.issue_ids));
    return [...covered].reduce((sum, id) => sum + (issueById.get(id)?.points ?? 0), 0);
  };
  const possible = Math.min(100, score + gain());
  const projected = Math.min(100, score + gain(done));
  const allText = ordered.map(({ fix }) => `### ${fix.title}\n${fix.where}\n\n${fix.code}`).join("\n\n");
  const anyAi = fixes.some((f) => f.written_by === "ai");

  function toggle(id: string) {
    setDone((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <FixPackBanner
        count={fixes.length}
        doneCount={done.size}
        score={score}
        projected={projected}
        possible={possible}
        allText={allText}
        anyAi={anyAi}
      />

      <ol className="relative flex flex-col gap-5">
        {ordered.map(({ fix, points }, i) => (
          <FixStep
            key={fix.id}
            step={i + 1}
            last={i === ordered.length - 1}
            fix={fix}
            points={points}
            severity={worstSeverity(fix, issueById)}
            done={done.has(fix.id)}
            onToggle={() => toggle(fix.id)}
            highlighted={highlightId === fix.id}
          />
        ))}
      </ol>
    </div>
  );
}

/* ---------- banner with the score climb ---------- */

function FixPackBanner({
  count,
  doneCount,
  score,
  projected,
  possible,
  allText,
  anyAi,
}: {
  count: number;
  doneCount: number;
  score: number;
  projected: number;
  possible: number;
  allText: string;
  anyAi: boolean;
}) {
  const allDone = doneCount === count;
  return (
    <motion.section
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: "easeOut" }}
      className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#ff8a57] via-[#d2461b] to-[#b8325a] p-[1.5px] shadow-[0_18px_50px_-20px_rgba(210,70,27,0.55)]"
    >
      <div className="glass relative flex flex-col gap-6 rounded-[calc(1.5rem-1.5px)] p-5 sm:p-7">
        {/* soft glow in the corner */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-16 size-64 rounded-full bg-[radial-gradient(circle,rgba(255,122,74,0.28),transparent_65%)]"
        />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-xl">
            <p className="text-xs font-bold tracking-[0.18em] text-accent uppercase">Your fix pack</p>
            <h3 className="mt-1 text-2xl font-extrabold tracking-tight">
              {count} {count === 1 ? "fix" : "fixes"}, worth{" "}
              <span className="text-gradient">+{possible - score} points</span>
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              Ready to paste. Fill in anything in{" "}
              <mark className="rounded bg-[#ff7a4a]/20 px-1 font-mono text-[0.8em] text-ink ring-1 ring-[#ff7a4a]/40">
                [brackets]
              </mark>
              : those are facts we couldn&apos;t find on your site, so we never made them up.
              {anyAi && " Fixes marked “AI draft” were written by AI from your site’s text: check every fact first."}
            </p>
          </div>
          <CopyButton text={allText} label="Copy all fixes" variant="primary" />
        </div>

        {/* Score climb: earned (teal) + ticked fixes (orange) + still possible (dashed) */}
        <div className="relative">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <p className="text-sm font-semibold text-ink">
              Tick fixes as you publish them
              <span className="ml-2 font-normal text-muted">
                {doneCount} of {count} done
              </span>
            </p>
            <p className="flex items-baseline gap-2 font-mono">
              <span className="text-lg text-muted">{score}</span>
              <span className="text-muted" aria-hidden="true">
                →
              </span>
              <span className="text-3xl font-extrabold text-ink">
                <CountUp to={projected} duration={0.9} />
              </span>
              <span className="text-sm text-muted">/ 100</span>
            </p>
          </div>
          <div
            role="img"
            aria-label={`Score now ${score}. With the ticked fixes live: about ${projected}. With every fix live: about ${possible}.`}
            className="relative mt-3 h-5 overflow-hidden rounded-full bg-status-track"
          >
            <div
              className="absolute inset-y-0 left-0 rounded-full border-2 border-dashed border-viz-focus/50"
              style={{ width: `${possible}%` }}
            />
            <motion.div
              className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-[#fb923c] to-viz-focus shadow-[0_0_16px_rgba(234,88,12,0.55)]"
              initial={{ width: `${score}%` }}
              animate={{ width: `${projected}%` }}
              transition={{ type: "spring", stiffness: 120, damping: 18 }}
            />
            <motion.div
              className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-[#2dd4bf] to-viz-earned"
              initial={{ width: 0 }}
              animate={{ width: `${score}%` }}
              transition={{ duration: 1, ease: [0.16, 1, 0.3, 1] }}
            />
          </div>
          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
            <Key className="bg-gradient-to-r from-[#2dd4bf] to-viz-earned">Your score now</Key>
            <Key className="bg-gradient-to-r from-[#fb923c] to-viz-focus">Ticked fixes</Key>
            <Key className="border-2 border-dashed border-viz-focus/60">All fixes</Key>
          </div>
          <AnimatePresence>
            {allDone && (
              <motion.p
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                className="mt-3 rounded-xl bg-ok-soft px-3 py-2 text-sm font-medium text-ok"
              >
                All done! Once the fixes are live on your site, run a new check to see your real new score.
              </motion.p>
            )}
          </AnimatePresence>
        </div>
      </div>
    </motion.section>
  );
}

function Key({ className, children }: { className: string; children: React.ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`inline-block h-2.5 w-5 rounded-full ${className}`} aria-hidden="true" />
      {children}
    </span>
  );
}

/* ---------- one step ---------- */

function FixStep({
  step,
  last,
  fix,
  points,
  severity,
  done,
  onToggle,
  highlighted,
}: {
  step: number;
  last: boolean;
  fix: Fix;
  points: number;
  severity: AuditIssue["severity"] | null;
  done: boolean;
  onToggle: () => void;
  highlighted: boolean;
}) {
  return (
    <motion.li
      id={`fix-${fix.id}`}
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: Math.min(step, 8) * 0.07, ease: "easeOut" }}
      className="relative flex scroll-mt-24 gap-3 sm:gap-5"
    >
      {/* the path: numbered dot + line to the next step */}
      <div className="relative flex shrink-0 flex-col items-center" aria-hidden="true">
        <motion.div
          className={`relative z-10 grid size-9 place-items-center rounded-full text-sm font-extrabold text-white sm:size-11 sm:text-base ${
            done
              ? "bg-gradient-to-br from-[#2dd4bf] to-viz-earned shadow-[0_6px_18px_-6px_rgba(13,148,136,0.8)]"
              : "bg-gradient-to-br from-[#ff8a57] to-[#d2461b] shadow-[0_6px_18px_-6px_rgba(210,70,27,0.8)]"
          }`}
          animate={done ? { scale: [1, 1.18, 1] } : { scale: 1 }}
          transition={{ duration: 0.35 }}
        >
          {done ? "✓" : step}
        </motion.div>
        {!last && (
          <div className="relative -mb-5 w-0.5 flex-1 overflow-hidden bg-line">
            <motion.div
              className="absolute inset-x-0 top-0 bg-viz-earned"
              animate={{ height: done ? "100%" : "0%" }}
              transition={{ duration: 0.5, ease: "easeOut" }}
            />
          </div>
        )}
      </div>

      <article
        className={`glass min-w-0 flex-1 rounded-2xl p-4 transition-[box-shadow,opacity] duration-500 sm:p-6 ${
          highlighted ? "shadow-[0_0_0_2px_var(--color-accent),0_0_0_8px_rgba(255,122,74,0.18)]" : ""
        } ${done ? "opacity-80" : ""}`}
      >
        {/* header */}
        <div className="flex flex-wrap items-start gap-3 sm:gap-4">
          <span className="hidden size-11 shrink-0 place-items-center rounded-xl bg-accent-soft text-accent sm:grid">
            <FixIcon id={fix.id} />
          </span>
          <div className="min-w-0 flex-1">
            <h3 className={`text-lg leading-snug font-bold ${done ? "text-muted line-through decoration-2" : ""}`}>{fix.title}</h3>
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              {points > 0 && (
                <span className="rounded-full bg-ok-soft px-2.5 py-0.5 font-mono text-xs font-bold whitespace-nowrap text-ok">+{points} points</span>
              )}
              {severity && <StatusBadge status={SEVERITY_STATUS[severity]} label={capitalise(severity)} />}
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${
                  fix.written_by === "ai" ? "bg-[#7DEBD0]/20 text-[#0f766e] dark:text-[#7DEBD0]" : "border border-line text-muted"
                }`}
              >
                {fix.written_by === "ai" ? "✦ AI draft" : "Written by rules"}
              </span>
            </div>
          </div>
          <DoneToggle done={done} onToggle={onToggle} />
        </div>

        {/* where to paste */}
        <div className="mt-4 flex gap-3 rounded-xl border border-accent/25 bg-accent-soft/60 px-4 py-3">
          <svg viewBox="0 0 24 24" className="mt-0.5 size-4 shrink-0 text-accent" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21Z" />
            <circle cx="12" cy="9.5" r="2.5" />
          </svg>
          <p className="text-sm leading-relaxed text-ink">
            <span className="font-semibold">Where to paste it: </span>
            {fix.where}
          </p>
        </div>

        <CodeWindow fix={fix} />

        {fix.placeholders.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <span className="font-semibold text-muted">Fill in:</span>
            {fix.placeholders.map((p) => (
              <span key={p} className="rounded-md border border-dashed border-[#ff7a4a]/60 bg-[#ff7a4a]/10 px-2 py-0.5 font-mono text-ink">
                {p.slice(1, -1)}
              </span>
            ))}
          </div>
        )}
      </article>
    </motion.li>
  );
}

function DoneToggle({ done, onToggle }: { done: boolean; onToggle: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={done}
      onClick={onToggle}
      className={`inline-flex shrink-0 basis-full items-center justify-center gap-2 rounded-full border px-3 py-1.5 text-sm font-semibold transition sm:basis-auto ${
        done ? "border-viz-earned bg-viz-earned/15 text-ink" : "border-line text-muted hover:border-viz-earned hover:text-ink"
      }`}
    >
      <span
        className={`grid size-4 place-items-center rounded-[5px] border-2 text-[10px] leading-none text-white transition ${
          done ? "border-viz-earned bg-viz-earned" : "border-muted/60"
        }`}
        aria-hidden="true"
      >
        {done && "✓"}
      </span>
      {done ? "Done" : "Mark as done"}
    </button>
  );
}

/* ---------- editor-style code window ---------- */

type Kind = "html" | "json" | "md" | "robots" | "text";

function languageOf(fix: Fix): { label: string; kind: Kind } {
  const code = fix.code.trimStart();
  if (fix.id === "llms") return { label: "llms.txt", kind: "md" };
  if (fix.id === "robots" || /^user-agent:/i.test(code)) return { label: "robots.txt", kind: "robots" };
  if (code.startsWith("<")) return { label: "HTML", kind: "html" };
  if (code.startsWith("{") || code.startsWith("[{")) return { label: "JSON-LD", kind: "json" };
  return { label: "Text", kind: "text" };
}

function CodeWindow({ fix }: { fix: Fix }) {
  const [open, setOpen] = useState(false);
  const { label, kind } = languageOf(fix);
  const lines = fix.code.replace(/\n+$/, "").split("\n");
  const foldable = lines.length > FOLD_AFTER;
  const shown = foldable && !open ? lines.slice(0, FOLD_AFTER) : lines;
  const digits = String(lines.length).length;
  const prose = kind === "text"; // the answer paragraph reads better in the normal font

  return (
    <div className="mt-4 overflow-hidden rounded-xl bg-code-bg shadow-[0_14px_40px_-18px_rgba(0,0,0,0.6)] ring-1 ring-white/10">
      {/* title bar */}
      <div className="flex items-center gap-3 border-b border-white/10 bg-white/[0.04] px-4 py-2">
        <span className="flex gap-1.5" aria-hidden="true">
          <span className="size-2.5 rounded-full bg-[#ff5f57]" />
          <span className="size-2.5 rounded-full bg-[#febc2e]" />
          <span className="size-2.5 rounded-full bg-[#28c840]" />
        </span>
        <span className="rounded-md bg-white/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#e3eaf2]">{label}</span>
        <span className="hidden text-[11px] text-[#8b9bb4] sm:inline">
          {lines.length} {lines.length === 1 ? "line" : "lines"}
        </span>
        <span className="ml-auto">
          <CopyButton text={fix.code} variant="dark" />
        </span>
      </div>

      {/* code */}
      <div className="relative">
        <pre className={`overflow-x-auto py-3 leading-relaxed text-code-fg [font-variant-ligatures:none] ${prose ? "font-sans text-[0.95rem]" : "font-mono text-[0.8rem]"}`}>
          <code className="block [font-family:inherit]">
            {shown.map((line, i) => (
              <span key={i} className="flex px-4 hover:bg-white/[0.03]">
                <span
                  className="mr-4 shrink-0 text-right text-[#5b6b82] select-none"
                  style={{ width: `${digits}ch` }}
                  aria-hidden="true"
                >
                  {i + 1}
                </span>
                <span className="min-w-0 flex-1 whitespace-pre-wrap break-words">{highlight(line, kind) || " "}</span>
              </span>
            ))}
          </code>
        </pre>
        {foldable && !open && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-code-bg to-transparent" aria-hidden="true" />
        )}
      </div>
      {foldable && (
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className="flex w-full items-center justify-center gap-2 border-t border-white/10 py-2 text-xs font-semibold text-[#7DEBD0] transition hover:bg-white/[0.04]"
        >
          {open ? "Show less" : `Show all ${lines.length} lines`}
          <span className={`transition-transform ${open ? "rotate-180" : ""}`} aria-hidden="true">
            ▾
          </span>
        </button>
      )}
    </div>
  );
}

/* ---------- light syntax colours (on the dark code background) ---------- */

// "[your phone number]" is a placeholder; "[Prices](https://...)" is a Markdown link.
const PH = String.raw`\[[^[\]\n]{2,80}\](?!\()`;
const PLACEHOLDER = new RegExp(`(${PH})`, "g");

const TOKENS: Record<Kind, RegExp> = {
  json: new RegExp(String.raw`(?<ph>${PH})|(?<com><!--.*?(?:-->|$))|(?<tag><\/?[A-Za-z][^>]*>)|(?<key>"(?:[^"\\]|\\.)*"(?=\s*:))|(?<str>"(?:[^"\\]|\\.)*")`, "g"),
  html: new RegExp(String.raw`(?<ph>${PH})|(?<com><!--.*?(?:-->|$))|(?<tag><\/?[A-Za-z][^>]*>)|(?<key>"(?:[^"\\]|\\.)*"(?=\s*:))|(?<str>"(?:[^"\\]|\\.)*")`, "g"),
  robots: new RegExp(String.raw`(?<ph>${PH})|(?<com>#.*)|(?<kw>\b(?:User-agent|Allow|Disallow|Sitemap|Crawl-delay)\b)`, "gi"),
  md: new RegExp(String.raw`(?<head>^#.*)|(?<link>\[[^\]\n]+\]\([^)\n]+\))|(?<ph>${PH})|(?<kw>^\s*[-*] )`, "g"),
  text: new RegExp(`(?<ph>${PH})`, "g"),
};

const TOKEN_CLASS: Record<string, string> = {
  tag: "text-[#ff9e7a]",
  key: "text-[#7DEBD0]",
  str: "text-[#ffd8a8]",
  com: "text-[#8b9bb4] italic",
  kw: "font-semibold text-[#7DEBD0]",
  head: "font-bold text-white",
  link: "text-[#93c5fd]",
};

function highlight(line: string, kind: Kind): React.ReactNode[] {
  const out: React.ReactNode[] = [];
  let last = 0;
  for (const match of line.matchAll(TOKENS[kind])) {
    const start = match.index ?? 0;
    if (start > last) out.push(line.slice(last, start));
    const [type] = Object.entries(match.groups ?? {}).find(([, value]) => value !== undefined) ?? ["plain"];
    out.push(
      type === "ph" ? (
        <Placeholder key={start} text={match[0]} />
      ) : (
        <span key={start} className={TOKEN_CLASS[type]}>
          {withPlaceholders(match[0])}
        </span>
      ),
    );
    last = start + match[0].length;
  }
  if (last < line.length) out.push(line.slice(last));
  return out;
}

/** Keeps [placeholders] glowing even inside a coloured string, tag or heading. */
function withPlaceholders(text: string): React.ReactNode[] {
  return text.split(PLACEHOLDER).map((part, i) => (i % 2 === 1 ? <Placeholder key={i} text={part} /> : part));
}

function Placeholder({ text }: { text: string }) {
  return (
    <mark className="rounded bg-[#ff7a4a]/25 px-0.5 font-semibold text-[#ffb08f] ring-1 ring-[#ff7a4a]/50">{text}</mark>
  );
}

/* ---------- copy button ---------- */

export function CopyButton({
  text,
  label = "Copy",
  variant = "plain",
}: {
  text: string;
  label?: string;
  variant?: "plain" | "dark" | "primary";
}) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt("Copy this text:", text); // clipboard blocked: let the visitor copy by hand
    }
  }
  const style = {
    plain: "rounded-lg border border-line bg-bg px-3 py-1.5 text-sm text-ink hover:border-accent hover:text-accent",
    dark: "rounded-md bg-white/10 px-2.5 py-1 text-xs text-[#e3eaf2] hover:bg-white/20",
    primary:
      "rounded-xl bg-gradient-to-r from-[#c8431a] to-[#b8325a] px-4 py-2.5 text-sm text-white shadow-[0_10px_24px_-10px_rgba(200,67,26,0.8)] hover:-translate-y-0.5 hover:shadow-[0_14px_28px_-10px_rgba(200,67,26,0.9)]",
  }[variant];
  return (
    <button type="button" onClick={copy} className={`relative inline-flex shrink-0 items-center gap-1.5 font-semibold transition ${style}`}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.span
          key={copied ? "done" : "copy"}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={{ duration: 0.15 }}
          className="inline-flex items-center gap-1.5"
        >
          {copied ? (
            <>
              <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="m5 12.5 4.5 4.5L19 7.5" />
              </svg>
              Copied
            </>
          ) : (
            <>
              <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="9" y="9" width="11" height="11" rx="2.5" />
                <path d="M15 9V6.5A2.5 2.5 0 0 0 12.5 4h-6A2.5 2.5 0 0 0 4 6.5v6A2.5 2.5 0 0 0 6.5 15H9" />
              </svg>
              {label}
            </>
          )}
        </motion.span>
      </AnimatePresence>
    </button>
  );
}

/* ---------- small helpers ---------- */

const ICONS: Record<string, string> = {
  faq_schema: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z M9.6 9.6a2.4 2.4 0 1 1 3.4 2.2c-.6.3-1 .8-1 1.5v.2 M12 16.3v.2",
  answer: "M4 6h16 M4 10h16 M4 14h10 M4 18h7",
  business_schema: "M4 10v10h16V10 M3 10l2-6h14l2 6 M3 10h18 M9.5 20v-5.5h5V20",
  llms: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5 M9 13h6 M9 17h4",
  robots: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z M9 12l2 2 4-4",
  noindex: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z",
  titles: "M6 4v16 M18 4v16 M6 12h12",
};
const WRENCH = "M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z";

function FixIcon({ id }: { id: string }) {
  return (
    <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={ICONS[id] ?? WRENCH} />
    </svg>
  );
}

function worstSeverity(fix: Fix, issueById: Map<string, AuditIssue>): AuditIssue["severity"] | null {
  const found = fix.issue_ids.map((id) => issueById.get(id)?.severity).filter((s): s is AuditIssue["severity"] => !!s);
  return found.sort((a, b) => SEVERITY_ORDER[a] - SEVERITY_ORDER[b])[0] ?? null;
}

function capitalise(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}
