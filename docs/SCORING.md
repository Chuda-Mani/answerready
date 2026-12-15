# How the ReadMySite score works

**Scoring rules version 3.3** · in code: `backend/app/scoring.py` (`SCORING_VERSION = "3.3"`)

## What the score means

The **AI readiness score** (0–100) measures how easy a website makes it for AI tools
(ChatGPT, Perplexity, Claude, Google AI Overviews, Copilot) to **read, understand and quote** it.

- It is **not** a ranking, and it does **not** predict whether any AI tool will cite the site.
  No AI company publishes how it chooses sources.
- **There is no official standard** for "AI readiness". These rules are our own judgment,
  published in full here so anyone can check and question them.
- It is calculated by **fixed rules, not by AI**, so the same site always gets the same score.
- Every lost point is linked to exactly one issue. The issues' "+points" always add up to
  100 minus the score.

## Grades

| Score | Grade |
|-------|-------|
| 70–100 | AI can quote you |
| 45–69 | AI quotes you sometimes |
| 0–44 | AI tools struggle to quote you |

## Two kinds of site

A dental clinic should show its address and opening hours; a developer's portfolio should say who
the person is and link to their profiles. Judging both by the same rules is unfair, so each site
is scored as one of:

| Site type | Examples |
|-----------|----------|
| **Business site** | clinics, shops, restaurants, software, online stores, organisations, publishers |
| **Personal site / portfolio** | a person's portfolio, resume, freelancer or creator site |

**How the type is decided** (code, `backend/app/checks/profile.py`, no AI):

1. Business schema on the site (Organization, LocalBusiness, Dentist...) → **business**.
2. A Person profile schema (and no business schema) → **personal**.
3. Otherwise **personal** only if at least two of these show on the homepage:
   - a first-person introduction ("Hi, I'm …", "I am …", "My name is …") in the first ~120 words
   - personal-site words in the title or main heading (portfolio, resume, developer, designer,
     intern, freelancer, student, writer, researcher…)
   - a link to a personal LinkedIn profile (`linkedin.com/in/…`) or a GitHub profile
4. Anything else → **business**.

The report shows the type and why. If it's wrong, the visitor can run the check again as the
other type (`site_type` in `POST /api/audits`).

## The five areas

| Area | Business site | Personal site | Points |
|------|---------------|---------------|--------|
| 1 | Crawler access | Crawler access | 20 |
| 2 | Structured data | Structured data | 25 |
| 3 | Answer-first content | Answer-first content | 20 |
| 4 | Business details | Profile details | 15 |
| 5 | Question coverage | Sections and titles | 20 |
| | | **Total** | **100** |

---

### 1. Crawler access (20): can AI tools get in? (both types)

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

**Business site**

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **FAQ schema** (`FAQPage` with question + answer pairs) | 3 or more pairs = 10 · 1–2 = 6 · none = 0 | 10 | High (none) / Medium (few) |
| **llms.txt** (`/llms.txt` summary file) | has `# title` and `> summary` = 5 · incomplete = 3 · missing = 0 | 5 | Medium |
| **Readable schema, no errors** | at least one readable schema block **and** no broken JSON-LD blocks | 10 | High (broken) / Medium (none at all) |

**Personal site**

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **Person profile schema** (`Person`, or a `ProfilePage` about a person) | with a name = 10 · without a name = 5 · none = 0 | 10 | High |
| **llms.txt** | as above | 5 | Medium |
| **Readable schema, no errors** | as above | 10 | High (broken) |

- FAQ schema is useful but **not required**: Google shows FAQ results only for some sites now, and
  AI tools mostly need clear answers on the page. So it weighs 10, not 17 as in version 2.
- Only a person who is the page's main subject counts (not an article's author or a company's
  founder).
- A personal site with **no structured data at all** gets **one** issue ("No Person profile",
  covering the Person schema, readable-schema and Person-details points), because one fix solves it.
- llms.txt is new and no large AI company has confirmed it reads it, so it weighs little.
- A server that answers `/llms.txt` with its normal HTML "not found" page counts as missing.
- Schema is read in both JSON-LD and microdata formats. One broken block never hides the others.
- Items that point to each other by `@id` are followed: a FAQPage whose questions are only
  `{"@id": "#q1"}` links (as Yoast, Rank Math and many large sites write them) counts in full.

### 3. Answer-first content (20): how quickly does the homepage say what it is?

We count the words a visitor reads before the first **direct answer** sentence.

| Words before the direct answer | Points |
|--------------------------------|--------|
| 0–60 | 20 |
| 61–120 | 12 |
| 121–200 | 6 |
| over 200, or none found | 0 (High) |
| none in the first 120 words, but the **meta description** has one | 10 (High) |

The meta description (the summary under your title in search results) is a second chance:
search engines and AI search tools see it, so a direct answer there earns half points. The page
text still counts more, because AI answers mostly quote what is written on the page.

A **direct answer** is a 5–50 word statement (not a question):

- Business site: phrases like "*is a / is an / is one of*", "*we offer / we provide / we help*",
  "*offers / provides / specializes*", or an everyday "does" verb after the name ("*makes /
  builds / fixes / teaches / ...*", full list `DOES_VERBS` in `app/checks/answer_first.py`),
  and the business's name (from schema, title or domain) must
  come first, or the sentence starts with "We" / "Our".
  Example: "BrightSmile Dental is a family dental clinic in Vijayawada."
- Personal site: the same, **and** a first-person introduction counts:
  "Hi, I'm Priya Sharma, a UX designer in Pune." · "I build data pipelines for startups."

### 4. Details (15)

**Business details** (business site): from Organization / LocalBusiness schema (and about 50
specific types such as Dentist, Restaurant, HairSalon, AccountingService).

| Check | Points | Severity if lost |
|-------|--------|------------------|
| Has business schema | 5 | High |
| Details, **local business** (customers visit: Dentist, Restaurant...): name, address, phone, opening hours, website, 2 each | 10 | Medium |
| Details, **online business** (Organization, Corporation, NGO, OnlineBusiness, OnlineStore): name 4, a way to contact (phone, email or ContactPoint) 3, website 3 | 10 | Medium |

Online businesses are not asked for an address or opening hours.

**Profile details** (personal site):

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **Links to professional profiles** on the homepage | LinkedIn, GitHub, GitLab, X, Behance, Dribbble, Medium, Kaggle, Hugging Face, Stack Overflow, DEV, Google Scholar, ORCID, YouTube: 2 or more = 5 · 1 = 3 | 5 | Medium |
| **A way to contact you** | an email (`mailto:`) link or a Contact section / page | 5 | Medium |
| **Person schema details** | role (`jobTitle`) 2 · profile links (`sameAs`) 2 · photo (`image`) 1 | 5 | Medium |

### 5. Coverage (20)

**Question coverage** (business site):

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **Questions on the pages** | questions a visitor can see, 2 points each, up to 5: headings ending in "?", click-to-open FAQ accordions (`<summary>`), FAQ lists (`<dt>`), and FAQ schema questions that are also shown on the page (questions hidden in code only don't count). The same question in two places counts once. | 10 | Medium |
| **Good page titles** | 10 × share of pages whose title is present, not generic ("Home", "Contact Us"), 3+ words, at most 65 characters, and not repeated on another page. A title whose only problem is being over 65 characters counts half: search results cut it off, but AI tools still read all of it | 10 | Medium |

**Sections and titles** (personal site):

| Check | Rule | Points | Severity if lost |
|-------|------|--------|------------------|
| **Key sections** | About · Projects or work · Experience · Skills · Contact, 2 each, found in headings, menu links or page addresses | 10 | Medium |
| **Good page titles** | as above | 10 | Medium |

---

## AI-written text

Questions and some fixes are drafted by an open-source AI model and checked by code before they
are shown (evidence must appear on the site, no invented numbers, valid schema). AI text never
changes the score. People are referred to by name or as "they": a name doesn't tell anyone a
person's pronouns, so code rewrites any "he/she/his/her" the model writes (quotes copied from the
site are left exactly as they are).

## Severity levels

| Level | Meaning |
|-------|---------|
| **Critical** | AI tools can't reach or list the site |
| **High** | AI tools can reach the site but struggle to understand or quote it |
| **Medium** | Worth fixing; smaller effect |

## Honesty rules

- Never promise rankings or "you will appear in ChatGPT".
- If a site blocks our check (403, timeout, challenge page), say so. Never report its missing
  data as the site's fault.
- Never say blocking training bots removes a site from AI search.
- Say clearly that there is no official standard and that these weights are our judgment.

## Change history

| Version | Date | Changes |
|---------|------|---------|
| 1 | 2026-12-07 | Crawlers split into search / training / user groups (from each company's docs). llms.txt 8 → 3 points, FAQ schema 12 → 17. Named "AI readiness score". |
| 2 | 2026-12-07 | Added `noindex` check (5). Search bots weighted (Googlebot 5, others 2); training bots 5 → 2. "No broken schema" now needs at least one readable schema block. Online businesses not asked for address or hours. |
| 3 | 2026-12-09 | **Two site types**: business and personal site / portfolio, detected by code, with Profile details and Sections replacing business details and question headings for personal sites, and first-person introductions counting as answer-first. Business sites: FAQ schema 17 → 10 (High, no longer Critical), llms.txt 3 → 5, readable schema 5 → 10. AI text made gender-neutral by code. |
| 3.1 | 2026-12-09 | **Bug fix, same weights**: question coverage counted only headings, so FAQs in click-to-open accordions scored as if they had no questions (a real 21-question FAQ scored about 1). Now also counts accordion and FAQ-list questions, and FAQ schema questions shown on the page. |
| 3.2 | 2026-12-09 | **Bug fix, same weights**: answer-first only knew a few verbs (offers, provides, helps...), so "Answer Ready makes sure the answer mentions you" or "Acme Plumbing fixes leaks" didn't count. Added everyday verbs (makes, builds, fixes, teaches...); the business name must still come first. Issue "Few questions are answered on your pages" renamed "Not enough question-and-answer sections" so it isn't confused with the AI questions count. |
| 3.3 | 2026-12-15 | **Fairness fixes after testing 13 real sites, same weights**: (1) the crawler read the homepage twice (`site.com` and `site.com/`), giving almost every site a false "duplicate title"; (2) FAQ questions linked by `@id` (Yoast, Rank Math, Stripe) were not found, so real FAQs scored 0 of 10; (3) online businesses lost points for having no phone number, now any contact (phone, email or ContactPoint) counts; (4) a title that is only too long now keeps half credit; (5) an answer found only in the meta description earns 10 of 20 instead of 0. |

When the rules change: bump `SCORING_VERSION`, add a row here, and mention it in client reports
so a rule change is never mistaken for the site getting worse.
