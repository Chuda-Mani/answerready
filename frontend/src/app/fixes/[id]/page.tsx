import type { Metadata } from "next";
import { Suspense } from "react";

import { Aurora } from "@/components/Aurora";

import { FixesView } from "./FixesView";

// The private page the fixes email links to (/fixes/<id>?t=<signature>). Never listed by
// search engines, and the link (with its signature) is never sent on to other sites.
export const metadata: Metadata = {
  title: "Your fixes | ReadMySite",
  robots: { index: false, follow: false },
  alternates: { canonical: null },
  referrer: "no-referrer",
};

export default function FixesPage() {
  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[36rem] [mask-image:linear-gradient(to_bottom,black,transparent)]">
        <Aurora soft still />
      </div>
      <section className="relative mx-auto max-w-5xl px-5 py-10 sm:py-14">
        <Suspense fallback={<p className="text-muted">Loading your fixes...</p>}>
          <FixesView />
        </Suspense>
      </section>
    </div>
  );
}
