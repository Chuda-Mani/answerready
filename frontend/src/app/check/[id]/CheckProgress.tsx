"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

/** Placeholder: step 4c turns this into the live scanning screen. */
export function CheckProgress() {
  const { id } = useParams<{ id: string }>();
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-3xl font-extrabold">Your check has started</h1>
      <p className="text-muted">
        The live scanning screen arrives in the next build step. Check id:{" "}
        <code className="font-mono text-sm text-ink">{id}</code>
      </p>
      <Link href="/" className="font-medium text-accent underline-offset-4 hover:underline">
        Back to the home page
      </Link>
    </div>
  );
}
