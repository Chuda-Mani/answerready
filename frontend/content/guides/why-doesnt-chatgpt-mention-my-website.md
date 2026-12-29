---
title: Why doesn't ChatGPT mention my website?
description: The common reasons AI tools like ChatGPT, Perplexity and Google's AI Overviews skip a website, how to check each one, and what you can and can't fix.
summary: Usually it's one of four things. The AI tool can't reach your site, can't read your pages, can't tell what you do, or doesn't trust your site enough yet to quote it. The first three are often quick to fix. Trust grows over time, and no one can guarantee a mention.
date: 2026-12-25
category: Troubleshooting
related: what-is-aeo, does-blocking-gptbot-remove-my-site-from-chatgpt, how-do-i-get-chatgpt-to-describe-my-startup-correctly
---

You ask ChatGPT about your kind of business in your city. It names three of your competitors, and not you. It's a frustrating moment, and a common one. The good news: the reason is often something on your website that you can check and fix yourself.

New to this topic? Start with [What is AEO (Answer Engine Optimization)?](/guides/what-is-aeo)

## How an AI tool decides what to quote

Before an AI tool can mention your website, four things have to go right, in this order:

<figure class="guide-figure">
<svg viewBox="0 0 680 230" role="img" aria-label="Four steps before an AI tool can quote your website: it must reach your site, read your pages, understand what you do, and trust your site. A problem at any step stops the steps after it.">
<defs><marker id="why-ar1" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="currentColor" fill-opacity=".5"/></marker></defs>
<g font-size="12" fill="currentColor">
<rect x="10" y="30" width="140" height="150" rx="12" fill="#7DEBD0" fill-opacity=".12" stroke="#2BB894" stroke-opacity=".5"/>
<text x="80" y="58" text-anchor="middle" font-weight="700" fill="#14946F">1</text><text x="80" y="80" text-anchor="middle" font-weight="700">Can it reach you?</text>
<text x="80" y="106" text-anchor="middle" opacity=".65" font-size="11">robots.txt and</text><text x="80" y="120" text-anchor="middle" opacity=".65" font-size="11">firewall let</text><text x="80" y="134" text-anchor="middle" opacity=".65" font-size="11">search bots in</text>
<line x1="152" y1="105" x2="170" y2="105" stroke="currentColor" stroke-opacity=".5" marker-end="url(#why-ar1)"/>
<rect x="174" y="30" width="140" height="150" rx="12" fill="#7DEBD0" fill-opacity=".12" stroke="#2BB894" stroke-opacity=".5"/>
<text x="244" y="58" text-anchor="middle" font-weight="700" fill="#14946F">2</text><text x="244" y="80" text-anchor="middle" font-weight="700">Can it read you?</text>
<text x="244" y="106" text-anchor="middle" opacity=".65" font-size="11">your text is in</text><text x="244" y="120" text-anchor="middle" opacity=".65" font-size="11">the page, not only</text><text x="244" y="134" text-anchor="middle" opacity=".65" font-size="11">added by JavaScript</text>
<line x1="316" y1="105" x2="334" y2="105" stroke="currentColor" stroke-opacity=".5" marker-end="url(#why-ar1)"/>
<rect x="338" y="30" width="140" height="150" rx="12" fill="#7DEBD0" fill-opacity=".12" stroke="#2BB894" stroke-opacity=".5"/>
<text x="408" y="58" text-anchor="middle" font-weight="700" fill="#14946F">3</text><text x="408" y="80" text-anchor="middle" font-weight="700">Does it get you?</text>
<text x="408" y="106" text-anchor="middle" opacity=".65" font-size="11">what you do, where,</text><text x="408" y="120" text-anchor="middle" opacity=".65" font-size="11">and clear answers</text><text x="408" y="134" text-anchor="middle" opacity=".65" font-size="11">to real questions</text>
<line x1="480" y1="105" x2="498" y2="105" stroke="currentColor" stroke-opacity=".5" marker-end="url(#why-ar1)"/>
<rect x="502" y="30" width="168" height="150" rx="12" fill="#C8431A"/>
<text x="586" y="58" text-anchor="middle" font-weight="700" fill="#fff" opacity=".85">4</text><text x="586" y="80" text-anchor="middle" font-weight="700" fill="#fff">Does it trust you?</text>
<text x="586" y="106" text-anchor="middle" fill="#fff" opacity=".85" font-size="11">other sites and listings</text><text x="586" y="120" text-anchor="middle" fill="#fff" opacity=".85" font-size="11">mention you, and your</text><text x="586" y="134" text-anchor="middle" fill="#fff" opacity=".85" font-size="11">details match everywhere</text>
<text x="244" y="212" text-anchor="middle" opacity=".7" font-size="12">Steps 1 to 3: usually quick to fix on your own site</text>
<text x="586" y="212" text-anchor="middle" opacity=".7" font-size="12">Step 4: grows over time</text>
</g>
</svg>
<figcaption>A problem at an early step stops everything after it. If an AI tool can't reach your site, nothing else on it matters.</figcaption>
</figure>

Below are the most common reasons a website fails one of these steps, starting with the ones that are easiest to fix.

## 1. AI search bots are blocked

Each AI tool uses a bot (crawler) to read websites. If your robots.txt file tells that bot to stay out, the tool can't use your pages. OpenAI says sites that block its search bot, OAI-SearchBot, "will not be shown in ChatGPT search answers".

This often happens by accident, when someone copies a "block all AI bots" robots.txt from the internet. Blocking *training* bots like GPTBot is fine and doesn't remove you from ChatGPT search; blocking *search* bots does. Our guide [Does blocking GPTBot remove my site from ChatGPT?](/guides/does-blocking-gptbot-remove-my-site-from-chatgpt) explains which bot is which.

A firewall can block bots too. OpenAI asks site owners to confirm that their hosting or content delivery network (such as a security service in front of your site) allows traffic from its search bot.

**How to check:** open `yoursite.com/robots.txt` and look for `Disallow: /` under `OAI-SearchBot`, `PerplexityBot`, `Claude-SearchBot` or `User-agent: *`. If you use a security or firewall service, check its bot settings too.

## 2. Your pages only show text after JavaScript runs

Many modern websites are built so the text appears only after JavaScript runs in the visitor's browser. People see a full page; a bot that doesn't run JavaScript sees an almost empty one. A study by Vercel found that "none of the major AI crawlers currently render JavaScript", including the bots of OpenAI, Anthropic and Perplexity. Google's AI features are different: they use Googlebot, which can run JavaScript.

**How to check:** in your browser, right-click your homepage and choose "View page source". If you can't find your main headline and the text about what you do in that source, most AI bots can't either. The fix is usually a setting in your website builder or framework that creates the page on the server, sometimes called server-side rendering or prerendering.

## 3. Your homepage doesn't say clearly what you do

AI tools look for a clear statement they can quote. If your homepage opens with a slogan like "Dream it. Build it." and only says what you actually do several paragraphs later, a tool has to guess.

**How to fix:** put one plain sentence near the top that says who you are, what you do and where. For example: "BrightSmile Dental is a family dental clinic in Vijayawada, open seven days a week."

## 4. Your site doesn't answer the questions people ask

People ask AI tools specific questions: "How much does a 2BHK interior cost in Hyderabad?" or "Which dentist near me is open on Sunday?" If your site never answers questions like these, there's nothing for a tool to quote, even if your service is a perfect match.

**How to fix:** list the ten questions customers ask you most often (price ranges, timelines, areas you serve, how the process works) and answer each one clearly on your site. An FAQ section is a simple way to do this.

## 5. Your business details are unclear or don't match

If your name, address, phone number or services are hard to find, or are different on your website, your Google Business Profile and other listings, an AI tool can't be sure which details are right.

**How to fix:** make your details easy to find on your site, keep them identical everywhere, and consider adding structured data (machine-readable facts about your business). Google says structured data isn't required for its AI features, so treat it as a helpful extra, not a requirement.

## 6. Other sites rarely mention you yet

This is the one you can't fix in an afternoon. When AI tools choose a few sources from many, they tend to pick sites that look established and trustworthy: ones that other websites, directories, reviews and news mention. A new website or a small business with few mentions elsewhere starts at a disadvantage.

**What helps over time:** a complete Google Business Profile, listings in trusted directories for your field, genuine customer reviews, and being mentioned by local news, partners or industry sites. Avoid buying links or fake reviews: they tend to backfire.

## What you can't control

Even with everything above in place, some things are out of your hands:

- **Answers change.** AI tools write each answer fresh, so the same question can name different businesses on different days, or for different people.
- **Wording matters.** "Best interior designer" and "interior designer in Kukatpally for a 2BHK" are different questions. You're more likely to appear for specific questions your site clearly answers.
- **No guarantees.** OpenAI says it plainly about ChatGPT search: "Placement is not guaranteed." Anyone who promises you a mention is promising something no one can deliver.

## A four-step check you can do today

1. Open your robots.txt and make sure AI search bots aren't blocked.
2. View your homepage source and make sure your main text is there.
3. Read the first two lines of your homepage: do they say what you do and where?
4. Ask an AI tool the questions your customers ask, and check whether your site answers them.

An AEO checker such as ReadMySite runs these checks for you and shows which one to fix first.

## Frequently asked questions

### Why does ChatGPT mention my competitor but not me?

Often their site passes a step yours doesn't: their bots aren't blocked, their text is readable without JavaScript, or they answer the exact question clearly. They may also be mentioned on more other websites. Comparing both sites against the steps above usually shows the difference.

### Why do I get a different answer every time I ask?

AI tools write each answer fresh and can use different sources each time, so results vary between attempts, days and people. That's why one test isn't a reliable measure; asking several related questions over a few days gives a fairer picture.

### Does Google's AI use the same rules as ChatGPT?

Not exactly. Google says a page must be indexed and "eligible to be shown in Google Search with a snippet" to appear as a link in its AI features, and that you don't need any special files or markup. Googlebot can also run JavaScript, which many other AI bots can't.

### Can a firewall or security service block AI tools?

Yes. Bot protection can turn away AI search bots even when your robots.txt allows them. OpenAI asks site owners to make sure their host or content delivery network allows traffic from its search bot.

## Sources

Checked on 25 December 2026:

- OpenAI: [Overview of OpenAI crawlers](https://developers.openai.com/api/docs/bots)
- OpenAI Help Center: [Searching the web with ChatGPT](https://help.openai.com/en/articles/9237897-chatgpt-search)
- Google Search Central: [Optimizing your website for generative AI features on Google Search](https://developers.google.com/search/docs/appearance/ai-features)
- Vercel: [The rise of the AI crawler](https://vercel.com/blog/the-rise-of-the-ai-crawler) (a study published 17 December 2024; crawler behaviour may have changed since)
