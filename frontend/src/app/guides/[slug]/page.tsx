import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { formatDate, getAllGuides, getGuide, relatedGuides, type Guide } from "@/lib/guides";
import { SITE_NAME, SITE_URL, jsonLdString } from "@/lib/site";

const TITLE_SUFFIX = ` | ${SITE_NAME}`;
const MAX_TITLE = 65; // our own title rule: longer titles get cut off in search results
const SHARE_IMAGE_ALT =
  "ReadMySite: Be the answer. Free AI visibility checker that shows how ChatGPT, Perplexity and Google's AI read your website.";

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
      // Setting openGraph here replaces the site-wide one, so name the share image again
      // (src/app/opengraph-image.png) or shared guide links show a grey placeholder.
      images: [{ url: "/opengraph-image.png", width: 1200, height: 630, alt: SHARE_IMAGE_ALT }],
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
      <div className="short-answer mt-7 rounded-2xl px-5 py-4 sm:px-6 sm:py-5">
        <p className="short-answer-label flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-wider">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="9" />
            <path d="m8 12.5 2.7 2.7L16 9.8" />
          </svg>
          Short answer
        </p>
        <p className="mt-2 leading-relaxed text-ink">{guide.summary}</p>
      </div>

      <div className="guide-body mt-8" dangerouslySetInnerHTML={{ __html: guide.html }} />

      {guide.faq.length > 0 && (
        <section aria-labelledby="faq-heading" className="mt-12">
          <h2 id="faq-heading" className="text-[1.45rem] font-extrabold text-ink">Frequently asked questions</h2>
          <div className="mt-5 flex flex-col gap-3">
            {guide.faq.map((item, index) => (
              <details key={item.question} open={index === 0} className="faq-card group rounded-2xl">
                <summary className="flex cursor-pointer list-none items-start gap-3 px-5 py-4 [&::-webkit-details-marker]:hidden">
                  <span aria-hidden="true" className="faq-badge mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg font-mono text-xs font-bold">
                    Q
                  </span>
                  {/* A heading, so the question also stands out to search engines and AI tools. */}
                  <h3 className="flex-1 pt-0.5 font-bold leading-snug text-ink">{item.question}</h3>
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="mt-1 shrink-0 text-muted transition duration-300 group-open:rotate-180">
                    <path d="m6 9 6 6 6-6" />
                  </svg>
                </summary>
                <div className="guide-body faq-answer mb-5 mr-5 text-[0.95rem]" dangerouslySetInnerHTML={{ __html: item.answerHtml }} />
              </details>
            ))}
          </div>
        </section>
      )}

      {guide.afterFaqHtml && (
        <div className="guide-body guide-sources mt-12" dangerouslySetInnerHTML={{ __html: guide.afterFaqHtml }} />
      )}

      <RelatedGuides guide={guide} />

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

/** "Read next": one or two other guides as plain links (the in-text links do most of the
 * interlinking; this just offers a clear next step at the end). */
function RelatedGuides({ guide }: { guide: Guide }) {
  const related = relatedGuides(guide);
  if (!related.length) return null;
  return (
    <nav aria-labelledby="read-next" className="mt-12 border-t border-line/70 pt-6">
      <p id="read-next" className="font-mono text-xs font-semibold uppercase tracking-wider text-muted">
        Read next
      </p>
      <ul className="mt-3 flex flex-col gap-2">
        {related.map((item) => (
          <li key={item.slug}>
            <Link href={`/guides/${item.slug}`} className="group inline-flex items-baseline gap-2 font-semibold text-ink transition hover:text-accent">
              <span aria-hidden="true" className="text-accent transition duration-300 group-hover:translate-x-1">
                &rarr;
              </span>
              {item.title}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
