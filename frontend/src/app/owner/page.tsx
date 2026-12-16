import type { Metadata } from "next";

import { OwnerPassForm } from "./OwnerPassForm";

// A private tool for the site owner: not linked anywhere, not in the sitemap, not indexed.
export const metadata: Metadata = {
  title: "Owner pass | ReadMySite",
  robots: { index: false, follow: false },
  alternates: { canonical: null },
};

export default function OwnerPage() {
  return (
    <section className="mx-auto max-w-lg px-5 py-16">
      <p className="font-mono text-xs font-medium uppercase tracking-wider text-accent">Owner</p>
      <h1 className="mt-2 text-2xl font-extrabold text-ink">Owner pass</h1>
      <p className="mt-3 text-sm leading-relaxed text-muted">
        Paste the owner pass to run unlimited checks from this browser. It&apos;s saved on this device
        only. Visitors without it keep the normal daily limit.
      </p>
      <OwnerPassForm />
    </section>
  );
}
