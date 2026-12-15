# AnswerReady: build notes

My learning notebook for this project: what we built, the tools, how to run it,
and the words I learned. Updated after each finished part.

---

## 1. What AnswerReady does

A visitor pastes a website address. AnswerReady reads the site and gives back:

1. an **AI visibility score** out of 100,
2. the **issues** (why AI tools struggle to find and quote the site),
3. the **questions** people ask AI about that kind of business, and whether the site answers them,
4. **ready-to-paste fixes** (robots.txt rules, FAQ schema, business schema, llms.txt,
   an answer-first paragraph, better page titles).

Free check = score + issues. Entering an email unlocks the fixes. 3 free checks per visitor per day.

---

## 2. The big picture

```
 Visitor's browser                     My server
┌──────────────────┐   "check this    ┌──────────────────────┐
│ FRONTEND         │ ───────────────► │ BACKEND              │
│ the page they    │   website"       │ reads their site,    │
│ see              │ ◄─────────────── │ scores it, asks AI   │
└──────────────────┘   the report     │ for fixes            │
                                      └──────────┬───────────┘
                              ┌──────────────────┼──────────────────┐
                              ▼                  ▼                  ▼
                       Customer's site      AI model          Database
                       (we read it)         (Groq, free)      (Supabase, free)
```

- **Frontend** = what people see. **Backend** = the hidden worker.
- They talk through an **API**: a set of web addresses the backend answers.

---

## 3. Tech stack (everything is free)

| Part | Tool | In plain words | Status |
|------|------|----------------|--------|
| Backend language | Python 3.13 | The programming language for the server | ✅ |
| Web framework | FastAPI | Turns Python functions into web addresses (`def health()` → `/health`) | ✅ |
| Server runner | uvicorn | Runs the FastAPI app and listens for requests | ✅ |
| Downloader | httpx | Downloads web pages | ✅ |
| Page reader | BeautifulSoup | Picks out titles, headings, text and links from a page | ✅ |
| Schema reader | extruct | Reads hidden structured data (JSON-LD) on a page | step 2d |
| Tests | pytest | Runs small automatic checks on the code | ✅ |
| Style checker | ruff | Finds messy or wrong-looking code | ✅ |
| Auto-checks | GitHub Actions (CI) | Runs ruff + pytest on GitHub after every push | ✅ |
| AI model | Groq (main), OpenRouter (backup), Ollama (laptop) | Free open-source AI models (Llama, Qwen) | step 3 |
| Frontend | Next.js + Tailwind | Builds and styles the web pages | step 4 |
| Database | Supabase (Postgres) | Stores audits and emails | step 5 |
| Hosting | Vercel (frontend), Render (backend) | Puts the app on the internet | step 6 |

Already installed on my laptop: Python 3.13, Node.js 24 (needed for Next.js later), git, GitHub CLI (`gh`).

---

## 4. Setup (what's configured)

- **GitHub repo:** https://github.com/Chuda-Mani/answerready (public)
- **Git identity:** Chuda Mani Kakarla, personal Gmail. Personal accounts only, never office ones.
- **Secrets:** go in `.env` (never committed). `.env.example` shows which keys exist, with fake values.
  No keys needed until step 3 (Groq).
- **Virtual environment:** `backend/.venv` holds this project's Python packages, separate from the
  rest of my laptop. Not committed to git.
- **VS Code tip:** Ctrl+Shift+P → "Python: Select Interpreter" → pick the one in `backend\.venv`.

---

## 5. Folder map

```
answerready/
├── CLAUDE.md                 project rulebook (what to build, the rules)
├── README.md                 front page of the GitHub repo
├── .gitignore                files git must never save (.env, .venv, caches)
├── .env.example              template listing the secret keys
├── docs/
│   ├── prototype.html        clickable design (open in a browser, try "Explain mode")
│   ├── SCORING.md            full scoring rules (for me and for clients)
│   └── NOTES.md              this file
├── .github/workflows/
│   └── backend-ci.yml        GitHub's automatic checks
├── frontend/                   the website (Next.js 16 + Tailwind 4)
│   ├── src/app/              pages, layout, globals.css (colours), icon.svg
│   ├── src/components/       Logo, ThemeToggle, header, footer, Reveal, home/UrlForm, report/, robot/ (3D robot)
│   └── src/lib/              api.ts (talks to the backend), robotSignal.ts (URL box → robot messages)
└── backend/
    ├── pyproject.toml        list of Python packages + test/lint settings
    ├── app/
    │   ├── main.py           the FastAPI app (GET /health)
    │   ├── fetcher.py        safe page downloader
    │   ├── parser.py         page reader (title, headings, text, links)
    │   ├── scoring.py        score out of 100 + issues list
    │   ├── crawler.py        reads homepage + up to 15 pages (respects robots.txt)
    │   ├── audit.py          runs every check, returns one report
    │   ├── jobs.py           running/finished checks (in memory until step 5)
    │   ├── config.py         reads settings and keys from .env
    │   ├── ai/client.py      AI connection: Groq → OpenRouter → Ollama
    │   ├── ai/questions.py   questions people ask AI + answered/partly/not answered
    │   ├── fixes.py          ready-to-paste fixes written by code
    │   ├── ai/fixes.py       fixes drafted by AI (FAQ, answer paragraph, titles), checked by code
    │   └── checks/           rule checks (plain code, no AI)
    │       ├── robots.py     AI crawler check (robots.txt)
    │       ├── schema.py     structured data check (FAQ + business schema)
    │       ├── llms_txt.py   llms.txt check
    │       ├── answer_first.py  words before the first direct answer
    │       └── titles.py     page title check
    └── tests/
        ├── conftest.py       shared test settings
        ├── test_health.py    tests for /health
        ├── test_fetcher.py   tests for the downloader
        ├── test_parser.py    tests for the page reader
        ├── test_robots.py    tests for the AI crawler check
        ├── test_schema.py    tests for the structured data check
        ├── test_llms_txt.py, test_answer_first.py, test_titles.py
        ├── test_scoring.py   tests for the score and issues
        ├── test_crawler.py, test_audit.py, test_api.py, test_ai_client.py, test_questions.py, test_fixes.py, test_ai_fixes.py
        └── fixtures/         saved sample pages (made-up businesses) for tests
```

---

## 6. Commands cheat sheet

Run these from the `backend` folder in the VS Code terminal:

| What | Command |
|------|---------|
| Go into the backend folder | `cd backend` |
| Turn on the virtual environment | `.venv\Scripts\activate` |
| Install / update packages | `pip install -e ".[dev]"` |
| Start the server | `uvicorn app.main:app --reload` → open http://127.0.0.1:8000/docs |
| Check a site in the browser | on /docs: **POST /api/audits** → Try it out → `{"url": "example.com"}` → Execute; copy the id into **GET /api/audits/{job_id}** |
| Stop the server | Ctrl+C |
| Run tests | `pytest` (add `-v` to see each test's name) |
| Check code style | `ruff check .` and `ruff format --check .` |
| Auto-fix style | `ruff format .` |

Git (from the main `answerready` folder):

| What | Command |
|------|---------|
| What changed? | `git status` |
| History | `git log --oneline` |
| Save a snapshot | `git add -A` then `git commit -m "message"` |
| Send to GitHub | `git push` |
| See CI results | `gh run list` or the Actions tab on GitHub |

---

## 7. Words I learned

- **API / endpoint:** a web address the backend answers, like `/health`.
- **GET / POST:** GET = "give me something", POST = "here's something, do work with it".
- **Status code:** a number in every web reply. 200 = OK, 404 = not found, 500 = server error.
- **Virtual environment (venv):** a private box of Python packages for one project.
- **Dependency:** a package my code needs (FastAPI, httpx, ...), listed in `pyproject.toml`.
- **Test:** code that checks other code automatically. Green = pass, red = fail.
- **CI (Continuous Integration):** GitHub runs my tests after every push. ✓ green or ✗ red.
- **Lint:** checking code style and common mistakes automatically (ruff).
- **Commit:** a saved snapshot of the code with a message. **Push:** send commits to GitHub.
- **Async (`async`/`await`):** lets the server wait for many slow websites at once instead of one by one.
- **SSRF:** an attack where someone makes my server fetch private addresses (localhost,
  192.168.x.x, the cloud's secret 169.254.169.254). The fetcher blocks this.
- **Redirect:** a site saying "go to this other address instead". We re-check every new address.
- **DNS:** turns a name (example.com) into an IP address (93.184.216.34).
- **Mock / fake:** a pretend version of something (like the internet) so tests are fast and reliable.
- **AEO (Answer Engine Optimization):** making a site easy for AI tools (ChatGPT, Perplexity,
  Google AI Overviews) to find and quote.
- **robots.txt:** a file that tells crawlers (including AI bots) what they may read.
- **Schema / JSON-LD:** hidden structured facts on a page (business name, hours, FAQs) that machines read.
- **llms.txt:** a short summary file that tells AI tools what a site is about.

---

## 8. Build plan and progress

| # | Step | Status |
|---|------|--------|
| 1 | Backend skeleton: FastAPI, `/health`, pytest, CI | ✅ done |
| 2a | Safe page downloader (SSRF protection, limits) | ✅ done |
| 2b | Page reader: title, headings, text, links | ✅ done |
| 2c | AI crawler check (robots.txt) | ✅ done |
| 2d | Structured data check (FAQ, business schema) | ✅ done |
| 2e | llms.txt, answer-first, title checks | ✅ done |
| 2f | Score calculator + issues list | ✅ done |
| 2g | `POST /api/audits` endpoint | ✅ done |
| 3 | AI: questions + fixes (Groq), validators | ✅ done |
| 4 | Frontend pages (Next.js) | 🔨 next |
| 5 | Email unlock, Supabase, 3 checks/day | ⏭️ |
| 6 | Deploy (Vercel + Render), close the DNS-rebinding gap, demo video | ⏭️ |

---

## 9. Log

### 2026-12-03
- **Step 1, backend skeleton.** FastAPI app with `GET /health` → `{"status": "ok"}`, first pytest test,
  GitHub Actions CI (ruff + pytest on every push). Pushed to GitHub; CI green.
- **CI fix.** Updated GitHub actions to v7 to remove the "Node.js 20 deprecated" warning.
- **Step 2a, safe downloader** (`backend/app/fetcher.py`). Only http/https on ports 80/443, blocks
  private/internal IPs (re-checked on every redirect), max 5 redirects, 2 MB, 20 seconds, friendly errors.
  36 new tests with a fake internet; also checked on the real internet. 38 tests total.
- **Decisions.** Keep the name AnswerReady with the tagline "AI visibility checker". Keep the Claude
  co-author line on commits. Buy a domain (.com, about ₹1,000/year) only around step 6;
  free `*.vercel.app` / `*.onrender.com` addresses until then.
- **Known gap.** DNS rebinding: to close before launch (step 6).

### 2026-12-06
- **Notes.** Added this file (`docs/NOTES.md`).
- **Step 2b, page reader** (`backend/app/parser.py`). `parse_html(html, url)` returns the title,
  meta description, meta robots, language, headings (in order), visible text without scripts, menus or
  footer, word count, and unique internal links (same site, www. counts as the same; skips PDFs, images,
  mailto/tel, outside sites). 3 saved sample pages in `tests/fixtures/`, 14 new tests, 52 total.
  Checked on python.org: 934 words, 14 headings, 63 internal links.
- **Lesson.** An unclosed `<title>` swallows the rest of the page (browsers do the same), so a
  failing test can be a wrong test, not wrong code. Always check which one before "fixing".
- **Step 2c, AI crawler check** (`backend/app/checks/robots.py`). Downloads `/robots.txt` and reports
  allowed/blocked for GPTBot (ChatGPT), PerplexityBot, ClaudeBot and Google-Extended (Gemini).
  Follows the robots.txt standard (RFC 9309): a bot's own group beats `*`, the longest matching rule
  wins, Allow wins ties, `*` and `$` wildcards. No file (404) = all allowed; server error = treated as
  blocked. Own small reader instead of Python's `urllib.robotparser`, which doesn't follow "longest
  rule wins". 21 new tests, 73 total. Real sites: nytimes.com and bbc.com block all four bots;
  python.org and github.com allow them.
- **Learned.** AI Overviews use the normal Googlebot; Google-Extended only controls Gemini.
  Many AI tools answer from search results, so think about AI access *and* search access.
- **Ideas for later.** Also check OAI-SearchBot (ChatGPT search), ChatGPT-User and Perplexity-User.
- **Business decisions.**
  - No own CMS. Deliver guides into the client's existing site: (1) Google Doc / copy-ready page,
    (2) a limited Editor login they give us, (3) later, auto-create WordPress *drafts* via an
    application password. No client portal until there are enough clients to need one.
  - Monthly plan = 2–4 guides a month, drafted by the agent, always reviewed by me before delivery.
  - The public repo holds the free audit tool (the showcase). Paid features (guide-writing prompts,
    client workflow) go in a separate **private** repo when we build them.
- **Step 2d, structured data check** (`backend/app/checks/schema.py`). Finds FAQ schema (question +
  answer pairs, HTML stripped, unanswered questions skipped) and business schema (Organization,
  LocalBusiness and ~50 specific types like Dentist, Restaurant, HairSalon), with which details are
  missing (name, address, telephone, opening hours, url). Reads JSON-LD (including `@graph`, lists,
  nested items, `https://schema.org/...` names) and microdata. Counts broken JSON-LD blocks.
  2 new sample pages, 12 new tests, 85 total.
- **Why our own JSON-LD reader.** Tested first: extruct drops *every* JSON-LD block when one is
  broken, which would wrongly say "no business schema". So JSON-LD is read block by block; extruct
  only reads microdata. Lesson: test a library on the awkward case before building on it.
- **Real sites.** wordpress.org: Organization, missing address/phone/hours. python.org: WebSite only.
  apollohospitals.com answered **403** (its firewall blocks bots) and zomato.com never answered.
- **Rule for 2g.** If a site blocks us (403, timeout, challenge page), the report must say
  "this site blocked our check", never "you have no schema". Never tell a client something false.
- **Step 2e, last three checks.**
  - `llms_txt.py`: downloads `/llms.txt`; found / missing / invalid / unreachable. "Invalid" catches
    sites that answer 200 with their HTML "not found" page. Also notes title line, summary line, links.
  - `answer_first.py`: counts words before the first "direct answer" sentence (a 5–50 word statement
    like "X is a ...", "we offer ..."; questions don't count). 60 words or fewer = answer-first.
  - `titles.py`: flags missing, generic ("Home", "Contact Us"), too short (<3 words), too long
    (>65 characters) and duplicate titles.
  - Parser now also keeps `blocks` (each heading/paragraph separately, in order).
  - 37 new tests, 122 total.
- **Real sites.** wordpress.org and docs.anthropic.com have llms.txt; python.org doesn't. All three put
  the answer 100+ words down. mayoclinic.org blocked us (403 "Access Denied"), the 2g rule again.
- **Known limit (answer-first).** The rule checks a sentence's *shape*, not its *meaning*: on python.org
  it picked a sentence about Python lists. Fix: in 2g require the sentence to mention the business name
  (from schema/title/domain); in step 3 let the AI double-check.
- **Step 2f, score + issues** (`backend/app/scoring.py`). `compute_score(pages, schemas, robots, llms)`
  returns the score, 5 area scores (for the report bars), a grade ("AI can quote you" ≥70,
  "AI quotes you sometimes" ≥45, else "AI tools struggle to quote you") and the issues list.
  - Points: crawlers 5 per bot · FAQ schema 12/8 · llms.txt 8/5 · no broken schema 5 ·
    answer-first 20/12/6/0 (≤60/≤120/≤200/more words) · business 5 + 2 per detail ·
    question headings 2 each (max 10) · good titles up to 10.
  - **Promise:** every lost point belongs to one issue, so issue points add up to 100 minus the score.
    A test checks this on every sample page.
  - Issues are built only when points are lost (`lambda`), which avoids a crash on perfect sites.
  - 23 new tests, 145 total.
- **First real reports (homepage only).** wordpress.org 52/100; python.org 47/100. Both lose most
  points on FAQ schema and answer-first.
### 2026-12-07
- **Question: can we trust the score?** Three layers: (1) the *facts* we measure are accurate (standards
  + tests), with known gaps: sites that block us, JavaScript-built sites, answer-first judges shape not
  meaning; (2) the *points* are our judgment (no AI company publishes how it picks sources); (3) *does a
  higher score get quoted more?* is not proven yet. So it's an **AI readiness score**, not a ranking.
- **Fixed a real mistake: the bot list.** Checked each company's docs (OpenAI, Anthropic, Perplexity,
  Google). GPTBot / ClaudeBot / Google-Extended are **training** bots; **search** bots are OAI-SearchBot,
  Claude-SearchBot, PerplexityBot (+ Googlebot for AI Overviews, Bingbot for Bing/Copilot). OpenAI says
  blocking GPTBot does NOT remove you from ChatGPT search, so our old text "ChatGPT can't read or quote
  you" was wrong. **User** bots (ChatGPT-User, Claude-User, Perplexity-User) may ignore robots.txt, so
  they're shown, not scored.
- **Scoring rules v1** (`SCORING_VERSION = "1"`):
  - Crawlers 20 = search bots 3 each (15, blocked = critical) + training bots 5 (all) / 3 (some) / 0
    (blocked = medium; "a valid choice").
  - llms.txt 8 → 3 points (no big AI company has confirmed it reads it); FAQ schema 12 → 17.
  - Report carries `version` and a `HOW_WE_SCORE` text; issue wording made honest.
  - CLAUDE.md updated to match. 6 new tests, 151 total.
- **Real check:** nytimes.com and bbc.com block AI search and training bots but allow Googlebot and
  Bingbot, so they still appear in Google AI Overviews and Bing/Copilot. The old check missed this.
- **Later:** check the score against reality (≈20 real sites by hand; in v2 ask Perplexity/ChatGPT and
  see whether higher scores really get quoted more).
- **Scoring rules v2** (full rules now in `docs/SCORING.md`):
  - **A. noindex check:** a homepage with a `noindex` robots tag loses 5 (critical); Google, Bing and
    AI search won't list it.
  - **B. Search bots weighted:** Googlebot 5, Bingbot / OAI-SearchBot / PerplexityBot / Claude-SearchBot
    2 each (13). Training bots 5 → 2.
  - **C. No free points:** "no broken schema" (5) now needs at least one readable schema block.
  - **D. Fair to online businesses:** Organization / Corporation / NGO / OnlineBusiness / OnlineStore
    aren't asked for address or hours (name 4, phone 3, website 3).
  - Not done: **E** (split FAQ into visible text + schema), better in step 3 with the AI.
  - 11 new tests, 162 total. wordpress.org 52 → 50 (business 9 → 12, but llms.txt worth less);
    python.org 47.
- **Step 2g-1, audit engine.**
  - `crawler.py`: homepage + up to 15 internal pages, 5 at a time, 45 s limit. Respects robots.txt for
    our own bot (AnswerReadyBot). Stops honestly if the site blocks us (401/403/429 or a bot-check page)
    or its robots.txt forbids bots. Flags JavaScript-built homepages (little text, many scripts).
  - `audit.py`: `run_audit(url)` runs robots.txt → llms.txt → pages → schema → score, reports progress
    steps, returns one JSON-ready report with status `done` / `blocked` / `failed`.
  - Answer-first now needs the business's **name before "is a / offers"** (or "We/Our ..."). Names come from
    schema, title parts and domain (`name_keys`). python.org now finds "Python is a programming language..."
    instead of the sentence about lists.
  - **Bug the tests caught:** we fetched `/llms.txt` even when robots.txt forbade all bots. Now robots.txt is
    read first and llms.txt only if allowed (else `not_checked`).
  - 26 new tests, 188 total.
- **Real audits:** wordpress.org 53 (15 pages, 6.8 s), python.org 45 (16 pages, 8.5 s); mayoclinic.org and
  nytimes.com blocked us (403) → reported honestly, no made-up score.
- **Step 2g-2, the API.** `POST /api/audits {url}` answers at once (202) with a job id and runs the check in
  the background; `GET /api/audits/{id}` returns each step's state (waiting / running / done / skipped) and
  the report when finished. Bad addresses get a 400 with a clear message. Jobs are kept **in memory** (max 500,
  lost on restart) until Supabase in step 5. `Annotated[..., Depends(...)]` lets tests swap in fakes.
  10 new tests (198 total), including a real audit end to end on a fake site.
- **Polling** = the website asks "how far along?" every second; that drives the scanning screen.
- **Real run through the server:** wordpress.org → 56/100, 16 pages. Earlier 53 with 15 pages: the rules are
  fixed, but **a page that fails to load can shift the score a few points.** Show "pages read" next to it.
- **Step 2 is complete.** The backend can check any public website and return a full report.
- **Step 3a, AI connection** (`backend/app/ai/client.py`, `backend/app/config.py`).
  - Groq, OpenRouter and Ollama all use the same "OpenAI-style" chat API, so one client tries them in order:
    Groq (`openai/gpt-oss-120b`) → OpenRouter (`openrouter/free`) → Ollama (laptop). Model names from
    each provider's docs; changeable in `.env`.
  - Asks for **JSON** (`response_format: json_object`); pulls the JSON out even if the model adds text or
    `<think>` notes. On 429 "too many requests" waits (max 10 s) and retries once, then moves on.
  - Keys only in `.env` (read with python-dotenv); placeholders count as "not set"; keys never appear in
    error messages or `repr`. Tests use a fake AI, so CI needs no secrets. 18 new tests, 216 total.
  - **Groq key:** created with my personal Gmail, 90-day expiry; a separate key for the live server in step 6.- **First real Groq call.** Key accepted, but `llama-3.3-70b-versatile` answered **404 model_not_found**:
  Groq has retired it (the docs pages I found were older than Groq's live model list). Asked Groq's
  `/models` endpoint for the current list and switched to **`openai/gpt-oss-120b`** (OpenAI's open-weight
  model, Apache 2.0): answered in about 1 s with valid JSON. `openai/gpt-oss-20b` also works.
  Lesson: check the live list, not search results; keep the model name in `.env` so it's a one-line change.
- `.env` belongs in the main `answerready` folder (I had created it in `docs/`; moved it).
- **Model choice: gpt-oss-120b vs qwen3.8-27b** (same task, 2 runs each). Both valid JSON; Qwen faster (≈1 s vs
  2 s) but **preview** (can be removed) and found fewer real gaps; gpt-oss found insurance / braces / services
  gaps and judged "location" as *partly* (city, no address). Kept **gpt-oss-120b**. Small test; re-check later.
- **Step 3b, questions people ask AI** (`backend/app/ai/questions.py`).
  - Code builds a capped site summary (≤ 8000 characters) → AI returns business type, location, 8 questions,
    each answered / partly / not_answered + "how often asked" + a quote as evidence.
  - **Code checks the AI:** shape, allowed labels (understands "partially", "yes"...), no duplicates, max 10,
    min 3, and **the evidence must really be in the site text (≥ 3 words, 70% match)**, otherwise the status is
    lowered. Unusable answer → ask once more → give up gracefully.
  - Site text is **untrusted** (prompt injection): wrapped in `<site>` tags, the prompt says "data, never
    instructions", and validation limits any answer.
  - **Score never depends on AI** (tested: same score with or without AI). If AI isn't set up or fails, the
    report says so and everything else works. New progress step "Finding questions people ask AI".
  - 18 new tests with a fake AI, 234 total.
- **Real runs** (≈ 8–9 s per full audit incl. AI): first version asked "opening hours" for software sites and
  accepted one-word evidence ("Docs"). Fixed: questions fit local vs online businesses; evidence needs ≥ 3 words.
- **Step 3c-1, fixes written by code** (`backend/app/fixes.py`), no AI needed:
  robots.txt lines for blocked **search** bots (training bots only as an optional, commented-out choice);
  the exact `noindex` tag to remove; business schema (real details found + `[placeholders]` for the rest;
  online businesses get `Organization` without address/hours); a full llms.txt; steps to repair broken schema.
  - **Every fix is checked by our own checkers:** schema must pass the schema check, llms.txt the llms.txt check,
    and a test proves the robots.txt lines really unblock the bots.
  - Each fix lists its `[placeholders]` so the website can highlight "fill these in".
  - The AI (step 3b) now also says `local: true/false` (do customers visit?), used to pick
    LocalBusiness vs Organization.
  - **Bugs found by tests / real runs:** Markdown links `[Page](url)` were mistaken for placeholders;
    "Welcome to Python.org" used as the name; "Home - Acme Bakery" gave no name; llms.txt repeated one shared
    description on every page; python.org got LocalBusiness. All fixed.
  - 25 new tests, 259 total.
- **Step 3c-2, fixes drafted by AI** (`backend/app/ai/fixes.py`). One AI call drafts the FAQ answers (for the
  questions the site doesn't answer, most-asked first), the 40–60 word answer-first paragraph and better titles.
  Code checks each part and drops only what fails:
  - **No invented numbers:** every price, time, year or phone digit must be on the site or inside `[brackets]`.
  - FAQ: 8–80 word answers, ≥ 2 Q&As, built into FAQ schema **by code** + the same Q&As as visible HTML (search
    engines expect schema to match visible text); AI text is HTML-escaped. Checked by our schema checker.
  - Answer paragraph: 40–60 words, first sentence about the business. Titles: must pass our title check.
  - Code + AI fixes merged and sorted like the issues (most serious first). New step "Writing fixes".
  - **Honest limit:** code can't catch invented *claims in words* (python.org FAQ said Python "may run slower
    than compiled languages", which the site never says). Prompt tightened ("if the site doesn't say it, don't
    state it") and every AI fix says **"AI draft: check every fact before publishing."** I review before clients.
  - Fake-AI bug: the test fake crashed when it ran out of answers; now it raises AIError like the real client.
  - 21 new tests, 280 total. Real run: python.org full audit incl. AI questions + fixes ≈ 11 s.
- **Step 3 is complete.** URL → score + issues + questions + ready-to-paste fixes.
### 2026-12-07 (frontend)
- **Frontend choices** (asked: "make it look excellent", 3D, a cute robot, charts):
  Next.js + Tailwind; **Three.js via React Three Fiber + drei** for a friendly robot built from simple shapes in
  code (original mascot, no model file, loads *after* the page, pauses off-screen, 2D robot on phones, still for
  "reduce motion"); **Motion** for UI animation; **Recharts** for charts (score ring, radar for 5 areas, donut for
  questions, bars for points per fix, bot grid). Robot only on home + scanning screens, not on the report.
  Robot style: **friendly**. Light **and** dark mode.
- **Step 4a, frontend setup** (`frontend/`). `create-next-app` → Next.js **16.5**, React 19, Tailwind **4**.
  Its `AGENTS.md` says this Next.js has breaking changes: read `node_modules/next/dist/docs/` first.
  Did that for fonts, cache components, app icons, CSS.
  - Design tokens (prototype colours, light + dark) in `globals.css` as Tailwind classes (`bg-panel`,
    `text-ink`, `text-accent`...). Fonts self-hosted by `next/font` (no requests to Google).
  - **Logo:** a rounded speech bubble ("answer") with a check mark ("ready") whose tip ends in a spark (AI);
    warm orange gradient; wordmark Answer**Ready**. Also the browser-tab icon (`src/app/icon.svg`).
  - Light/dark with **next-themes**: follows the device, sun/moon button, remembered, no flash on load.
  - Checked with headless Edge screenshots (light, dark, and phones at 390/360 px inside frames, because
    Edge can't make a window that narrow).
  - **Frontend CI:** lint + build on every push to `frontend/`.- **Brand refresh (my call, asked to pick the best).** Feedback: v1 logo (bubble + check) was clean but
  common, and the page looked like a template. Memorable brands have *one character, one colour, one moment*:
  - **Character:** logo = mascot = a friendly robot whose head is a speech bubble (the answer), dark screen face
    with mint eyes + smile, antenna ending in a spark (AI). Full version (with antenna) and a simple version
    (no antenna, bigger face) because the full one got muddy at 16 px. The 3D robot (4e) will match it.
  - **Colour:** AnswerReady orange everywhere; mint `#7DEBD0` as second colour.
  - **Moment (planned, 4d):** animated score reveal + a shareable score card ("My site is 56% AI-ready")
    so every shared score advertises AnswerReady.
  - **Brand line: "Be the answer."** Short, repeatable, no ranking promise. In hero, footer, page title.
  - Brand rules added to CLAUDE.md. Checked by rendering the logo at 16–140 px on light and dark.
- **Lesson:** a leftover `next start` server kept serving the old build (unstyled screenshot). Stopping
  `npm` doesn't stop the Node process it starts; stop whatever listens on the port instead.- **Supabase (step 5):** a free online database to *remember* reports (shareable links), lead emails and the
  3-checks-a-day counts. `SUPABASE_URL` + `SUPABASE_KEY` (backend only, secret). Not needed until step 5.
- **Step 4b, home page + CORS.**
  - **CORS** = the backend's list of websites allowed to call it from a browser. Only `http://localhost:3000`
    for now (`ALLOWED_ORIGINS` in .env; add the real site address at launch). Tests prove another site is refused.
  - `frontend/src/lib/api.ts`: `startAudit` / `getAudit`, friendly messages (backend's own 400 reason,
    "couldn't reach AnswerReady" when it's down). Backend address from `NEXT_PUBLIC_API_URL`
    (`frontend/.env.example`; NEXT_PUBLIC values are visible in the browser, so never secrets).
  - Home page: floating robot, URL box (quick browser check, then backend), AI tools row, How it works (4 cards),
    What we check (5 areas with points + honesty link to SCORING.md), dark "Be the answer." call to action.
    **Motion** fade-ins on scroll, off for "reduce motion". `/check/<id>` placeholder inside `<Suspense>`
    (Next 16 rule for pages that read the address).
  - **End-to-end test with Playwright** driving the installed Edge (playwright-core in the scratchpad, no big
    download): empty box, "hello world", `ftp://` (backend refuses, its reason shown), `example.com` → moves
    to `/check/<id>`; phone width has 0 px sideways overflow.
  - **Lesson:** full-page screenshots showed blank sections because scroll fade-ins only start when scrolled
    into view; scrolling gradually like a visitor showed everything. 3 new backend tests (283 total).- **First real check from the website failed: "We couldn't reach AnswerReady".** Causes: (1) `next dev` ran on
  **3001** because 3000 was busy, and CORS only allowed 3000 → now any `localhost` / `127.0.0.1` port is
  allowed (lookalike domains still refused, tested); (2) my earlier e2e test had used port 8000 too and its
  clean-up broke the reload watcher of my running backend, leaving an **old copy holding port 8000** (two
  listeners, Windows sent requests to the old one). Found with netstat; I stopped the leftover (PID 53400).
  **Rule now: automated tests use ports 8001 / 3100 only.**
- **First real report: my own portfolio** scored 20/100 (crawlers 20/20, everything else 0). Not answered:
  how to contact me, freelance services/rates, where I'm based. The AI wrote "he" → prompts now say "use the
  name or 'they'; never guess he/she".
- **Step 4c, scanning screen** (`/check/<id>`): polls once a second; robot with a mint scan line; progress bar;
  6 steps (waiting / spinner / ✓ / skipped); timer + rotating "Did you know?" tips; score count-up when done
  (full report page = 4d); honest screens for blocked, robots-disallow, unreachable, expired (404) and offline.
  - Next.js 16 keeps the previous page alive but **hidden** after navigation (instant Back), so tests must
    match exact text. `next dev` builds into `.next/dev`, so `next build` can run at the same time.
  - E2E on test ports: example.com finished in 11.9 s; mayoclinic.org → "This site blocked our check";
    unknown id → "This check has expired"; phone 0 px overflow.- **Step 4d-1, the report** (`frontend/src/components/report/`), shown on `/check/<id>` when the check is done.
  - Followed the **dataviz guidelines** (read before writing chart code): pick the form first, colour last,
    *validate colours with the script, never by eye*. This changed my plan:
    - 5 areas → **meter list** (name, bar, "12/20"), not a radar chart (radars are hard to read precisely).
    - Questions → **tall segmented bar** (answered / partly / not) + legend + the full list as table view, not a donut.
    - Points per fix → **ranked bars**, largest first, one hue (brand orange), "+17" at the tip.
    - Score → one **hero number** (same sans font, proportional digits) inside a ring meter; "Now 45 → Fix the top 3: 97"
      (not "after all fixes", which is always 100 by design).
    - AI bots → grid with ✓/✕ **icon + label**.
  - **Validator caught a real problem:** my old green/amber/red failed colour-blind separation (4.8, needs ≥ 8) and
    normal-vision distinctness (13.5, needs ≥ 15). Switched charts/badges to the validated status set
    (#0aac23 / #fbb315 / #dc3c3d): 8.9 and 26.4. Amber is light by design → always icon + label.
  - No chart library needed: plain HTML/SVG (lighter, full light/dark control). Recharts skipped.
  - Tabs: Issues (points chart + cards), Questions (bar + list with evidence), Fixes (copy buttons, `[placeholders]`
    highlighted, "AI draft" labels, copy all), AI bots (search / training / user). "How this score works" at the end.
  - Fixed during testing: Tailwind can't see class names built in code (icon circles had no colour) → write them
    out in full; PowerShell treats `[id]` as a wildcard → use literal paths; evidence had double quotes → backend
    strips them; long fix lines → wrap; phone tabs hid Fixes/AI bots → short names, counts hidden on phones.
  - E2E (test ports): python.org report, every tab, light/dark/phone, copy button really copies; 0 page errors.- **Step 4d-2, shareable score card** (`report/ShareCard.tsx`): a 1200×630 PNG (LinkedIn/WhatsApp preview size)
  drawn in the browser on a canvas: robot, AnswerReady, website, grade, score ring, "Be the answer.". Always the dark
  brand look. Buttons: Download image, Share (phone share menu with the image), Copy link, Share on LinkedIn.
  Honest wording: "AI readiness score 56/100", not "56% AI-ready". Link sharing only useful once online (step 6).
  Fixed during testing: very long names shrank unreadably → now wrap onto two lines at a dot/dash; "Fix the top 1"
  → "Fix the top issue". Tested with a pretend report (intercepted API call) and the real downloaded PNG.- **Step 4e-1, the 3D robot** (`frontend/src/components/robot/`). Three.js via **React Three Fiber 9** + **drei 10**
  (checked: they support React 19.3). Built only from simple shapes in code (rounded box head + flattened cone tail,
  dark screen, glowing mint eyes/smile, antenna, extruded 4-point spark): matches the logo, no model file.
  Floats, blinks every 2.5–5.5 s, turns to follow the mouse anywhere on the page, spark twinkles; soft contact shadow.
  - `HeroRobot.tsx`: flat robot first (instant), 3D loaded afterwards with `next/dynamic` (`ssr: false`) and
    faded in; **reduce motion or no WebGL → flat robot only**; pauses (`frameloop="never"`) when scrolled away;
    phones/touch get lower resolution and no antialiasing.
  - Tested in headless Edge with the software 3D renderer: canvas renders, follows the mouse left/right, no errors,
    no 3D with reduce motion. First version looked brownish and the tail like a spike → brighter lights and colour,
    tail flattened and tucked in.- **Feedback: make the robot cuter; edges too sharp; text too big, too much scrolling.**
  - Measured first: laptop page 3.0 screens (≈3.7 on my 1280×800 scaled screen), headline 60 px, body 18 px; phone
    4.7 screens. My laptop has no touch screen, so it already got full 3D quality: the "sharp edges" were the
    **shape** (boxy head, tight corners, hard shiny highlights), not a quality setting.
  - **Cuter robot:** much rounder squishy head (corner radius 0.5), rounded screen, soft matte "toy" finish (sheen,
    little clearcoat), bigger eyes with white sparkles, pink blush cheeks, softer wider smile, rounded tail, happy
    head tilt, a little hop every 5–9 s, softer lighting, antialiasing always on.
  - **Shorter page:** headline 46 px, section titles 30 px, body 16–17 px, ~30% less spacing, robot area 220 px.
    Now 2.5 screens on a laptop, 4.1 on phones; robot + headline + URL box fit in the first view.- **Step 4e-1b, the robot as a typing buddy** (asked: robot hidden while typing; it should watch the box, talk, wink).
  - **Side-by-side hero on laptops** (text + URL box left, robot right; stacked on phones, robot 210 px): at
    1280×650 the URL box ends at 426 px, so robot + box are visible together without scrolling.
  - `lib/robotSignal.ts`: a tiny external store; the URL box reports focus, text and key presses.
  - Robot **turns to look at the URL box** while it's focused and **nods on each key press**; **winks** one eye
    every 7–13 s (plus normal blinks).
  - **Speech bubble** (HTML, aria-hidden): idle messages every 5.5 s ("Hi there! 👋", "Paste your website and I'll
    read it like an AI does.", ...), "Type your website, like yourbusiness.com ✍️" on focus, and
    "Ooh, <site>! Press 'Check my site' when you're ready." once a site is typed. Grows upwards (anchored by its
    bottom) so it never covers the robot; first message shows without waiting for an animation.
  - Debugging lesson: a "missing" bubble on phone turned out to be the test (two software-3D pages in one browser);
    asked the browser what was drawn there instead of guessing, then photographed with and without 3D.
### Step 4 visual pass ("make all the CSS look good; make the analytics impressive")
- **Atmosphere** (`Aurora.tsx` + `globals.css`): soft blurred brand-colour blobs (orange, coral, mint, yellow;
  violet in dark mode), faint grain, frosted-glass panels, gradient headline + icons, sparkles around the 3D robot.
  Night variant for always-dark panels (the CTA band looked muddy brown with light colours). Styles in the
  `components` layer so Tailwind utilities can override them. Button gradient darkened for contrast (4.9 / 5.8 : 1).
- **Report redesign:** hero band with the **robot reacting to the score** (mood: happy / neutral / encouraging, never
  sad; tips in its bubble), glowing score ring, grade pill, **"Your potential" bar** (now → after top 3 fixes),
  4 count-up stat tiles, five-area meters with **tooltips** (hover + keyboard), **Biggest wins** cards with
  "See the fix →" (switches tab, scrolls, highlights the fix), tabs with a sliding underline, panels and lists that
  fade/slide in. Chart rules kept (forms, validated status colours, icon + label, values always readable).
- **Performance lesson (measured, not guessed):** the test browser's software renderer drew 1–2 frames/s on any 3D
  page, so it can't judge real speed; but switching **glass blur** off made screenshots 5× faster, so live blur is
  the costly part. Now: blur 16 → 10 px, report/scanning aurora **still** (no drift behind glass), and **phones +
  "reduce transparency"** get solid panels without live blur. Look checked with 3D off.
- **Phone bug:** one-line ("truncate") titles made a single-column grid as wide as the longest title, pushing the
  five-area card off screen → `grid-cols-1` (column = screen width). Stat labels wrap instead of cutting off.
- Replayed a **saved real report** in tests (intercepted API call): fast, repeatable, no AI calls.
- **Bold, animated charts:** 270° **score gauge** (gradient arc with glow, moving tip, ghost arc of the score after the
  top 3 fixes, "↗ N possible" pill); **"Your 100 points"** grid (one square = one point: filled teal = earned,
  hollow = missing, grouped by issue; hover/focus an issue and its squares light up orange, click opens its fix);
  thick glowing **five-area meters** with a one-time shimmer and count-up; **racing points bars** (hover dims the
  rest); a **questions bar** that fills piece by piece; and an **AI access map** (robot in the middle, bots on three
  rings — search, training, user — solid green line = allowed, broken red line = blocked, ✓/✕ on every node).
  Everything animates when scrolled into view. New colours teal `--viz-earned` + orange `--viz-focus` passed the
  colour-blind checks in light and dark (red next to green failed, so the grid uses filled vs hollow + teal/orange).
- **Map layout lesson:** spreading each ring separately put some bots at the same angle, so lines ran through other
  bots. Now all 11 bots have their own direction, 30° apart; inner bots sit at the sides (sideways labels never cross
  an outer line), outer bots at top and bottom, and the bottom is kept free for the ring names.
- **Fixes tab makeover** (`components/report/fixes.tsx`): a **"Your fix pack" banner** (number of fixes, points they
  are worth, big "Copy all fixes" button) with a **score-climb bar**: tick "Mark as done" on a fix and the bar grows
  and the number counts up (e.g. 45 → 82). It's an estimate; the banner says to run a new check once fixes are live.
  Fixes are **numbered steps** joined by a line (same order as Biggest wins); a done step turns teal with ✓.
  Each fix shows an icon, +points, severity, AI draft / rules, a **"Where to paste it"** box, and an
  **editor-style code window** (file type, line numbers, light syntax colours, glowing `[placeholders]`, long code
  folds after 14 lines). Prose (the answer paragraph) uses the reading font, code the code font.
  Lesson: a `<code>` tag forces the code font, so it has to be told to inherit; font ligatures turned `<!--` into
  an arrow, so ligatures are off in code.
- **Bug: robot turned into a white box with a sad-face icon** after typing in the URL box. Cause: the "can this device
  do 3D?" test made a new WebGL context on *every* render (React re-runs that check each render, and the hero robot
  re-renders on every key). Browsers allow ~16 contexts, then kill the oldest, which was the robot's. Proved it with
  a test: 24 keys made 25 contexts and the browser warned "Too many active WebGL contexts". Fix: test once per page
  and hand the test context back; after the fix, 24 keys made 0. Safety net: if the browser still drops the robot's
  context, the flat robot shows instead, and 3D comes back when the context is restored.
- **Bug: "Show my fixes" seemed to do nothing.** It switched tabs, but the tabs are far below the hero, so nothing
  visible changed. Now it also scrolls down to the tabs.
- **Step 5a – Supabase set up** (personal account, free plan, Mumbai region). Data API on, auto-grant **off**,
  RLS **on**. Only the backend talks to the database, with the **secret** key in `.env`; the website never does,
  so the `NEXT_PUBLIC_...` setup Supabase suggests was skipped on purpose.
- **Step 5b – Saved reports.** `backend/db/schema.sql` creates `audits` (each check: status, score, full report
  as JSON, steps) and `leads` (for 5c), with two locks: public access revoked, Row Level Security on.
  `app/db.py` saves/loads through Supabase's Data API with plain httpx (no new library). Running checks stay in
  memory (fast polling); each check is saved when it starts and when it ends. Opening a link looks in memory, then
  the database, so links survive restarts. Database down → the check still works (logged), and an old link says
  "try again" (503), not "not found". Ids are checked (32 hex characters) before any database call. A check cut off
  by a restart shows "interrupted, please run it again". 16 new tests with a fake Supabase; a live round trip
  (save → load → delete) worked against the real database, and a request without a key was refused (401).
- **Step 5c – Email unlock.** Reports are sent **without fix code** until unlocked (titles, points and
  where-to-paste notes stay, so visitors see what's waiting). Locked is the default in `Job.to_dict()`; only the
  database save asks for `full=True`. `POST /api/audits/{id}/unlock {email, consent}` checks the email
  (`app/leads.py`: real-looking, no throwaway inboxes), needs the consent box ticked, saves the email to `leads`
  with the **exact consent sentence** (kept in one place, `CONSENT_TEXT`, and sent to the website so the shown and
  stored text can't differ), and sets `audits.unlocked_at`, so the link stays unlocked. Emails never go in logs; if
  the lead can't be saved, the visitor still gets the fixes (logged). Consent text is honest: no automatic emails
  yet, "reply stop" to unsubscribe. Website: an unlock panel (robot + lock, email box, consent checkbox, clear
  errors), locked code shown as blurred bars (no real text to un-blur), "Unlock with your email" jumps to the box.
  32 new backend tests (338 total); browser test confirmed no fix code in the page while locked.
  New column: `alter table public.audits add column if not exists unlocked_at timestamptz;`
- **Step 5d – 3 free checks per visitor per 24 hours** (`app/limits.py`). A visitor = their IP, stored only as
  a **keyed hash** (HMAC-SHA256 with `VISITOR_HASH_SECRET`): a plain hash of an IPv4 address can be reversed by
  trying all ~4 billion, a keyed one can't. Only running/finished checks count (failed ones used no AI); the URL is
  checked first so a typo is never "come back tomorrow". The 4th check gets 429 + Retry-After and "You can run
  another in about 5 hours". Localhost is never limited. Database down → visitors are let through (logged).
  Behind the host's proxy, only the address the proxy adds (end of X-Forwarded-For) is trusted, so faked headers
  don't help (`TRUSTED_PROXY_HOPS`, set in Step 6). Caught a subtle bug before it shipped: reloading a saved report
  without its hash and saving it again would have erased the hash, so it's now loaded too. 20 new tests (358);
  the count query verified against the real database (then cleaned up).
- **Step 6 prep.** (1) **DNS rebinding closed:** the downloader now connects to the exact IP it checked
  (`pin_to_ip`), sending the site's name in the Host header and as the HTTPS name (SNI), so certificates are still
  checked against the real name. Proven on real sites (python.org, Cloudflare, Vercel, Google) and by pointing
  example.com at Google's server: refused with "certificate is not valid for 'example.com'". IPv4 preferred.
  (2) **"Waking up our server…"** shows if starting a check takes over 4 s (free Render sleeps after 15 min).
  (3) **`render.yaml`** Blueprint: backend/ folder, Singapore, free plan, /health check, secrets typed into
  Render's dashboard (never in the file), `VISITOR_HASH_SECRET` generated by Render, `TRUSTED_PROXY_HOPS=1`
  (Render appends the visitor's address to X-Forwarded-For; to be verified live with `DEBUG_CLIENT_IP=1`).
  Python pinned to 3.13 (`backend/.python-version`). Clean `pip install .` + start tested in an empty environment.
- **Step 6 – backend live on Render** (`https://answerready-api.onrender.com`, Singapore, free). Verified: health,
  our API, bad input handled, database reachable. **Visitor address, measured live** (diagnostic `DEBUG_CLIENT_IP`,
  then removed): requests go visitor → Cloudflare → 2 Render layers, and reach the app through a local relay
  (connection = 127.0.0.1). First guess `TRUSTED_PROXY_HOPS=1` picked Render's own address, which would have put
  **every visitor in one shared 3-a-day limit**; uvicorn also trusted forwarded headers (`connection=6.6.6.6`).
  Fixes: trust **`CF-Connecting-IP`** (Cloudflare sets it and returns 403 to anyone faking it), fallback 3rd
  from the end of X-Forwarded-For, `--no-proxy-headers`, never fall back to a fakeable address, and behind a
  proxy nobody counts as "local". Final live test: fake 6.6.6.6 ignored, chosen = the real address.
  Lessons: test on the real host; Render keeps existing env values when render.yaml changes; and verify that an
  edit really applied (one render.yaml change silently hadn't).
- **Scoring v3: fair scores for personal sites.** My own portfolio scored 20/100 because every site was judged as a
  business (FAQ, business details, "X is a…" sentences). Now code decides the **site type** (business schema →
  business; Person schema → personal; else 2 of: first-person intro, portfolio words in title/H1, LinkedIn `/in/` or
  GitHub link). Personal sites are scored on a **Person profile** schema, profile links, a way to contact, key
  sections (About, Work, Experience, Skills, Contact), and "Hi, I'm …" counts as answer-first. Business weights
  changed too: FAQ schema 17 → 10 (High, not Critical; it helps but isn't required), llms.txt 3 → 5, readable
  schema 5 → 10. Same portfolio: **20 → 58**, with real fixes (a Person profile using the site's actual GitHub and
  LinkedIn links, a shorter title, llms.txt, a Skills section). Report shows "Scored as a personal site · Why?" and
  "Check it as a business site" (a new check, so fixes and questions match). `docs/SCORING.md` rewritten.
- **Bug caught in live AI output:** questions said "Is he available…" even though the prompt forbids guessing
  pronouns. Lesson: rules in prompts aren't enough; enforce in code. `app/ai/pronouns.py` rewrites he/she/his/her
  to the neutral form in AI questions and fixes (never in quotes copied from the site). 402 backend tests.
- **Scoring v3.1 (bug fix, same weights).** A competitor-style site with a 21-question FAQ got "Few questions are
  answered" (3/20): question coverage only counted `<h2>…?</h2>` headings, and its FAQ used click-to-open
  accordions (`<details><summary>`). Now the page reader also collects accordion (`<summary>`) and FAQ-list
  (`<dt>`) questions (`ParsedPage.faq_questions`), and FAQ schema questions count when the same text is shown on
  the page (hidden-in-code questions don't). Duplicates count once. Report key renamed `question_headings` →
  `page_questions`. That site: coverage 3 → 13, score 55 → 65. Lesson: test checks on real modern sites, not only
  hand-written fixtures. 406 backend tests.
- **Scoring v3.2 (bug fix, same weights).** Same site scored 0/20 on answer-first: "Answer Ready makes sure the
  answer mentions you" wasn't recognised because the check only knew a few verbs (offers, provides, helps...). Added
  everyday "does" verbs (`DOES_VERBS`: makes, builds, fixes, teaches...); the business name must still come first,
  so python.org still picks "Python is a programming language..." and not a random sentence. Issue renamed "Not
  enough question-and-answer sections" (it read like a contradiction of the "Questions answered 5/8" tile). That
  site: 55 → 85 across v3.1 + v3.2. 412 backend tests.
- **Renamed AnswerReady → ReadMySite (domain `readmysite.in`, Dynadot, ₹630/yr flat).** answerready.co turned out
  to be a Melbourne agency selling the same AI-search service, so the old name would have sent people (and AI
  tools) to them. Checked ~100 names against the official registries (Verisign RDAP for .com, NIXI whois for .in)
  and web searches for clashes. Robot mascot and colours unchanged; wordmark "Read" + orange "MySite"; page title
  "ReadMySite: Free AI visibility check. See your site the way AI reads it"; crawler is now `ReadMySiteBot`; share
  card says "Check your website free at readmysite.in"; consent text uses the new name. Repo folder, GitHub repo,
  Render service and history notes keep the old name. Lesson: check the name for same-market businesses *before*
  building a brand on it.
- **Scoring v3.3 (fairness audit, same weights).** Ran the checker on 15 real sites (Stripe, HubSpot, Shopify,
  Notion, Ahrefs, Healthline, Practo, python.org, answerready.co, two portfolios, ...) and compared each result
  with the page itself. Five unfair results fixed: homepage read twice (`site.com` vs `site.com/`) → false
  "duplicate title" on nearly every site (new `parser.page_key`); FAQ schema linked by `@id` ignored (Stripe 11 FAQs
  counted as 0; Yoast/Rank Math use the same pattern); online businesses penalised for no phone (now phone, email
  or ContactPoint); over-long titles counted as fully bad (now half credit); answer only in the meta description
  got 0 (now 10/20). Results: Stripe 62 → 88, answerready.co 85 → 92, Practo 52 → 60, others ±1-2. Checked and
  left as fair: Shopify/Healthline/Practo homepages really never say what they are in the text; Brittany Chiang's
  portfolio really has no email or contact section. Known limit: a personal *blog* (joshwcomeau.com) is detected
  as a business; the visitor can re-check it as a personal site. 425 backend tests.
