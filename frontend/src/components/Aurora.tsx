/**
 * Soft, blurred colour blobs drifting slowly behind a section (the "aurora" look of 3D
 * showcase sites), in brand colours only. Plain CSS (see globals.css), so it costs almost
 * nothing; the drift stops for visitors who prefer reduced motion.
 */
/**
 * `night` uses the dark-mode colours in both themes (for panels that are always dark).
 * `still` stops the drift: use it behind pages with many glass panels, which would otherwise
 * have to re-blur the moving colours on every frame.
 */
export function Aurora({
  soft = false,
  grain = true,
  night = false,
  still = false,
}: {
  soft?: boolean;
  grain?: boolean;
  night?: boolean;
  still?: boolean;
}) {
  const classes = ["aurora", soft && "aurora-soft", night && "aurora-night", still && "aurora-still", grain && "grain"];
  return (
    <div aria-hidden="true" className={classes.filter(Boolean).join(" ")}>
      <span />
      <span />
      <span />
      <span />
    </div>
  );
}