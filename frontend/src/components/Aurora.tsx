/**
 * Soft, blurred colour blobs drifting slowly behind a section (the "aurora" look of 3D
 * showcase sites), in brand colours only. Plain CSS (see globals.css), so it costs almost
 * nothing; the drift stops for visitors who prefer reduced motion.
 */
/** `night` uses the dark-mode colours in both themes (for panels that are always dark). */
export function Aurora({ soft = false, grain = true, night = false }: { soft?: boolean; grain?: boolean; night?: boolean }) {
  return (
    <div
      aria-hidden="true"
      className={`aurora ${soft ? "aurora-soft" : ""} ${night ? "aurora-night" : ""} ${grain ? "grain" : ""}`}
    >
      <span />
      <span />
      <span />
      <span />
    </div>
  );
}