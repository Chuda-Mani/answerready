#!/usr/bin/env node
/**
 * Guide topic checker: run it BEFORE drafting a new guide, so we never publish duplicates.
 *
 *   npm run guides:topics                          list every guide's topics, flag overlaps
 *   npm run guides:topics -- "AEO vs SEO"          how close is this idea to what we have?
 *
 * It compares titles, "## " section headings and FAQ questions ("### ...?") of every guide in
 * content/guides (drafts included) by shared meaningful words. The rule (docs/GUIDES.md):
 *   - same main question as an existing guide  -> update that guide instead
 *   - a smaller question a guide already covers -> add it to that guide's FAQ
 *   - clearly different                         -> a new guide is fine
 */

import fs from "node:fs";
import path from "node:path";

const DIR = path.join(process.cwd(), "content", "guides");
const STRONG = 0.6; // share of meaningful words in common: likely the same question
const SOME = 0.35; // worth a look
const STOP = new Set(
  ("a an and are as at be by can do does for from has have how i if in is it its me my of on or " +
    "our should so that the their this to was what whats when where which who why will with you " +
    "your yours vs versus about need get one each all not any more most").split(" "),
);
// Words almost every guide uses: they say nothing about which question a guide answers.
const COMMON = new Set("aeo ai site website guide business".split(" "));

function words(text) {
  return new Set(
    text
      .toLowerCase()
      .replace(/[’']/g, "")
      .replace(/[^a-z0-9.]+/g, " ")
      .split(" ")
      .map((w) => stem(w.replace(/\.$/, "")))
      .filter((w) => w && !STOP.has(w) && !COMMON.has(w)),
  );
}

/** Rough word forms: "difference"/"different" -> "differ", "bots" -> "bot". */
function stem(w) {
  if (w.includes(".")) return w; // keep names like robots.txt, llms.txt
  for (const end of ["ences", "ence", "ent", "ings", "ing", "ed", "es", "s"]) {
    if (w.length > end.length + 3 && w.endsWith(end)) return w.slice(0, -end.length);
  }
  return w;
}

/** 0 to 1: shared meaningful words, relative to both texts (Dice coefficient). */
function similarity(a, b) {
  const [x, y] = [words(a), words(b)];
  if (!x.size || !y.size) return 0;
  const shared = [...x].filter((w) => y.has(w)).length;
  return (2 * shared) / (x.size + y.size);
}

function readGuides() {
  if (!fs.existsSync(DIR)) return [];
  return fs
    .readdirSync(DIR)
    .filter((f) => f.endsWith(".md"))
    .map((file) => {
      const raw = fs.readFileSync(path.join(DIR, file), "utf8").replace(/\r\n/g, "\n");
      const title = (raw.match(/^title:\s*(.+)$/m) || [, file])[1].trim();
      const draft = /^draft:\s*true\s*$/m.test(raw);
      const topics = [{ kind: "title", text: title }];
      for (const m of raw.matchAll(/^##\s+(.+)$/gm)) {
        if (!/^(frequently asked questions|sources)$/i.test(m[1].trim())) {
          topics.push({ kind: "section", text: m[1].trim() });
        }
      }
      for (const m of raw.matchAll(/^###\s+(.+\?)\s*$/gm)) topics.push({ kind: "faq", text: m[1].trim() });
      return { slug: file.replace(/\.md$/, ""), title, draft, topics };
    });
}

const guides = readGuides();
const idea = process.argv.slice(2).join(" ").trim();

if (idea) {
  const matches = guides
    .flatMap((g) => g.topics.map((t) => ({ ...t, guide: g, score: similarity(idea, t.text) })))
    .filter((m) => m.score >= SOME)
    .sort((a, b) => b.score - a.score);
  console.log(`\nIdea: "${idea}"\n`);
  if (!matches.length) {
    console.log("No close matches: a new guide is fine.\n");
  } else {
    for (const m of matches.slice(0, 10)) {
      const level = m.score >= STRONG ? "STRONG" : "some  ";
      console.log(`  ${level} ${Math.round(m.score * 100)}%  [${m.kind}] "${m.text}"  <- ${m.guide.slug}${m.guide.draft ? " (draft)" : ""}`);
    }
    const best = matches[0];
    let advice = "\nSome overlap: read the matches. A new guide is fine only if it answers a clearly different question.\n";
    if (best.score >= STRONG && best.kind === "title") {
      advice = `\nSame question as "${best.guide.title}". Update that guide instead of writing a new one.\n`;
    } else if (best.score >= STRONG) {
      advice =
        `\n"${best.guide.title}" already covers this as a ${best.kind === "faq" ? "FAQ question" : "section"}. ` +
        "Either improve it there, or, if it truly needs a full guide, write the new guide and shorten that " +
        "answer to a sentence plus a link to the new guide.\n";
    }
    console.log(advice);
  }
} else {
  let overlaps = 0;
  for (const g of guides) {
    console.log(`\n${g.title}${g.draft ? "  (draft)" : ""}  [${g.slug}]`);
    for (const t of g.topics.slice(1)) console.log(`   ${t.kind.padEnd(7)} ${t.text}`);
  }
  console.log("\nPossible overlaps between guides (check they answer different questions):");
  for (let i = 0; i < guides.length; i++) {
    for (let j = i + 1; j < guides.length; j++) {
      for (const a of guides[i].topics) {
        for (const b of guides[j].topics) {
          const score = similarity(a.text, b.text);
          if (score >= STRONG) {
            overlaps++;
            console.log(`   ${Math.round(score * 100)}%  "${a.text}" (${guides[i].slug})  ~  "${b.text}" (${guides[j].slug})`);
          }
        }
      }
    }
  }
  if (!overlaps) console.log("   none");
  console.log();
}
