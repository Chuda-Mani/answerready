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

export interface AuditIssue {
  id: string;
  severity: "critical" | "high" | "medium";
  title: string;
  detail: string;
  points: number;
}

/** The finished report (the parts the screens use so far; step 4d adds the rest). */
export interface AuditResult {
  status: "done" | "blocked" | "failed";
  reason?: string; // for blocked/failed: "blocked", "robots_disallow", "unreachable", "error"
  message?: string; // plain-English explanation for blocked/failed
  url: string;
  score?: number;
  grade?: string;
  issues?: AuditIssue[];
  pages_read?: number;
  warnings?: string[];
}

export interface Job {
  id: string;
  url: string;
  status: JobStatus;
  created_at: string;
  steps: JobStep[];
  result: AuditResult | null;
}

/** An error whose message is safe and friendly to show to visitors. */
export class ApiError extends Error {
  readonly status?: number; // HTTP status, if the backend answered (404 = unknown check)

  constructor(message: string, status?: number) {
    super(message);
    this.status = status;
  }
}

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
    throw new ApiError(await friendlyError(response), response.status);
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
