/**
 * A tiny "messenger" between the URL box and the robot, so the robot can react to typing:
 * look at the box when it's focused, nod on each key press, and talk about what's typed.
 *
 * It's a plain external store (subscribe + snapshot) that React components read with
 * useSyncExternalStore. No library needed.
 */

export interface RobotSignal {
  focused: boolean; // the URL box has the cursor
  text: string; // what's typed so far
  lastKeyAt: number; // performance.now() of the last key press (0 = none yet)
}

let state: RobotSignal = { focused: false, text: "", lastKeyAt: 0 };
let inputElement: HTMLElement | null = null;
const listeners = new Set<() => void>();

export const robotSignal = {
  get: (): RobotSignal => state,
  set(change: Partial<RobotSignal>) {
    state = { ...state, ...change };
    listeners.forEach((listener) => listener());
  },
  subscribe(listener: () => void) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
  /** The URL box registers itself so the robot knows where to look. */
  setInput(element: HTMLElement | null) {
    inputElement = element;
  },
  input: () => inputElement,
};

const SERVER_STATE: RobotSignal = { focused: false, text: "", lastKeyAt: 0 };
export const serverRobotSignal = () => SERVER_STATE;
