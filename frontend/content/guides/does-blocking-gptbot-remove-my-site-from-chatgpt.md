---
title: Does blocking GPTBot remove my site from ChatGPT?
description: No. GPTBot is OpenAI's training crawler; ChatGPT search uses OAI-SearchBot. What each AI bot does, and how to set your robots.txt.
summary: No. GPTBot only collects pages to train OpenAI's future models. ChatGPT search uses a different crawler, OAI-SearchBot, and OpenAI says each setting is independent. So you can block GPTBot and still appear in ChatGPT search answers, as long as OAI-SearchBot is allowed in your robots.txt.
date: 2026-12-16
category: AI crawlers
related: what-is-aeo, why-doesnt-chatgpt-mention-my-website
---

Many website owners blocked **GPTBot** in their robots.txt to keep their content out of AI training. Then they worried: did that also remove them from ChatGPT? It didn't. AI companies now use **separate crawlers for separate jobs**, and blocking one doesn't block the others.

New to this topic? Start with [What is AEO (Answer Engine Optimization)?](/guides/what-is-aeo)

## OpenAI's three bots, and what each one does

| Bot name in robots.txt | What it's for | If you block it |
|---|---|---|
| `GPTBot` | Collecting pages that may be used to **train** OpenAI's models | Your content shouldn't be used for training. Nothing in OpenAI's documentation says it removes you from ChatGPT search. |
| `OAI-SearchBot` | Finding pages to show in **ChatGPT search** answers | Your site won't be shown in ChatGPT search answers, though it can still appear as a plain navigational link. |
| `ChatGPT-User` | Visiting a page when **a person asks ChatGPT** to look at it | It's started by a user, so OpenAI says robots.txt rules may not apply. It isn't used to decide what appears in search. |

OpenAI states it plainly: **"Each setting is independent."** Its own example is a site that allows OAI-SearchBot to appear in search results while disallowing GPTBot to opt out of training.

## The same split at Anthropic, Perplexity and Google

The other big AI companies work the same way: one bot for training, one for search, and one for live visits a person asks for.

| Company | Training | Search | Live visits for a user |
|---|---|---|---|
| Anthropic (Claude) | `ClaudeBot` | `Claude-SearchBot` | `Claude-User` |
| Perplexity | none (it says PerplexityBot isn't used to train AI models) | `PerplexityBot` | `Perplexity-User` |
| Google | `Google-Extended` | `Googlebot` (Google Search and AI Overviews) | n/a |

Two details are worth knowing:

- **Google-Extended doesn't affect Google Search.** Google says it doesn't change whether your site is included in Google Search, and it isn't a ranking signal. Whether your pages are used in AI Overviews and AI Mode is a separate setting in Google Search Console.
- **Live-visit bots may ignore robots.txt.** OpenAI says robots.txt rules may not apply to ChatGPT-User, and Perplexity says Perplexity-User generally ignores them, because a person asked for that page.

## A robots.txt that blocks training but keeps you in AI search

If you don't want your content used for AI training but still want AI search tools to find and quote you, this robots.txt does both:

```
# Block AI training crawlers
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: Google-Extended
Disallow: /

# Allow AI search crawlers (and everyone else)
User-agent: OAI-SearchBot
User-agent: Claude-SearchBot
User-agent: PerplexityBot
User-agent: *
Allow: /
```

It goes in a plain text file at the top level of your site: `https://yoursite.com/robots.txt`. OpenAI says changes can take about 24 hours to show up in ChatGPT search, and Perplexity says up to 24 hours.

## Should you block AI training bots at all?

It's your choice, and blocking them is a perfectly valid one. The trade-off: future AI models may know less about your business from their training, even though AI *search* tools can still find your current pages. Many businesses that want to be recommended by AI tools allow both. Others block training on principle and rely on search. What matters most is that you **don't block the search bots by accident**, which is a common mistake when someone copies a "block all AI" robots.txt from the internet.

## How to check your own site

Open your robots.txt and look for each bot name above. A line like `Disallow: /` under `User-agent: OAI-SearchBot`, or under `User-agent: *` with no exception, keeps ChatGPT search out.

An AEO checker such as ReadMySite reads your robots.txt the same way these bots do and shows, bot by bot, which AI search and training crawlers can get in.

## Frequently asked questions

### If I block GPTBot, will my business disappear from ChatGPT?

Not from ChatGPT search. ChatGPT's search answers depend on OAI-SearchBot, which is a separate setting. Blocking GPTBot tells OpenAI your content shouldn't be used to train its models.

### Does blocking OAI-SearchBot hide my site from ChatGPT completely?

It keeps your site out of ChatGPT search answers. OpenAI says such sites can still appear as navigational links, and a person can still ask ChatGPT to visit your page, which uses ChatGPT-User.

### Does blocking Google-Extended remove me from Google's AI Overviews?

No. Google says Google-Extended doesn't affect inclusion or ranking in Google Search. Use for AI Overviews and AI Mode is controlled by a separate setting in Google Search Console.

### How long does a robots.txt change take to work?

OpenAI says about 24 hours for ChatGPT search, and Perplexity says up to 24 hours. Other crawlers pick up changes the next time they read your robots.txt.

### Can I block ChatGPT-User, Claude-User or Perplexity-User?

You can list them in robots.txt, but OpenAI says its rules may not apply to ChatGPT-User, and Perplexity says Perplexity-User generally ignores them, because these visits happen when a person asks the AI about a page.

## Sources

Checked on 16 December 2026, from each company's own documentation:

- OpenAI: [Overview of OpenAI crawlers](https://developers.openai.com/api/docs/bots)
- Anthropic: [Does Anthropic crawl data from the web, and how can site owners block the crawler?](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler)
- Perplexity: [Perplexity crawlers](https://docs.perplexity.ai/guides/bots)
- Google: [Google-Extended](https://developers.google.com/crawling/docs/google-extended)
