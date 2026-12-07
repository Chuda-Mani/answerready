import { LogoMark } from "@/components/Logo";

export default function Home() {
  return (
    <section className="relative overflow-hidden">
      {/* Soft, warm glow behind the hero */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-1/2 top-[-12rem] h-[32rem] w-[52rem] -translate-x-1/2 rounded-full bg-accent/15 blur-3xl"
      />
      <div className="relative mx-auto flex max-w-3xl flex-col items-center gap-6 px-5 py-24 text-center">
        <LogoMark size={120} className="drop-shadow-[0_14px_28px_rgba(200,67,26,0.35)]" />
        <span className="rounded-full bg-accent-soft px-3 py-1 font-mono text-xs font-medium uppercase tracking-wider text-accent">
          Be the answer · AI visibility checker
        </span>
        <h1 className="text-4xl font-extrabold leading-[1.08] sm:text-6xl">
          Is your website ready for <span className="text-accent">AI answers?</span>
        </h1>
        <p className="max-w-xl text-lg text-muted">
          People now ask ChatGPT, Perplexity and Google&apos;s AI Overviews instead of searching.
          See whether AI can find and quote you, and get the fixes written for you.
        </p>
        <p className="rounded-xl border border-dashed border-line bg-panel px-4 py-3 text-sm text-muted">
          The website checker opens here in the next build step.
        </p>
      </div>
    </section>
  );
}
