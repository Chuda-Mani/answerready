# How the AnswerReady score works

**Scoring rules version 2** · in code: `backend/app/scoring.py` (`SCORING_VERSION = "2"`)

## What the score means

The **AI readiness score** (0–100) measures how easy a website makes it for AI tools
(ChatGPT, Perplexity, Claude, Google AI Overviews, Copilot) to **read, understand and quote** it.

- It is **not** a ranking, and it does **not** predict whether any AI tool will cite the site.
  No AI company publishes how it chooses sources.
- It is calculated by **fixed rules, not by AI**, so the same site always gets the same score.
- Every lost point is linked to exactly one issue. The issues' "+points" always add up to
  100 minus the score.

## Grades

| Score | Grade |
|-------|-------|
| 70–100 | AI can quote you |
| 45–69 | AI quotes you sometimes |
| 0–44 | AI tools struggle to quote you |

## The five areas

| Area | Points |
|------|--------|
| 1. Crawler access | 20 |
| 2. Structured data | 25 |
| 3. Answer-first content | 20 |
| 4. Business details | 15 |
| 5. Question coverage | 20 |
| **Total** | **100** |

---

### 1. Crawler access (20): can AI tools get in?

Read from the site's `robots.txt` file and the homepage's robots meta tag.

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **Search bots allowed** | Googlebot 5 · Bingbot 2 · OAI-SearchBot (ChatGPT search) 2 · PerplexityBot 2 · Claude-SearchBot 2 | 13 | Critical |
| **Homepage can be listed** | No `noindex` (or `none`) robots meta tag on the homepage | 5 | Critical |
| **Training bots allowed** | GPTBot, ClaudeBot, Google-Extended: all = 2 · some = 1 · none = 0 | 2 | Medium |
| User bots | ChatGPT-User, Claude-User, Perplexity-User: shown in the report, not scored (they act for a person and may ignore robots.txt) | 0 | n/a |

- No `robots.txt` (404) means everything is allowed.
- `robots.txt` gives a server error: bots may treat the whole site as blocked, so 0 of the 15 bot
  points, reported as one critical issue.
- Blocking **training** bots does **not** remove a site from AI search (OpenAI says this
  explicitly). It is a valid choice, so it costs only 2 points.
- robots.txt is read by the official standard (RFC 9309): a bot's own rules beat the `*` rules,
  the longest matching rule wins, `Allow` wins ties.

### 2. Structured data (25): does the site give machines its facts directly?

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **FAQ schema** (`FAQPage` with question + answer pairs) | 3 or more pairs = 17 · 1–2 = 11 · none = 0 | 17 | Critical (none) / Medium (few) |
| **llms.txt** (`/llms.txt` summary file) | has `# title` and `> summary` = 3 · incomplete = 2 · missing = 0 | 3 | Medium |
| **Readable schema, no errors** | at least one readable schema block **and** no broken JSON-LD blocks | 5 | High (broken) / Medium (none at all) |

- llms.txt is new and no large AI company has confirmed it reads it, so it weighs little.
- A server that answers `/llms.txt` with its normal HTML "not found" page counts as missing.
- Schema is read in both JSON-LD and microdata formats. One broken block never hides the others.

### 3. Answer-first content (20): how quickly does the homepage say what the business is?

We count the words a visitor reads before the first **direct answer** sentence.

| Words before the direct answer | Points |
|--------------------------------|--------|
| 0–60 | 20 |
| 61–120 | 12 |
| 121–200 | 6 |
| over 200, or none found | 0 (High) |

A **direct answer** is a 5–50 word statement (not a question) with phrases like
"*is a / is an / is one of*", "*we offer / we provide / we help*", "*offers / provides / specializes*".
Example: "BrightSmile Dental is a family dental clinic in Vijayawada."

*Known limit:* the rule checks a sentence's shape, not its meaning. Planned fixes: require the
sentence to mention the business name (step 2g) and let the AI double-check (step 3).

### 4. Business details (15): does the site say who and where it is?

From Organization / LocalBusiness schema (and about 50 specific types such as Dentist,
Restaurant, HairSalon, AccountingService).

| Check | Points | Severity if lost |
|-------|--------|------------------|
| Has business schema | 5 | High |
| Details, **local business** (customers visit: Dentist, Restaurant...): name, address, phone, opening hours, website, 2 each | 10 | Medium |
| Details, **online business** (Organization, Corporation, NGO, OnlineBusiness, OnlineStore): name 4, phone 3, website 3 | 10 | Medium |

Online businesses are not asked for an address or opening hours.

### 5. Question coverage (20): does the site answer the questions people ask?

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **Question headings** | headings ending in "?", 2 points each, up to 5 | 10 | Medium |
| **Good page titles** | 10 × share of pages whose title is present, not generic ("Home", "Contact Us"), 3+ words, at most 65 characters, and not repeated on another page | 10 | Medium |

*Planned (step 3):* the AI lists the real questions people ask about this kind of business and
checks whether the site answers them. That will replace the question-heading count.

---

## Severity levels

| Level | Meaning |
|-------|---------|
| **Critical** | AI tools can't reach or list the site, or a key signal is completely missing |
| **High** | AI tools can reach the site but struggle to understand or quote it |
| **Medium** | Worth fixing; smaller effect |

## Honesty rules

- Never promise rankings or "you will appear in ChatGPT".
- If a site blocks our check (403, timeout, challenge page), say so. Never report its missing
  data as the site's fault.
- Never say blocking training bots removes a site from AI search.

## Change history

| Version | Date | Changes |
|---------|------|---------|
| 1 | 2026-12-07 | Crawlers split into search / training / user groups (from each company's docs). llms.txt 8 → 3 points, FAQ schema 12 → 17. Named "AI readiness score". |
| 2 | 2026-12-07 | Added `noindex` check (5). Search bots weighted (Googlebot 5, others 2); training bots 5 → 2. "No broken schema" now needs at least one readable schema block. Online businesses not asked for address or hours. |

When the rules change: bump `SCORING_VERSION`, add a row here, and mention it in client reports
so a rule change is never mistaken for the site getting worse.
