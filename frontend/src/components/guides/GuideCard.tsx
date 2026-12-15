import Link from "next/link";

import { formatDate, type Guide } from "@/lib/guides";

/** One guide as a card: category, title, one-line description, date and reading time. */
export function GuideCard({ guide }: { guide: Guide }) {
  return (
    <Link
      href={`/guides/${guide.slug}`}
      className="guide-card group relative flex h-full flex-col rounded-2xl p-5 transition duration-300 hover:-translate-y-1"
    >
      <div className="flex items-center justify-between gap-3">
        <span className="guide-pill rounded-full px-2.5 py-0.5 font-mono text-[0.7rem] font-semibold uppercase tracking-wider">
          {guide.category}
        </span>
        <span className="font-mono text-xs text-muted">{guide.readingMinutes} min read</span>
      </div>
      <h3 className="mt-3 text-lg font-bold leading-snug text-ink">{guide.title}</h3>
      <p className="mt-2 line-clamp-3 flex-1 text-sm leading-relaxed text-muted">{guide.description}</p>
      <div className="mt-4 flex items-center justify-between border-t border-line/70 pt-3 text-xs text-muted">
        <span>{formatDate(guide.updated)}</span>
        <span className="inline-flex items-center gap-1 font-semibold text-accent">
          Read guide
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="transition duration-300 group-hover:translate-x-1">
            <path d="M5 12h14M13 6l6 6-6 6" />
          </svg>
        </span>
      </div>
    </Link>
  );
}
