"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { FixesTab } from "@/components/report/fixes";
import { ApiError, type AuditResult, getFixes, type Job } from "@/lib/api";

/** The copy-ready fixes for one report, opened from the private link in the fixes email. */
export function FixesView() {
  const { id } = useParams<{ id: string }>();
  const token = useSearchParams().get("t") ?? "";
  const [job, setJob] = useState<Job | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    let stopped = false;
    getFixes(id, token)
      .then((loaded) => {
        if (!stopped) setJob(loaded);
      })
      .catch((error) => {
        if (stopped) return;
        setProblem(
          error instanceof ApiError && error.status === 404
            ? "This fixes link isn't valid. Please use the link from your ReadMySite email, or run a new check."
            : error instanceof Error
              ? error.message
              : "We couldn't load your fixes. Please try again.",
        );
      });
    return () => {
      stopped = true;
    };
  }, [id, token]);

  if (problem) {
    return (
      <div className="glass mx-auto max-w-xl rounded-3xl p-8 text-center">
        <h1 className="text-2xl font-extrabold tracking-tight">We couldn&apos;t open these fixes</h1>
        <p className="mt-3 text-muted">{problem}</p>
        <Link
          href="/#check"
          className="mt-6 inline-flex rounded-xl bg-accent px-5 py-2.5 font-semibold text-white transition hover:opacity-90"
        >
          Check a website
        </Link>
      </div>
    );
  }

  if (!job) return <p className="text-muted">Loading your fixes...</p>;

  const result = job.result as AuditResult;
  const host = hostOf(result.final_url ?? result.url);

  return (
    <div className="flex flex-col gap-8">
      <header>
        <p className="text-xs font-bold tracking-[0.18em] text-accent uppercase">Your fix pack</p>
        <h1 className="mt-2 text-3xl font-extrabold tracking-tight break-words sm:text-4xl">{host}</h1>
        <p className="mt-2 text-muted">
          AI readiness score <strong className="text-ink">{result.score ?? 0}/100</strong> · checked on{" "}
          {formatDate(job.created_at)}
        </p>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted">
          This page is private to you: keep the link to yourself. Copy each fix, replace every{" "}
          <span className="font-mono text-ink">[placeholder]</span> with your real details, then check your site again.
        </p>
        <a
          href={`/fixes/${encodeURIComponent(id)}/report.pdf?t=${encodeURIComponent(token)}`}
          className="mt-4 inline-flex items-center gap-2 rounded-xl border border-line bg-panel px-4 py-2 text-sm font-semibold text-ink transition hover:border-accent"
        >
          <span aria-hidden="true">⬇</span> Download the full report (PDF)
        </a>
      </header>

      <FixesTab fixes={result.fixes ?? []} issues={result.issues ?? []} score={result.score ?? 0} />

      <aside className="grid gap-4 sm:grid-cols-2">
        <div className="glass rounded-2xl p-6">
          <h2 className="text-lg font-bold">Made the changes?</h2>
          <p className="mt-1 text-sm text-muted">Check your site again for free and see your new score.</p>
          <Link
            href="/#check"
            className="mt-4 inline-flex rounded-xl bg-accent px-5 py-2.5 font-semibold text-white transition hover:opacity-90"
          >
            Re-check my site
          </Link>
        </div>
        <div className="glass rounded-2xl p-6">
          <h2 className="text-lg font-bold">Rather not touch code?</h2>
          <p className="mt-1 text-sm text-muted">We can apply these fixes for you and check the result. Just reply to the fixes email.</p>
          <a
            href={`mailto:hello@readmysite.in?subject=${encodeURIComponent(`Fix Pack for ${host}`)}`}
            className="mt-4 inline-flex rounded-xl border border-line px-5 py-2.5 font-semibold text-ink transition hover:border-accent"
          >
            Ask us to do it
          </a>
        </div>
      </aside>
    </div>
  );
}

function hostOf(url: string): string {
  return url.replace(/^https?:\/\//, "").split("/")[0].replace(/^www\./, "");
}

function formatDate(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}
