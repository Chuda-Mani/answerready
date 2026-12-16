import { Aurora } from "@/components/Aurora";
import { UrlForm } from "@/components/home/UrlForm";
import { LogoMark } from "@/components/Logo";
import { Reveal } from "@/components/Reveal";
import { HeroRobot } from "@/components/robot/HeroRobot";
import { FAQS, SCORING_RULES_URL, homepageJsonLd, jsonLdString } from "@/lib/site";

const ENGINES = ["ChatGPT", "Perplexity", "Claude", "Gemini", "Google AI Overviews", "Copilot"];

const STEPS = [
  {
    title: "We read your site like an AI does",
    text: "Your pages, headings, hidden structured data and the robots.txt rules AI crawlers follow.",
    icon: <EyeIcon />,
  },
  {
    title: "We score your AI readiness",
    text: "Five areas, fixed rules, explained in plain words. Businesses and portfolios are each judged on what matters for them.",
    icon: <GaugeIcon />,
  },
  {
    title: "We find the questions people ask AI",
    text: "What people ask AI about a business like yours (or about you), and whether your site actually answers it.",
    icon: <ChatIcon />,
  },
  {
    title: "You get fixes, ready to paste",
    text: "FAQ schema, crawler rules, llms.txt, an answer-first intro. Facts we can't find stay as [blanks] for you.",
    icon: <WandIcon />,
  },
];

const AREAS = [
  { name: "Crawler access", points: 20, text: "Can AI search tools get in? We read robots.txt and noindex tags." },
  { name: "Structured data", points: 25, text: "Schema machines read directly: FAQ for businesses, a Person profile for portfolios. Plus llms.txt." },
  { name: "Answer-first", points: 20, text: "Does your homepage say what you do within the first 60 words?" },
  { name: "Business or profile details", points: 15, text: "Businesses: name, phone, website, and address and hours if customers visit. Portfolios: profile links and a way to contact you." },
  { name: "Coverage", points: 20, text: "Businesses: do your pages answer real questions? Portfolios: clear About, Work, Experience, Skills and Contact sections." },
];

export default function Home() {
  return (
    <>
      {/* Structured data: who we are, the free tool and the FAQ (Next.js docs: a plain script tag). */}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLdString(homepageJsonLd()) }} />

      {/* ---------- Hero ---------- */}
      <section id="check" className="relative overflow-hidden">
        <Aurora />
        <div aria-hidden="true" className="hero-grid pointer-events-none absolute inset-0 opacity-60" />
        {/* Side by side on laptops (text + URL box left, robot right) so the robot can watch
            you type; stacked on phones. */}
        <div className="relative mx-auto grid max-w-6xl items-center gap-6 px-5 pb-14 pt-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:gap-10 lg:pb-16 lg:pt-10">
          <div className="order-1 flex justify-center lg:order-2">
            <HeroRobot />
          </div>
          <div className="order-2 flex flex-col items-center gap-5 text-center lg:order-1 lg:items-start lg:text-left">
            <span className="glass inline-flex items-center gap-2 rounded-full px-3 py-1 font-mono text-xs font-medium uppercase tracking-wider text-accent">
              <span className="size-1.5 rounded-full bg-gradient-to-r from-[#ff8a57] to-[#ff6b9a]" aria-hidden="true" />
              Be the answer · AI visibility checker
            </span>
            <h1 className="text-[2.05rem] font-extrabold leading-[1.08] sm:text-[2.6rem] lg:text-[2.9rem]">
              Is your website ready for <span className="text-gradient">AI answers?</span>
            </h1>
            {/* Answer-first: the first sentence says what ReadMySite is (we follow our own advice). */}
            <p className="max-w-xl text-base text-muted sm:text-[1.05rem]">
              <strong className="font-semibold text-ink">ReadMySite is a free AI visibility checker.</strong>{" "}
              People now ask ChatGPT, Perplexity and Google&apos;s AI Overviews instead of searching.
              See whether they can find and quote your website, and get the fixes written for you.
            </p>
            <UrlForm />
            <div aria-label="AI tools we check for" className="flex flex-wrap justify-center gap-2 lg:justify-start">
              {ENGINES.map((engine) => (
                <span
                  key={engine}
                  className="glass rounded-full px-3 py-1 text-xs font-medium text-muted"
                >
                  {engine}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ---------- How it works ---------- */}
      <section id="how-it-works" className="relative scroll-mt-20 overflow-hidden border-t border-line/70">
        <Aurora soft grain={false} still />
        <div className="relative mx-auto max-w-6xl px-5 py-14">
          <Reveal className="mx-auto mb-8 max-w-2xl text-center">
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">How it works</p>
            <h2 className="mt-2 text-2xl font-extrabold sm:text-[1.9rem]">From your link to ready-to-paste fixes</h2>
          </Reveal>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((step, index) => (
              <Reveal key={step.title} delay={index * 0.08}>
                <div className="glass flex h-full flex-col gap-2.5 rounded-2xl p-5 transition duration-300 hover:-translate-y-1.5 hover:shadow-[0_24px_50px_-22px_rgba(232,88,42,0.55)]">
                  <div className="flex items-center justify-between">
                    <span className="grid size-11 place-items-center rounded-xl bg-gradient-to-br from-[#ff8a57] to-[#e0436f] text-white shadow-[0_8px_20px_-8px_rgba(232,88,42,0.7)]">
                      {step.icon}
                    </span>
                    <span className="font-mono text-sm font-medium text-muted">0{index + 1}</span>
                  </div>
                  <h3 className="font-bold leading-snug">{step.title}</h3>
                  <p className="text-sm leading-relaxed text-muted">{step.text}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- What we check ---------- */}
      <section id="what-we-check" className="relative scroll-mt-20 overflow-hidden border-t border-line/70">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 bg-gradient-to-b from-transparent via-[#7debd0]/10 to-transparent" />
        <div className="relative mx-auto max-w-6xl px-5 py-14">
          <Reveal className="mx-auto mb-8 max-w-2xl text-center">
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">What we check</p>
            <h2 className="mt-2 text-2xl font-extrabold sm:text-[1.9rem]">Five areas. One AI readiness score.</h2>
          </Reveal>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-5">
            {AREAS.map((area, index) => (
              <Reveal key={area.name} delay={index * 0.06}>
                <div className="glass flex h-full flex-col gap-3 rounded-2xl p-5 transition duration-300 hover:-translate-y-1.5">
                  <div className="flex items-baseline justify-between gap-2">
                    <h3 className="font-bold leading-snug lg:whitespace-nowrap">{area.name}</h3>
                    <span className="font-mono text-sm font-semibold text-accent">{area.points}</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-line" aria-hidden="true">
                    <div className="h-full rounded-full bg-gradient-to-r from-[#ff8a57] to-[#e0436f]" style={{ width: `${area.points * 4}%` }} />
                  </div>
                  <p className="text-sm leading-relaxed text-muted">{area.text}</p>
                </div>
              </Reveal>
            ))}
          </div>
          <Reveal className="mx-auto mt-6 max-w-2xl text-center text-sm text-muted">
            A readiness score, not a ranking: no tool can promise that AI will quote you.{" "}
            <a
              href={SCORING_RULES_URL}
              target="_blank"
              rel="noreferrer"
              className="font-medium text-accent underline-offset-4 hover:underline"
            >
              See exactly how we score
            </a>
          </Reveal>
        </div>
      </section>

      {/* ---------- FAQ: the same list feeds the FAQ schema above, so the two always match ---------- */}
      <section id="faq" className="relative scroll-mt-20 border-t border-line/70">
        <div className="mx-auto max-w-3xl px-5 py-14">
          <Reveal className="mb-8 text-center">
            <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">FAQ</p>
            <h2 className="mt-2 text-2xl font-extrabold sm:text-[1.9rem]">Questions people ask about ReadMySite</h2>
          </Reveal>
          <div className="flex flex-col gap-3">
            {FAQS.map((faq, index) => (
              <details key={faq.question} open={index === 0} className="glass group rounded-2xl px-5 py-4">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-bold [&::-webkit-details-marker]:hidden">
                  {faq.question}
                  {/* An icon, not a "+" character, so the question's text still ends with "?". */}
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true" className="shrink-0 text-accent transition group-open:rotate-45">
                    <path d="M12 5v14M5 12h14" />
                  </svg>
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-muted">{faq.answer}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- Closing call to action ---------- */}
      <section className="border-t border-line/70">
        <div className="mx-auto max-w-6xl px-5 py-14">
          <Reveal>
            <div className="relative overflow-hidden rounded-3xl bg-[#0b1017] px-6 py-12 text-center text-code-fg ring-1 ring-white/10 sm:px-12">
              <Aurora night />
              <LogoMark size={52} className="relative mx-auto mb-4" />
              <h2 className="relative text-3xl font-extrabold text-white sm:text-4xl">Be the answer.</h2>
              <p className="relative mx-auto mt-3 max-w-lg text-[#d5dde7]">
                Find out in 15 seconds what AI tools see on your website, and what to fix first.
              </p>
              <a
                href="#check"
                className="relative mt-6 inline-flex items-center gap-2 rounded-xl bg-[#ff7a4a] px-6 py-3 font-semibold text-[#140a05] transition hover:bg-[#ff9468]"
              >
                Check my site, free
              </a>
            </div>
          </Reveal>
        </div>
      </section>
    </>
  );
}

/* ---------- small line icons ---------- */

function Icon({ children }: { children: React.ReactNode }) {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  );
}
function EyeIcon() {
  return (
    <Icon>
      <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" />
      <circle cx="12" cy="12" r="3" />
    </Icon>
  );
}
function GaugeIcon() {
  return (
    <Icon>
      <path d="M4.5 18a9 9 0 1 1 15 0" />
      <path d="M12 13l4-5" />
      <circle cx="12" cy="13" r="1.2" />
    </Icon>
  );
}
function ChatIcon() {
  return (
    <Icon>
      <path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z" />
      <path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.4M12 15.5h.01" />
    </Icon>
  );
}
function WandIcon() {
  return (
    <Icon>
      <path d="M4 20 15 9M14 4v3M19 9h-3M17.5 5.5l-2 2M6 4l.5 1.5L8 6l-1.5.5L6 8l-.5-1.5L4 6l1.5-.5L6 4Z" />
    </Icon>
  );
}
