/**
 * Guides: answer-first articles, one Markdown file each in content/guides/<slug>.md.
 *
 * A guide file looks like this:
 *
 *     ---
 *     title: Does blocking GPTBot remove my site from ChatGPT?
 *     description: One or two sentences for search results (under ~160 characters).
 *     summary: The short answer in 40-60 words, shown in a box at the top.
 *     date: 2026-12-16
 *     updated: 2026-12-16        (optional)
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
 */

import fs from "node:fs";
import path from "node:path";

import { marked } from "marked";

const GUIDES_DIR = path.join(process.cwd(), "content", "guides");
const REQUIRED = ["title", "description", "summary", "date"] as const;
const FAQ_HEADING = /^##\s+frequently asked questions\s*$/im;
const WORDS_PER_MINUTE = 200;

export interface GuideFaq {
  question: string;
  answer: string; // plain text, for the FAQ schema
}

export interface Guide {
  slug: string;
  title: string;
  description: string;
  summary: string;
  date: string; // YYYY-MM-DD
  updated: string; // YYYY-MM-DD, same as date if never updated
  html: string; // the article, rendered from Markdown
  faq: GuideFaq[];
  readingMinutes: number;
}

export function getAllGuides(): Guide[] {
  if (!fs.existsSync(GUIDES_DIR)) return [];
  return fs
    .readdirSync(GUIDES_DIR)
    .filter((file) => file.endsWith(".md"))
    .map((file) => readGuide(file.replace(/\.md$/, "")))
    .sort((a, b) => b.date.localeCompare(a.date)); // newest first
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
  for (const key of ["date", "updated"]) {
    if (fields[key] && !/^\d{4}-\d{2}-\d{2}$/.test(fields[key])) {
      throw new Error(`Guide ${slug}.md: "${key}" must look like 2026-12-16.`);
    }
  }
  const body = match[2].trim();
  return {
    slug,
    title: fields.title,
    description: fields.description,
    summary: fields.summary,
    date: fields.date,
    updated: fields.updated || fields.date,
    html: marked.parse(body, { async: false }),
    faq: extractFaq(body),
    readingMinutes: Math.max(1, Math.round(body.split(/\s+/).length / WORDS_PER_MINUTE)),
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

/** Questions ("### ...?") and answers under the "## Frequently asked questions" heading. */
function extractFaq(body: string): GuideFaq[] {
  const start = body.search(FAQ_HEADING);
  if (start < 0) return [];
  const section = body.slice(start).split("\n").slice(1).join("\n");
  const end = section.search(/^##\s/m); // stop at the next "## " section, if any
  const faqText = end >= 0 ? section.slice(0, end) : section;
  return faqText
    .split(/^###\s+/m)
    .slice(1)
    .map((chunk) => {
      const [question, ...rest] = chunk.split("\n");
      return { question: question.trim(), answer: plainText(rest.join("\n")) };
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
