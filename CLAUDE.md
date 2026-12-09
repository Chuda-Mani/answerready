# ReadMySite

Personal project of Chuda Mani Kakarla. An AEO (Answer Engine Optimization) agent: the user pastes a website URL and gets an AI visibility score, the issues, the questions people ask AI about that business, and ready-to-paste fixes.

The clickable design prototype is `docs/prototype.html` (open it in a browser; turn on "Explain mode" for build notes). Build the real product to match it.

## Brand

- Name **ReadMySite** (domain `readmysite.in`; renamed from "AnswerReady" on 2026-12-09 because answerready.co is an agency selling the same service). Wordmark "Read" + "**MySite**" in orange. Brand line **"Be the answer."** (aspirational, never a promise of rankings); description line "See your site the way AI reads it." The repo folder, GitHub repo and Render service keep the old `answerready` names (internal only).
- Logo and mascot are one character: a friendly robot whose head is a speech bubble, dark screen face with mint eyes and a smile, antenna ending in a spark. Full version with antenna; simple version (no antenna) for tiny sizes. Source: `frontend/src/components/Logo.tsx`.
- Colours: ReadMySite orange (`#C8431A` light / `#FF7A4A` dark, gradient `#FF8A57`→`#D2461B`), mint `#7DEBD0` as the second colour. Light and dark mode everywhere.

## Hard rules

1. **Personal and independent.** This is NOT office work. Never copy code, prompts, configs or content from any employer repo (including any earlier AEO agent built at work). Write everything fresh.
2. **Personal accounts only.** Personal Gmail (kakarlachudamani@gmail.com), personal GitHub (Chuda-Mani), personal API keys. No office keys, servers or cloud accounts. Git in this repo is set to the personal email.
3. **Zero budget, open-source models.** No GPU purchase, no paid APIs in v1.
4. **Secrets never committed.** Keys live in `.env` (gitignored); `.env.example` holds placeholders only.
5. The user is learning: explain each change in plain words, say exactly which file and where, and verify before handing over.

## v1 scope (build this first)

URL box → read the site → score + issues (plain Python code, no AI) → questions + fixes (one open-source model) → email box unlocks the full report → copy fixes.

Not in v1: sign-in, payments, WordPress/GitHub apply, calling ChatGPT/Perplexity to track citations.

## Stack (all free)

| Part | Choice |
|------|--------|
| Frontend | Next.js + Tailwind, hosted on Vercel |
| Backend | Python FastAPI, hosted on Render or Railway |
| Crawler | httpx + BeautifulSoup (Playwright later for JS-heavy sites); `extruct` for JSON-LD/microdata |
| AI model | Groq free API with open-weight models (default `openai/gpt-oss-120b`; check https://console.groq.com/docs/models, models get retired) as primary, OpenRouter free models as fallback, Ollama locally for dev |
| Database | Supabase Postgres (free): audits, leads (emails) |
| Tests | pytest (backend), Vitest/Playwright (frontend) |

## How an audit works

1. `POST /api/audits {url}` creates a job; frontend shows progress (polling or SSE).
2. Fetch homepage + up to ~15 internal links (respect robots.txt for our own crawler, timeouts, size limits).
3. Rule checks (code): crawler access in robots.txt, in three groups taken from each company's own docs: **search** bots (OAI-SearchBot, Claude-SearchBot, PerplexityBot, Googlebot, Bingbot), **training** bots (GPTBot, ClaudeBot, Google-Extended) and **user** bots (ChatGPT-User, Claude-User, Perplexity-User: shown, not scored, since they may ignore robots.txt). Blocking training bots does not remove a site from AI search, so never say it does. Also: FAQ schema, Organization/LocalBusiness schema, llms.txt present, answer-first content (words before first direct answer), title quality.
4. Score = the "AI readiness score", weighted checks computed in code, deterministic: crawler access 20 (search bots 13 with Googlebot 5, homepage not `noindex` 5, training bots 2), structured data 25 (FAQ 10, llms.txt 5, readable schema with no errors 10), answer-first 20, business details 15 (online businesses not asked for address/hours), question coverage 20. Personal sites / portfolios (detected in code) are scored on a Person profile, profile links, contact and key sections instead of FAQ and business details (scoring v3). Full rules: `docs/SCORING.md`. Scoring rules are versioned (`SCORING_VERSION` in `backend/app/scoring.py`); bump it and update `docs/SCORING.md` whenever weights change. It measures readiness, not rankings.
5. AI step: suggest questions people ask about this business type; mark answered / partly / not answered from page text.
6. AI step: write fixes (robots.txt rules, FAQ JSON-LD, business JSON-LD, llms.txt, 40–60 word answer-first paragraph, page titles). Facts not found on the site appear as `[placeholders]`, never invented.
7. Validate every fix in code (valid JSON-LD, word counts) before showing it.
8. Free check shows score + issues; full fixes after the visitor enters an email. Limit 3 free checks per visitor per day (protects the free AI quota).

## Security notes

The backend fetches arbitrary user-supplied URLs: block private/internal IPs and localhost (SSRF), cap redirects, response size and time; never execute fetched scripts.

## Business plan (context)

Free check (lead magnet) → Fix pack, one-time (~₹2,999 / $49) → Monthly AEO plan (~₹1,999–4,999 / $29–99): 2–4 answer-first guides a month on unanswered questions plus a monthly score report. The agent drafts, the user reviews before anything goes to a client. Never promise rankings or "you will appear in ChatGPT".

## Suggested build order

1. Backend skeleton: FastAPI, `/health`, pytest, GitHub Actions CI.
2. Crawler + rule checks + score, fully tested on saved HTML fixtures.
3. AI client (Groq, with OpenRouter fallback) + question and fix generation + validators.
4. Frontend pages from the prototype: home, scanning, report tabs.
5. Email unlock + Supabase storage + rate limit.
6. Deploy (Vercel + Render), record a demo video.
