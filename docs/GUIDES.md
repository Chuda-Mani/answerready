# Guides: how we write them

Guides live in `frontend/content/guides/<slug>.md` and are published at `readmysite.in/guides`.
Field reference: the comment at the top of `frontend/src/lib/guides.ts`.

## Rules

1. **One question per guide, no duplicates.** Before drafting, check the idea:
   ```
   cd frontend
   npm run guides:topics -- "your idea as a question"
   npm run guides:topics            # every guide's sections and FAQ, plus overlaps
   ```
   - Same main question as an existing guide → **update that guide** (set `updated:` to today).
   - A smaller question an existing guide already covers → **add it to that guide's FAQ**.
   - Clearly different question → new guide. If an existing FAQ answer covers part of it,
     shorten that answer to a sentence and link to the new guide.
   - The checker matches words, not meaning, so also read the full topic list yourself.
   - The build stops if two guides share a title or FAQ question (`assertNoDuplicates`).
2. **Honest.** No ranking promises, no "best" claims about ourselves, no competitors named
   negatively. ReadMySite is mentioned at most once in the text; the page adds one call to action.
3. **Checked facts.** Every claim about an AI company comes from its own documentation, listed
   under `## Sources` with the date checked.
4. **Answer first.** `summary:` is the short answer in 40-60 words.
5. **Interlinked.** Link to related guides inside the text where it helps the reader; every guide
   links to "What is AEO?" or is linked from it. `related:` sets the "Read next" links.
6. **Approved before publishing.** New guides start with `draft: true`. Preview with
   `SHOW_DRAFTS=1 npx next build` on test port 3100, show screenshots, publish only after the
   owner's OK (remove `draft: true`).

## Pace

Two guides a week for the first 6-8 weeks, then one a week plus updates to existing guides.

## Topic queue

| Topic | Status | Notes |
|---|---|---|
| Does blocking GPTBot remove my site from ChatGPT? | Live | AI crawlers |
| What is AEO (Answer Engine Optimization)? | Live (18 Dec) | "Start here" guide |
| Why doesn't ChatGPT mention my website? | Live (25 Dec) | Troubleshooting; came from competitor FAQ gap check |
| How do I get ChatGPT to describe my startup correctly? | Live (30 Dec) | Startups (main audience); answer-first, our strongest area |
| AEO vs SEO | Merged | Covered by "What is AEO?" (section + FAQ); improve it there, no separate guide |
| How to choose an AEO checker | Next | Fair criteria, no "best", no competitor bashing |
| What is llms.txt, and does my website need one? | Queued | Then shorten the llms.txt FAQ in "What is AEO?" to a link |
| Does FAQ schema still matter? | Queued | |
| How to write the first 60 words of your homepage for AI | Queued | Check overlap with "What is AEO?" item 2 first |
