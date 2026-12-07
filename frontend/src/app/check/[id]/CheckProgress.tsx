"use client";

import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { CountUp } from "@/components/CountUp";
import { ScanningRobot } from "@/components/ScanningRobot";
import { ApiError, getAudit, type Job, type JobStep } from "@/lib/api";

const POLL_EVERY_MS = 1000;
const MAX_NETWORK_FAILURES = 5; // then show "can't reach AnswerReady"
const TIP_EVERY_MS = 4500;

const TIPS = [
  "AI search tools read your robots.txt before anything else on your site.",
  "FAQ schema gives AI tools clean question-and-answer pairs they can quote.",
  "A clear first sentence about what you do helps AI describe you correctly.",
  "Blocking AI training bots does not remove you from AI search.",
  "llms.txt is a new, short summary file for AI tools. It takes minutes to add.",
  "Every issue in your report shows how many points fixing it adds.",
];

type Problem = { kind: "expired" | "offline"; message: string };

export function CheckProgress() {
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<Job | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);

  // Ask the backend "how far along?" once a second until the check has finished.
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failures = 0;

    async function poll() {
      try {
        const latest = await getAudit(id);
        if (stopped) return;
        failures = 0;
        setJob(latest);
        if (latest.status === "running") timer = setTimeout(poll, POLL_EVERY_MS);
      } catch (error) {
        if (stopped) return;
        if (error instanceof ApiError && error.status === 404) {
          setProblem({
            kind: "expired",
            message: "This check has expired or doesn't exist. Please start a new one.",
          });
          return;
        }
        failures += 1;
        if (failures >= MAX_NETWORK_FAILURES) {
          setProblem({
            kind: "offline",
            message: error instanceof Error ? error.message : "We couldn't reach AnswerReady.",
          });
          return;
        }
        timer = setTimeout(poll, POLL_EVERY_MS * 2);
      }
    }

    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [id]);

  if (problem) return <ProblemCard problem={problem} />;

  const host = job ? hostOf(job.url) : "your site";
  const running = !job || job.status === "running";

  return (
    <div className="flex flex-col items-center gap-7 text-center">
      <ScanningRobot active={running} />
      <div className="flex flex-col gap-2">
        <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
          {running ? "Checking" : "Finished"}
        </p>
        <h1 className="break-all text-3xl font-extrabold sm:text-4xl">{host}</h1>
      </div>

      {job?.status === "done" && job.result ? (
        <FinishedCard job={job} />
      ) : job && job.status !== "running" && job.result ? (
        <EndedEarlyCard job={job} />
      ) : (
        <>
          <ProgressBar steps={job?.steps ?? []} />
          <StepList steps={job?.steps ?? []} />
          <RunningFooter />
        </>
      )}
    </div>
  );
}

/* ---------- while running ---------- */

function ProgressBar({ steps }: { steps: JobStep[] }) {
  const finished = steps.filter((s) => s.state === "done" || s.state === "skipped").length;
  const running = steps.some((s) => s.state === "running") ? 0.5 : 0;
  const percent = steps.length ? Math.round(((finished + running) / steps.length) * 100) : 4;
  return (
    <div
      className="h-2.5 w-full max-w-md overflow-hidden rounded-full bg-line"
      role="progressbar"
      aria-label="Check progress"
      aria-valuenow={percent}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <motion.div
        className="h-full rounded-full bg-gradient-to-r from-[#ff8a57] to-accent"
        initial={{ width: "4%" }}
        animate={{ width: `${Math.max(percent, 4)}%` }}
        transition={{ duration: 0.6, ease: "easeOut" }}
      />
    </div>
  );
}

function StepList({ steps }: { steps: JobStep[] }) {
  return (
    <ol className="flex w-full max-w-md flex-col gap-2 text-left" aria-live="polite">
      {steps.map((step) => (
        <li
          key={step.key}
          className={`flex items-center gap-3 rounded-xl border px-4 py-3 transition-colors ${
            step.state === "running"
              ? "border-accent/60 bg-panel text-ink shadow-[0_8px_24px_-14px_rgba(200,67,26,0.6)]"
              : step.state === "done"
                ? "border-line bg-panel text-ink"
                : "border-line/60 bg-panel/50 text-muted"
          }`}
        >
          <StepIcon state={step.state} />
          <span className="flex-1 font-medium">{step.label}</span>
          <span className="font-mono text-xs text-muted">
            {step.state === "running" ? "working" : step.state === "skipped" ? "skipped" : ""}
          </span>
        </li>
      ))}
    </ol>
  );
}

function StepIcon({ state }: { state: JobStep["state"] }) {
  if (state === "done") {
    return (
      <motion.span
        initial={{ scale: 0.4, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        className="grid size-6 place-items-center rounded-full bg-ok text-white dark:text-[#06140d]"
        aria-label="done"
      >
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M5 12.5l4.5 4.5L19 7.5" />
        </svg>
      </motion.span>
    );
  }
  if (state === "running") {
    return (
      <span
        className="size-6 animate-spin rounded-full border-[3px] border-accent border-t-transparent"
        aria-label="in progress"
      />
    );
  }
  if (state === "skipped") {
    return (
      <span className="grid size-6 place-items-center rounded-full border-2 border-line text-muted" aria-label="skipped">
        –
      </span>
    );
  }
  return <span className="size-6 rounded-full border-2 border-line" aria-label="waiting" />;
}

function RunningFooter() {
  const [seconds, setSeconds] = useState(0);
  const [tip, setTip] = useState(0);
  useEffect(() => {
    const clock = setInterval(() => setSeconds((s) => s + 1), 1000);
    const tips = setInterval(() => setTip((t) => (t + 1) % TIPS.length), TIP_EVERY_MS);
    return () => {
      clearInterval(clock);
      clearInterval(tips);
    };
  }, []);
  return (
    <div className="flex w-full max-w-md flex-col items-center gap-3">
      <p className="font-mono text-xs text-muted">{seconds}s · usually 10-20 seconds</p>
      <div className="relative min-h-16 w-full rounded-2xl border border-dashed border-line bg-panel/60 px-5 py-3">
        <p className="text-xs font-semibold uppercase tracking-wider text-accent">Did you know?</p>
        <AnimatePresence mode="wait">
          <motion.p
            key={tip}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.3 }}
            className="mt-1 text-sm text-muted"
          >
            {TIPS[tip]}
          </motion.p>
        </AnimatePresence>
      </div>
    </div>
  );
}

/* ---------- when it ends ---------- */

function FinishedCard({ job }: { job: Job }) {
  const result = job.result!;
  const score = result.score ?? 0;
  const color = score >= 70 ? "text-ok" : score >= 45 ? "text-warn" : "text-bad";
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex w-full max-w-md flex-col items-center gap-4 rounded-3xl border border-line bg-panel p-8"
    >
      <p className="text-sm font-medium text-muted">AI readiness score</p>
      <p className={`font-display text-7xl font-extrabold tabular-nums ${color}`}>
        <CountUp to={score} />
        <span className="text-2xl text-muted">/100</span>
      </p>
      <p className={`font-semibold ${color}`}>{result.grade}</p>
      <p className="text-sm text-muted">
        {result.issues?.length ?? 0} issues found · {result.pages_read ?? 1} page
        {(result.pages_read ?? 1) === 1 ? "" : "s"} read
      </p>
      {result.warnings?.map((warning) => (
        <p key={warning} className="rounded-xl bg-warn-soft px-4 py-3 text-left text-sm text-warn">
          {warning}
        </p>
      ))}
      <p className="text-xs text-muted">The full report page arrives in the next build step.</p>
      <Link href="/" className="font-medium text-accent underline-offset-4 hover:underline">
        Check another site
      </Link>
    </motion.div>
  );
}

function EndedEarlyCard({ job }: { job: Job }) {
  const result = job.result!;
  const title =
    result.reason === "blocked"
      ? "This site blocked our check"
      : result.reason === "robots_disallow"
        ? "This site asks bots not to read it"
        : "We couldn't check this site";
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      role="alert"
      className="flex w-full max-w-md flex-col items-center gap-4 rounded-3xl border border-line bg-panel p-8"
    >
      <h2 className="text-2xl font-extrabold">{title}</h2>
      <p className="text-muted">{result.message}</p>
      <TryAnotherSite />
    </motion.div>
  );
}

function ProblemCard({ problem }: { problem: Problem }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-5 text-center">
      <ScanningRobot active={false} />
      <h1 className="text-3xl font-extrabold">
        {problem.kind === "expired" ? "This check has expired" : "We lost the connection"}
      </h1>
      <p className="max-w-md text-muted">{problem.message}</p>
      <TryAnotherSite />
    </div>
  );
}

function TryAnotherSite() {
  return (
    <Link
      href="/"
      className="inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-3 font-semibold text-on-accent transition hover:bg-accent-strong"
    >
      Try another site
    </Link>
  );
}

function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
