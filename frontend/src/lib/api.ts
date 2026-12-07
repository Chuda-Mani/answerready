/**
 * Talking to the AnswerReady backend (FastAPI).
 *
 * The backend address comes from NEXT_PUBLIC_API_URL (see frontend/.env.example).
 * "NEXT_PUBLIC_" means it is visible in the browser, so never put a secret in it.
 */

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type StepState = "waiting" | "running" | "done" | "skipped";
export type JobStatus = "running" | "done" | "blocked" | "failed";

export interface JobStep {
  key: string;
  label: string;
  state: StepState;
}

export interface Job {
  id: string;
  url: string;
  status: JobStatus;
  created_at: string;
  steps: JobStep[];
  result: Record<string, unknown> | null; // the full report; typed in detail in step 4d
}

/** An error whose message is safe and friendly to show to visitors. */
export class ApiError extends Error {}

const OFFLINE_MESSAGE = "We couldn't reach AnswerReady just now. Please try again in a moment.";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError(OFFLINE_MESSAGE); // network down or backend not running
  }
  if (!response.ok) {
    throw new ApiError(await friendlyError(response));
  }
  return (await response.json()) as T;
}

async function friendlyError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    // 400: our backend sends a plain-English "detail" (e.g. "Only http and https...").
    if (typeof body?.detail === "string") return body.detail;
  } catch {
    // not JSON: fall through
  }
  if (response.status === 422) return "Enter a website address, like yourbusiness.com.";
  if (response.status === 404) return "We couldn't find that check. Please start a new one.";
  return OFFLINE_MESSAGE;
}

/** Start checking a website. Answers at once with a job; poll getAudit for progress. */
export function startAudit(url: string): Promise<Job> {
  return request<Job>("/api/audits", { method: "POST", body: JSON.stringify({ url }) });
}

/** Progress of a check, and the report once it's finished. */
export function getAudit(id: string): Promise<Job> {
  return request<Job>(`/api/audits/${encodeURIComponent(id)}`);
}
