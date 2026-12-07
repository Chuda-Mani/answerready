"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useState } from "react";

import { LogoMark } from "@/components/Logo";
import type { AuditResult, Job } from "@/lib/api";

import { AreaMeters, ScoreRing } from "./charts";
import { ShareCard } from "./ShareCard";
import { statusForPercent } from "./status";
import { BotsTab, Card, FixesTab, IssuesTab, QuestionsTab } from "./tabs";

type TabKey = "issues" | "questions" | "fixes" | "bots";

/** The full report for one finished check. */
export function Report({ job }: { job: Job }) {
  const result = job.result as AuditResult;
  const [tab, setTab] = useState<TabKey>("issues");
  const score = result.score ?? 0;
  const issues = result.issues ?? [];
  const topThree = [...issues].sort((a, b) => b.points - a.points).slice(0, 3);
  const afterTopThree = Math.min(100, score + topThree.reduce((sum, i) => sum + i.points, 0));
  const host = hostOf(result.final_url ?? result.url);
  const questionCount = result.questions?.questions?.length ?? 0;
  const blockedSearch = (result.crawlers ?? []).filter((c) => c.group === "search" && !c.allowed).length;

  const tabs: { key: TabKey; label: string; short: string; count?: number }[] = [
    { key: "issues", label: "Issues", short: "Issues", count: issues.length },
    { key: "questions", label: "Questions people ask AI", short: "Questions", count: questionCount || undefined },
    { key: "fixes", label: "Fixes", short: "Fixes", count: result.fixes?.length ?? 0 },
    { key: "bots", label: "AI bots", short: "AI bots", count: blockedSearch || undefined },
  ];

  return (
    <div className="flex flex-col gap-6">
      {/* ---------- header ---------- */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex items-center gap-4">
          <LogoMark size={56} className="animate-float" />
          <div>
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">AI readiness report</p>
            <h1 className="break-all text-3xl font-extrabold">{host}</h1>
            <p className="text-sm text-muted">
              {result.pages_read ?? 1} page{(result.pages_read ?? 1) === 1 ? "" : "s"} read · scoring rules v
              {result.scoring_version ?? "2"}
            </p>
          </div>
        </div>
        <Link
          href="/"
          className="rounded-xl border border-line bg-panel px-4 py-2 text-sm font-semibold transition hover:border-accent hover:text-accent"
        >
          Check another site
        </Link>
      </div>

      {result.warnings?.map((warning) => (
        <p key={warning} role="note" className="rounded-2xl border border-line bg-warn-soft px-5 py-4 text-sm text-warn">
          {warning}
        </p>
      ))}

      {/* ---------- overview: score + five areas ---------- */}
      <div className="grid gap-4 lg:grid-cols-[22rem_minmax(0,1fr)]">
        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex flex-col items-center gap-4 rounded-2xl border border-line bg-panel p-6 text-center"
        >
          <p className="text-sm font-medium text-muted">AI readiness score</p>
          <ScoreRing score={score} />
          <p className="font-bold text-ink">{result.grade}</p>
          {topThree.length > 0 && afterTopThree > score && (
            <div className="grid w-full grid-cols-[1fr_auto_1fr] items-center gap-2 rounded-xl bg-bg p-3">
              <StatTile label="Now" value={score} />
              <span className="text-muted" aria-hidden="true">→</span>
              <StatTile
                label={topThree.length === 1 ? "Fix the top issue" : `Fix the top ${topThree.length}`}
                value={afterTopThree}
                highlight
              />
            </div>
          )}
        </motion.section>
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.08 }}>
          <Card title="Your five areas" subtitle="How the score is made up">
            <AreaMeters categories={result.categories ?? []} />
          </Card>
        </motion.div>
      </div>

      <ShareCard host={host} score={score} grade={result.grade ?? ""} />

      {/* ---------- tabs ---------- */}
      <div role="tablist" aria-label="Report sections" className="grid grid-cols-4 border-b border-line sm:flex sm:gap-1">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            id={`tab-${t.key}`}
            aria-selected={tab === t.key}
            aria-controls={`panel-${t.key}`}
            onClick={() => setTab(t.key)}
            className={`-mb-px flex shrink-0 items-center justify-center gap-2 border-b-2 px-1 py-3 text-sm font-semibold transition sm:justify-start sm:px-4 ${
              tab === t.key ? "border-accent text-ink" : "border-transparent text-muted hover:text-ink"
            }`}
          >
            <span className="sm:hidden">{t.short}</span>
            <span className="hidden sm:inline">{t.label}</span>
            {t.count !== undefined && (
              <span className="hidden rounded-full bg-line px-2 py-0.5 font-mono text-xs text-ink sm:inline">{t.count}</span>
            )}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "issues" && <IssuesTab issues={issues} />}
        {tab === "questions" && <QuestionsTab section={result.questions} />}
        {tab === "fixes" && <FixesTab fixes={result.fixes ?? []} />}
        {tab === "bots" && <BotsTab crawlers={result.crawlers ?? []} />}
      </div>

      {/* ---------- how we score ---------- */}
      {result.how_we_score && (
        <details className="rounded-2xl border border-line bg-panel p-5 text-sm text-muted">
          <summary className="cursor-pointer font-semibold text-ink">How this score works</summary>
          <ul className="mt-3 flex list-disc flex-col gap-1.5 pl-5">
            {result.how_we_score.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function StatTile({ label, value, highlight = false }: { label: string; value: number; highlight?: boolean }) {
  const status = statusForPercent(value);
  return (
    <div className="flex flex-col items-center">
      <span className="text-xs text-muted">{label}</span>
      <span className={`font-sans text-2xl font-semibold ${highlight ? "text-ok" : "text-ink"}`}>{value}</span>
      <span className="sr-only">{status}</span>
    </div>
  );
}

function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
