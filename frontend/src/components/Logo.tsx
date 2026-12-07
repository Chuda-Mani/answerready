import { useId } from "react";

/**
 * The AnswerReady logo.
 *
 * Mark: a friendly, rounded speech bubble (an "answer") holding a check mark ("ready").
 * The check ends in a small spark: a nod to AI. Warm orange, works on light and dark.
 * Wordmark: "Answer" in the text colour, "Ready" in the brand orange.
 */

export function LogoMark({ size = 32, className = "" }: { size?: number; className?: string }) {
  const gradientId = useId(); // unique per use, so two logos on one page don't clash
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id={gradientId} x1="6" y1="4" x2="42" y2="44" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#FF8A57" />
          <stop offset="1" stopColor="#D2461B" />
        </linearGradient>
      </defs>
      {/* Speech bubble with a little tail at the bottom left */}
      <path
        d="M16 4h16c6.6 0 12 5.4 12 12v6c0 6.6-5.4 12-12 12H22.5l-8.2 7.4c-1.3 1.2-3.3.2-3.1-1.5l.6-6.4C7.3 31.9 4 27.4 4 22v-6C4 9.4 9.4 4 16 4Z"
        fill={`url(#${gradientId})`}
      />
      {/* Check mark */}
      <path
        d="M14.5 19.5l6 6 11.5-11.5"
        fill="none"
        stroke="#fff"
        strokeWidth="4.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* The spark (AI) at the tip of the check */}
      <path
        d="M37 6.2l1.2 3 3 1.2-3 1.2-1.2 3-1.2-3-3-1.2 3-1.2 1.2-3Z"
        fill="#FFF4D6"
      />
    </svg>
  );
}

export function Logo({ size = 30 }: { size?: number }) {
  return (
    <span className="inline-flex items-center gap-2">
      <LogoMark size={size} />
      <span className="font-display text-[1.2rem] font-extrabold tracking-tight text-ink">
        Answer<span className="text-accent">Ready</span>
      </span>
    </span>
  );
}
