"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ApiError, startAudit } from "@/lib/api";
import { robotSignal } from "@/lib/robotSignal";

/** Quick checks in the browser, before asking the backend (which checks properly). */
export function quickCheck(raw: string): string | null {
  const value = raw.trim();
  if (!value) return "Enter your website address, like yourbusiness.com.";
  if (/\s/.test(value) || !value.includes(".")) {
    return "That doesn't look like a website address. Try something like yourbusiness.com.";
  }
  return null;
}

const WAKING_AFTER_MS = 4000;

export function UrlForm({ autoFocus = false }: { autoFocus?: boolean }) {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // The free server sleeps when nobody has used it for a while and takes up to a minute to
  // wake. If starting takes longer than a moment, say so instead of looking stuck.
  const [waking, setWaking] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = quickCheck(url);
    if (problem) {
      setError(problem);
      return;
    }
    setError(null);
    setBusy(true);
    const wakingTimer = setTimeout(() => setWaking(true), WAKING_AFTER_MS);
    try {
      const job = await startAudit(url.trim());
      router.push(`/check/${job.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
      setBusy(false);
    } finally {
      clearTimeout(wakingTimer);
      setWaking(false);
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="w-full max-w-xl">
      <div className="glass group flex items-center gap-2 rounded-2xl p-2 transition focus-within:border-accent focus-within:shadow-[0_14px_44px_-12px_rgba(232,88,42,0.55)]">
        <GlobeIcon />
        <label htmlFor="site-url" className="sr-only">
          Your website address
        </label>
        <input
          id="site-url"
          type="text"
          inputMode="url"
          autoComplete="url"
          autoCapitalize="none"
          spellCheck={false}
          autoFocus={autoFocus}
          placeholder="yourbusiness.com"
          value={url}
          ref={(element) => robotSignal.setInput(element)}
          onFocus={() => robotSignal.set({ focused: true })}
          onBlur={() => robotSignal.set({ focused: false })}
          onChange={(e) => {
            setUrl(e.target.value);
            robotSignal.set({ text: e.target.value, lastKeyAt: performance.now() });
            if (error) setError(null);
          }}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? "site-url-error" : "site-url-hint"}
          className="min-w-0 flex-1 bg-transparent py-3 text-base text-ink outline-none placeholder:text-muted/70 focus-visible:outline-none sm:text-lg"
        />
        <button
          type="submit"
          disabled={busy}
          className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-gradient-to-r from-[#c8431a] to-[#b8325a] px-4 py-3 font-semibold text-white shadow-[0_10px_24px_-10px_rgba(214,60,104,0.8)] transition hover:brightness-110 disabled:cursor-wait disabled:opacity-80 sm:px-5"
        >
          {busy ? (
            <>
              <Spinner /> Starting
            </>
          ) : (
            <>
              Check my site <ArrowIcon />
            </>
          )}
        </button>
      </div>
      <p
        id={error ? "site-url-error" : "site-url-hint"}
        role={error ? "alert" : undefined}
        className={`mt-3 min-h-6 text-sm ${error ? "font-medium text-bad" : "text-muted"}`}
      >
        {error ??
          (waking
            ? "Waking up our server… the first check after a quiet spell can take up to a minute."
            : "Free · no sign-up · takes about 15 seconds")}
      </p>
    </form>
  );
}

function GlobeIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="ml-2 hidden shrink-0 text-muted sm:block" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3Z" />
    </svg>
  );
}

function ArrowIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  );
}

function Spinner() {
  return (
    <span className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden="true" />
  );
}
