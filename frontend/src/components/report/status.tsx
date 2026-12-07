/**
 * Status colours (good / warning / serious / critical) for charts and badges.
 * Validated as a set with the dataviz palette checker: colour-blind safe and distinct for
 * normal vision. Warning is light by design, so a status colour NEVER carries meaning alone:
 * it always sits next to an icon and a text label.
 */

export type Status = "good" | "warning" | "serious" | "critical";

/** Fill colour classes (marks only; text keeps the normal text colours). */
export const STATUS_FILL: Record<Status, string> = {
  good: "bg-status-good",
  warning: "bg-status-warning",
  serious: "bg-status-serious",
  critical: "bg-status-critical",
};

/** SVG fill classes, written out in full so Tailwind generates them. */
export const STATUS_SVG_FILL: Record<Status, string> = {
  good: "fill-status-good",
  warning: "fill-status-warning",
  serious: "fill-status-serious",
  critical: "fill-status-critical",
};

export const STATUS_STROKE: Record<Status, string> = {
  good: "stroke-status-good",
  warning: "stroke-status-warning",
  serious: "stroke-status-serious",
  critical: "stroke-status-critical",
};

/** Text placed INSIDE a status fill: white, except near-black on the light warning amber. */
export const ON_STATUS: Record<Status, string> = {
  good: "text-white",
  warning: "text-[#0b0b0b]",
  serious: "text-white",
  critical: "text-white",
};

/** A score or share (0-100) as a status, using the same bands as the grades. */
export function statusForPercent(percent: number): Status {
  if (percent >= 70) return "good";
  if (percent >= 45) return "warning";
  return "critical";
}

export const SEVERITY_STATUS: Record<"critical" | "high" | "medium", Status> = {
  critical: "critical",
  high: "serious",
  medium: "warning",
};

/** A small filled circle with a glyph: the icon half of "icon + label". */
export function StatusIcon({ status, size = 18 }: { status: Status; size?: number }) {
  const glyph =
    status === "good" ? (
      <path d="M7.5 12.5l3 3 6-6.5" strokeWidth="2.6" />
    ) : status === "critical" ? (
      <path d="M8.5 8.5l7 7M15.5 8.5l-7 7" strokeWidth="2.6" />
    ) : (
      <path d="M12 7.5v5.5M12 16.5h.01" strokeWidth="2.8" />
    );
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" className="shrink-0">
      <circle cx="12" cy="12" r="11" className={STATUS_SVG_FILL[status]} />
      <g
        fill="none"
        stroke={status === "warning" ? "#0b0b0b" : "#ffffff"}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {glyph}
      </g>
    </svg>
  );
}

/** Icon + text label, e.g. a severity or "Not answered" badge. */
export function StatusBadge({ status, label }: { status: Status; label: string }) {
  return (
    <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-line bg-panel px-2.5 py-1 text-xs font-semibold text-ink">
      <StatusIcon status={status} size={14} />
      {label}
    </span>
  );
}
