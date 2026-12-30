/**
 * Guides: answer-first articles, one Markdown file each in content/guides/<slug>.md.
 *
 * A guide file looks like this:
 *
 *     ---
 *     title: Does blocking GPTBot remove my site from ChatGPT?
 *     description: One or two sentences for search results (25 to 160 characters; the build checks).
 *     summary: The short answer in 40-60 words, shown in a box at the top.
 *     date: 2026-12-16
 *     updated: 2026-12-16        (optional)
 *     category: AI crawlers      (optional: a short label shown on the card)
 *     related: what-is-aeo, ...  (optional: slugs of guides to suggest at the end)
 *     featured: true             (optional: the "Start here" guide on the guides page)
 *     draft: true                (optional: never published until removed)
 *     ---
 *     The article in Markdown...
 *
 *     ## Frequently asked questions
 *     ### A question ending with a question mark?
 *     Its answer.
 *
 * Questions under "## Frequently asked questions" also become FAQ schema automatically, so
 * the visible FAQ and the schema always match. Files are read when the site is built, so a
 * new guide goes live with the next deploy. A guide missing a required field stops the
 * build with a clear message, instead of publishing a broken page.
 *
 * Drafts: "draft: true" keeps a guide off the live site (no page, not in the list, sitemap
 * or llms.txt) until the owner approves it. To preview drafts locally, build with
 * SHOW_DRAFTS=1.
 */

import fs from "node:fs";
import path from "node:path";

import { marked } from "marked";

const GUIDES_DIR = path.join(process.cwd(), "content", "guides");
const REQUIRED = ["title", "description", "summary", "date"] as const;
const MIN_DESCRIPTION = 25; // Bing's guideline for meta descriptions: 25 to 160 characters
const MAX_DESCRIPTION = 160;
const FAQ_HEADING = /^##\s+frequently asked questions\s*$/im;
const WORDS_PER_MINUTE = 200;

export interface GuideFaq {
  question: string;
  answer: string; // plain text, for the FAQ schema
  answerHtml: string; // the answer as HTML, for the page
}

export interface Guide {
  slug: string;
  title: string;
  description: string;
  summary: string;
  date: string; // YYYY-MM-DD
  updated: string; // YYYY-MM-DD, same as date if never updated
  draft: boolean; // true = not published yet
  category: string;
  featured: boolean;
  related: string[]; // slugs, as written in the file (checked when the page is built)
  html: string; // the article up to the FAQ, rendered from Markdown
  faq: GuideFaq[];
  afterFaqHtml: string; // anything after the FAQ (e.g. "## Sources")
  readingMinutes: number;
}

/** Words of prose in a guide, without the HTML of figures. */
function proseWords(markdown: string): number {
  return markdown.replace(/<figure[\s\S]*?<\/figure>/g, " ").split(/\s+/).filter(Boolean).length;
}

export function getAllGuides(): Guide[] {
  if (!fs.existsSync(GUIDES_DIR)) return [];
  const showDrafts = process.env.SHOW_DRAFTS === "1";
  const all = fs
    .readdirSync(GUIDES_DIR)
    .filter((file) => file.endsWith(".md"))
    .map((file) => readGuide(file.replace(/\.md$/, "")));
  assertNoDuplicates(all); // drafts included, so a duplicate is caught before it's published
  return all
    .filter((guide) => showDrafts || !guide.draft)
    .sort((a, b) => b.date.localeCompare(a.date)); // newest first
}

/**
 * No duplicates: the same question may be a guide's title OR another guide's FAQ question,
 * never both, and never twice. Stops the build with a clear message. (Near-duplicates are
 * a judgement call: check ideas with "npm run guides:topics" before drafting; docs/GUIDES.md.)
 */
function assertNoDuplicates(guides: Guide[]): void {
  const seen = new Map<string, string>(); // question -> "slug (title|FAQ)"
  for (const guide of guides) {
    const questions = [
      { text: guide.title, where: `${guide.slug} (title)` },
      ...guide.faq.map((item) => ({ text: item.question, where: `${guide.slug} (FAQ)` })),
    ];
    for (const { text, where } of questions) {
      const key = text.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
      const earlier = seen.get(key);
      if (earlier && earlier.split(" ")[0] !== guide.slug) {
        throw new Error(
          `Duplicate guide question "${text}": in ${earlier} and ${where}. ` +
            "Update the existing guide or keep the question in one place only (docs/GUIDES.md).",
        );
      }
      seen.set(key, where);
    }
  }
}

export function getGuide(slug: string): Guide | undefined {
  return getAllGuides().find((guide) => guide.slug === slug);
}

function readGuide(slug: string): Guide {
  const file = path.join(GUIDES_DIR, `${slug}.md`);
  const raw = fs.readFileSync(file, "utf8").replace(/^﻿/, "").replace(/\r\n/g, "\n");
  const match = raw.match(/^---\n([\s\S]*?)\n---\n([\s\S]*)$/);
  if (!match) throw new Error(`Guide ${slug}.md must start with a --- block of details.`);
  const fields = parseFields(match[1]);
  for (const key of REQUIRED) {
    if (!fields[key]) throw new Error(`Guide ${slug}.md is missing "${key}:" in its --- block.`);
  }
  // Search engines cut longer descriptions off, and Bing reports them as an error.
  const length = fields.description.length;
  if (length < MIN_DESCRIPTION || length > MAX_DESCRIPTION) {
    throw new Error(
      `Guide ${slug}.md: "description" is ${length} characters; keep it between ` +
        `${MIN_DESCRIPTION} and ${MAX_DESCRIPTION}.`,
    );
  }
  for (const key of ["date", "updated"]) {
    if (fields[key] && !/^\d{4}-\d{2}-\d{2}$/.test(fields[key])) {
      throw new Error(`Guide ${slug}.md: "${key}" must look like 2026-12-16.`);
    }
  }
  const body = match[2].trim();
  const { main, faqText, after } = splitAtFaq(body);
  return {
    slug,
    title: fields.title,
    description: fields.description,
    summary: fields.summary,
    date: fields.date,
    updated: fields.updated || fields.date,
    draft: fields.draft === "true",
    category: fields.category || "Guide",
    featured: fields.featured === "true",
    related: (fields.related || "").split(",").map((s) => s.trim()).filter(Boolean),
    html: toHtml(main),
    faq: parseFaq(faqText),
    afterFaqHtml: toHtml(after),
    // Figures (inline SVG drawings) are looked at, not read: leave their markup out of the count.
    readingMinutes: Math.max(1, Math.round(proseWords(body) / WORDS_PER_MINUTE)),
  };
}

/** Guides to suggest at the end: the ones named in "related:", then the newest others. */
export function relatedGuides(guide: Guide, count = 2): Guide[] {
  const others = getAllGuides().filter((g) => g.slug !== guide.slug);
  const named = guide.related
    .map((slug) => others.find((g) => g.slug === slug))
    .filter((g): g is Guide => Boolean(g));
  const rest = others.filter((g) => !named.includes(g));
  return [...named, ...rest].slice(0, count);
}

function toHtml(markdown: string): string {
  return markdown.trim() ? marked.parse(markdown, { async: false }) : "";
}

/** Body -> the article before "## Frequently asked questions", the FAQ, and what follows. */
function splitAtFaq(body: string): { main: string; faqText: string; after: string } {
  const start = body.search(FAQ_HEADING);
  if (start < 0) return { main: body, faqText: "", after: "" };
  const section = body.slice(start).split("\n").slice(1).join("\n");
  const end = section.search(/^##\s/m); // the FAQ stops at the next "## " heading, if any
  return {
    main: body.slice(0, start),
    faqText: end >= 0 ? section.slice(0, end) : section,
    after: end >= 0 ? section.slice(end) : "",
  };
}

/** "key: value" lines. Quotes around a value are optional. */
function parseFields(block: string): Record<string, string> {
  const fields: Record<string, string> = {};
  for (const line of block.split("\n")) {
    const found = line.match(/^([a-z]+):\s*(.*)$/);
    if (found) fields[found[1]] = found[2].trim().replace(/^(["'])(.*)\1$/, "$2");
  }
  return fields;
}

/** Questions ("### ...?") and their answers from the FAQ section. */
function parseFaq(faqText: string): GuideFaq[] {
  return faqText
    .split(/^###\s+/m)
    .slice(1)
    .map((chunk) => {
      const [question, ...rest] = chunk.split("\n");
      const answer = rest.join("\n").trim();
      return { question: question.trim(), answer: plainText(answer), answerHtml: toHtml(answer) };
    })
    .filter((item) => item.question.endsWith("?") && item.answer);
}

/** Markdown to plain text: "[OpenAI's docs](https://...)" -> "OpenAI's docs". */
function plainText(markdown: string): string {
  return markdown
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, "")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/[`*_>#|]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

export function formatDate(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}
