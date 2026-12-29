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
import Link from "next/link";
import { type FormEvent, useState } from "react";

import { CountUp } from "@/components/CountUp";
import { LogoMark } from "@/components/Logo";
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
  locked = false,
  consentText = "",
  onUnlock,
}: {
  fixes: Fix[];
  issues: AuditIssue[];
  score: number;
  highlightId?: string | null;
  /** Fix code held back until an email unlocks it (step 5c). */
  locked?: boolean;
  consentText?: string;
  onUnlock?: (email: string, consent: boolean) => Promise<void>;
}) {
  const [done, setDone] = useState<Set<string>>(new Set());
  const [sentTo, setSentTo] = useState<string | null>(null); // the address the fixes went to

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
      <AnimatePresence mode="wait" initial={false}>
        {locked && sentTo ? (
          <SentPanel key="sent" email={sentTo} onAnother={() => setSentTo(null)} />
        ) : locked && onUnlock ? (
          <UnlockPanel
            key="locked"
            count={fixes.length}
            points={possible - score}
            consentText={consentText}
            onUnlock={async (email, consent) => {
              await onUnlock(email, consent);
              setSentTo(email);
            }}
          />
        ) : (
          <FixPackBanner
            key="unlocked"
            count={fixes.length}
            doneCount={done.size}
            score={score}
            projected={projected}
            possible={possible}
            allText={allText}
            anyAi={anyAi}
          />
        )}
      </AnimatePresence>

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
            locked={locked}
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
  locked,
}: {
  step: number;
  last: boolean;
  fix: Fix;
  points: number;
  severity: AuditIssue["severity"] | null;
  done: boolean;
  onToggle: () => void;
  highlighted: boolean;
  locked: boolean;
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
          {!locked && <DoneToggle done={done} onToggle={onToggle} />}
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

        {locked ? <LockedCode fix={fix} /> : <CodeWindow fix={fix} />}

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

/* ---------- locked: fixes are emailed (step 5c) ---------- */

function UnlockPanel({
  count,
  points,
  consentText,
  onUnlock,
}: {
  count: number;
  points: number;
  consentText: string;
  onUnlock: (email: string, consent: boolean) => Promise<void>;
}) {
  const [email, setEmail] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!agreed) {
      setError("Please tick the box to agree, then continue.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onUnlock(email.trim(), agreed); // on success this panel is replaced by "Sent!"
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong. Please try again.");
      setBusy(false);
    }
  }

  return (
    <motion.section
      id="unlock"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.97, transition: { duration: 0.25 } }}
      transition={{ duration: 0.45, ease: "easeOut" }}
      className="relative scroll-mt-24 overflow-hidden rounded-3xl bg-gradient-to-br from-[#ff8a57] via-[#d2461b] to-[#b8325a] p-[1.5px] shadow-[0_18px_50px_-20px_rgba(210,70,27,0.55)]"
    >
      <div className="glass relative grid gap-6 rounded-[calc(1.5rem-1.5px)] p-5 sm:p-7 md:grid-cols-[auto_minmax(0,1fr)] md:items-center">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -left-16 size-64 rounded-full bg-[radial-gradient(circle,rgba(125,235,208,0.22),transparent_65%)]"
        />
        {/* the robot, holding the fixes behind a little lock */}
        <div className="relative mx-auto hidden md:block" aria-hidden="true">
          <LogoMark size={104} className="h-auto w-[104px] animate-float drop-shadow-[0_14px_24px_rgba(200,67,26,0.35)]" />
          <span className="absolute -right-2 -bottom-1 grid size-10 place-items-center rounded-full bg-gradient-to-br from-[#2dd4bf] to-viz-earned text-white shadow-[0_6px_16px_-4px_rgba(13,148,136,0.8)] ring-4 ring-panel">
            <LockIcon className="size-5" />
          </span>
        </div>

        <div className="relative">
          <p className="text-xs font-bold tracking-[0.18em] text-accent uppercase">Your fix pack is ready</p>
          <h3 className="mt-1 text-2xl font-extrabold tracking-tight">
            {count} {count === 1 ? "fix" : "fixes"}, worth <span className="text-gradient">+{points} points</span>
          </h3>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">
            <strong className="text-ink">Why your email?</strong> Because these fixes are about <em>your</em> site, and they
            shouldn&apos;t be lying around on a public page for anyone with the link. So our robot hand-delivers them to your
            inbox instead. 🤖📬
          </p>
          <ul className="mt-3 grid gap-1.5 text-sm text-muted sm:grid-cols-3">
            {[
              ["Private", "only your inbox gets the code"],
              ["Yours to keep", "a PDF report and a private copy-ready link"],
              ["No spam", "we never sell your email, reply \u201cstop\u201d anytime"],
            ].map(([title, text]) => (
              <li key={title} className="flex items-start gap-2">
                <span className="mt-0.5 grid size-4 shrink-0 place-items-center rounded-full bg-viz-earned/15 text-[10px] font-bold text-viz-earned" aria-hidden="true">
                  ✓
                </span>
                <span>
                  <strong className="text-ink">{title}:</strong> {text}
                </span>
              </li>
            ))}
          </ul>

          <form onSubmit={submit} className="mt-4 flex flex-col gap-3" noValidate>
            <div className="flex flex-col gap-2 sm:flex-row">
              <label htmlFor="unlock-email" className="sr-only">
                Your email
              </label>
              <input
                id="unlock-email"
                type="email"
                inputMode="email"
                autoComplete="email"
                required
                placeholder="you@yourbusiness.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? "unlock-error" : undefined}
                className="min-w-0 flex-1 rounded-xl border border-line bg-bg/70 px-4 py-3 text-ink placeholder:text-muted/70 focus:border-accent focus:ring-4 focus:ring-accent/20 focus:outline-none"
              />
              <button
                type="submit"
                disabled={busy}
                className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#c8431a] to-[#b8325a] px-5 py-3 font-semibold text-white shadow-[0_10px_24px_-10px_rgba(200,67,26,0.8)] transition hover:-translate-y-0.5 disabled:translate-y-0 disabled:opacity-70"
              >
                {busy ? (
                  <span className="size-4 animate-spin rounded-full border-2 border-white border-t-transparent" aria-hidden="true" />
                ) : (
                  <MailIcon className="size-4" />
                )}
                {busy ? "Sending…" : "Email me my fixes"}
              </button>
            </div>
            <label className="flex cursor-pointer items-start gap-2.5 text-xs leading-relaxed text-muted">
              <input
                type="checkbox"
                checked={agreed}
                onChange={(event) => setAgreed(event.target.checked)}
                className="mt-0.5 size-4 shrink-0 cursor-pointer accent-[#c8431a]"
              />
              <span>
                {consentText}{" "}
                {/* New tab, so the visitor's report stays open. */}
                <Link href="/privacy" target="_blank" className="font-medium text-accent underline-offset-2 hover:underline">
                  Privacy policy
                </Link>
              </span>
            </label>
            <AnimatePresence>
              {error && (
                <motion.p
                  id="unlock-error"
                  role="alert"
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className="flex items-center gap-2 text-sm font-medium text-status-critical"
                >
                  {error}
                </motion.p>
              )}
            </AnimatePresence>
          </form>
        </div>
      </div>
    </motion.section>
  );
}

/** After the email has gone out: where to look, and a way to send it to another address. */
function SentPanel({ email, onAnother }: { email: string; onAnother: () => void }) {
  return (
    <motion.section
      id="unlock"
      role="status"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, transition: { duration: 0.2 } }}
      transition={{ duration: 0.45, ease: "easeOut" }}
      className="relative scroll-mt-24 overflow-hidden rounded-3xl bg-gradient-to-br from-[#2dd4bf] via-viz-earned to-[#0f766e] p-[1.5px]"
    >
      <div className="glass flex flex-col gap-4 rounded-[calc(1.5rem-1.5px)] p-5 sm:flex-row sm:items-center sm:p-7">
        <span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-viz-earned/15 text-viz-earned" aria-hidden="true">
          <MailIcon className="size-7" />
        </span>
        <div>
          <p className="text-xs font-bold tracking-[0.18em] text-viz-earned uppercase">Sent</p>
          <h3 className="mt-1 text-2xl font-extrabold tracking-tight">On its way to your inbox 📬</h3>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-muted">
            Our robot just sent your fixes to <strong className="break-all text-ink">{email}</strong>: a private link with
            copy-ready code and a PDF report. It usually lands within a minute. Not there? Peek in your spam or promotions
            folder for <strong className="text-ink">hello@readmysite.in</strong>. New senders sometimes get shy.
          </p>
          <button
            type="button"
            onClick={onAnother}
            className="mt-3 text-sm font-semibold text-accent underline-offset-4 hover:underline"
          >
            Send to a different email
          </button>
        </div>
      </div>
    </motion.section>
  );
}

function MailIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="5" width="18" height="14" rx="2.5" />
      <path d="m4 7 8 6 8-6" />
    </svg>
  );
}

// Grey bars of different lengths stand in for the code: nothing real to un-blur.
const FAKE_LINE_WIDTHS = [62, 44, 81, 37, 70, 55, 88, 46];

function LockedCode({ fix }: { fix: Fix }) {
  const total = fix.lines ?? 6;
  const shown = Math.max(3, Math.min(total, FAKE_LINE_WIDTHS.length));

  function goToUnlock() {
    document.getElementById("unlock")?.scrollIntoView({ behavior: "smooth", block: "start" });
    setTimeout(() => document.getElementById("unlock-email")?.focus({ preventScroll: true }), 450);
  }

  return (
    <div className="mt-4 overflow-hidden rounded-xl bg-code-bg shadow-[0_14px_40px_-18px_rgba(0,0,0,0.6)] ring-1 ring-white/10">
      <div className="flex items-center gap-3 border-b border-white/10 bg-white/[0.04] px-4 py-2">
        <span className="flex gap-1.5" aria-hidden="true">
          <span className="size-2.5 rounded-full bg-[#ff5f57]" />
          <span className="size-2.5 rounded-full bg-[#febc2e]" />
          <span className="size-2.5 rounded-full bg-[#28c840]" />
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-md bg-white/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#e3eaf2]">
          <LockIcon className="size-3" /> Locked
        </span>
        <span className="text-[11px] text-[#8b9bb4]">
          {total} {total === 1 ? "line" : "lines"}
        </span>
      </div>
      <div className="relative">
        <div className="flex flex-col gap-3 px-4 py-4 blur-[1.5px]" aria-hidden="true">
          {FAKE_LINE_WIDTHS.slice(0, shown).map((width, i) => (
            <div key={i} className="flex items-center gap-4">
              <span className="w-3 text-right font-mono text-[0.8rem] text-[#5b6b82]">{i + 1}</span>
              <span
                className={`h-2.5 rounded-full ${i % 3 === 0 ? "bg-[#ff9e7a]/35" : i % 3 === 1 ? "bg-[#7DEBD0]/30" : "bg-white/20"}`}
                style={{ width: `${width}%`, marginLeft: i % 4 === 1 || i % 4 === 2 ? "1.25rem" : 0 }}
              />
            </div>
          ))}
        </div>
        <div className="absolute inset-0 grid place-items-center bg-gradient-to-b from-code-bg/10 via-code-bg/50 to-code-bg/80">
          <button
            type="button"
            onClick={goToUnlock}
            className="inline-flex items-center gap-2 rounded-full bg-white/10 px-4 py-2 text-sm font-semibold text-white ring-1 ring-white/20 backdrop-blur-sm transition hover:bg-white/20"
          >
            <MailIcon className="size-4" /> Get it by email
          </button>
        </div>
      </div>
    </div>
  );
}

function LockIcon({ className = "", open = false }: { className?: string; open?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="4.5" y="10.5" width="15" height="10" rx="2.5" />
      <path d={open ? "M8 10.5V7.5a4 4 0 0 1 7.6-1.7" : "M8 10.5V7.5a4 4 0 0 1 8 0v3"} />
    </svg>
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
  person_schema: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z M4.5 20a7.5 7.5 0 0 1 15 0",
  profile_links: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1 M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1",
  contact: "M4 6h16v12H4z M4 7l8 6 8-6",
  sections: "M4 5h16 M4 10h16 M4 15h10 M4 20h7",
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
