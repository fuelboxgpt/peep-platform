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
export type Variant = { variant_id: string; product_id: string; variant_code: string;
  // PH-05 (ADR-089 §4, ADR-090): absent on an API older than the contract lock; the page then shows UNKNOWN
  compliance_profile?: ComplianceProfile; asil_level?: AsilLevel | null; profile_decision_ref?: string | null };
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

// ------------------------------------------------------------------ PH-05 (WT-3): the locked bodies of
// src/peep/api/models_ph05.py (ADR-089, ADR-090) as amended by A1 (ADR-092; contracts/openapi/peep-api.v1.json). Value
// sets equal the contract's enums; they change only by a contract amendment.
export type ComplianceProfile = "GENERAL_PE" | "AUTOMOTIVE_ISO26262_ASPICE";
export type AsilLevel = "QM" | "ASIL_A" | "ASIL_B" | "ASIL_C" | "ASIL_D" | "SEooC";
export type Asil = "QM" | "ASIL_A" | "ASIL_B" | "ASIL_C" | "ASIL_D";
export type Role = "AUTHOR" | "REVIEWER" | "SAFETY_MANAGER" | "APPROVER" | "ADMINISTRATOR";   // A1: + ADMINISTRATOR (ADR-092 §2.3)
export type VStage = "V-REQ" | "V-ARCH" | "V-DESIGN" | "V-IMPL" | "V-UNIT" | "V-INT" | "V-SYS";
export type ProcessGroup = "SYS" | "HWE" | "SWE";
export type Verdict = "ACCEPT" | "ACCEPT_WITH_OBSERVATIONS" | "REWORK_REQUIRED" | "REJECT";
export type Severity = "Blocker" | "Major" | "Minor";
export type Decision = "APPROVED" | "SELF_APPROVED" | "REJECTED";
export type ApprovalRole = "APPROVER" | "SAFETY_MANAGER";
export type AsilBasis = "ASSIGNED" | "ASSUMED";
export type AuthorBasis = "DERIVED" | "DECLARED";
export type ProfileBasis = "DRAFT_CREATION" | "SET_EXPLICITLY" | "LOCKFILE_PIN" | "UNKNOWN";
export type TraceGapKind = "SOURCE" | "DESIGN" | "TEST_CASE" | "EVIDENCE";
export type ReviewState = "NOT_REVIEWED" | "IN_REWORK" | "ACCEPTED" | "APPROVED" | "SELF_APPROVED" | "REJECTED" | "STALE";

export const COMPLIANCE_PROFILES: ComplianceProfile[] = ["GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE"];
export const ASIL_LEVELS: AsilLevel[] = ["QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "SEooC"];
export const V_STAGES: VStage[] = ["V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS"];
export const VERDICTS: Verdict[] = ["ACCEPT", "ACCEPT_WITH_OBSERVATIONS", "REWORK_REQUIRED", "REJECT"];
export const SEVERITIES: Severity[] = ["Blocker", "Major", "Minor"];
export const DECISIONS: Decision[] = ["APPROVED", "SELF_APPROVED", "REJECTED"];
export const APPROVAL_ROLES: ApprovalRole[] = ["APPROVER", "SAFETY_MANAGER"];
export const ROLES: Role[] = ["AUTHOR", "REVIEWER", "SAFETY_MANAGER", "APPROVER", "ADMINISTRATOR"];
/** `ReleaseBlockerCode` of the contract (A1, ADR-092 §2.4): every `release_blockers` entry is "<CODE>: <one line>". */
export const RELEASE_BLOCKER_CODES = ["PROFILE_UNKNOWN", "SUSPECT_LINK", "UNTAGGED", "ASIL_MISSING", "NOT_REVIEWED",
  "REVIEW_NOT_ACCEPTED", "REVIEW_STALE", "NO_INDEPENDENT_APPROVAL", "NO_SAFETY_APPROVAL", "APPROVAL_REJECTED",
  "CHANGE_TRACKING_MISSING"] as const;
export type ReleaseBlockerCode = (typeof RELEASE_BLOCKER_CODES)[number];

/** Splits one release blocker into its code and text. An entry that does not follow the contract's pattern keeps its
 *  whole text and gets no code: it is shown as sent, never guessed into a code. */
export function parseBlocker(entry: string): { code: ReleaseBlockerCode | null; text: string } {
  const m = /^([A-Z_]+): ([^\r\n]+)$/.exec(entry);
  if (m && (RELEASE_BLOCKER_CODES as readonly string[]).includes(m[1] as string))
    return { code: m[1] as ReleaseBlockerCode, text: m[2] as string };
  return { code: null, text: entry };
}

export type CompliancePolicyIn = { compliance_profile: ComplianceProfile; asil_level: AsilLevel | null; decision_ref?: string };
export type Membership = { user_id: string; display_name: string; roles: Role[] };
export type TraceLink = { id: string; revision_id: string; link_type: string; source_kind: string; source_id: string;
  target_kind: string; target_id: string; source_fingerprint: string; is_suspect: boolean; suspect_change_id: string | null;
  created_by: string; created_at: string };
export type TraceConfirmationIn = { change_id: string; rationale: string };
export type TraceConfirmation = { id: string; trace_link_id: string; change_id: string; confirmed_by: string; rationale: string;
  confirmed_at: string };
export type VModelItem = { entity_id: string; entity_kind: string; label: string; process_group: ProcessGroup | null;
  asil: Asil | null; asil_basis: AsilBasis | null; suspect_links_in: number; suspect_links_out: number; review_state: ReviewState; latest_round: number | null };
export type VModelStage = { v_stage: VStage; verified_by: VStage | null; items: VModelItem[] };
export type TraceGap = { v_stage: VStage; entity_id: string; entity_kind: string; label: string; missing: TraceGapKind };
/** A1 (ADR-092 §2.1): profile and ASIL level are the revision's own (pinned at freeze); `compliance_profile` null = UNKNOWN
 *  (a revision created before migration 0029 that no APPROVER has set yet). */
export type VModelBoard = { revision_id: string; compliance_profile: ComplianceProfile | null; asil_level: AsilLevel | null;
  stages: VModelStage[]; suspect_link_count: number; release_blockers: string[]; trace_gaps: TraceGap[] };
export type ReviewFinding = { finding_id: string; severity: Severity; statement: string; required_fix: string | null };
/** A1 (ADR-092 §2.2, A-02): no author in the body; the server derives the authors (a body with `author_id` is refused, 422). */
export type ReviewRoundIn = { subject_kind: string; subject_id: string; round: number; review_ref?: string;
  verdict: Verdict; summary?: string; findings: { finding_id: string; severity: Severity; statement: string; required_fix?: string }[] };
export type ReviewRound = { id: string; revision_id: string; subject_kind: string; subject_id: string; subject_fingerprint: string;
  round: number; review_ref: string | null; author_ids: string[]; author_basis: AuthorBasis; reviewer_id: string; independent: boolean;
  /** independent, and the reviewer is not among the authors now (A-53; task review PH-05-STAGE-R1-FIX1 r1 PR-002) */
  independent_now: boolean; verdict: Verdict;
  summary: string | null; findings: ReviewFinding[]; reviewed_at: string };
export type ApprovalIn = { subject_kind: string; subject_id: string; review_id?: string; approval_role: ApprovalRole;
  decision: Decision; rationale?: string };
export type Approval = { id: string; revision_id: string; subject_kind: string; subject_id: string; review_id: string | null;
  approver_id: string; approval_role: ApprovalRole; decision: Decision; rationale: string | null; decided_at: string; stale: boolean;
  /** the Mode B release gate counts this sign-off now (PH-05-STAGE-R1-FIX1 N-15) */
  counts_now: boolean;
  /** the Mode B release gate needs this sign-off: it applies, the role is needed on the subject, and this is the newest
   *  record of its role on the latest round (task review PH-05-STAGE-R1-FIX1 r2 PR-007) */
  needed_for_release: boolean };
export type StandardSummary = { package_id: "iso26262" | "aspice"; version: string; title: string; edition: string; content_hash: string };
export type StandardWorkProduct = { work_product_id: string; name: string; clause_refs: string[]; process_group: ProcessGroup | null };
export type Standard = StandardSummary & { clauses: { clause_id: string; title: string; work_products: string[] }[];
  work_products: StandardWorkProduct[]; tailoring: unknown[]; fmeda_targets: unknown[] };

export type RevisionComplianceIn = { compliance_profile: ComplianceProfile; asil_level: AsilLevel | null; rationale: string;
  decision_ref?: string };
export type RevisionCompliance = { revision_id: string; compliance_profile: ComplianceProfile | null; asil_level: AsilLevel | null;
  basis: ProfileBasis; set_by: string | null; set_at: string | null; rationale: string | null; decision_ref: string | null };
export type AssumptionOfUseIn = { key: string; requirement_id: string; statement: string };
/** `flagged_for_review` (A-32; AssumptionOfUseOut): copied into a child draft whose ASIL level is no longer SEooC — kept as
 *  a record, never changed there, only deleted. */
export type AssumptionOfUse = AssumptionOfUseIn & { id: string; revision_id: string; created_by: string; created_at: string;
  flagged_for_review: boolean };
/** The fields of RequirementOut the PH-05 screens use; `id` is the requirement's entity id (A1, ADR-092 §2.6, A-06). */
export type RequirementRef = { id: string; key: string; statement: string };

export const ph05 = {
  setProfile: async (variantId: string, body: CompliancePolicyIn) =>
    (await send<Variant>("PUT", `/variants/${variantId}/compliance-profile`, { body })).body,
  board: (revisionId: string) => get<VModelBoard>(`/revisions/${revisionId}/vmodel`),
  traceLinks: (revisionId: string) => getAll<TraceLink>(`/revisions/${revisionId}/trace-links`),
  confirmLink: async (revisionId: string, linkId: string, body: TraceConfirmationIn) =>
    (await send<TraceConfirmation>("POST", `/revisions/${revisionId}/trace-links/${linkId}/confirmations`, { body })).body,
  reviews: (revisionId: string) => getAll<ReviewRound>(`/revisions/${revisionId}/reviews`),
  postReview: async (revisionId: string, body: ReviewRoundIn) =>
    (await send<ReviewRound>("POST", `/revisions/${revisionId}/reviews`, { body })).body,
  approvals: (revisionId: string) => getAll<Approval>(`/revisions/${revisionId}/approvals`),
  postApproval: async (revisionId: string, body: ApprovalIn) =>
    (await send<Approval>("POST", `/revisions/${revisionId}/approvals`, { body })).body,
  memberships: () => getAll<Membership>("/memberships"),
  setRoles: async (userId: string, roles: Role[]) =>
    (await send<Membership>("PUT", `/memberships/${userId}/roles`, { body: { roles } })).body,
  setRevisionProfile: async (revisionId: string, body: RevisionComplianceIn) =>
    (await send<RevisionCompliance>("PUT", `/revisions/${revisionId}/compliance-profile`, { body })).body,
  requirements: (revisionId: string) => getAll<RequirementRef>(`/revisions/${revisionId}/requirements`),
  assumptions: (revisionId: string) => getAll<AssumptionOfUse>(`/revisions/${revisionId}/assumptions-of-use`),
  addAssumption: async (revisionId: string, body: AssumptionOfUseIn, ifMatch: string) =>
    (await send<AssumptionOfUse>("POST", `/revisions/${revisionId}/assumptions-of-use`, { body, ifMatch })).body,
  saveAssumption: async (revisionId: string, aouId: string, body: AssumptionOfUseIn, ifMatch: string) =>
    (await send<AssumptionOfUse>("PUT", `/revisions/${revisionId}/assumptions-of-use/${aouId}`, { body, ifMatch })).body,
  deleteAssumption: async (revisionId: string, aouId: string, ifMatch: string) => {
    await send<null>("DELETE", `/revisions/${revisionId}/assumptions-of-use/${aouId}`, { ifMatch });
    return true;
  },
  standards: async () => {
    const list = await getAll<StandardSummary>("/standards");
    return Promise.all(list.map((s) => get<Standard>(`/standards/${s.package_id}/${encodeURIComponent(s.version)}`)));
  },
};

// ------------------------------------------------------------------ S6-SCH: electrical design (MOD-09), read only
export type ElectricalDesignSummary = { id: string; revision_id: string; name: string; assembly_ref: string | null };
export type SchPin = { number: string; name: string; electrical_type: string; functional_role: string | null;
  topology_terminal: string | null; net: string | null; no_connect: string | null };
export type SchSymbol = { id: string; refdes: string; unit: number; symbol_ref: string; component_revision_id: string | null;
  dnp: boolean; design_object_path: string | null; design_object_current: boolean; block_instance: string | null; pins: SchPin[] };
export type SchNet = { id: string; name: string; net_class: string | null; power_domain: string | null;
  topology_net_path: string | null; topology_net_current: boolean | null; members: string[] };
export type ElectricalDesign = ElectricalDesignSummary & { nets: SchNet[]; symbols: SchSymbol[];
  counts: Record<string, number> };
export type CheckReport = { status: "PASS" | "FINDINGS"; ruleset: string; fidelity: string; note: string;
  rules: { rule: string; status: string; findings: number; note: string | null }[];
  findings: { rule: string; code: string; severity: string; message: string; net: string | null; refdes: string | null;
    pin: string | null }[] };
// ------------------------------------------------------------------ S6-INTEG (MOD-16, Q.5): src/peep/api/models_integration.py
export type Upload = { id: string; operation: string; filename: string; sha256: string; size_bytes: number;
  detected_type: string; status: "ACCEPTED" | "REJECTED"; reason_code: string | null; reason: string | null;
  scan_status: "SCAN_NOT_CONFIGURED" | "NOT_RUN" | "CLEAN" | "INFECTED"; scan_engine: string | null;
  sandbox: Record<string, unknown>; parsed: Record<string, unknown> | null; artifact_id: string | null;
  manual_package_id: string | null; uploaded_by: string; created_at: string };
export type ToolAdapterInfo = { id: string; adapter_key: string; version: string; tool_version_range: string;
  operations: Record<string, string[]> };
export type Tool = { id: string; key: string; name: string; licence_model: string; licence_status: string;
  licence_observed_at: string | null; install_status: "AVAILABLE" | "UNAVAILABLE"; installed_version: string | null;
  discovered_at: string; fixture: boolean; adapters: ToolAdapterInfo[] };
export type ImportOperationInfo = { name: string; allowed_types: string[]; max_bytes: number; description: string };
export type ToolList = { items: Tool[]; operations: ImportOperationInfo[] };
// S6-BOM (MOD-08; A-68): the read-only BOM page. Bodies of BomOut, ValidationOut, SnapshotOut and the `cost` object of
// DiffOut (src/peep/api/models_bom.py). Amounts are decimal strings; PEEP never sends a guessed price.
export type BomAlternate = { id: string; line_id: string; component_revision_id: string; component: string; scope: string;
  status: "UNAPPROVED" | "APPROVED"; approval_record_id: string | null; impact_review_ref: string | null;
  proposal_id: string | null; part_approval: string; lifecycle: string };
export type BomEffectivity = { predicate: Record<string, unknown>; truth: "T" | "F" | "U" | "E" };
export type BomLine = { id: string; item_path: string; item_type: string; component_revision_id: string; component: string;
  quantity: string; unit: string; quantity_rule: string; quantity_factor: number; source: string; assignment_path: string | null;
  note: string | null; effectivity: BomEffectivity | null; alternates: BomAlternate[]; part_approval: string; lifecycle: string;
  lifecycle_since: string | null; fixture: boolean };
export type Bom = { id: string; revision_id: string; kind: string; root_path: string; inputs_hash: string; stale: boolean;
  stale_reasons: string[]; generated_at: string; lines: BomLine[] };
export type BomSummary = { id: string; kind: string; root_path: string; line_count: number; stale: boolean };
export type BomFinding = { code: string; severity: string; blocks_release: boolean; item_path: string | null;
  component: string | null; message: string };
export type BomValidation = { revision_id: string; kind: string; stale: boolean; blocks_release: boolean; findings: BomFinding[] };
export type SourcingSnapshot = { id: string; label: string; retrieved_at: string; currency: string; fixture: boolean; parts: number };
/** `total_a` is a total only when `complete`; otherwise it leaves out the lines named in `unpriced_a` and `not_evaluated_a`. */
export type BomCost = { snapshot_a: string; currency: string; build_quantity: number; fixture: boolean; complete: boolean;
  unpriced_a: string[]; not_evaluated_a: string[]; stale_a: boolean; total_a: string };
export const bomApi = {
  list: (revisionId: string) => get<{ items: BomSummary[] }>(`/revisions/${revisionId}/boms`),
  bom: (revisionId: string, kind: string) => get<Bom>(`/revisions/${revisionId}/boms/${kind}`),
  validation: (revisionId: string, kind: string) => get<BomValidation>(`/revisions/${revisionId}/boms/${kind}/validation`),
  snapshots: () => get<{ items: SourcingSnapshot[] }>("/sourcing-snapshots"),
  /** The BOM against itself with one snapshot: only the totals of side A are read. */
  cost: async (revisionId: string, kind: string, snapshotId: string) =>
    (await get<{ cost: BomCost | null }>(`/bom-diff?revision_a=${revisionId}&revision_b=${revisionId}&kind=${kind}&snapshot=${snapshotId}`)).cost,
};
