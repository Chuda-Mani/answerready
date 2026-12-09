"use client";

import { motion } from "motion/react";

import type { AuditIssue, Crawler, QuestionsSection } from "@/lib/api";

import { PointsChart, QuestionsBar } from "./charts";
import { BotMap } from "./innovative";
import { SEVERITY_STATUS, StatusBadge, StatusIcon } from "./status";

/** Props that make list items slide in one after another. */
const slideIn = (index: number) => ({
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.35, delay: Math.min(index, 10) * 0.05, ease: "easeOut" as const },
});

/* ---------- Issues ---------- */

export function IssuesTab({ issues }: { issues: AuditIssue[] }) {
  if (!issues.length) {
    return <EmptyNote>No issues found. AI tools should find this site easy to read and quote.</EmptyNote>;
  }
  return (
    <div className="flex flex-col gap-6">
      <Card title="Where your points are" subtitle="Points the score gains when each issue is fixed">
        <PointsChart issues={issues} />
      </Card>
      <ul className="flex flex-col gap-3">
        {issues.map((issue, i) => (
          <motion.li
            key={issue.id}
            {...slideIn(i)}
            className="glass flex flex-col gap-3 rounded-2xl p-5 transition-transform duration-200 hover:-translate-y-0.5 sm:flex-row sm:items-start"
          >
            <StatusBadge status={SEVERITY_STATUS[issue.severity]} label={capitalise(issue.severity)} />
            <div className="flex-1">
              <h3 className="font-bold">{issue.title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-muted">{issue.detail}</p>
            </div>
            <span className="shrink-0 rounded-full bg-ok-soft px-2.5 py-1 font-mono text-sm font-semibold text-ok">
              +{issue.points} points
            </span>
          </motion.li>
        ))}
      </ul>
    </div>
  );
}

/* ---------- Questions people ask AI ---------- */

const QUESTION_LABEL = {
  answered: { label: "Answered", status: "good" as const },
  partly: { label: "Partly", status: "warning" as const },
  not_answered: { label: "Not answered", status: "critical" as const },
};

export function QuestionsTab({ section, personal = false }: { section?: QuestionsSection; personal?: boolean }) {
  if (!section || section.status !== "done" || !section.questions || !section.counts) {
    return <EmptyNote>{section?.message ?? "Questions weren't checked this time."}</EmptyNote>;
  }
  const where = [section.business_type, section.location].filter(Boolean).join(" · ");
  return (
    <div className="flex flex-col gap-6">
      <Card
        title="Does your site answer what people ask AI?"
        subtitle={
          personal
            ? "Questions recruiters and clients ask AI about you"
            : where
              ? `Questions people ask about a ${where}`
              : "Questions people ask about a business like yours"
        }
      >
        <QuestionsBar counts={section.counts} />
      </Card>
      {/* The full list doubles as the chart's table view. */}
      <ul className="glass flex flex-col divide-y divide-line overflow-hidden rounded-2xl">
        {section.questions.map((q, i) => (
          <motion.li key={q.question} {...slideIn(i)} className="flex flex-col gap-2 p-5 sm:flex-row sm:items-start sm:gap-4">
            <div className="sm:w-36">
              <StatusBadge status={QUESTION_LABEL[q.status].status} label={QUESTION_LABEL[q.status].label} />
            </div>
            <div className="flex-1">
              <p className="font-medium text-ink">{q.question}</p>
              {q.evidence && <p className="mt-1 text-sm italic text-muted">&ldquo;{q.evidence}&rdquo;</p>}
            </div>
            <span className="shrink-0 text-xs text-muted">Asked often: {capitalise(q.asked)}</span>
          </motion.li>
        ))}
      </ul>
      <p className="text-xs text-muted">
        Questions and how often they are asked are AI estimates. &ldquo;Answered&rdquo; is only shown when the
        site&apos;s own words prove it.
      </p>
    </div>
  );
}

/* ---------- AI bots ---------- */

const BOT_GROUPS: { group: Crawler["group"]; title: string; note: string }[] = [
  { group: "search", title: "AI search bots", note: "These decide whether AI answers can find and quote your pages." },
  { group: "training", title: "AI training bots", note: "Blocking these is a valid choice: it does not remove you from AI search." },
  { group: "user", title: "User-triggered bots", note: "They visit when a person asks an AI about your page. Shown for information; not scored." },
];

export function BotsTab({ crawlers }: { crawlers: Crawler[] }) {
  return (
    <div className="flex flex-col gap-4">
      <Card title="AI access map" subtitle="Which AI bots can reach your site: solid lines get in, broken lines are blocked">
        <BotMap crawlers={crawlers} />
      </Card>
    <div className="grid gap-4 lg:grid-cols-3">
      {BOT_GROUPS.map(({ group, title, note }) => (
        <Card key={group} title={title} subtitle={note}>
          <ul className="flex flex-col gap-2">
            {crawlers
              .filter((c) => c.group === group)
              .map((c, i) => (
                <motion.li key={c.bot} {...slideIn(i)} className="flex items-center gap-3 rounded-xl border border-line bg-bg/40 px-3 py-2.5">
                  <StatusIcon status={c.allowed ? "good" : "critical"} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-mono text-sm text-ink">{c.bot}</p>
                    <p className="truncate text-xs text-muted">{c.product}</p>
                  </div>
                  <span className="text-xs font-semibold text-ink">{c.allowed ? "Allowed" : "Blocked"}</span>
                </motion.li>
              ))}
          </ul>
        </Card>
      ))}
    </div>
    </div>
  );
}

/* ---------- shared pieces ---------- */

export function Card({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <section className="glass rounded-2xl p-5 sm:p-6">
      <h3 className="font-bold">{title}</h3>
      {subtitle && <p className="mt-0.5 text-sm text-muted">{subtitle}</p>}
      <div className="mt-5">{children}</div>
    </section>
  );
}

function EmptyNote({ children }: { children: React.ReactNode }) {
  return <p className="rounded-2xl border border-dashed border-line bg-panel/60 p-6 text-center text-muted">{children}</p>;
}

function capitalise(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}
