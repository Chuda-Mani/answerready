import type { Metadata } from "next";
import Link from "next/link";

import { formatDate, getAllGuides } from "@/lib/guides";

export const metadata: Metadata = {
  title: "Guides: Getting Your Website Into AI Answers | ReadMySite",
  description:
    "Plain-English guides for business owners on AI search: how ChatGPT, Perplexity and Google's AI Overviews find websites, and what to fix on yours.",
  alternates: { canonical: "/guides" },
};

export default function GuidesPage() {
  const guides = getAllGuides();
  return (
    <section className="mx-auto max-w-3xl px-5 py-12">
      <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">Guides</p>
      <h1 className="mt-2 text-3xl font-extrabold text-ink sm:text-4xl">Guides to AI search</h1>
      <p className="mt-3 max-w-2xl leading-relaxed text-muted">
        ReadMySite guides answer one question each, in plain English: how AI tools like ChatGPT,
        Perplexity and Google&apos;s AI Overviews read websites, and what you can fix on yours.
      </p>

      <div className="mt-8 flex flex-col gap-4">
        {guides.map((guide) => (
          <Link
            key={guide.slug}
            href={`/guides/${guide.slug}`}
            className="glass block rounded-2xl p-5 transition duration-300 hover:-translate-y-1"
          >
            <h2 className="text-lg font-bold leading-snug text-ink">{guide.title}</h2>
            <p className="mt-2 text-sm leading-relaxed text-muted">{guide.description}</p>
            <p className="mt-3 font-mono text-xs text-muted">
              {formatDate(guide.updated)} · {guide.readingMinutes} min read
            </p>
          </Link>
        ))}
      </div>
    </section>
  );
}
