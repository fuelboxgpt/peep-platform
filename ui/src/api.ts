// Calls to the PEEP REST API v1 (N.2). Same origin: the session cookie (HttpOnly, SameSite=Strict) goes with every
// call; the page never sees or stores a token. Errors are N.7 problem documents (RFC 9457 with `code`).

export type Problem = {
  status: number;
  code: string;
  title?: string;
  detail?: string;
  user_message?: string;
  correlation_id?: string;
  field_errors?: { path: string; message: string }[];
  details?: Record<string, unknown>;
};

export class ApiError extends Error {
  readonly problem: Problem;
  constructor(problem: Problem) {
    super(problem.user_message || problem.detail || problem.code);
    this.problem = problem;
  }
  get code(): string {
    return this.problem.code;
  }
  get status(): number {
    return this.problem.status;
  }
}

export const BASE = "/api/v1";

/** Parse any non-2xx answer into an ApiError; a body that is not a problem document still gives a usable error. */
export async function toError(r: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await r.json();
  } catch {
    body = null;
  }
  if (body && typeof body === "object" && typeof (body as Problem).code === "string") {
    return new ApiError({ ...(body as Problem), status: r.status });
  }
  return new ApiError({ status: r.status, code: r.status >= 500 ? "INTERNAL_ERROR" : "HTTP_" + r.status,
    detail: `The server answered ${r.status} ${r.statusText}`.trim() });
}

export type Sent<T> = { body: T; etag: string | null };

export async function send<T>(method: string, path: string, opts: { body?: unknown; ifMatch?: string | null;
  idempotencyKey?: string } = {}): Promise<Sent<T>> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (opts.ifMatch) headers["If-Match"] = opts.ifMatch;
  if (opts.idempotencyKey) headers["Idempotency-Key"] = opts.idempotencyKey;
  const r = await fetch(BASE + path, { method, headers, credentials: "same-origin",
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body) });
  if (!r.ok) throw await toError(r);
  const text = await r.text();
  return { body: (text ? JSON.parse(text) : null) as T, etag: r.headers.get("ETag") };
}

export const get = async <T>(path: string): Promise<T> => (await send<T>("GET", path)).body;

/** Read every page of a cursor-paged list (N.2 `next_cursor`). */
export async function getAll<T>(path: string): Promise<T[]> {
  const out: T[] = [];
  let cursor: string | null = null;
  for (let i = 0; i < 100; i++) {
    const sep = path.includes("?") ? "&" : "?";
    const page: Page<T> = await get<Page<T>>(path + sep + "limit=200" + (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""));
    out.push(...page.items);
    if (!page.next_cursor) return out;
    cursor = page.next_cursor;
  }
  throw new Error("too many pages");
}

// ------------------------------------------------------------------ response types (src/peep/api/models.py)
export type Page<T> = { items: T[]; next_cursor: string | null };
export type SessionInfo = { user_id: string; tenant_id: string; organisation_id: string; display_name: string; auth_mode: string };
export type Health = { status: "ok" | "degraded"; database: boolean; identity_installed: boolean; packages_complete: boolean | null };
export type Project = { project_id: string; organisation_id: string; project_code: string; name: string };
export type Product = { product_id: string; project_id: string; product_code: string; name: string };
export type Variant = { variant_id: string; product_id: string; variant_code: string };
export type PinnedPackage = { package_id: string; version: string; label: string; fixture: boolean };
export type Revision = {
  revision_id: string; variant_id: string; parent_revision_id: string | null; state: string; freeze_class: string | null;
  version: number; etag: string; created_at: string; created_by: string; frozen_at: string | null; rejected_at: string | null;
  content_hash: string | null; lockfile_hash: string | null; fixture: boolean; packages: PinnedPackage[];
};
export type Package = { package_version_id: string; package_id: string; version: string; package_type: string; scope: string;
  content_hash: string; label: string; fixture: boolean; published_at: string };
export type PackagePage = Page<Package> & { shipped_complete: boolean;
  shipped_problems: { file: string; package: string | null; code: string; message: string }[] };

export function newKey(): string {
  return crypto.randomUUID();
}
