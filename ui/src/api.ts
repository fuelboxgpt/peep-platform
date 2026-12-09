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

/** A place the error catalogue could not fill is sent as a lone "?" ("A ? with this code already exists"; UI02-N-06). */
const UNFILLED = /(^|\s)\?(?=\s|$|[.,;:])/;

/** The first line of a refusal: PEEP's general message; when that message has unfilled places and PEEP also gave its
 *  specific text (`detail`), the specific text instead (PR-UI02-008, PROPOSED until the catalogue is filled). */
export function headline(p: Problem): string {
  const general = p.user_message && !(UNFILLED.test(p.user_message) && p.detail) ? p.user_message : null;
  return general || p.detail || p.code;
}

export class ApiError extends Error {
  readonly problem: Problem;
  constructor(problem: Problem) {
    super(headline(problem));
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

// ------------------------------------------------------------------ UI-01b reads (N-113, N-114, N-119, N-120, N-121)
export type Element = { kind: "DESIGN_OBJECT" | "PORT_INSTANCE" | "NET_INSTANCE" | "TERMINAL"; id: string | null; path: string | null;
  type_key: string | null; topology: string | null; merged_into: string | null };
export type Context = { id: string; key: string; context_type: string; legacy_key: string | null; envelope_key: string | null;
  variables: Record<string, unknown> };
export type ValueOut = { form: string; value?: number | boolean | string | null; lo?: number | null; hi?: number | null; unit?: string | null };
export type Parameter = { id: string; path: string | null; bindable_kind: string; definition: string; definition_version: string;
  context: string; behaviour: string; configurability: string; lock_stage: string; status: string; provenance: string;
  source_ref: string | null; fixed_level: string | null; missing_data_reason: string | null; override_reason: string | null;
  value: ValueOut | null };
export type Definition = { key: string; package_id: string; package_version: string; bindable_kind: string; applies_to: string[];
  quantity_identity: string; unit: string; value_forms: string[]; enum_values: string[] | null; contexts: string[];
  behaviour: string; configurability: string; source: string | null };
export type IndexDomain = { key: string; default_values: string[] | null };
export type Topology = { ref: string; key: string; variant: string; revision: string; conversion_function: string; family: string;
  level_count: number | null; isolation: string; power_flow_capability: string; root_type: string; package_ref: string;
  label: string; fixture: boolean; index_domains: IndexDomain[]; config_options: { name: string; values_named: string[] }[] };
export type RootType = { key: string; package_ref: string; label: string; fixture: boolean; index_domains: IndexDomain[] };
export type TopologyPage = Page<Topology> & { system_root_types: RootType[] };
export type StageRecord = { stage_path: string; topology_revision: string; outcome: string; structure_hash: string;
  instantiated_structure_hash: string | null; counts: Record<string, number> | null; findings: Finding[] };
export type Finding = { code: string; severity: string; element_path: string | null; message: string };
/** A terminal declared "not connected", with the engineer's reason (NEW, UI-02; S2ST-N-04 PROPOSED). */
export type NotConnected = { id: string; revision_id: string; terminal_path: string; reason: string; declared_by: string };
/** A lock-stage milestone recorded on a design (S2-ST; AIB §8.2). */
export type Milestone = { revision_id: string; lock_stage: string; recorded_by: string; recorded_at: string };
export type FreezeResult = { revision_id: string; freeze_class: string; passed: boolean;
  preconditions: { precondition: string; passed: boolean; findings: string[] }[]; content_hash: string | null; lockfile_hash: string | null;
  // S2-RUN-b: the design's latest calculation run at the freeze, and what the freeze recorded about it
  assessment?: string | null; assessment_basis?: string | null; run_id?: string | null; run_current?: boolean | null };
export type Verification = { revision_id: string; lockfile_hash_ok: boolean; package_hashes_ok: boolean; structure_hashes_ok: boolean;
  content_hash_ok: boolean; method_hashes_ok: boolean; mismatches: string[] };

// ------------------------------------------------------------------ S2-REL (RELEASE check, replay; DR-062)
export type Precondition = { precondition: string; passed: boolean; findings: string[] };
export type ReleaseCheck = { revision_id: string; passed: boolean; preconditions: Precondition[] };
export type ReplayRun = { run_id: string; idempotency_key: string; result: string; inputs_from: string;
  stored_output_hash: string | null; replay_output_hash: string | null; differences: string[]; runtime_differences?: string[];
  named_by_freeze?: boolean };
export type Replay = { id: string; revision_id: string; outcome: string; lockfile_hash: string | null;
  integrity: { lockfile_hash_ok: boolean | null; package_hashes_ok: boolean | null; structure_hashes_ok: boolean | null;
    content_hash_ok: boolean | null; method_hashes_ok: boolean | null;
    /** Stored results and evidence give each run's output hash (S2-ST, PR-S2ST-004); absent on older reports. */
    stored_results_ok?: boolean | null; mismatches: string[] };
  runtime: { pinned: Record<string, unknown> | null; now: Record<string, unknown>; differences: string[]; information: string[];
    note: string | null };
  runs: ReplayRun[]; created_at: string };

/** Plain names of the freeze conditions (AIB Rev 1.1 §6.3). */
export const PRECONDITION_LABEL: Record<string, string> = {
  P1: "Knowledge pinned (lockfile complete)", P2: "Published topologies with matching hashes",
  P3: "Structure check stored and current", P4: "Configuration choices valid", P5: "Assumptions and open issues recorded",
  P6: "Every required terminal connected", P7: "No stale calculation results",
  P8: "Assessment FEASIBLE (SOFT failures waived)", P9: "Verification evidence for the verification plan",
};
