/**
 * Owner pass: lets the site owner run more than the daily free checks (for outreach).
 *
 * The owner pastes the pass once on /owner; it's kept in this browser only (localStorage)
 * and sent with each new check as the X-Owner-Pass header. The backend compares it with the
 * OWNER_PASS setting on the server. The pass is never in the code, the website or GitHub.
 */

const KEY = "readmysite-owner-pass";
const CHANGED = "readmysite-owner-pass-changed"; // tells this tab the pass was saved/removed

export function getOwnerPass(): string {
  if (typeof window === "undefined") return "";
  try {
    return window.localStorage.getItem(KEY) ?? "";
  } catch {
    return ""; // storage blocked (private mode): behave like a normal visitor
  }
}

export function setOwnerPass(pass: string): void {
  window.localStorage.setItem(KEY, pass.trim());
  window.dispatchEvent(new Event(CHANGED));
}

export function clearOwnerPass(): void {
  window.localStorage.removeItem(KEY);
  window.dispatchEvent(new Event(CHANGED));
}

/** For React's useSyncExternalStore: call onChange when the saved pass changes. */
export function subscribeOwnerPass(onChange: () => void): () => void {
  window.addEventListener(CHANGED, onChange);
  window.addEventListener("storage", onChange); // changed in another tab
  return () => {
    window.removeEventListener(CHANGED, onChange);
    window.removeEventListener("storage", onChange);
  };
}
