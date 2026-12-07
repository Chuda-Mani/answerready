import { Suspense } from "react";

import { CheckProgress } from "./CheckProgress";

/**
 * /check/<id>: progress of one website check.
 * The id is only known when someone visits, so (per the Next.js 16 docs) the part that
 * reads it sits inside <Suspense>, with a simple placeholder while it loads.
 */
export default function CheckPage() {
  return (
    <section className="mx-auto max-w-6xl px-5 py-12 sm:py-16">
      <Suspense fallback={<p className="text-muted">Loading your check...</p>}>
        <CheckProgress />
      </Suspense>
    </section>
  );
}
