"use client";

import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useState } from "react";

import { Aurora } from "@/components/Aurora";
import { CountUp } from "@/components/CountUp";
import { ReportRobot } from "@/components/robot/ReportRobot";
import { type AuditIssue, type AuditResult, type Job, unlockAudit } from "@/lib/api";

import { AreaMeters, PotentialBar, ScoreGauge } from "./charts";
import { PointsGrid } from "./innovative";
import { ShareCard } from "./ShareCard";
import { SiteTypeNote } from "./SiteTypeNote";
import { SEVERITY_STATUS, StatusBadge, StatusIcon, statusForPercent } from "./status";
import { FixesTab } from "./fixes";
import { BotsTab, Card, IssuesTab, QuestionsTab } from "./tabs";

type TabKey = "issues" | "questions" | "fixes" | "bots";

const rise = (delay = 0) => ({
  initial: { opacity: 0, y: 16 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.5, delay, ease: [0.21, 0.6, 0.35, 1] as const },
});

/** The full report for one finished check. */
export function Report({ job: firstJob }: { job: Job }) {
  // Starts as the report from the server; replaced by the unlocked one after an email (5c).
  const [job, setJob] = useState(firstJob);
  const result = job.result as AuditResult;
  const [tab, setTab] = useState<TabKey>("issues");
  const [highlightFix, setHighlightFix] = useState<string | null>(null);

  const score = result.score ?? 0;
  const issues = result.issues ?? [];
  const fixes = result.fixes ?? [];
  const ranked = [...issues].sort((a, b) => b.points - a.points);
  const topThree = ranked.slice(0, 3);
  const afterTopThree = Math.min(100, score + topThree.reduce((sum, i) => sum + i.points, 0));
  const host = hostOf(result.final_url ?? result.url);
  const questions = result.questions?.questions ?? [];
  const answered = questions.filter((q) => q.status === "answered").length;
  const searchBots = (result.crawlers ?? []).filter((c) => c.group === "search");
  const searchAllowed = searchBots.filter((c) => c.allowed).length;
  const status = statusForPercent(score);

  function seeFix(issueId: string) {
    const fix = fixes.find((f) => f.issue_ids.includes(issueId));
    setTab("fixes");
    if (!fix) return;
    setHighlightFix(fix.id);
    setTimeout(() => document.getElementById(`fix-${fix.id}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 350);
    setTimeout(() => setHighlightFix(null), 2600);
  }

  // "Show my fixes": open the Fixes tab AND scroll down to it (the tabs are far below the hero).
  function showFixes() {
    setTab("fixes");
    setTimeout(() => document.getElementById("report-tabs")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  }

  const tabs: { key: TabKey; label: string; short: string; count?: number }[] = [
    { key: "issues", label: "Issues", short: "Issues", count: issues.length },
    { key: "questions", label: "Questions people ask AI", short: "Questions", count: questions.length || undefined },
    { key: "fixes", label: "Fixes", short: "Fixes", count: fixes.length },
    { key: "bots", label: "AI bots", short: "AI bots", count: searchBots.length - searchAllowed || undefined },
  ];

  return (
    <div className="flex flex-col gap-6">
      {/* ---------- report hero: robot, score, site, potential ---------- */}
      <motion.section {...rise()} className="relative overflow-hidden rounded-3xl border border-line/60">
        <Aurora soft still />
        <div className="relative grid grid-cols-1 items-center justify-items-center gap-6 p-6 sm:p-8 lg:grid-cols-[auto_auto_minmax(0,1fr)] lg:justify-items-stretch lg:gap-10">
          <ReportRobot score={score} topTip={topThree[0] ? { title: topThree[0].title, points: topThree[0].points } : undefined} />
          <div className="flex flex-col items-center gap-3">
            <ScoreGauge score={score} potential={afterTopThree > score ? afterTopThree : undefined} size={232} />
            <span className="glass inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-semibold text-ink">
              <StatusIcon status={status} size={16} />
              {result.grade}
            </span>
          </div>
          <div className="flex w-full max-w-md flex-col gap-4 text-center lg:text-left">
            <div>
              <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">AI readiness report</p>
              <h1 className="mt-1 break-all text-3xl font-extrabold sm:text-4xl">{host}</h1>
              <p className="mt-1 text-sm text-muted">
                {result.pages_read ?? 1} page{(result.pages_read ?? 1) === 1 ? "" : "s"} read · scoring rules v
                {result.scoring_version ?? "2"}
              </p>
            </div>
            <SiteTypeNote result={result} />
            {topThree.length > 0 && afterTopThree > score && (
              <div className="glass rounded-2xl p-4">
                <PotentialBar score={score} after={afterTopThree} fixes={topThree.length} />
              </div>
            )}
            <div className="flex flex-wrap justify-center gap-2 lg:justify-start">
              <button
                type="button"
                onClick={showFixes}
                className="rounded-xl bg-gradient-to-r from-[#c8431a] to-[#b8325a] px-4 py-2 text-sm font-semibold text-white shadow-[0_10px_24px_-10px_rgba(184,50,90,0.8)] transition hover:brightness-110"
              >
                Show my fixes
              </button>
              <Link href="/" className="glass rounded-xl px-4 py-2 text-sm font-semibold transition hover:text-accent">
                Check another site
              </Link>
            </div>
          </div>
        </div>
      </motion.section>

      {result.warnings?.map((warning) => (
        <p key={warning} role="note" className="rounded-2xl border border-line bg-warn-soft px-5 py-4 text-sm text-warn">
          {warning}
        </p>
      ))}

      {/* ---------- headline numbers ---------- */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile delay={0.1} label="Issues found" value={issues.length} icon={<IssuesIcon />} />
        <StatTile delay={0.16} label="Questions answered" value={answered} total={questions.length || undefined} icon={<ChatIcon />} />
        <StatTile delay={0.22} label="AI search bots allowed" value={searchAllowed} total={searchBots.length} icon={<BotIcon />} />
        <StatTile delay={0.28} label="Pages read" value={result.pages_read ?? 1} icon={<PagesIcon />} />
      </div>

      {/* ---------- your 100 points + five areas ---------- */}
      {/* grid-cols-1 = one column exactly as wide as the screen (long one-line titles can't widen it) */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <motion.div {...rise(0.2)}>
          <Card title="Your 100 points" subtitle="Each square is one point: filled ones you have, hollow ones are waiting for a fix">
            <PointsGrid score={score} issues={issues} onSelect={seeFix} />
          </Card>
        </motion.div>
        <motion.div {...rise(0.26)}>
          <Card title="Your five areas" subtitle="How the score is made up · hover a bar for details">
            <AreaMeters categories={result.categories ?? []} />
          </Card>
        </motion.div>
      </div>

      {/* ---------- biggest wins ---------- */}
      {topThree.length > 0 && (
        <motion.div {...rise(0.3)}>
          <Card title="Biggest wins" subtitle="Fix these first: they add the most points">
            <ol className="grid grid-cols-1 gap-3 lg:grid-cols-3">
              {topThree.map((issue, i) => (
                <WinCard key={issue.id} rank={i + 1} issue={issue} onSeeFix={() => seeFix(issue.id)} />
              ))}
            </ol>
          </Card>
        </motion.div>
      )}
      <motion.div {...rise(0.3)}>
        <ShareCard host={host} score={score} grade={result.grade ?? ""} />
      </motion.div>

      {/* ---------- tabs ---------- */}
      <div id="report-tabs" role="tablist" aria-label="Report sections" className="grid scroll-mt-24 grid-cols-4 border-b border-line sm:flex sm:gap-1">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            id={`tab-${t.key}`}
            aria-selected={tab === t.key}
            aria-controls={`panel-${t.key}`}
            onClick={() => setTab(t.key)}
            className={`relative flex shrink-0 items-center justify-center gap-2 px-1 py-3 text-sm font-semibold transition sm:justify-start sm:px-4 ${
              tab === t.key ? "text-ink" : "text-muted hover:text-ink"
            }`}
          >
            <span className="sm:hidden">{t.short}</span>
            <span className="hidden sm:inline">{t.label}</span>
            {t.count !== undefined && (
              <span className="hidden rounded-full bg-line px-2 py-0.5 font-mono text-xs text-ink sm:inline">{t.count}</span>
            )}
            {tab === t.key && (
              <motion.span
                layoutId="report-tab-underline"
                className="absolute inset-x-2 -bottom-px h-[3px] rounded-full bg-gradient-to-r from-[#ff8a57] to-[#e0436f]"
                transition={{ type: "spring", stiffness: 420, damping: 34 }}
              />
            )}
          </button>
        ))}
      </div>
      <AnimatePresence mode="wait">
        <motion.div
          key={tab}
          role="tabpanel"
          id={`panel-${tab}`}
          aria-labelledby={`tab-${tab}`}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          transition={{ duration: 0.22 }}
        >
          {tab === "issues" && <IssuesTab issues={issues} />}
          {tab === "questions" && <QuestionsTab section={result.questions} personal={result.site_type === "personal"} />}
          {tab === "fixes" && (
            <FixesTab
              fixes={fixes}
              issues={issues}
              score={score}
              highlightId={highlightFix}
              locked={Boolean(job.fixes_locked)}
              consentText={job.consent_text}
              onUnlock={async (email, consent) => setJob(await unlockAudit(job.id, email, consent))}
            />
          )}
          {tab === "bots" && <BotsTab crawlers={result.crawlers ?? []} />}
        </motion.div>
      </AnimatePresence>

      {/* ---------- how we score ---------- */}
      {result.how_we_score && (
        <details className="glass rounded-2xl p-5 text-sm text-muted">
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

/* ---------- pieces ---------- */

function StatTile({
  label,
  value,
  total,
  icon,
  delay,
}: {
  label: string;
  value: number;
  total?: number;
  icon: React.ReactNode;
  delay: number;
}) {
  return (
    <motion.div {...rise(delay)} className="glass flex items-center gap-3 rounded-2xl p-4 transition-transform duration-200 hover:-translate-y-0.5">
      <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#ff8a57] to-[#e0436f] text-white shadow-[0_8px_20px_-8px_rgba(232,88,42,0.7)]">
        {icon}
      </span>
      <div className="min-w-0">
        <p className="text-xs leading-tight text-muted">{label}</p>
        <p className="font-sans text-2xl font-semibold text-ink">
          <CountUp to={value} duration={1.1} />
          {total !== undefined && <span className="text-base font-medium text-muted">/{total}</span>}
        </p>
      </div>
    </motion.div>
  );
}

function WinCard({ rank, issue, onSeeFix }: { rank: number; issue: AuditIssue; onSeeFix: () => void }) {
  return (
    <motion.li
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: 0.35 + rank * 0.1 }}
      className="flex flex-col gap-3 rounded-xl border border-line bg-bg/50 p-4 transition hover:-translate-y-0.5 hover:border-accent/50"
    >
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#ff8a57] to-[#e0436f] font-mono text-sm font-bold text-white">
          #{rank}
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-semibold leading-snug text-ink">{issue.title}</p>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <StatusBadge status={SEVERITY_STATUS[issue.severity]} label={capitalise(issue.severity)} />
            <span className="rounded-full bg-ok-soft px-2 py-0.5 font-mono text-xs font-bold text-ok">+{issue.points} points</span>
          </div>
        </div>
      </div>
      <button
        type="button"
        onClick={onSeeFix}
        className="mt-auto self-start rounded-lg px-2.5 py-1.5 text-sm font-semibold text-accent transition hover:bg-accent-soft"
      >
        See the fix →
      </button>
    </motion.li>
  );
}
function Icon({ children }: { children: React.ReactNode }) {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  );
}
function IssuesIcon() {
  return (
    <Icon>
      <path d="M12 9v4M12 17h.01M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
    </Icon>
  );
}
function ChatIcon() {
  return (
    <Icon>
      <path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z" />
    </Icon>
  );
}
function BotIcon() {
  return (
    <Icon>
      <rect x="4" y="8" width="16" height="11" rx="3" />
      <path d="M12 4v4M9 13h.01M15 13h.01" />
    </Icon>
  );
}
function PagesIcon() {
  return (
    <Icon>
      <path d="M8 3h8l4 4v11a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" />
      <path d="M16 3v4h4M4 7v12a2 2 0 0 0 2 2h9" />
    </Icon>
  );
}

function capitalise(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
