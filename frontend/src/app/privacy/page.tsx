import type { Metadata } from "next";

import { CONTACT_EMAIL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy Policy | ReadMySite",
  description:
    "What ReadMySite stores when you check a website or unlock a report, why, who helps us run it, and how to ask us to delete your data.",
  alternates: { canonical: "/privacy" },
};

const UPDATED = "30 December 2026";

/**
 * /privacy: plain-language privacy notice. Keep it true to the code: if what we store
 * changes (backend/db/schema.sql, app/leads.py, app/limits.py), update this page too.
 */
export default function PrivacyPage() {
  const mail = <a href={`mailto:${CONTACT_EMAIL}`} className="font-medium text-accent underline-offset-4 hover:underline">{CONTACT_EMAIL}</a>;
  return (
    <article className="mx-auto max-w-3xl px-5 py-12 leading-relaxed text-muted [&_h2]:mb-2 [&_h2]:mt-9 [&_h2]:text-xl [&_h2]:font-bold [&_h2]:text-ink [&_li]:mt-1.5 [&_strong]:text-ink [&_ul]:list-disc [&_ul]:pl-5">
      <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">Privacy</p>
      <h1 className="mt-2 text-3xl font-extrabold text-ink sm:text-4xl">Privacy Policy</h1>
      <p className="mt-2 text-sm">Last updated: {UPDATED}</p>

      <p className="mt-6">
        ReadMySite is a free AI visibility checker run by Chuda Mani Kakarla, an individual based in India.
        This page explains, in plain words, what we store when you use it, why, and how you can ask us to
        delete it. In short: we store as little as we can, we never sell your data, and we don&apos;t use
        tracking or advertising cookies.
      </p>

      <h2>What we store</h2>
      <ul>
        <li>
          <strong>The website you check and its report.</strong> The address you paste, the score, the
          issues and the fixes. We read only public pages, the same way search engines do.
        </li>
        <li>
          <strong>A scrambled code instead of your internet (IP) address.</strong> To allow 3 free checks a
          day, we turn your IP address into a one-way code with a secret key and store only that code. We
          never store the IP address itself, and the code can&apos;t be turned back into it.
        </li>
        <li>
          <strong>Your email address, only if you give it.</strong> When you ask for your fixes, we store
          your email, which report it was for, the time, and the exact consent text you agreed to.
        </li>
      </ul>
      <p className="mt-3">
        We do not ask for your name, phone number, password or payment details, and we don&apos;t build a
        profile of you.
      </p>

      <h2>Why we use it</h2>
      <ul>
        <li>To run the check and show you the report.</li>
        <li>To keep the free checks fair and protect our free AI quota from overuse (the daily limit).</li>
        <li>
          To email you the fixes you asked for (a PDF report and a private link), and, if you agreed, send
          occasional tips on being visible to AI tools. You can stop these at any time by replying
          &quot;stop&quot;. We send at most 3 fixes emails to one address per hour.
        </li>
      </ul>

      <h2>Your report link</h2>
      <p>
        Each report has its own link (readmysite.in/check/&hellip;). Anyone you share the link with can see
        the report, so share it only with people you choose. Report pages are marked so search engines
        don&apos;t list them. Reports describe a public website; they don&apos;t contain your email.
      </p>
      <p className="mt-3">
        The ready-to-paste fixes are not shown on the report page. They are emailed to you, with a
        private link (readmysite.in/fixes/&hellip;) that only works with the code in your email. Anyone you
        forward that email to can open the link, so forward it only to people you choose.
      </p>

      <h2>Who helps us run ReadMySite</h2>
      <p>We use a few services to run the site. Each gets only what it needs:</p>
      <ul>
        <li><strong>Vercel</strong> hosts the website.</li>
        <li><strong>Render</strong> runs the checker that reads websites.</li>
        <li><strong>Supabase</strong> stores the reports, the scrambled visitor codes and emails.</li>
        <li>
          <strong>Groq and OpenRouter</strong> run the AI models that suggest questions and draft fixes. They
          receive text from the public website being checked, never your email or IP address.
        </li>
        <li>
          <strong>Resend</strong> delivers the fixes email. It receives your email address and the report
          being sent to you.
        </li>
        <li><strong>Dynadot</strong> provides our domain and the email inbox for {CONTACT_EMAIL}.</li>
      </ul>
      <p className="mt-3">
        Some of these services store data outside India. Like most websites, our hosting providers may
        briefly keep technical logs (such as IP addresses) to keep their services secure.
      </p>

      <h2>Cookies</h2>
      <p>
        We don&apos;t use tracking, analytics or advertising cookies. Your browser only remembers whether you
        chose light or dark mode, and that stays on your device.
      </p>

      <h2>How long we keep it</h2>
      <ul>
        <li>Reports stay available while their link is in use, so you can come back to them.</li>
        <li>Your email stays until you unsubscribe or ask us to delete it.</li>
        <li>
          When you ask, we delete your email and the reports linked to it, normally within 30 days.
        </li>
      </ul>

      <h2>Your choices and rights</h2>
      <p>
        You can ask us to show you the data we hold about you, correct it, or delete it, and you can take
        back your consent to emails at any time. Write to {mail} from the email address you gave us.
        If you have a complaint about how we handle your data, write to the same address and we&apos;ll
        reply. Under India&apos;s Digital Personal Data Protection Act, you can also contact the Data
        Protection Board of India.
      </p>

      <h2>Children</h2>
      <p>ReadMySite is meant for adults. Please don&apos;t give us your email if you are under 18.</p>

      <h2>Changes to this page</h2>
      <p>
        If we change what we collect or how we use it, we&apos;ll update this page and the date at the top.
        For any question about privacy, write to {mail}.
      </p>
    </article>
  );
}
