import type { Metadata } from "next";
import Link from "next/link";

import { Aurora } from "@/components/Aurora";
import { GuideCard } from "@/components/guides/GuideCard";
import { formatDate, getAllGuides } from "@/lib/guides";

export const metadata: Metadata = {
  title: "Guides: Getting Your Website Into AI Answers | ReadMySite",
  description:
    "Plain-English guides for business owners on AI search: how ChatGPT, Perplexity and Google's AI Overviews find websites, and what to fix on yours.",
  alternates: { canonical: "/guides" },
};

const SHOW_COUNT_FROM = 5;

export default function GuidesPage() {
  const guides = getAllGuides();
  // "Start here": the guide marked featured (the basics), otherwise the newest one.
  const featured = guides.find((g) => g.featured) ?? guides[0];
  const rest = guides.filter((g) => g !== featured);

  return (
    <>
      {/* ---------- Header ---------- */}
      <section className="relative overflow-hidden border-b border-line/70">
        <Aurora soft still />
        <div className="relative mx-auto max-w-5xl px-5 pb-12 pt-12 sm:pt-16">
          <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">Guides</p>
          <h1 className="mt-2 max-w-3xl text-[2.1rem] font-extrabold leading-[1.1] text-ink sm:text-[2.7rem]">
            Guides to <span className="text-gradient">AI search</span>, in plain English
          </h1>
          <p className="mt-4 max-w-2xl leading-relaxed text-muted sm:text-[1.05rem]">
            ReadMySite guides answer one question each: how AI tools like ChatGPT, Perplexity and
            Google&apos;s AI Overviews read websites, and what you can fix on yours.
          </p>
          <ul className="mt-6 flex flex-wrap gap-2 text-xs font-medium text-muted">
            {[
              // The count only shows once there are enough guides for it to mean something.
              ...(guides.length >= SHOW_COUNT_FROM ? [`${guides.length} guides`] : []),
              "Short answer first",
              "Checked against official docs",
              "No hype, no ranking promises",
            ].map((chip) => (
              <li key={chip} className="glass rounded-full px-3 py-1">
                {chip}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <div className="mx-auto max-w-5xl px-5 py-12">
        {/* ---------- Start here ---------- */}
        {featured && (
          <Link
            href={`/guides/${featured.slug}`}
            className="featured-guide group relative block overflow-hidden rounded-3xl p-6 transition duration-300 hover:-translate-y-1 sm:p-8"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-gradient-to-r from-[#ff8a57] to-[#d2461b] px-3 py-1 font-mono text-[0.7rem] font-semibold uppercase tracking-wider text-white">
                Start here
              </span>
              <span className="guide-pill rounded-full px-2.5 py-0.5 font-mono text-[0.7rem] font-semibold uppercase tracking-wider">
                {featured.category}
              </span>
            </div>
            <h2 className="mt-4 max-w-3xl text-2xl font-extrabold leading-snug text-ink sm:text-[1.9rem]">
              {featured.title}
            </h2>
            <p className="mt-3 max-w-3xl leading-relaxed text-muted">{featured.summary}</p>
            <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted">
              <span className="inline-flex items-center gap-2 rounded-xl bg-[#ff7a4a] px-4 py-2 font-semibold text-[#140a05] transition group-hover:bg-[#ff9468]">
                Read the guide
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="transition duration-300 group-hover:translate-x-1">
                  <path d="M5 12h14M13 6l6 6-6 6" />
                </svg>
              </span>
              <span>
                {formatDate(featured.updated)} · {featured.readingMinutes} min read
              </span>
            </div>
          </Link>
        )}

        {/* ---------- All other guides ---------- */}
        {rest.length > 0 && (
          <section aria-labelledby="all-guides" className="mt-12">
            <h2 id="all-guides" className="text-xl font-extrabold text-ink">
              More guides
            </h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {rest.map((guide) => (
                <GuideCard key={guide.slug} guide={guide} />
              ))}
            </div>
          </section>
        )}

        {/* ---------- Check your site ---------- */}
        <aside className="mt-14 flex flex-col items-start gap-4 rounded-2xl border border-line/70 px-6 py-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="font-bold text-ink">Want to know where your own site stands?</p>
            <p className="mt-1 text-sm text-muted">A free AI visibility check takes about 15 seconds. No sign-up.</p>
          </div>
          <Link
            href="/#check"
            className="shrink-0 rounded-xl bg-[#ff7a4a] px-5 py-2.5 font-semibold text-[#140a05] transition hover:bg-[#ff9468]"
          >
            Check my site, free
          </Link>
        </aside>
      </div>
    </>
  );
}
