/**
 * Talking to the ReadMySite backend (FastAPI).
 *
 * The backend address comes from NEXT_PUBLIC_API_URL (see frontend/.env.example).
 * "NEXT_PUBLIC_" means it is visible in the browser, so never put a secret in it.
 */

import { getOwnerPass } from "./ownerPass";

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

export interface AuditCategory {
  key: string;
  label: string;
  points: number;
  max_points: number;
  percent: number;
}

export interface Crawler {
  bot: string;
  product: string;
  group: "search" | "training" | "user";
  allowed: boolean;
}

export interface Question {
  question: string;
  asked: "high" | "medium" | "low";
  status: "answered" | "partly" | "not_answered";
  evidence: string;
}

export interface QuestionsSection {
  status: "done" | "skipped" | "unavailable";
  message?: string;
  business_type?: string;
  location?: string;
  questions?: Question[];
  counts?: Record<Question["status"], number>;
}

export interface Fix {
  id: string;
  issue_ids: string[];
  title: string;
  where: string;
  code: string;
  written_by: "code" | "ai";
  placeholders: string[];
  lines?: number; // locked reports: how many lines the hidden code has
}

export interface BusinessDetails {
  type: string;
  name: string;
  address: string;
  telephone: string;
  opening_hours: string;
  url: string;
  missing_fields: string[];
}

/** The report from POST /api/audits (see backend/app/audit.py). */
export interface AuditResult {
  status: "done" | "blocked" | "failed";
  reason?: string; // for blocked/failed: "blocked", "robots_disallow", "unreachable", "error"
  message?: string; // plain-English explanation for blocked/failed
  url: string;
  final_url?: string;
  scoring_version?: string;
  score?: number;
  grade?: string;
  categories?: AuditCategory[];
  issues?: AuditIssue[];
  warnings?: string[];
  pages_read?: number;
  pages_skipped?: number;
  crawlers?: Crawler[];
  robots_status?: string;
  llms_txt?: { status: string; has_title: boolean; has_summary: boolean; link_count: number };
  business?: BusinessDetails | null;
  schema_types?: string[];
  answer_first?: {
    words_before_answer: number | null;
    answer_sentence: string;
    is_answer_first: boolean;
    description_sentence?: string; // the answer found only in the meta description
  };
  titles?: { url: string; title: string; problems: string[] }[];
  questions?: QuestionsSection;
  fixes?: Fix[];
  ai_fixes_status?: "done" | "skipped" | "unavailable";
  how_we_score?: string[];
  /** Scoring v3: which rules scored this site, and why we think it's that kind of site. */
  site_type?: SiteType;
  site_type_label?: string;
  site_type_reasons?: string[];
  site_type_chosen?: boolean;
  profile?: {
    profile_links: string[];
    has_contact: boolean;
    sections_found: string[];
    sections_missing: string[];
  } | null;
}

export type SiteType = "business" | "personal";

export interface Job {
  id: string;
  url: string;
  status: JobStatus;
  created_at: string;
  steps: JobStep[];
  result: AuditResult | null;
  unlocked_at?: string | null;
  /** True when the fix code is left out: the report page never shows it, fixes are emailed. */
  fixes_locked?: boolean;
  /** The exact consent sentence to show next to the email box (only while locked). */
  consent_text?: string;
  /** Set on the answer to unlockAudit: the fixes email has been sent. */
  fixes_emailed?: boolean;
}

/** An error whose message is safe and friendly to show to visitors. */
export class ApiError extends Error {
  readonly status?: number; // HTTP status, if the backend answered (404 = unknown check)

  constructor(message: string, status?: number) {
    super(message);
    this.status = status;
  }
}

const OFFLINE_MESSAGE = "We couldn't reach ReadMySite just now. Please try again in a moment.";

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
export function startAudit(url: string, siteType?: SiteType): Promise<Job> {
  const body = siteType ? { url, site_type: siteType } : { url };
  const ownerPass = getOwnerPass(); // only set on the owner's own browser (see /owner)
  return request<Job>("/api/audits", {
    method: "POST",
    body: JSON.stringify(body),
    headers: ownerPass ? { "X-Owner-Pass": ownerPass } : undefined,
  });
}

/** Progress of a check, and the report once it's finished. */
export function getAudit(id: string): Promise<Job> {
  return request<Job>(`/api/audits/${encodeURIComponent(id)}`);
}

/** The report with its fix code, from the private link in the fixes email (/fixes/<id>?t=...). */
export function getFixes(id: string, token: string): Promise<Job> {
  return request<Job>(`/api/fixes/${encodeURIComponent(id)}?t=${encodeURIComponent(token)}`);
}

/** Email a report's fixes (a PDF report plus a private copy-ready link) to this address.
 *  The fixes never come back here: they only reach whoever owns the inbox. */
export async function unlockAudit(id: string, email: string, consent: boolean): Promise<Job> {
  try {
    return await request<Job>(`/api/audits/${encodeURIComponent(id)}/unlock`, {
      method: "POST",
      body: JSON.stringify({ email, consent }),
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 422) {
      throw new ApiError("Please enter your email address.", 422);
    }
    throw error;
  }
}
