import { getAllGuides } from "@/lib/guides";
import { CONTACT_EMAIL, SCORING_RULES_URL, SITE_SUMMARY, SITE_URL } from "@/lib/site";

/**
 * /llms.txt: a short Markdown summary of the site for AI tools (see llmstxt.org).
 * It only reads files, so Next.js builds it once at build time, listing every guide in
 * content/guides automatically.
 */
export function GET() {
  const guides = getAllGuides()
    .map((guide) => `- [${guide.title}](${SITE_URL}/guides/${guide.slug}): ${guide.description}`)
    .join("\n");
  const text = `# ReadMySite

> ${SITE_SUMMARY}

ReadMySite checks five areas with fixed, published rules (no AI in the scoring, so the same site always gets the same score): crawler access for AI search bots, structured data, answer-first content, business or profile details, and question coverage. It measures readiness, not rankings: no tool can promise that an AI will quote a site.

Personal websites and portfolios are detected and scored on what matters for a person (a Person profile, profile links, a way to contact them and clear sections) instead of business details.

## Key pages

- [Free AI visibility check](${SITE_URL}/): paste a website address to get the score, the issues and the fixes
- [Guides](${SITE_URL}/guides): plain-English answers about AI search
- [How the score is calculated](${SCORING_RULES_URL}): every rule and weight, with a version history
- [Privacy policy](${SITE_URL}/privacy): what we store and how to ask for deletion
- [Contact](mailto:${CONTACT_EMAIL}): ${CONTACT_EMAIL}

## Guides

${guides}
`;
  return new Response(text, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
