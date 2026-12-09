"use client";

/**
 * "Scored as a personal site · Why? · Not right? Check as a business site".
 *
 * Businesses and portfolios are scored by different rules (scoring v3). Our code decides the
 * type; this shows the decision and the reasons, and lets the visitor run the check again as the
 * other type if we guessed wrong. (A new check, so the fixes and questions match the type too.)
 */

import { AnimatePresence, motion } from "motion/react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { ApiError, type AuditResult, type SiteType, startAudit } from "@/lib/api";

const NAMES: Record<SiteType, string> = { business: "a business site", personal: "a personal site" };

export function SiteTypeNote({ result }: { result: AuditResult }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!result.site_type) return null; // reports from before scoring v3

  const kind = result.site_type;
  const other: SiteType = kind === "personal" ? "business" : "personal";
  const reasons = result.site_type_reasons ?? [];

  async function checkAs() {
    setBusy(true);
    setError(null);
    try {
      const job = await startAudit(result.url, other);
      router.push(`/check/${job.id}`);
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Something went wrong. Please try again.");
      setBusy(false);
    }
  }

  return (
    <div className="glass rounded-2xl px-4 py-3 text-sm">
      <div className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 lg:justify-start">
        <span className="inline-flex items-center gap-2 font-semibold text-ink">
          <TypeIcon kind={kind} />
          Scored as {NAMES[kind]}
        </span>
        {reasons.length > 0 && (
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            className="font-medium text-accent underline-offset-4 hover:underline"
          >
            {open ? "Hide why" : "Why?"}
          </button>
        )}
      </div>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <p className="pt-2 leading-relaxed text-muted">
              {reasons.join(" ")}{" "}
              {kind === "personal"
                ? "So we checked what matters for a portfolio: who you are, your profile links, a way to contact you and clear sections."
                : "So we checked what matters for a business: what you do, your business details and the questions customers ask."}
            </p>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="mt-2 flex flex-wrap items-center justify-center gap-x-2 gap-y-1 text-muted lg:justify-start">
        <span>Not right?</span>
        <button
          type="button"
          onClick={checkAs}
          disabled={busy}
          className="inline-flex items-center gap-1.5 font-semibold text-ink underline decoration-accent/50 underline-offset-4 transition hover:text-accent disabled:cursor-wait disabled:opacity-70"
        >
          {busy && <span className="size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden="true" />}
          Check it as {NAMES[other]}
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-2 font-medium text-bad">
          {error}
        </p>
      )}
    </div>
  );
}

function TypeIcon({ kind }: { kind: SiteType }) {
  return (
    <svg viewBox="0 0 24 24" className="size-4 text-accent" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {kind === "personal" ? (
        <path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z M4.5 20a7.5 7.5 0 0 1 15 0" />
      ) : (
        <path d="M4 10v10h16V10 M3 10l2-6h14l2 6 M3 10h18 M9.5 20v-5.5h5V20" />
      )}
    </svg>
  );
}
