import { useId } from "react";

/**
 * The AnswerReady logo: a friendly robot whose head is a speech bubble.
 *
 * - speech-bubble head with a tail: the "answer"
 * - dark screen face with mint eyes and a smile: the friendly AI helper
 * - antenna ending in a spark: the AI touch
 * - AnswerReady orange; mint (#7DEBD0) is the second brand colour
 *
 * Two versions:
 * - full   (default): with antenna, for the header, hero and the 3D mascot
 * - simple: no antenna and a bigger face, for tiny sizes (browser tab, footer)
 *
 * Brand line: "Be the answer."
 */

const BUBBLE =
  "M16 11h16c6.1 0 11 4.9 11 11v4c0 6.1-4.9 11-11 11H22l-7.6 6.8c-1.2 1.1-3.1.1-2.9-1.5l.6-5.6C8 35.6 5 31.4 5 26.5V22c0-6.1 4.9-11 11-11Z";
const SPARK = "M24 0.8l1.3 3.1 3.1 1.3-3.1 1.3-1.3 3.1-1.3-3.1-3.1-1.3 3.1-1.3 1.3-3.1Z";
const MINT = "#7DEBD0";
const SCREEN = "#1A2130";

/** The full logo as a standalone SVG string, for drawing it onto images (share card). */
export function logoSvgString(): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><defs><linearGradient id="g" x1="6" y1="10" x2="40" y2="46" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#FF8A57"/><stop offset="1" stop-color="#D2461B"/></linearGradient></defs><path d="M24 11.5V7.2" stroke="#D2461B" stroke-width="2.6" stroke-linecap="round"/><path d="${SPARK}" fill="#FFB547"/><path d="${BUBBLE}" fill="url(#g)"/><rect x="10.5" y="15.5" width="27" height="17" rx="6.5" fill="${SCREEN}"/><ellipse cx="19" cy="22.6" rx="2.3" ry="3.1" fill="${MINT}"/><ellipse cx="29" cy="22.6" rx="2.3" ry="3.1" fill="${MINT}"/><path d="M20.6 27.6q3.4 2.5 6.8 0" fill="none" stroke="${MINT}" stroke-width="1.8" stroke-linecap="round"/></svg>`;
}

export function LogoMark({
  size = 32,
  variant = "full",
  className = "",
}: {
  size?: number;
  variant?: "full" | "simple";
  className?: string;
}) {
  const gradientId = useId(); // unique per use, so two logos on one page don't clash
  const simple = variant === "simple";
  return (
    <svg
      width={size}
      height={size}
      viewBox={simple ? "3 9 42 38" : "0 0 48 48"}
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id={gradientId} x1="6" y1="10" x2="40" y2="46" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#FF8A57" />
          <stop offset="1" stopColor="#D2461B" />
        </linearGradient>
      </defs>
      {!simple && (
        <>
          <path d="M24 11.5V7.2" stroke="#D2461B" strokeWidth="2.6" strokeLinecap="round" />
          <path d={SPARK} fill="#FFB547" />
        </>
      )}
      <path d={BUBBLE} fill={`url(#${gradientId})`} />
      {simple ? (
        <>
          <rect x="9.5" y="14.8" width="29" height="18.4" rx="7" fill={SCREEN} />
          <ellipse cx="18.6" cy="22.4" rx="2.9" ry="3.7" fill={MINT} />
          <ellipse cx="29.4" cy="22.4" rx="2.9" ry="3.7" fill={MINT} />
          <path d="M20.2 28.1q3.8 2.6 7.6 0" fill="none" stroke={MINT} strokeWidth="2.2" strokeLinecap="round" />
        </>
      ) : (
        <>
          <rect x="10.5" y="15.5" width="27" height="17" rx="6.5" fill={SCREEN} />
          <ellipse cx="19" cy="22.6" rx="2.3" ry="3.1" fill={MINT} />
          <ellipse cx="29" cy="22.6" rx="2.3" ry="3.1" fill={MINT} />
          <path d="M20.6 27.6q3.4 2.5 6.8 0" fill="none" stroke={MINT} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
    </svg>
  );
}

export function Logo({ size = 34 }: { size?: number }) {
  return (
    <span className="inline-flex items-center gap-2">
      <LogoMark size={size} />
      <span className="font-display text-[1.2rem] font-extrabold tracking-tight text-ink">
        Answer<span className="text-accent">Ready</span>
      </span>
    </span>
  );
}
