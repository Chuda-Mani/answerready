import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { formatDate, getAllGuides, getGuide, type Guide } from "@/lib/guides";
import { SITE_NAME, SITE_URL, jsonLdString } from "@/lib/site";

const TITLE_SUFFIX = ` | ${SITE_NAME}`;
const MAX_TITLE = 65; // our own title rule: longer titles get cut off in search results

// Every guide is built into a plain page when the site is built. An unknown link finds no
// guide and shows the 404 page (notFound below).
export function generateStaticParams() {
  return getAllGuides().map((guide) => ({ slug: guide.slug }));
}

export async function generateMetadata({ params }: PageProps<"/guides/[slug]">): Promise<Metadata> {
  const guide = getGuide((await params).slug);
  if (!guide) return {};
  const withSuffix = guide.title + TITLE_SUFFIX;
  return {
    title: withSuffix.length <= MAX_TITLE ? withSuffix : guide.title,
    description: guide.description,
    alternates: { canonical: `/guides/${guide.slug}` },
    openGraph: {
      type: "article",
      url: `/guides/${guide.slug}`,
      title: guide.title,
      description: guide.description,
      publishedTime: guide.date,
      modifiedTime: guide.updated,
    },
  };
}

export default async function GuidePage({ params }: PageProps<"/guides/[slug]">) {
  const guide = getGuide((await params).slug);
  if (!guide) notFound();

  return (
    <article className="mx-auto max-w-3xl px-5 py-12">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLdString(guideJsonLd(guide)) }} />

      <nav aria-label="Breadcrumb" className="font-mono text-xs font-medium uppercase tracking-wider text-accent">
        <Link href="/guides" className="hover:underline">Guides</Link>
      </nav>
      <h1 className="mt-2 text-3xl font-extrabold leading-tight text-ink sm:text-[2.4rem]">{guide.title}</h1>
      <p className="mt-3 text-sm text-muted">
        By Chuda Mani Kakarla · {guide.updated !== guide.date ? `Updated ${formatDate(guide.updated)}` : formatDate(guide.date)} ·{" "}
        {guide.readingMinutes} min read
      </p>

      {/* Answer-first: the short answer comes before everything else. */}
      <div className="mt-7 rounded-2xl border border-accent/30 bg-accent-soft px-5 py-4">
        <p className="font-mono text-xs font-semibold uppercase tracking-wider text-accent">Short answer</p>
        <p className="mt-1.5 leading-relaxed text-ink">{guide.summary}</p>
      </div>

      <div className="guide-body mt-8" dangerouslySetInnerHTML={{ __html: guide.html }} />

      <aside className="mt-12 rounded-2xl bg-[#0b1017] px-6 py-8 text-center ring-1 ring-white/10">
        <p className="text-xl font-extrabold text-white">Is your own site ready for AI answers?</p>
        <p className="mx-auto mt-2 max-w-md text-sm text-[#d5dde7]">
          Check your robots.txt, structured data and answer-first content in 15 seconds. Free, no sign-up.
        </p>
        <Link
          href="/#check"
          className="mt-5 inline-flex rounded-xl bg-[#ff7a4a] px-5 py-2.5 font-semibold text-[#140a05] transition hover:bg-[#ff9468]"
        >
          Check my site, free
        </Link>
      </aside>
    </article>
  );
}

/** Article + breadcrumb, plus FAQ schema built from the guide's own visible FAQ section. */
function guideJsonLd(guide: Guide) {
  const url = `${SITE_URL}/guides/${guide.slug}`;
  const graph: object[] = [
    {
      "@type": "Article",
      headline: guide.title,
      description: guide.description,
      url,
      mainEntityOfPage: url,
      datePublished: guide.date,
      dateModified: guide.updated,
      author: { "@type": "Person", name: "Chuda Mani Kakarla" },
      publisher: { "@id": `${SITE_URL}/#organization` },
    },
    {
      "@type": "BreadcrumbList",
      itemListElement: [
        { "@type": "ListItem", position: 1, name: "Guides", item: `${SITE_URL}/guides` },
        { "@type": "ListItem", position: 2, name: guide.title, item: url },
      ],
    },
  ];
  if (guide.faq.length) {
    graph.push({
      "@type": "FAQPage",
      mainEntity: guide.faq.map((item) => ({
        "@type": "Question",
        name: item.question,
        acceptedAnswer: { "@type": "Answer", text: item.answer },
      })),
    });
  }
  return { "@context": "https://schema.org", "@graph": graph };
}
