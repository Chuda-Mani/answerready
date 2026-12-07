import { LogoMark } from "@/components/Logo";

/**
 * The robot while a check runs: a mint scan line sweeps across its screen face and a soft
 * halo pulses behind it. (The full 3D robot replaces this in step 4e.)
 */
export function ScanningRobot({ active, size = 132 }: { active: boolean; size?: number }) {
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      {active && (
        <span
          aria-hidden="true"
          className="absolute inset-3 animate-ping rounded-full bg-accent/20 [animation-duration:2.2s]"
        />
      )}
      <LogoMark size={size} className={active ? "animate-float" : ""} />
      {active && (
        // Sits exactly over the robot's screen (x 10.5-37.5, y 15.5-32.5 of a 48 box).
        <span
          aria-hidden="true"
          className="pointer-events-none absolute animate-float overflow-hidden rounded-[22%]"
          style={{ left: "22%", width: "56%", top: "32.3%", height: "35.4%" }}
        >
          <span className="absolute inset-x-0 h-[2px] animate-scan bg-[#7debd0] shadow-[0_0_10px_2px_rgba(125,235,208,0.75)]" />
        </span>
      )}
    </div>
  );
}
