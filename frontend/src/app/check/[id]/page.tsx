import type { Metadata } from "next";
import { Suspense } from "react";

import { Aurora } from "@/components/Aurora";

import { CheckProgress } from "./CheckProgress";

// Each report is one visitor's check: useful to share, but not a page for search results.
export const metadata: Metadata = {
  title: "Your AI visibility report | ReadMySite",
  robots: { index: false, follow: true },
  alternates: { canonical: null },
};

/**
 * /check/<id>: progress of one website check.
 * The id is only known when someone visits, so (per the Next.js 16 docs) the part that
 * reads it sits inside <Suspense>, with a simple placeholder while it loads.
 */
export default function CheckPage() {
  return (
    <div className="relative overflow-hidden">
      {/* Colour at the top, fading out so the report below stays calm and readable. */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[42rem] [mask-image:linear-gradient(to_bottom,black,transparent)]">
        <Aurora soft still />
      </div>
      <section className="relative mx-auto max-w-6xl px-5 py-10 sm:py-14">
        <Suspense fallback={<p className="text-muted">Loading your check...</p>}>
          <CheckProgress />
        </Suspense>
      </section>
    </div>
  );
}
