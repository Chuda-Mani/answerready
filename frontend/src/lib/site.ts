/**
 * Facts about ReadMySite itself, in one place: the address, and the FAQ shown on the
 * homepage. The FAQ's visible text and its hidden FAQ schema are built from this same list,
 * so they always match (our own checker only counts schema questions that are on the page).
 */

export const SITE_URL = "https://www.readmysite.in";
export const SITE_NAME = "ReadMySite";
export const CONTACT_EMAIL = "hello@readmysite.in";
export const SITE_SUMMARY =
  "ReadMySite is a free AI visibility checker. It reads your website the way AI tools do, " +
  "gives it an AI readiness score out of 100, and writes ready-to-paste fixes.";
export const SCORING_RULES_URL =
  "https://github.com/Chuda-Mani/answerready/blob/main/docs/SCORING.md";

export const FAQS: { question: string; answer: string }[] = [
  {
    question: "What is ReadMySite?",
    answer:
      "ReadMySite is a free AI visibility checker. Paste your website's address and it reads your " +
      "pages the way AI tools like ChatGPT, Perplexity and Google's AI Overviews do. You get an AI " +
      "readiness score out of 100, a plain-English list of what's missing, and fixes ready to paste.",
  },
  {
    question: "Is the check really free?",
    answer:
      "Yes. The score and the list of issues are free, with up to 3 checks a day. To see the " +
      "ready-to-paste fixes, you enter your email address. There is no sign-up and no payment.",
  },
  {
    question: "Will this get my business into ChatGPT answers?",
    answer:
      "No tool can promise that, and we never will: no AI company publishes how it picks the sites " +
      "it quotes. ReadMySite checks how easy your site makes it for AI tools to read, understand " +
      "and quote you, and helps you fix the common blockers.",
  },
  {
    question: "How is the AI readiness score calculated?",
    answer:
      "By fixed rules written in code, not by AI, so the same site always gets the same score. It " +
      "has five areas: crawler access (20 points), structured data (25), answer-first content " +
      "(20), business or profile details (15) and question coverage (20). The full rules are " +
      "published.",
  },
  {
    question: "What kind of fixes do I get?",
    answer:
      "Code and text you can paste into your site: robots.txt rules for AI crawlers, FAQ and " +
      "business structured data, an llms.txt file, a short answer-first introduction and better " +
      "page titles. Facts we can't find on your site stay as [blanks] for you to fill in, so " +
      "nothing is made up.",
  },
  {
    question: "Does it work for portfolios and personal websites?",
    answer:
      "Yes. ReadMySite spots personal sites and portfolios and scores them on what matters for a " +
      "person: a clear introduction, a Person profile, links to profiles like LinkedIn or GitHub, " +
      "a way to contact you, and clear About, Work and Contact sections.",
  },
];

/** Structured data (JSON-LD) for the homepage: who we are, the free tool, and the FAQ. */
export function homepageJsonLd() {
  const organizationId = `${SITE_URL}/#organization`;
  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization",
        "@id": organizationId,
        name: SITE_NAME,
        url: `${SITE_URL}/`,
        logo: `${SITE_URL}/email/logo.png`, // a 192 px PNG: the most widely supported format
        slogan: "Be the answer.",
        email: CONTACT_EMAIL,
        contactPoint: { "@type": "ContactPoint", contactType: "customer support", email: CONTACT_EMAIL },
        description: SITE_SUMMARY,
        founder: { "@type": "Person", name: "Chuda Mani Kakarla" },
        sameAs: ["https://github.com/Chuda-Mani/answerready"],
      },
      {
        "@type": "WebSite",
        "@id": `${SITE_URL}/#website`,
        name: SITE_NAME,
        url: `${SITE_URL}/`,
        publisher: { "@id": organizationId },
      },
      {
        "@type": "WebApplication",
        name: `${SITE_NAME} AI visibility checker`,
        url: `${SITE_URL}/`,
        applicationCategory: "BusinessApplication",
        operatingSystem: "Any (runs in the browser)",
        offers: { "@type": "Offer", price: "0", priceCurrency: "INR" },
        publisher: { "@id": organizationId },
      },
      {
        "@type": "FAQPage",
        mainEntity: FAQS.map((faq) => ({
          "@type": "Question",
          name: faq.question,
          acceptedAnswer: { "@type": "Answer", text: faq.answer },
        })),
      },
    ],
  };
}

/** JSON for a <script type="application/ld+json">, with "<" escaped (Next.js docs: stops
 * a stray "</script>" in the text from breaking out of the tag). */
export function jsonLdString(data: unknown): string {
  return JSON.stringify(data).replace(/</g, "\\u003c");
}
