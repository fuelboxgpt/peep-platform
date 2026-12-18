// PH-05 (WT-3) page tests against mocked bodies of the locked contract as amended by A1 (ADR-092;
// contracts/openapi/peep-api.v1.json). FIXTURE data only: every label, id and text below is test data, not a standard value.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { V_STAGES, type VModelBoard } from "./api";
import { layout } from "./components/ph05/StageBoard";
import { ReviewsPage } from "./pages/Reviews";
import { VariantPage } from "./pages/Variant";
import { MembersPage } from "./pages/Members";
import { VModelPage } from "./pages/VModel";
import { parse } from "./route";

const RID = "11111111-1111-4111-8111-111111111111";
const VID = "22222222-2222-4222-8222-222222222222";
const PID = "33333333-3333-4333-8333-333333333333";
const REQ = "44444444-4444-4444-8444-444444444444";
const DES = "55555555-5555-4555-8555-555555555555";
const LINK = "66666666-6666-4666-8666-666666666666";
const CHG = "77777777-7777-4777-8777-777777777777";
const ME = "88888888-8888-4888-8888-888888888888";
const AUTHOR = "99999999-9999-4999-8999-999999999999";
const REV1 = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const PLAIN = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";   // a member who holds no role (FND-008)

type Call = { method: string; path: string; body: unknown; ifMatch: string | undefined };
type Hit = [number, unknown] | ((call: Call) => [number, unknown]);

/** Serve "METHOD path" (GET may omit the method); records every call. */
function serve(routes: Record<string, Hit>): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    const call = { method, path, body: init?.body ? JSON.parse(init.body as string) : undefined,
      ifMatch: (init?.headers as Record<string, string> | undefined)?.["If-Match"] };
    calls.push(call);
    const hit = routes[`${method} ${path}`] ?? (method === "GET" ? routes[path] : undefined);
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    const [status, body] = typeof hit === "function" ? hit(call) : hit;
    if (status === 204) return new Response(null, { status });
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}

const page = (items: unknown[]) => ({ items, next_cursor: null });
const item = (over: Record<string, unknown> = {}) => ({ entity_id: REQ, entity_kind: "REQUIREMENT", label: "FIXTURE-REQ-1",
  process_group: "SYS", asil: "ASIL_B", asil_basis: "ASSIGNED", suspect_links_in: 0, suspect_links_out: 1, review_state: "NOT_REVIEWED", latest_round: null, ...over });
const PAIR: Record<string, string | null> = { "V-REQ": "V-SYS", "V-ARCH": "V-INT", "V-DESIGN": "V-UNIT", "V-IMPL": null,
  "V-UNIT": null, "V-INT": null, "V-SYS": null };
const board = (over: Partial<VModelBoard> = {}): VModelBoard => ({
  revision_id: RID, compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_B", suspect_link_count: 1,
  release_blockers: ["SUSPECT_LINK: FIXTURE 1 suspect trace link"], trace_gaps: [],
  stages: V_STAGES.map((v) => ({ v_stage: v, verified_by: PAIR[v] as VModelBoard["stages"][number]["verified_by"],
    items: v === "V-REQ" ? [item()] as VModelBoard["stages"][number]["items"]
      : v === "V-DESIGN" ? [item({ entity_id: DES, entity_kind: "DESIGN_OBJECT", label: "FIXTURE/design", asil: null, asil_basis: null,
        suspect_links_in: 1, suspect_links_out: 0 })] as VModelBoard["stages"][number]["items"] : [] })),
  ...over,
});
const link = (over: Record<string, unknown> = {}) => ({ id: LINK, revision_id: RID, link_type: "SATISFIED_BY", source_kind: "REQUIREMENT",
  source_id: REQ, target_kind: "DESIGN_OBJECT", target_id: DES, source_fingerprint: "0".repeat(64), is_suspect: true,
  suspect_change_id: CHG, created_by: AUTHOR, created_at: "2026-12-16T01:00:00Z", ...over });
const round = (over: Record<string, unknown> = {}) => {
  const r = { id: REV1, revision_id: RID, subject_kind: "REQUIREMENT", subject_id: REQ, subject_fingerprint: "0".repeat(64), round: 1,
    review_ref: null, author_ids: [AUTHOR], author_basis: "DERIVED", reviewer_id: ME, independent: true, verdict: "ACCEPT",
    summary: "FIXTURE summary", findings: [], reviewed_at: "2026-12-16T02:00:00Z", ...over };
  return { independent_now: r.independent, ...r };        // independent now unless the case says otherwise (PR-002)
};
const approval = (over: Record<string, unknown> = {}) => ({ id: "f0f0f0f0-f0f0-4f0f-8f0f-f0f0f0f0f0f0", revision_id: RID,
  subject_kind: "REQUIREMENT", subject_id: REQ, review_id: REV1, approver_id: PLAIN, approval_role: "APPROVER", decision: "APPROVED",
  rationale: null, decided_at: "2026-12-16T03:00:00Z", stale: false, counts_now: true, needed_for_release: true, ...over });
const approvedBoard = (latest = 1) => board({ stages: board().stages.map((st) => ({ ...st,
  items: st.items.map((i) => ({ ...i, review_state: "APPROVED", latest_round: latest })) })) });
const variant = (over: Record<string, unknown> = {}) => ({ variant_id: VID, product_id: PID, variant_code: "V1",
  compliance_profile: "GENERAL_PE", asil_level: null, profile_decision_ref: null, ...over });
const NOT_BUILT: [number, unknown] = [501, { code: "NOT_IMPLEMENTED", status: 501, detail: "FIXTURE not built" }];
const REFUSED: [number, unknown] = [403, { code: "APPROVAL_POLICY_VIOLATION", status: 403, detail: "FIXTURE: the caller lacks the role" }];
const NOT_INDEPENDENT: [number, unknown] = [403, { code: "REVIEW_INDEPENDENCE_VIOLATION", status: 403,
  user_message: "FIXTURE-USER created or changed FIXTURE-REQ-1 and cannot review or approve it" }];
const revision = (over: Record<string, unknown> = {}) => ({ revision_id: RID, variant_id: VID, parent_revision_id: null, state: "DRAFT",
  freeze_class: null, version: 3, etag: "\"FIXTURE-ETAG-3\"", created_at: "2026-12-16T00:00:00Z", created_by: AUTHOR, frozen_at: null,
  rejected_at: null, content_hash: null, lockfile_hash: null, fixture: true, packages: [], ...over });
const session = { user_id: ME, tenant_id: PID, organisation_id: PID, display_name: "FIXTURE reviewer", auth_mode: "local" };

/** The stage sections of the board; the work products inside a stage are list items too, so they are left out. */
const stageSections = (board: HTMLElement) => within(board).getAllByRole("listitem").filter((el) => el.tagName === "SECTION");

afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.location.hash = ""; });

describe("PH-05 routes", () => {
  it("parses the board and review addresses", () => {
    expect(parse(`#/revisions/${RID}/vmodel`)).toEqual({ page: "vmodel", id: RID });
    expect(parse(`#/revisions/${RID}/reviews`)).toEqual({ page: "reviews", id: RID, subject: null });
    expect(parse(`#/revisions/${RID}/reviews/${REQ}`)).toEqual({ page: "reviews", id: RID, subject: REQ });
    expect(parse(`#/revisions/${RID}/vmodel/${REQ}`).page).toBe("unknown");
  });
});

describe("mode switcher", () => {
  it("shows Mode A and sets Mode B only with a chosen ASIL level", async () => {
    const calls = serve({ [`/variants/${VID}`]: [200, variant()], [`/variants/${VID}/revisions`]: [200, page([])],
      [`PUT /variants/${VID}/compliance-profile`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "SEooC" })] });
    render(<VariantPage id={VID} />);
    const box = await screen.findByRole("group", { name: "Compliance mode" });
    expect(within(box).getByText(/Mode A · GENERAL_PE/)).toBeTruthy();
    fireEvent.click(within(box).getByRole("button", { name: "Change mode" }));
    fireEvent.click(within(box).getByRole("radio", { name: /Mode B/ }));
    const save = within(box).getByRole("button", { name: "Save mode" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);                                   // no ASIL level is assumed
    fireEvent.change(within(box).getByRole("combobox"), { target: { value: "SEooC" } });
    expect(save.disabled).toBe(false);
    fireEvent.click(save);
    await waitFor(() => expect(calls.find((c) => c.method === "PUT")?.body)
      .toEqual({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "SEooC" }));
  });
  it("shows a refused mode change with its meaning (COMPLIANCE_PROFILE_CHANGE_REFUSED; FND-009)", async () => {
    serve({ [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_D" })],
      [`/variants/${VID}/revisions`]: [200, page([])],
      [`PUT /variants/${VID}/compliance-profile`]: [409, { code: "COMPLIANCE_PROFILE_CHANGE_REFUSED", status: 409, detail: "FIXTURE refused" }] });
    render(<VariantPage id={VID} />);
    const box = await screen.findByRole("group", { name: "Compliance mode" });
    fireEvent.click(within(box).getByRole("button", { name: "Change mode" }));
    fireEvent.click(within(box).getByRole("radio", { name: /Mode A/ }));
    fireEvent.change(within(box).getByPlaceholderText("ADR-nnn or DR-nnn"), { target: { value: "ADR-091" } });
    fireEvent.click(within(box).getByRole("button", { name: "Save mode" }));
    expect(await within(box).findByText("COMPLIANCE_PROFILE_CHANGE_REFUSED")).toBeTruthy();
    expect(within(box).getByText(/needs a new owner decision record/)).toBeTruthy();
  });
  it("leaving Mode B asks for a decision record and sends it with a null ASIL level", async () => {
    const calls = serve({ [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_D" })],
      [`/variants/${VID}/revisions`]: [200, page([])], [`PUT /variants/${VID}/compliance-profile`]: [200, variant()] });
    render(<VariantPage id={VID} />);
    const box = await screen.findByRole("group", { name: "Compliance mode" });
    expect(within(box).getAllByText("ASIL D").length).toBeGreaterThanOrEqual(1);
    fireEvent.click(within(box).getByRole("button", { name: "Change mode" }));
    fireEvent.click(within(box).getByRole("radio", { name: /Mode A/ }));
    const save = within(box).getByRole("button", { name: "Save mode" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    fireEvent.change(within(box).getByPlaceholderText("ADR-nnn or DR-nnn"), { target: { value: "ADR-091" } });
    fireEvent.click(save);
    await waitFor(() => expect(calls.find((c) => c.method === "PUT")?.body)
      .toEqual({ compliance_profile: "GENERAL_PE", asil_level: null, decision_ref: "ADR-091" }));
  });
  it("a variant without a stated profile reads UNKNOWN, not Mode A", async () => {
    serve({ [`/variants/${VID}`]: [200, { variant_id: VID, product_id: PID, variant_code: "V1" }], [`/variants/${VID}/revisions`]: [200, page([])] });
    render(<VariantPage id={VID} />);
    expect((await screen.findAllByText("Mode UNKNOWN")).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/Mode A ·/)).toBeNull();
  });
  it("a Mode B variant without an ASIL level reads ASIL UNKNOWN, never an ASIL value (FND-011, R-13)", async () => {
    serve({ [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: null })],
      [`/variants/${VID}/revisions`]: [200, page([])] });
    render(<VariantPage id={VID} />);
    const box = await screen.findByRole("group", { name: "Compliance mode" });
    expect(within(box).getByText("ASIL UNKNOWN")).toBeTruthy();
    expect(within(box).queryAllByText(/^(QM|ASIL [A-D]|SEooC)$/)).toEqual([]);  // no ASIL level that PEEP did not send
    const heading = screen.getByRole("heading", { level: 1 });
    expect(within(heading).getByText("ASIL UNKNOWN")).toBeTruthy();
    expect(within(heading).queryAllByText(/^(QM|ASIL [A-D]|SEooC)$/)).toEqual([]);
  });
});

describe("V-model board", () => {
  it("lays the seven stages out as a V from the board's own pairing", () => {
    const l = layout(board().stages);
    expect(l.map((x) => `${x.stage.v_stage}:${x.side}:${x.row}`)).toEqual(["V-REQ:left:1", "V-ARCH:left:2", "V-DESIGN:left:3",
      "V-IMPL:point:4", "V-UNIT:right:3", "V-INT:right:2", "V-SYS:right:1"]);
  });
  it("renders seven stages, suspect badges, release blockers, and confirms a suspect link", async () => {
    const calls = serve({ [`/revisions/${RID}/vmodel`]: [200, board()], [`/revisions/${RID}/trace-links`]: [200, page([link()])],
      "/standards": [200, page([])],
      [`POST /revisions/${RID}/trace-links/${LINK}/confirmations`]: [201, { id: REV1, trace_link_id: LINK, change_id: CHG,
        confirmed_by: ME, rationale: "FIXTURE rationale", confirmed_at: "2026-12-16T03:00:00Z" }] });
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    expect(stageSections(stages).length).toBe(7);
    expect(within(stages).getByText("⚠ 1 suspect out")).toBeTruthy();
    expect(within(stages).getByText("⚠ 1 suspect in")).toBeTruthy();
    expect(within(stages).getByText("ASIL not set")).toBeTruthy();       // a missing ASIL is said, not defaulted to QM
    expect(screen.getByText("A RELEASE freeze is blocked now.")).toBeTruthy();
    const table = await screen.findByRole("table", { name: "Trace links" });
    expect(within(table).getByText("⚠ Suspect")).toBeTruthy();
    fireEvent.click(within(table).getByRole("button", { name: "Confirm and clear" }));
    fireEvent.change(within(table).getByRole("textbox"), { target: { value: "FIXTURE rationale" } });
    fireEvent.click(within(table).getByRole("button", { name: "Confirm and clear" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ change_id: CHG, rationale: "FIXTURE rationale" }));
  });
  it("names V-SYS 'System validation' as ADR-089 §2a does (FND-005)", async () => {
    serve({ [`/revisions/${RID}/vmodel`]: [200, board()], [`/revisions/${RID}/trace-links`]: [200, page([])], "/standards": [200, page([])] });
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    expect(within(within(stages).getByRole("listitem", { name: "V-SYS" })).getByText("System validation")).toBeTruthy();
    expect(within(stages).queryByText("System verification")).toBeNull();
  });
  it("keeps a refused confirmation visible after the list is read again (FND-007)", async () => {
    let confirmed = false;                       // another user cleared the link first: the reload no longer shows it suspect
    serve({ [`/revisions/${RID}/vmodel`]: [200, board()], "/standards": [200, page([])],
      [`/revisions/${RID}/trace-links`]: () => [200, page([confirmed ? link({ is_suspect: false, suspect_change_id: null }) : link()])],
      [`POST /revisions/${RID}/trace-links/${LINK}/confirmations`]: () => {
        confirmed = true;
        return [409, { code: "TRACE_LINK_NOT_SUSPECT", status: 409, detail: "FIXTURE: the link is not suspect" }];
      } });
    render(<VModelPage id={RID} />);
    const table = await screen.findByRole("table", { name: "Trace links" });
    fireEvent.click(within(table).getByRole("button", { name: "Confirm and clear" }));
    fireEvent.change(within(table).getByRole("textbox"), { target: { value: "FIXTURE rationale" } });
    fireEvent.click(within(table).getByRole("button", { name: "Confirm and clear" }));
    await waitFor(() => expect(within(screen.getByRole("table", { name: "Trace links" })).getByText("Current")).toBeTruthy());
    const kept = screen.getByRole("group", { name: "Last refused confirmation" });
    expect(within(kept).getByText("TRACE_LINK_NOT_SUSPECT")).toBeTruthy();
    expect(within(kept).getByText("This link is no longer suspect. The list was read again.")).toBeTruthy();
    fireEvent.click(within(kept).getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByRole("group", { name: "Last refused confirmation" })).toBeNull();
  });
  it("a suspect link without the change that made it suspect cannot be confirmed (FND-009)", async () => {
    serve({ [`/revisions/${RID}/vmodel`]: [200, board()], "/standards": [200, page([])],
      [`/revisions/${RID}/trace-links`]: [200, page([link({ suspect_change_id: null })])] });
    render(<VModelPage id={RID} />);
    const table = await screen.findByRole("table", { name: "Trace links" });
    expect(within(table).getByText(/did not name the change that made this link suspect/)).toBeTruthy();
    expect(within(table).queryByRole("button", { name: "Confirm and clear" })).toBeNull();
  });
  it("says so when the board's stages break the contract, and still shows them (FND-009)", async () => {
    const b = board();
    serve({ [`/revisions/${RID}/vmodel`]: [200, { ...b, stages: [...b.stages].reverse() }],
      [`/revisions/${RID}/trace-links`]: [200, page([])], "/standards": [200, page([])] });
    render(<VModelPage id={RID} />);
    expect(await screen.findByText(/the contract is "V-REQ, V-ARCH, V-DESIGN, V-IMPL, V-UNIT, V-INT, V-SYS"/)).toBeTruthy();
    expect(stageSections(screen.getByRole("list", { name: "V-model stages" })).length).toBe(7);
  });
  it("Mode A: the board says suspect links and reviews are information only (FND-009)", async () => {
    serve({ [`/revisions/${RID}/vmodel`]: [200, board({ compliance_profile: "GENERAL_PE", asil_level: null, release_blockers: [] })],
      [`/revisions/${RID}/trace-links`]: [200, page([link()])], "/standards": [200, page([])] });
    render(<VModelPage id={RID} />);
    expect(await screen.findByText(/shown for information; they do not gate a release/)).toBeTruthy();
    expect(screen.queryByText("A RELEASE freeze is blocked now.")).toBeNull();
  });
  it("says 'not built yet' while the server answers 501", async () => {
    serve({ [`/revisions/${RID}/vmodel`]: NOT_BUILT, [`/revisions/${RID}/trace-links`]: NOT_BUILT, "/standards": NOT_BUILT });
    render(<VModelPage id={RID} />);
    expect((await screen.findAllByText("Not built yet.")).length).toBeGreaterThanOrEqual(1);
  });
});

describe("review and sign-off", () => {
  const base = (rounds: unknown[] = [], b: VModelBoard = board()) => ({ [`/revisions/${RID}/vmodel`]: [200, b] as Hit,
    [`/revisions/${RID}/reviews`]: [200, page(rounds)] as Hit, [`/revisions/${RID}/approvals`]: [200, page([])] as Hit,
    "/session": [200, session] as Hit,
    "/memberships": [200, page([{ user_id: AUTHOR, display_name: "FIXTURE author", roles: ["AUTHOR"] },
      { user_id: ME, display_name: "FIXTURE reviewer", roles: ["AUTHOR", "REVIEWER"] },
      { user_id: PLAIN, display_name: "FIXTURE engineer", roles: [] }])] as Hit });
  const modeA = () => board({ compliance_profile: "GENERAL_PE", asil_level: null, release_blockers: [] });
  const fillRework = (form: HTMLElement) => {
    fireEvent.change(within(form).getByLabelText("Verdict"), { target: { value: "REWORK_REQUIRED" } });
    fireEvent.click(within(form).getByRole("button", { name: "Add a finding" }));
    fireEvent.change(within(form).getByLabelText("Finding id"), { target: { value: "FND-001" } });
    fireEvent.change(within(form).getByLabelText("Severity"), { target: { value: "Major" } });
    fireEvent.change(within(form).getByLabelText("Statement"), { target: { value: "FIXTURE statement" } });
  };

  it("A-02: posts ReviewRoundIn without an author and shows REVIEW_INDEPENDENCE_VIOLATION with its meaning", async () => {
    const calls = serve({ ...base(), [`POST /revisions/${RID}/reviews`]: NOT_INDEPENDENT });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    expect(within(form).queryByLabelText(/Author of the work product/)).toBeNull();   // the reviewer names no author
    expect(within(form).getByText(/takes its authors from its own records/)).toBeTruthy();
    expect(within(form).getByRole("note", { name: "Independence" }).textContent).toMatch(/REVIEW_INDEPENDENCE_VIOLATION/);
    const submit = within(form).getByRole("button", { name: "Record review round" }) as HTMLButtonElement;
    expect(submit.disabled).toBe(true);                                  // the verdict is not pre-chosen
    fillRework(form);
    fireEvent.click(submit);
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      round: 1, verdict: "REWORK_REQUIRED", findings: [{ finding_id: "FND-001", severity: "Major", statement: "FIXTURE statement" }] }));
    expect(await within(form).findByText("REVIEW_INDEPENDENCE_VIOLATION")).toBeTruthy();
    expect(within(form).getByText(/created or changed FIXTURE-REQ-1 and cannot review or approve it/)).toBeTruthy();  // user_message
    expect(within(form).getByText(/nobody who created or changed a work product may review or approve it/)).toBeTruthy();
  });
  it("shows REVIEW_AUTHOR_UNKNOWN with its meaning (A-02)", async () => {
    serve({ ...base(), [`POST /revisions/${RID}/reviews`]: [409, { code: "REVIEW_AUTHOR_UNKNOWN", status: 409,
      user_message: "No author is recorded for FIXTURE-REQ-1; it cannot be reviewed in Mode B" }] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    fillRework(form);
    fireEvent.click(within(form).getByRole("button", { name: "Record review round" }));
    expect(await within(form).findByText("REVIEW_AUTHOR_UNKNOWN")).toBeTruthy();
    expect(within(form).getByText(/No author is recorded for FIXTURE-REQ-1/)).toBeTruthy();
    expect(within(form).getByText(/has no record of who created or changed this work product/)).toBeTruthy();
  });
  it("an accepting verdict with a Major finding cannot be sent", async () => {
    serve(base());
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    fireEvent.change(within(form).getByLabelText("Verdict"), { target: { value: "ACCEPT" } });
    fireEvent.click(within(form).getByRole("button", { name: "Add a finding" }));
    fireEvent.change(within(form).getByLabelText("Finding id"), { target: { value: "FND-001" } });
    fireEvent.change(within(form).getByLabelText("Severity"), { target: { value: "Major" } });
    fireEvent.change(within(form).getByLabelText("Statement"), { target: { value: "FIXTURE statement" } });
    expect(within(form).getByText(/An accepting verdict cannot carry a Blocker or Major finding/)).toBeTruthy();
    expect((within(form).getByRole("button", { name: "Record review round" }) as HTMLButtonElement).disabled).toBe(true);
  });
  it("posts ApprovalIn on the latest round; Mode B does not offer self-approval", async () => {
    const calls = serve({ ...base([round()]), [`POST /revisions/${RID}/approvals`]: REFUSED });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Sign off" });
    const self = within(form).getByRole("option", { name: /Self-approved/ }) as HTMLOptionElement;
    expect(self.disabled).toBe(true);
    fireEvent.change(within(form).getByLabelText("Signing as"), { target: { value: "SAFETY_MANAGER" } });
    fireEvent.change(within(form).getByLabelText("Decision"), { target: { value: "APPROVED" } });
    fireEvent.click(within(form).getByRole("button", { name: "Record sign-off" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      review_id: REV1, approval_role: "SAFETY_MANAGER", decision: "APPROVED" }));
    expect(await within(form).findByText("APPROVAL_POLICY_VIOLATION")).toBeTruthy();
    expect(within(form).getByText(/refused this for a role or policy reason/)).toBeTruthy();
  });
  it("a round shows the authors PEEP derived, by name", async () => {
    serve(base([round({ author_ids: [AUTHOR, PLAIN] })]));
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByText("Authors (derived by PEEP)")).toBeTruthy();
    expect(await screen.findByText("FIXTURE author, FIXTURE engineer")).toBeTruthy();   // names once the members are read
    expect(screen.getByText("Independent (I3)")).toBeTruthy();
  });
  it("A-18: a round with a declared author is never independent and Mode B sign-off says it does not count", async () => {
    serve(base([round({ author_basis: "DECLARED", independent: false })]));
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByText("Author (declared by the reviewer)")).toBeTruthy();
    expect(screen.getByText(/this round\s+is never independent and does not count for the Mode B release gate/)).toBeTruthy();
    const form = await screen.findByRole("form", { name: "Sign off" });
    expect(within(form).getByText(/its author was declared by the reviewer/)).toBeTruthy();
  });
  it("a round without a recorded author reads UNKNOWN", async () => {
    serve(base([round({ author_ids: [], independent: false })]));
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByText("UNKNOWN: no author recorded")).toBeTruthy();
    expect(screen.getByText("Not independent")).toBeTruthy();
  });
  it("Mode B: an approver among the derived authors is warned before posting", async () => {
    serve(base([round({ author_ids: [AUTHOR, ME] })]));
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Sign off" });
    expect(await within(form).findByText(/You are among the authors PEEP recorded in the latest round/)).toBeTruthy();
  });
  it("Mode B: a latest round PEEP derived as not independent is said not to count (FND-011, R-04)", async () => {
    serve(base([round({ author_ids: [AUTHOR, PLAIN], reviewer_id: PLAIN, independent: false })]));
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Sign off" });
    expect(within(form).getByText(/^The latest round is not independent\. An approval resting on it does\s+not count for the Mode B release gate/))
      .toBeTruthy();
    expect(within(form).queryByText(/declared by the reviewer/)).toBeNull();
    expect(within(form).queryByText(/You are among the authors/)).toBeNull();   // the caller is not an author here
  });
  it("the next review round follows the highest recorded round, whatever order PEEP lists them in (FND-011, R-05)", async () => {
    const REV2 = "ffffffff-ffff-4fff-8fff-ffffffffffff";
    const calls = serve({ ...base([round({ id: REV2, round: 2, verdict: "REWORK_REQUIRED" }), round()]),
      [`POST /revisions/${RID}/reviews`]: [201, round({ round: 3 })] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    expect(within(form).getByRole("heading", { name: "Record review round 3" })).toBeTruthy();
    fillRework(form);
    fireEvent.click(within(form).getByRole("button", { name: "Record review round" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      round: 3, verdict: "REWORK_REQUIRED", findings: [{ finding_id: "FND-001", severity: "Major", statement: "FIXTURE statement" }] }));
  });
  it("Mode A: the review form says a self-review never satisfies an independent-review gate (RK-17)", async () => {
    const calls = serve({ ...base([], modeA()), [`POST /revisions/${RID}/reviews`]: [201, round({ author_ids: [ME], independent: false })] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByText(/Mode A: self-approval is allowed; it never counts as an independent review/)).toBeTruthy();
    const form = await screen.findByRole("form", { name: "Record a review round" });
    expect(within(form).getByRole("note", { name: "Independence" }).textContent)
      .toMatch(/recorded as not independent; it never satisfies an independent-review gate/);
    expect(within(form).queryByText(/REVIEW_INDEPENDENCE_VIOLATION/)).toBeNull();
    fireEvent.change(within(form).getByLabelText("Verdict"), { target: { value: "ACCEPT" } });
    fireEvent.click(within(form).getByRole("button", { name: "Record review round" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      round: 1, verdict: "ACCEPT", findings: [] }));
  });
  it("Mode A: self-approval is offered and posted (FND-009)", async () => {
    const calls = serve({ ...base([round({ author_ids: [ME], reviewer_id: ME, independent: false })], modeA()),
      [`POST /revisions/${RID}/approvals`]: [201, { id: REV1, revision_id: RID, subject_kind: "REQUIREMENT", subject_id: REQ,
        review_id: REV1, approver_id: ME, approval_role: "APPROVER", decision: "SELF_APPROVED", rationale: null, stale: false,
        decided_at: "2026-12-16T04:00:00Z" }] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Sign off" });
    const self = within(form).getByRole("option", { name: "Self-approved" }) as HTMLOptionElement;
    expect(self.disabled).toBe(false);
    expect(within(form).queryByText(/You are among the authors/)).toBeNull();
    fireEvent.change(within(form).getByLabelText("Signing as"), { target: { value: "APPROVER" } });
    fireEvent.change(within(form).getByLabelText("Decision"), { target: { value: "SELF_APPROVED" } });
    fireEvent.click(within(form).getByRole("button", { name: "Record sign-off" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      review_id: REV1, approval_role: "APPROVER", decision: "SELF_APPROVED" }));
    expect(await within(form).findByText("Sign-off recorded: Self-approved.")).toBeTruthy();
  });
  it("PR-002: a round whose reviewer has since become an author is shown not independent now, in the round, the list and sign-off",
    async () => {
      serve(base([round({ independent: true, independent_now: false })],
        board({ release_blockers: ["NO_INDEPENDENT_APPROVAL: FIXTURE-REQ-1"], stages: board().stages.map((st) => ({ ...st,
          items: st.items.map((i) => ({ ...i, review_state: "APPROVED", latest_round: 1 })) })) })));
      render(<ReviewsPage id={RID} subject={REQ} />);
      const list = await screen.findByRole("table", { name: "Work products" });
      const row = within(list).getAllByRole("row").find((r) => r.textContent?.includes("FIXTURE-REQ-1")) as HTMLElement;
      expect(within(row).getByText("Approved")).toBeTruthy();
      expect(within(row).getByText("Not independent now")).toBeTruthy();
      expect(await screen.findByText("Independent when recorded")).toBeTruthy();
      expect(screen.queryByText("Independent (I3)")).toBeNull();
      expect(screen.getByText(/has since created or changed this work product or its ASIL/)).toBeTruthy();
      const form = await screen.findByRole("form", { name: "Sign off" });
      expect(within(form).getByText(/^The latest round is not independent now \(its reviewer has since become one of the authors\)/))
        .toBeTruthy();
    });
  it("PR-002: an independent round whose reviewer is still not an author shows no 'not independent now'", async () => {
    serve(base([round()], board({ stages: board().stages.map((st) => ({ ...st,
      items: st.items.map((i) => ({ ...i, review_state: "APPROVED", latest_round: 1 })) })) })));
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByText("Independent (I3)")).toBeTruthy();
    expect(screen.queryByText("Not independent now")).toBeNull();
    expect(screen.queryByText("Independent when recorded")).toBeNull();
  });
  it("FND-021: a round that never was independent gets no 'not independent now' mark, in the list or the round", async () => {
    // stage review R2 plant UG: `independent: false, independent_now: false` is not a round that stopped being independent
    serve(base([round({ independent: false, independent_now: false })], board({ stages: board().stages.map((st) => ({ ...st,
      items: st.items.map((i) => ({ ...i, review_state: "ACCEPTED", latest_round: 1 })) })) })));
    render(<ReviewsPage id={RID} subject={REQ} />);
    const list = await screen.findByRole("table", { name: "Work products" });
    expect(within(list).getAllByRole("row").some((r) => r.textContent?.includes("FIXTURE-REQ-1"))).toBe(true);
    await screen.findByRole("form", { name: "Sign off" });
    expect(screen.queryByText("Not independent now")).toBeNull();
    expect(screen.queryByText("Independent when recorded")).toBeNull();
  });
  it("N-15: Mode B, a sign-off the gate no longer counts is marked in the sign-off list and the work-product list", async () => {
    serve({ ...base([round()], approvedBoard()), [`/revisions/${RID}/approvals`]: [200, page([
      approval({ counts_now: false }), approval({ id: "f1f1f1f1-f1f1-4f1f-8f1f-f1f1f1f1f1f1", approval_role: "SAFETY_MANAGER" })])] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const table = await screen.findByRole("table", { name: "Sign-offs" });
    const [approver, safety] = within(table).getAllByRole("row").slice(1) as [HTMLElement, HTMLElement];
    expect(within(approver).getByText("Approved")).toBeTruthy();
    expect(within(approver).getByText("Sign-off does not count now")).toBeTruthy();
    expect(within(safety).queryByText("Sign-off does not count now")).toBeNull();
    const list = screen.getByRole("table", { name: "Work products" });
    expect(within(list).getByText("Sign-off does not count now")).toBeTruthy();
  });
  it("N-15: Mode A shows no 'does not count' mark (no release gate)", async () => {
    serve({ ...base([round()], board({ compliance_profile: "GENERAL_PE", asil_level: null, release_blockers: [],
      stages: approvedBoard().stages })), [`/revisions/${RID}/approvals`]: [200, page([approval({ counts_now: false,
      needed_for_release: false })])] });                       // as PEEP answers in Mode A: no release check
    render(<ReviewsPage id={RID} subject={REQ} />);
    const table = await screen.findByRole("table", { name: "Sign-offs" });
    expect(within(table).getByText("Approved")).toBeTruthy();
    expect(screen.queryByText("Sign-off does not count now")).toBeNull();
  });
  it("PR-007: a sign-off the release check does not need gets no mark (SAFETY_MANAGER on a QM item), in either list",
    async () => {
      const qm = board({ release_blockers: [], stages: approvedBoard().stages.map((st) => ({ ...st,
        items: st.items.map((i) => ({ ...i, asil: "QM" })) })) });
      serve({ ...base([round()], qm), [`/revisions/${RID}/approvals`]: [200, page([approval(),
        approval({ id: "f1f1f1f1-f1f1-4f1f-8f1f-f1f1f1f1f1f1", approval_role: "SAFETY_MANAGER", counts_now: false,
          needed_for_release: false })])] });                  // as PEEP answers: counts_now false, not needed (QM)
      render(<ReviewsPage id={RID} subject={REQ} />);
      const table = await screen.findByRole("table", { name: "Sign-offs" });
      expect(within(table).getAllByText("Approved").length).toBe(2);
      expect(screen.queryByText("Sign-off does not count now")).toBeNull();
    });
  it("PR-007: an UNKNOWN design marks a sign-off only when PEEP says the release check needs it", async () => {
    const unknown = (blockers: string[]) => board({ compliance_profile: null, asil_level: null, release_blockers: blockers,
      stages: approvedBoard().stages });
    serve({ ...base([round()], unknown([])), [`/revisions/${RID}/approvals`]: [200, page([approval({ counts_now: false,
      needed_for_release: false })])] });                      // a variant that never was Mode B: no release check
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByRole("table", { name: "Sign-offs" })).toBeTruthy();
    expect(screen.queryByText("Sign-off does not count now")).toBeNull();
    cleanup();
    serve({ ...base([round()], unknown(["PROFILE_UNKNOWN: FIXTURE", "NO_INDEPENDENT_APPROVAL: FIXTURE-REQ-1"])),
      [`/revisions/${RID}/approvals`]: [200, page([approval({ counts_now: false })])] });   // the variant is or was Mode B
    render(<ReviewsPage id={RID} subject={REQ} />);
    const table = await screen.findByRole("table", { name: "Sign-offs" });
    expect(within(table).getByText("Sign-off does not count now")).toBeTruthy();
    expect(within(screen.getByRole("table", { name: "Work products" })).getByText("Sign-off does not count now")).toBeTruthy();
  });
  it("PR-008 (i): a stale sign-off gets the stale mark, not 'does not count now', in either list", async () => {
    serve({ ...base([round()], approvedBoard()), [`/revisions/${RID}/approvals`]: [200, page([approval({ stale: true,
      counts_now: false })])] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const table = await screen.findByRole("table", { name: "Sign-offs" });
    expect(within(table).getByText(/Stale/)).toBeTruthy();
    expect(screen.queryByText("Sign-off does not count now")).toBeNull();
  });
  it("N-17: Mode A says what would hold under a Mode B release check, never 'the Mode B release gate'", async () => {
    serve(base([round({ independent: true, independent_now: false })], board({ compliance_profile: "GENERAL_PE", asil_level: null,
      release_blockers: [], stages: approvedBoard().stages })));
    render(<ReviewsPage id={RID} subject={REQ} />);
    const list = await screen.findByRole("table", { name: "Work products" });
    expect(within(list).getByText("Not independent now").getAttribute("title"))
      .toMatch(/That round would not count as an independent review for a Mode B release check \(A-53\)/);
    expect(await screen.findByText(/this round would not count as independent for a Mode B release check/)).toBeTruthy();
    expect(screen.queryByText(/Mode B release gate/)).toBeNull();
    for (const el of screen.getAllByText("Not independent now")) expect(el.getAttribute("title")).not.toMatch(/release gate/);
  });
  it("N-17: an UNKNOWN design says 'would not count' until PEEP says a sign-off is needed for release", async () => {
    const unknown = board({ compliance_profile: null, asil_level: null, release_blockers: [], stages: approvedBoard().stages });
    const rounds = [round({ id: "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee", round: 1, author_basis: "DECLARED", independent: false }),
      round({ round: 2, independent: true, independent_now: false })];
    serve({ ...base(rounds, unknown), [`/revisions/${RID}/approvals`]: [200, page([approval({ counts_now: false,
      needed_for_release: false })])] });                      // a variant that never was Mode B (PEEP: not needed)
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Sign off" });
    expect(within(form).getByText(/An approval resting on it would not count for a Mode B release check/)).toBeTruthy();
    expect(screen.getByText(/this round would not count as independent for a Mode B release check/)).toBeTruthy();
    expect(screen.getByText(/is never independent and would not count for a Mode B release check/)).toBeTruthy();
    expect(screen.queryByText(/Mode B release gate/)).toBeNull();
    for (const el of screen.getAllByText("Not independent now")) expect(el.getAttribute("title")).toMatch(/would not count/);
    cleanup();
    serve({ ...base(rounds, unknown), [`/revisions/${RID}/approvals`]: [200, page([approval({ counts_now: false })])] });
    render(<ReviewsPage id={RID} subject={REQ} />);           // PEEP says a sign-off is needed: the check applies
    const form2 = await screen.findByRole("form", { name: "Sign off" });
    expect(within(form2).getByText(/An approval resting on it does not count for the Mode B release gate/)).toBeTruthy();
    expect(screen.getByText(/this round no longer counts as independent for the\s+Mode B release gate/)).toBeTruthy();
    expect(screen.getByText(/is never independent and does not count for the Mode B release gate/)).toBeTruthy();
    for (const el of screen.getAllByText("Not independent now")) expect(el.getAttribute("title")).toMatch(/for the Mode B release gate/);
  });
  it("PR-010: the review panel takes its wording from the whole design's sign-offs, not only the open work product's",
    async () => {
      const unknown = board({ compliance_profile: null, asil_level: null, release_blockers: [], stages: approvedBoard().stages });
      serve({ ...base([round({ independent: true, independent_now: false })], unknown),
        [`/revisions/${RID}/approvals`]: [200, page([approval({ id: "f2f2f2f2-f2f2-4f2f-8f2f-f2f2f2f2f2f2",
          subject_kind: "DESIGN_ELEMENT", subject_id: DES, review_id: null, counts_now: true,
          needed_for_release: true })])] });                   // FIXTURE: another work product's sign-off, needed for release
      render(<ReviewsPage id={RID} subject={REQ} />);          // the open work product (REQ) has no sign-off of its own
      expect(await screen.findByText("No sign-off recorded for this work product.")).toBeTruthy();
      expect(screen.getByText(/this round no longer counts as independent for the\s+Mode B release gate/)).toBeTruthy();
      const form = await screen.findByRole("form", { name: "Sign off" });
      expect(within(form).getByText(/An approval resting on it does not count for the Mode B release gate/)).toBeTruthy();
      expect(screen.queryByText(/would not count for a Mode B release check/)).toBeNull();
    });
  it("UNKNOWN profile: the page never says Mode A and does not offer self-approval", async () => {
    serve(base([round()], board({ compliance_profile: null, asil_level: null,
      release_blockers: ["PROFILE_UNKNOWN: FIXTURE profile not set"] })));
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByText(/The compliance profile of this design is UNKNOWN/)).toBeTruthy();
    expect(screen.queryByText(/Mode A: self-approval is allowed/)).toBeNull();
    expect(screen.getAllByText("Mode UNKNOWN").length).toBeGreaterThanOrEqual(1);
    const form = await screen.findByRole("form", { name: "Sign off" });
    const self = within(form).getByRole("option", { name: /Self-approved/ }) as HTMLOptionElement;
    expect(self.disabled).toBe(true);
    expect(self.textContent).toMatch(/not offered while the profile is UNKNOWN/);
  });
});

describe("amendment A1 on the V-model page (ADR-092)", () => {
  const AOU = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";
  const UNTAGGED = "dddddddd-dddd-4ddd-8ddd-dddddddddddd";
  const members = (myRoles: string[]) => [200, page([{ user_id: ME, display_name: "FIXTURE approver", roles: myRoles },
    { user_id: AUTHOR, display_name: "FIXTURE author", roles: ["AUTHOR"] }])] as Hit;
  const vpage = (b: VModelBoard, over: Record<string, Hit> = {}) => ({ [`/revisions/${RID}/vmodel`]: [200, b] as Hit,
    [`/revisions/${RID}/trace-links`]: [200, page([])] as Hit, "/standards": [200, page([])] as Hit,
    [`/revisions/${RID}`]: [200, revision()] as Hit, [`/variants/${VID}`]: [200, variant()] as Hit,
    [`/revisions/${RID}/requirements`]: [200, page([])] as Hit, "/session": [200, session] as Hit,
    [`/revisions/${RID}/assumptions-of-use`]: [200, page([])] as Hit, [`/revisions/${RID}/reviews`]: [200, page([])] as Hit,
    [`/revisions/${RID}/approvals`]: [200, page([])] as Hit, "/memberships": members(["APPROVER"]), ...over });
  const unknownBoard = () => board({ compliance_profile: null, asil_level: null,
    release_blockers: ["PROFILE_UNKNOWN: FIXTURE profile and ASIL level not set", "NOT_REVIEWED: FIXTURE-REQ-1"] });

  it("lists release blockers by code with their meaning, and a line without a contract code as sent", async () => {
    serve(vpage(board({ release_blockers: ["ASIL_MISSING: FIXTURE/design", "NO_SAFETY_APPROVAL: FIXTURE-REQ-1", "FIXTURE free text"] })));
    render(<VModelPage id={RID} />);
    const box = await screen.findByRole("alert", { name: "Release blockers" });
    expect(within(box).getByText("ASIL_MISSING")).toBeTruthy();
    expect(within(box).getByText(/QM must be stated to waive the safety sign-off/)).toBeTruthy();
    expect(within(box).getByText("NO_SAFETY_APPROVAL")).toBeTruthy();
    expect(within(box).getByText(/without a release-blocker code of the contract/)).toBeTruthy();
  });
  it("reports trace gaps per gate in Mode B, and none in Mode A", async () => {
    serve(vpage(board({ trace_gaps: [{ v_stage: "V-REQ", entity_id: REQ, entity_kind: "REQUIREMENT", label: "FIXTURE-REQ-1",
      missing: "TEST_CASE" }] })));
    render(<VModelPage id={RID} />);
    const gaps = await screen.findByRole("table", { name: "Trace gaps" });
    expect(within(gaps).getByText("FIXTURE-REQ-1")).toBeTruthy();
    expect(within(gaps).getByText(/no trace to a test case/)).toBeTruthy();
    cleanup();
    serve(vpage(board({ compliance_profile: "GENERAL_PE", asil_level: null, release_blockers: [] })));
    render(<VModelPage id={RID} />);
    await screen.findByText(/shown for information; they do not gate a release/);
    expect(screen.queryByText("Trace gaps")).toBeNull();
  });
  it("shows the design's own profile, not the variant's, with the variant's current value beside it", async () => {
    serve(vpage(board({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_B" }),
      { [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_D" })] }));
    render(<VModelPage id={RID} />);
    const card = await screen.findByRole("group", { name: "Compliance profile of this design" });
    expect(within(card).getAllByText("ASIL B").length).toBeGreaterThanOrEqual(1);
    expect(await within(card).findByText(/this design keeps its own values/)).toBeTruthy();
    expect(within(card).queryByRole("form")).toBeNull();                // known profile: nothing to set
  });
  it("a Mode B design without an ASIL level reads ASIL UNKNOWN, never an ASIL value (FND-011, R-13)", async () => {
    serve(vpage(board({ asil_level: null })));
    render(<VModelPage id={RID} />);
    const card = await screen.findByRole("group", { name: "Compliance profile of this design" });
    expect(within(card).getByText("ASIL UNKNOWN")).toBeTruthy();
    expect(within(card).queryAllByText(/^(QM|ASIL [A-D]|SEooC)$/)).toEqual([]);
    const heading = screen.getByRole("heading", { level: 1 });
    expect(within(heading).getByText("ASIL UNKNOWN")).toBeTruthy();
    expect(within(heading).queryAllByText(/^(QM|ASIL [A-D]|SEooC)$/)).toEqual([]);
  });
  it("an UNKNOWN board says 'ASIL not set' for a work product without an ASIL (FND-011, R-14)", async () => {
    serve(vpage(unknownBoard()));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    const design = within(stages).getByRole("listitem", { name: "V-DESIGN" });
    expect(within(design).getByText("ASIL not set")).toBeTruthy();
    expect(within(design).queryAllByText(/^(QM|ASIL [A-D]|SEooC)$/)).toEqual([]);
  });
  it("A-17: an UNKNOWN profile is said, never defaulted, and an APPROVER sets profile, ASIL and rationale", async () => {
    const calls = serve(vpage(unknownBoard(), { [`PUT /revisions/${RID}/compliance-profile`]: [200, { revision_id: RID,
      compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_C", basis: "SET_EXPLICITLY", set_by: ME,
      set_at: "2026-12-17T01:00:00Z", rationale: "FIXTURE rationale", decision_ref: null }] }));
    render(<VModelPage id={RID} />);
    const card = await screen.findByRole("group", { name: "Compliance profile of this design" });
    expect(within(card).getAllByText("Mode UNKNOWN").length).toBeGreaterThanOrEqual(1);
    expect(within(card).getByText(/PEEP does not take it from the variant/)).toBeTruthy();
    expect(screen.getByText("PROFILE_UNKNOWN")).toBeTruthy();
    expect(screen.queryByText(/Mode A: suspect links and reviews are shown for information/)).toBeNull();
    const form = await within(card).findByRole("form", { name: "Set the compliance profile of this design" });
    for (const r of within(form).getAllByRole("radio")) expect((r as HTMLInputElement).checked).toBe(false);   // nothing pre-chosen
    const save = within(form).getByRole("button", { name: "Set profile" }) as HTMLButtonElement;
    fireEvent.click(within(form).getByRole("radio", { name: /Mode B/ }));
    expect(save.disabled).toBe(true);                                   // no ASIL level, no rationale
    fireEvent.change(within(form).getByLabelText(/ASIL level or SEooC/), { target: { value: "ASIL_C" } });
    expect(save.disabled).toBe(true);                                   // still no rationale
    fireEvent.change(within(form).getByLabelText(/Rationale/), { target: { value: "FIXTURE rationale" } });
    expect(save.disabled).toBe(false);
    fireEvent.click(save);
    await waitFor(() => expect(calls.find((c) => c.method === "PUT")?.body).toEqual({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE",
      asil_level: "ASIL_C", rationale: "FIXTURE rationale" }));
    expect(await within(card).findByText(/set by an APPROVER/)).toBeTruthy();
  });
  it("A-23: Mode A on a design whose variant has been Mode B needs an owner decision record", async () => {
    const calls = serve(vpage(unknownBoard(), {
      [`/variants/${VID}`]: [200, variant({ compliance_profile: "GENERAL_PE", profile_decision_ref: "ADR-091" })],
      [`PUT /revisions/${RID}/compliance-profile`]: [409, { code: "COMPLIANCE_PROFILE_CHANGE_REFUSED", status: 409, detail: "FIXTURE refused" }] }));
    render(<VModelPage id={RID} />);
    const form = await screen.findByRole("form", { name: "Set the compliance profile of this design" });
    fireEvent.click(within(form).getByRole("radio", { name: /Mode A/ }));
    fireEvent.change(within(form).getByLabelText(/Rationale/), { target: { value: "FIXTURE rationale" } });
    const save = within(form).getByRole("button", { name: "Set profile" }) as HTMLButtonElement;
    await waitFor(() => expect(within(form).getByText(/required: Mode A on a design whose variant is or may have been Mode B/)).toBeTruthy());
    expect(save.disabled).toBe(true);
    fireEvent.change(within(form).getByPlaceholderText("ADR-nnn or DR-nnn"), { target: { value: "ADR-092" } });
    expect(save.disabled).toBe(false);
    fireEvent.click(save);
    await waitFor(() => expect(calls.find((c) => c.method === "PUT")?.body).toEqual({ compliance_profile: "GENERAL_PE",
      asil_level: null, rationale: "FIXTURE rationale", decision_ref: "ADR-092" }));
    expect(await within(form).findByText("COMPLIANCE_PROFILE_CHANGE_REFUSED")).toBeTruthy();
    expect(within(form).getByText(/can be set only once, only while it is UNKNOWN/)).toBeTruthy();
  });
  it("a malformed owner decision record keeps 'Set profile' disabled (FND-011, R-07)", async () => {
    serve(vpage(unknownBoard(), { [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE",
      asil_level: "ASIL_B" })] }));
    render(<VModelPage id={RID} />);
    const form = await screen.findByRole("form", { name: "Set the compliance profile of this design" });
    fireEvent.click(within(form).getByRole("radio", { name: /Mode A/ }));
    fireEvent.change(within(form).getByLabelText(/Rationale/), { target: { value: "FIXTURE rationale" } });
    await waitFor(() => expect(within(form).getByText(/required: Mode A on a design whose variant is or may have been Mode B/)).toBeTruthy());
    const save = within(form).getByRole("button", { name: "Set profile" }) as HTMLButtonElement;
    const ref = within(form).getByPlaceholderText("ADR-nnn or DR-nnn");
    for (const bad of ["adr-092", "ADR-92", "DR-", "ADR-092a", "OWNER-ANSWERS-R1 A-23", "FIXTURE"]) {
      fireEvent.change(ref, { target: { value: bad } });
      expect([bad, save.disabled]).toEqual([bad, true]);
    }
    fireEvent.change(ref, { target: { value: "DR-0611" } });
    expect(save.disabled).toBe(false);
  });
  it("A-23: Mode A on a design of a variant that was never Mode B needs no decision record", async () => {
    const calls = serve(vpage(unknownBoard(), { [`PUT /revisions/${RID}/compliance-profile`]: [200, { revision_id: RID,
      compliance_profile: "GENERAL_PE", asil_level: null, basis: "SET_EXPLICITLY", set_by: ME, set_at: null, rationale: "FIXTURE rationale",
      decision_ref: null }] }));
    render(<VModelPage id={RID} />);
    const form = await screen.findByRole("form", { name: "Set the compliance profile of this design" });
    await waitFor(() => expect(within(form).queryByText(/PEEP did not list the members/)).toBeNull());
    fireEvent.click(within(form).getByRole("radio", { name: /Mode A/ }));
    fireEvent.change(within(form).getByLabelText(/Rationale/), { target: { value: "FIXTURE rationale" } });
    await waitFor(() => expect((within(form).getByRole("button", { name: "Set profile" }) as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(within(form).getByRole("button", { name: "Set profile" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PUT")?.body).toEqual({ compliance_profile: "GENERAL_PE",
      asil_level: null, rationale: "FIXTURE rationale" }));
  });
  it("an UNKNOWN profile cannot be set from the page by a member without APPROVER", async () => {
    serve(vpage(unknownBoard(), { "/memberships": members(["REVIEWER"]) }));
    render(<VModelPage id={RID} />);
    const card = await screen.findByRole("group", { name: "Compliance profile of this design" });
    expect(await within(card).findByText(/You do not hold APPROVER/)).toBeTruthy();
    expect(within(card).queryByRole("form")).toBeNull();
  });
  it("names a link end that is an untagged requirement by its key, through RequirementOut.id (A-06)", async () => {
    serve(vpage(board(), { [`/revisions/${RID}/trace-links`]: [200, page([link({ source_id: UNTAGGED, is_suspect: false,
      suspect_change_id: null })])], [`/revisions/${RID}/requirements`]: [200, page([{ id: UNTAGGED, key: "FIXTURE-REQ-9",
      statement: "FIXTURE statement" }])] }));
    render(<VModelPage id={RID} />);
    const table = await screen.findByRole("table", { name: "Trace links" });
    expect(await within(table).findByText("FIXTURE-REQ-9")).toBeTruthy();
    expect(within(table).getByText(/not on the board/)).toBeTruthy();
  });
  it("SEooC: lists the assumptions of use by requirement key and records one with If-Match (A-05, A-06)", async () => {
    const seooc = board({ asil_level: "SEooC", release_blockers: [] });
    const calls = serve(vpage(seooc, {
      [`/revisions/${RID}/requirements`]: [200, page([{ id: REQ, key: "FIXTURE-REQ-1", statement: "FIXTURE requirement" }])],
      [`/revisions/${RID}/assumptions-of-use`]: [200, page([{ id: AOU, revision_id: RID, key: "AOU-FIXTURE-1", requirement_id: REQ,
        statement: "FIXTURE assumption", created_by: AUTHOR, created_at: "2026-12-16T05:00:00Z" }])],
      [`POST /revisions/${RID}/assumptions-of-use`]: [201, { id: AOU, revision_id: RID, key: "AOU-FIXTURE-2", requirement_id: REQ,
        statement: "FIXTURE second", created_by: ME, created_at: "2026-12-16T06:00:00Z" }] }));
    render(<VModelPage id={RID} />);
    const box = await screen.findByRole("group", { name: "Assumptions of use" });
    const table = await within(box).findByRole("table", { name: "Assumptions of use" });
    expect(within(table).getByText("AOU-FIXTURE-1")).toBeTruthy();
    expect(await within(table).findByText("FIXTURE-REQ-1")).toBeTruthy();
    fireEvent.click(within(box).getByRole("button", { name: "Add an assumption of use" }));
    const form = within(box).getByRole("form", { name: "Record an assumption of use" });
    const record = within(form).getByRole("button", { name: "Record" }) as HTMLButtonElement;
    fireEvent.change(within(form).getByLabelText("Key"), { target: { value: "aou-1" } });
    fireEvent.change(within(form).getByLabelText("Requirement it supports"), { target: { value: REQ } });
    fireEvent.change(within(form).getByLabelText("Statement"), { target: { value: "FIXTURE second" } });
    expect(record.disabled).toBe(true);                                 // the key does not match ^AOU-…$
    fireEvent.change(within(form).getByLabelText("Key"), { target: { value: "AOU-FIXTURE-2" } });
    expect(record.disabled).toBe(false);
    fireEvent.click(record);
    await waitFor(() => expect(calls.find((c) => c.method === "POST")).toMatchObject({ ifMatch: "\"FIXTURE-ETAG-3\"",
      body: { key: "AOU-FIXTURE-2", requirement_id: REQ, statement: "FIXTURE second" } }));
  });
  it("SEooC: a refused assumption shows SEOOC_ASSUMPTION_REFUSED with its meaning", async () => {
    serve(vpage(board({ asil_level: "SEooC", release_blockers: [] }), {
      [`/revisions/${RID}/requirements`]: [200, page([{ id: REQ, key: "FIXTURE-REQ-1", statement: "FIXTURE requirement" }])],
      [`/revisions/${RID}/assumptions-of-use`]: [200, page([{ id: AOU, revision_id: RID, key: "AOU-FIXTURE-1", requirement_id: REQ,
        statement: "FIXTURE assumption", created_by: AUTHOR, created_at: "2026-12-16T05:00:00Z" }])],
      [`DELETE /revisions/${RID}/assumptions-of-use/${AOU}`]: [409, { code: "SEOOC_ASSUMPTION_REFUSED", status: 409,
        user_message: "Assumption of use refused: FIXTURE rule" }] }));
    render(<VModelPage id={RID} />);
    const box = await screen.findByRole("group", { name: "Assumptions of use" });
    await within(box).findByRole("table", { name: "Assumptions of use" });
    await waitFor(() => expect((within(box).getByRole("button", { name: "Delete AOU-FIXTURE-1" }) as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(within(box).getByRole("button", { name: "Delete AOU-FIXTURE-1" }));
    expect(await within(box).findByText("SEOOC_ASSUMPTION_REFUSED")).toBeTruthy();
    expect(within(box).getByText(/Assumption of use refused: FIXTURE rule/)).toBeTruthy();
    expect(within(box).getByText(/belong to a design whose ASIL level is SEooC/)).toBeTruthy();
  });
  it("PR-002: the board marks an Approved work product whose latest round is not independent now", async () => {
    const approved = board({ stages: board().stages.map((st) => ({ ...st,
      items: st.items.map((i) => ({ ...i, review_state: "APPROVED", latest_round: 2 })) })) });
    const REV0 = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
    serve(vpage(approved, { [`/revisions/${RID}/reviews`]: [200, page([round({ round: 2, independent_now: false }),
      round({ id: REV0, round: 1 })])] }));          // the latest round decides, whatever order PEEP lists them in
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    const req = within(stages).getAllByRole("listitem").find((el) => el.tagName === "LI" && el.textContent?.includes("FIXTURE-REQ-1")) as HTMLElement;
    expect(within(req).getByText("Approved")).toBeTruthy();
    expect((await within(req).findByText("Not independent now")).getAttribute("title"))
      .toMatch(/no longer counts as an independent review for the Mode B release gate/);       // Mode B: the check applies
  });
  it("N-17: on a Mode A board the 'Not independent now' mark says what would hold under a Mode B release check", async () => {
    const modeA = board({ compliance_profile: "GENERAL_PE", asil_level: null, release_blockers: [], stages: approvedBoard().stages });
    serve(vpage(modeA, { [`/revisions/${RID}/reviews`]: [200, page([round({ independent_now: false })])] }));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    expect((await within(stages).findByText("Not independent now")).getAttribute("title"))
      .toMatch(/would not count as an independent review for a Mode B release check/);
  });
  it("PR-002: the board shows no such mark while the latest round is independent now", async () => {
    const approved = board({ stages: board().stages.map((st) => ({ ...st,
      items: st.items.map((i) => ({ ...i, review_state: "APPROVED", latest_round: 2 })) })) });
    const REV0 = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
    const calls = serve(vpage(approved, { [`/revisions/${RID}/reviews`]: [200, page([round({ round: 2 }),
      round({ id: REV0, round: 1, independent_now: false })])] }));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/reviews`)).toBe(true));
    expect(within(stages).getAllByText("Approved").length).toBeGreaterThan(0);
    expect(within(stages).queryByText("Not independent now")).toBeNull();
  });
  it("FND-021: the board gives no 'not independent now' mark to a latest round that never was independent", async () => {
    // task review PH-05-STAGE-R2-FIX1 r1 002 (plant UG on the V-model board alone)
    const accepted = board({ stages: board().stages.map((st) => ({ ...st,
      items: st.items.map((i) => ({ ...i, review_state: "ACCEPTED", latest_round: 1 })) })) });
    const calls = serve(vpage(accepted, { [`/revisions/${RID}/reviews`]: [200, page([round({ independent: false,
      independent_now: false })])] }));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/reviews`)).toBe(true));
    expect(within(stages).getAllByText("Review accepted").length).toBeGreaterThan(0);
    expect(within(stages).queryByText("Not independent now")).toBeNull();
  });
  it("N-15: the board marks an Approved work product whose current sign-off the gate no longer counts", async () => {
    const REV0 = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
    serve(vpage(approvedBoard(2), { [`/revisions/${RID}/reviews`]: [200, page([round({ round: 2 }), round({ id: REV0, round: 1 })])],
      [`/revisions/${RID}/approvals`]: [200, page([
        approval({ id: "f2f2f2f2-f2f2-4f2f-8f2f-f2f2f2f2f2f2", review_id: REV0, counts_now: false, needed_for_release: false,
          decided_at: "2026-12-16T01:00:00Z" }),                  // older round: not read by the release check
        approval({ counts_now: true }),
        approval({ id: "f3f3f3f3-f3f3-4f3f-8f3f-f3f3f3f3f3f3", approval_role: "SAFETY_MANAGER", counts_now: false })])] }));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    const req = within(stages).getAllByRole("listitem").find((el) => el.tagName === "LI" && el.textContent?.includes("FIXTURE-REQ-1")) as HTMLElement;
    expect(within(req).getByText("Approved")).toBeTruthy();
    expect(await within(req).findByText("Sign-off does not count now")).toBeTruthy();
  });
  it("N-15: no board mark when the newest sign-off of each role on the latest round counts", async () => {
    const REV0 = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
    const calls = serve(vpage(approvedBoard(2), { [`/revisions/${RID}/reviews`]: [200, page([round({ round: 2 }), round({ id: REV0, round: 1 })])],
      [`/revisions/${RID}/approvals`]: [200, page([                // PEEP's order: oldest first
        approval({ id: "f2f2f2f2-f2f2-4f2f-8f2f-f2f2f2f2f2f2", review_id: REV0, approval_role: "SAFETY_MANAGER", counts_now: false,
          needed_for_release: false, decided_at: "2026-12-16T01:00:00Z" }),   // a sign-off of the earlier round only
        approval({ id: "f4f4f4f4-f4f4-4f4f-8f4f-f4f4f4f4f4f4", counts_now: false, needed_for_release: false,
          decided_at: "2026-12-16T02:30:00Z" }),                  // superseded by the newer APPROVER record below
        approval({ counts_now: true })])] }));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/approvals`)).toBe(true));
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/reviews`)).toBe(true));
    expect(within(stages).getAllByText("Approved").length).toBeGreaterThan(0);
    expect(within(stages).queryByText("Sign-off does not count now")).toBeNull();
  });
  it("N-15: a REJECTED sign-off gets no 'does not count' mark (the review state says Rejected)", async () => {
    const calls = serve(vpage(approvedBoard(), { [`/revisions/${RID}/reviews`]: [200, page([round()])],
      [`/revisions/${RID}/approvals`]: [200, page([approval({ decision: "REJECTED", counts_now: false })])] }));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/approvals`)).toBe(true));
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/reviews`)).toBe(true));
    expect(within(stages).queryByText("Sign-off does not count now")).toBeNull();
  });
  it("PR-008 (ii): the board takes the latest round, with rounds in PEEP's order (oldest first)", async () => {
    const REV0 = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
    const at = (rounds: unknown[]) => vpage(approvedBoard(2), { [`/revisions/${RID}/reviews`]: [200, page(rounds)] });
    const reqItem = async () => {
      const stages = await screen.findByRole("list", { name: "V-model stages" });
      return within(stages).getAllByRole("listitem").find((el) => el.tagName === "LI" && el.textContent?.includes("FIXTURE-REQ-1")) as HTMLElement;
    };
    const calls = serve(at([round({ id: REV0, round: 1, independent_now: false }), round({ round: 2 })]));   // only round 1 is not
    render(<VModelPage id={RID} />);
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/reviews`)).toBe(true));
    expect(within(await reqItem()).getByText("Approved")).toBeTruthy();
    expect(within(await reqItem()).queryByText("Not independent now")).toBeNull();
    cleanup();
    serve(at([round({ id: REV0, round: 1 }), round({ round: 2, independent_now: false })]));       // the latest round is not
    render(<VModelPage id={RID} />);
    expect(await within(await reqItem()).findByText("Not independent now")).toBeTruthy();
  });
  it("PR-008 (i): a stale sign-off gets no 'does not count now' mark on the board", async () => {
    const calls = serve(vpage(approvedBoard(), { [`/revisions/${RID}/reviews`]: [200, page([round()])],
      [`/revisions/${RID}/approvals`]: [200, page([approval({ stale: true, counts_now: false })])] }));
    render(<VModelPage id={RID} />);
    const stages = await screen.findByRole("list", { name: "V-model stages" });
    await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/approvals`)).toBe(true));
    await waitFor(() => expect(within(stages).getAllByText("Approved").length).toBeGreaterThan(0));
    expect(within(stages).queryByText("Sign-off does not count now")).toBeNull();
  });
  it("PR-008 (iii) / PR-007: no 'does not count now' mark on a Mode A board, nor for a sign-off the check does not need",
    async () => {
      const modeA = board({ compliance_profile: "GENERAL_PE", asil_level: null, release_blockers: [], stages: approvedBoard().stages });
      const notNeeded = [approval({ counts_now: false, needed_for_release: false })];             // as PEEP answers
      for (const b of [modeA, board({ release_blockers: [], stages: approvedBoard().stages }),
        board({ compliance_profile: null, asil_level: null, release_blockers: [], stages: approvedBoard().stages })]) {
        const calls = serve(vpage(b, { [`/revisions/${RID}/reviews`]: [200, page([round()])],
          [`/revisions/${RID}/approvals`]: [200, page(notNeeded)] }));
        render(<VModelPage id={RID} />);
        const stages = await screen.findByRole("list", { name: "V-model stages" });
        await waitFor(() => expect(calls.some((c) => c.path === `/revisions/${RID}/approvals`)).toBe(true));
        await waitFor(() => expect(within(stages).getAllByText("Approved").length).toBeGreaterThan(0));
        expect(within(stages).queryByText("Sign-off does not count now")).toBeNull();
        cleanup();
      }
    });
  it("no assumptions of use on a design that is not SEooC", async () => {
    serve(vpage(board()));
    render(<VModelPage id={RID} />);
    await screen.findByRole("list", { name: "V-model stages" });
    expect(screen.queryByRole("group", { name: "Assumptions of use" })).toBeNull();
  });
  it("K5: a design that is no longer SEooC shows its flagged assumptions of use, for deletion only (A-32; stage R1 FND-005)",
    async () => {
      const calls = serve(vpage(board({ asil_level: "ASIL_B", release_blockers: [] }), {
        [`/revisions/${RID}/requirements`]: [200, page([{ id: REQ, key: "FIXTURE-REQ-1", statement: "FIXTURE requirement" }])],
        [`/revisions/${RID}/assumptions-of-use`]: [200, page([{ id: AOU, revision_id: RID, key: "AOU-FIXTURE-1", requirement_id: REQ,
          statement: "FIXTURE copied assumption", created_by: AUTHOR, created_at: "2026-12-16T05:00:00Z", flagged_for_review: true }])],
        [`DELETE /revisions/${RID}/assumptions-of-use/${AOU}`]: [204, null] }));
      render(<VModelPage id={RID} />);
      const box = await screen.findByRole("group", { name: "Assumptions of use" });
      const table = await within(box).findByRole("table", { name: "Assumptions of use" });
      expect(within(table).getByText("AOU-FIXTURE-1")).toBeTruthy();
      expect(within(table).getByText("Flagged for review")).toBeTruthy();
      expect(within(box).getByText(/no longer SEooC/)).toBeTruthy();
      expect(within(box).queryByRole("button", { name: "Edit" })).toBeNull();                  // never changed there (A-32)
      expect(within(box).queryByRole("button", { name: "Add an assumption of use" })).toBeNull();
      await waitFor(() => expect((within(box).getByRole("button", { name: "Delete AOU-FIXTURE-1" }) as HTMLButtonElement).disabled).toBe(false));
      fireEvent.click(within(box).getByRole("button", { name: "Delete AOU-FIXTURE-1" }));
      await waitFor(() => expect(calls.find((c) => c.method === "DELETE")).toMatchObject({
        path: `/revisions/${RID}/assumptions-of-use/${AOU}`, ifMatch: "\"FIXTURE-ETAG-3\"" }));
    });
  it("K5: on a SEooC design a flagged assumption of use is marked and offered for deletion only (A-32)", async () => {
    serve(vpage(board({ asil_level: "SEooC", release_blockers: [] }), {
      [`/revisions/${RID}/requirements`]: [200, page([{ id: REQ, key: "FIXTURE-REQ-1", statement: "FIXTURE requirement" }])],
      [`/revisions/${RID}/assumptions-of-use`]: [200, page([
        { id: AOU, revision_id: RID, key: "AOU-FIXTURE-1", requirement_id: REQ, statement: "FIXTURE copied", created_by: AUTHOR,
          created_at: "2026-12-16T05:00:00Z", flagged_for_review: true },
        { id: UNTAGGED, revision_id: RID, key: "AOU-FIXTURE-2", requirement_id: REQ, statement: "FIXTURE own", created_by: AUTHOR,
          created_at: "2026-12-16T05:00:00Z", flagged_for_review: false }])] }));
    render(<VModelPage id={RID} />);
    const box = await screen.findByRole("group", { name: "Assumptions of use" });
    const table = await within(box).findByRole("table", { name: "Assumptions of use" });
    expect(within(table).getAllByText("Flagged for review")).toHaveLength(1);
    const [flagged, own] = within(table).getAllByRole("row").slice(1) as [HTMLElement, HTMLElement];
    expect(within(flagged).queryByRole("button", { name: "Edit" })).toBeNull();
    expect(within(flagged).getByRole("button", { name: "Delete AOU-FIXTURE-1" })).toBeTruthy();
    expect(within(own).getByRole("button", { name: "Edit" })).toBeTruthy();
    expect(within(box).getByRole("button", { name: "Add an assumption of use" })).toBeTruthy();
  });
  it("SEooC: a design that is not in draft offers no assumption write (FND-011, R-09)", async () => {
    serve(vpage(board({ asil_level: "SEooC", release_blockers: [] }), {
      [`/revisions/${RID}`]: [200, revision({ state: "FROZEN", frozen_at: "2026-12-16T07:00:00Z" })],
      [`/revisions/${RID}/requirements`]: [200, page([{ id: REQ, key: "FIXTURE-REQ-1", statement: "FIXTURE requirement" }])],
      [`/revisions/${RID}/assumptions-of-use`]: [200, page([{ id: AOU, revision_id: RID, key: "AOU-FIXTURE-1", requirement_id: REQ,
        statement: "FIXTURE assumption", created_by: AUTHOR, created_at: "2026-12-16T05:00:00Z" }])] }));
    render(<VModelPage id={RID} />);
    const box = await screen.findByRole("group", { name: "Assumptions of use" });
    const table = await within(box).findByRole("table", { name: "Assumptions of use" });
    expect(await within(table).findByText("FIXTURE-REQ-1")).toBeTruthy();
    expect(within(box).getByText(/The design is not in draft, so the assumptions are read-only/)).toBeTruthy();
    expect(within(box).queryAllByRole("button")).toEqual([]);
    expect(within(box).queryByRole("form")).toBeNull();
  });
  it("SEooC: editing and deleting an assumption of use send If-Match (FND-011, R-16)", async () => {
    const calls = serve(vpage(board({ asil_level: "SEooC", release_blockers: [] }), {
      [`/revisions/${RID}/requirements`]: [200, page([{ id: REQ, key: "FIXTURE-REQ-1", statement: "FIXTURE requirement" }])],
      [`/revisions/${RID}/assumptions-of-use`]: [200, page([{ id: AOU, revision_id: RID, key: "AOU-FIXTURE-1", requirement_id: REQ,
        statement: "FIXTURE assumption", created_by: AUTHOR, created_at: "2026-12-16T05:00:00Z" }])],
      [`PUT /revisions/${RID}/assumptions-of-use/${AOU}`]: [200, { id: AOU, revision_id: RID, key: "AOU-FIXTURE-1", requirement_id: REQ,
        statement: "FIXTURE changed", created_by: AUTHOR, created_at: "2026-12-16T05:00:00Z" }],
      [`DELETE /revisions/${RID}/assumptions-of-use/${AOU}`]: [204, null] }));
    render(<VModelPage id={RID} />);
    const box = await screen.findByRole("group", { name: "Assumptions of use" });
    await within(box).findByRole("table", { name: "Assumptions of use" });
    await waitFor(() => expect((within(box).getByRole("button", { name: "Edit" }) as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(within(box).getByRole("button", { name: "Edit" }));
    const form = within(box).getByRole("form", { name: "Edit AOU-FIXTURE-1" });
    fireEvent.change(within(form).getByLabelText("Statement"), { target: { value: "FIXTURE changed" } });
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PUT")).toMatchObject({ ifMatch: "\"FIXTURE-ETAG-3\"",
      body: { key: "AOU-FIXTURE-1", requirement_id: REQ, statement: "FIXTURE changed" } }));
    await waitFor(() => expect((within(box).getByRole("button", { name: "Delete AOU-FIXTURE-1" }) as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(within(box).getByRole("button", { name: "Delete AOU-FIXTURE-1" }));
    await waitFor(() => expect(calls.find((c) => c.method === "DELETE")).toMatchObject({
      path: `/revisions/${RID}/assumptions-of-use/${AOU}`, ifMatch: "\"FIXTURE-ETAG-3\"" }));
  });
});

describe("mode switcher refusals of amendment A1", () => {
  it("shows MODE_B_NEEDS_TWO_MEMBERS with PEEP's message and its meaning (A-19, A-22)", async () => {
    serve({ [`/variants/${VID}`]: [200, variant()], [`/variants/${VID}/revisions`]: [200, page([])],
      [`PUT /variants/${VID}/compliance-profile`]: [409, { code: "MODE_B_NEEDS_TWO_MEMBERS", status: 409,
        user_message: "Mode B needs two or more people: this install has 1 member(s) who are people. Add members before choosing AUTOMOTIVE_ISO26262_ASPICE" }] });
    render(<VariantPage id={VID} />);
    const box = await screen.findByRole("group", { name: "Compliance mode" });
    fireEvent.click(within(box).getByRole("button", { name: "Change mode" }));
    fireEvent.click(within(box).getByRole("radio", { name: /Mode B/ }));
    fireEvent.change(within(box).getByRole("combobox"), { target: { value: "ASIL_B" } });
    fireEvent.click(within(box).getByRole("button", { name: "Save mode" }));
    expect(await within(box).findByText("MODE_B_NEEDS_TWO_MEMBERS")).toBeTruthy();
    expect(within(box).getByText(/this install has 1 member\(s\) who are people/)).toBeTruthy();
    expect(within(box).getByText(/Service and AI accounts do not count/)).toBeTruthy();
  });
});

describe("members and roles (A-03, A-19)", () => {
  const OTHER = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee";
  const list = (myRoles: string[]) => ({ "/session": [200, session] as Hit,
    "/memberships": [200, page([{ user_id: ME, display_name: "FIXTURE me", roles: myRoles },
      { user_id: OTHER, display_name: "FIXTURE other", roles: ["AUTHOR"] }])] as Hit });

  it("parses the members address", () => {
    expect(parse("#/members")).toEqual({ page: "members" });
  });
  it("an APPROVER changes another member's roles with the complete set; never their own", async () => {
    const calls = serve({ ...list(["APPROVER"]), [`PUT /memberships/${OTHER}/roles`]: [200, { user_id: OTHER,
      display_name: "FIXTURE other", roles: ["AUTHOR", "REVIEWER"] }] });
    render(<MembersPage />);
    const mine = await screen.findByRole("group", { name: "Roles of FIXTURE me" });
    await waitFor(() => expect(within(mine).getAllByRole("checkbox").every((c) => (c as HTMLInputElement).disabled)).toBe(true));
    expect(await screen.findByText("Nobody changes their own roles.")).toBeTruthy();
    const other = screen.getByRole("group", { name: "Roles of FIXTURE other" });
    await waitFor(() => expect((within(other).getByRole("checkbox", { name: "REVIEWER" }) as HTMLInputElement).disabled).toBe(false));
    fireEvent.click(within(other).getByRole("checkbox", { name: "REVIEWER" }));
    fireEvent.click(screen.getByRole("button", { name: "Save roles" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PUT")?.body).toEqual({ roles: ["AUTHOR", "REVIEWER"] }));
  });
  it("an ADMINISTRATOR may change roles too, and ROLE_CHANGE_REFUSED is shown with its meaning", async () => {
    serve({ ...list(["ADMINISTRATOR"]), [`PUT /memberships/${OTHER}/roles`]: [403, { code: "ROLE_CHANGE_REFUSED", status: 403,
      user_message: "Role change refused: FIXTURE rule" }] });
    render(<MembersPage />);
    const other = await screen.findByRole("group", { name: "Roles of FIXTURE other" });
    await waitFor(() => expect((within(other).getByRole("checkbox", { name: "AUTHOR" }) as HTMLInputElement).disabled).toBe(false));
    fireEvent.click(within(other).getByRole("checkbox", { name: "AUTHOR" }));
    fireEvent.click(screen.getByRole("button", { name: "Save roles" }));
    expect(await screen.findByText("ROLE_CHANGE_REFUSED")).toBeTruthy();
    expect(screen.getByText(/Role change refused: FIXTURE rule/)).toBeTruthy();
    expect(screen.getByText(/never their own, and at least one member must keep APPROVER or ADMINISTRATOR/)).toBeTruthy();
  });
  it("a member without APPROVER or ADMINISTRATOR sees the roles read-only", async () => {
    serve(list(["AUTHOR", "REVIEWER"]));
    render(<MembersPage />);
    expect(await screen.findByText(/You hold neither APPROVER nor ADMINISTRATOR/)).toBeTruthy();
    for (const c of screen.getAllByRole("checkbox")) expect((c as HTMLInputElement).disabled).toBe(true);
    expect(screen.queryByRole("button", { name: "Save roles" })).toBeNull();
  });
});
