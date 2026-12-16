// PH-05 (WT-3) page tests against mocked bodies of the locked contract (src/peep/api/models_ph05.py). FIXTURE data
// only: every label, id and text below is test data, not a standard value.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { V_STAGES, type VModelBoard } from "./api";
import { layout } from "./components/ph05/StageBoard";
import { ReviewsPage } from "./pages/Reviews";
import { VariantPage } from "./pages/Variant";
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

type Call = { method: string; path: string; body: unknown };
type Hit = [number, unknown] | ((call: Call) => [number, unknown]);

/** Serve "METHOD path" (GET may omit the method); records every call. */
function serve(routes: Record<string, Hit>): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    const call = { method, path, body: init?.body ? JSON.parse(init.body as string) : undefined };
    calls.push(call);
    const hit = routes[`${method} ${path}`] ?? (method === "GET" ? routes[path] : undefined);
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    const [status, body] = typeof hit === "function" ? hit(call) : hit;
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}

const page = (items: unknown[]) => ({ items, next_cursor: null });
const item = (over: Record<string, unknown> = {}) => ({ entity_id: REQ, entity_kind: "REQUIREMENT", label: "FIXTURE-REQ-1",
  process_group: "SYS", asil: "ASIL_B", suspect_links_in: 0, suspect_links_out: 1, review_state: "NOT_REVIEWED", latest_round: null, ...over });
const PAIR: Record<string, string | null> = { "V-REQ": "V-SYS", "V-ARCH": "V-INT", "V-DESIGN": "V-UNIT", "V-IMPL": null,
  "V-UNIT": null, "V-INT": null, "V-SYS": null };
const board = (over: Partial<VModelBoard> = {}): VModelBoard => ({
  revision_id: RID, compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_B", suspect_link_count: 1,
  release_blockers: ["FIXTURE: 1 suspect trace link"],
  stages: V_STAGES.map((v) => ({ v_stage: v, verified_by: PAIR[v] as VModelBoard["stages"][number]["verified_by"],
    items: v === "V-REQ" ? [item()] as VModelBoard["stages"][number]["items"]
      : v === "V-DESIGN" ? [item({ entity_id: DES, entity_kind: "DESIGN_OBJECT", label: "FIXTURE/design", asil: null,
        suspect_links_in: 1, suspect_links_out: 0 })] as VModelBoard["stages"][number]["items"] : [] })),
  ...over,
});
const link = (over: Record<string, unknown> = {}) => ({ id: LINK, revision_id: RID, link_type: "SATISFIED_BY", source_kind: "REQUIREMENT",
  source_id: REQ, target_kind: "DESIGN_OBJECT", target_id: DES, source_fingerprint: "0".repeat(64), is_suspect: true,
  suspect_change_id: CHG, created_by: AUTHOR, created_at: "2026-12-16T01:00:00Z", ...over });
const round = (over: Record<string, unknown> = {}) => ({ id: REV1, revision_id: RID, subject_kind: "REQUIREMENT", subject_id: REQ,
  subject_fingerprint: "0".repeat(64), round: 1, review_ref: null, author_id: AUTHOR, reviewer_id: ME, independent: true,
  verdict: "ACCEPT", summary: "FIXTURE summary", findings: [], reviewed_at: "2026-12-16T02:00:00Z", ...over });
const variant = (over: Record<string, unknown> = {}) => ({ variant_id: VID, product_id: PID, variant_code: "V1",
  compliance_profile: "GENERAL_PE", asil_level: null, profile_decision_ref: null, ...over });
const NOT_BUILT: [number, unknown] = [501, { code: "NOT_IMPLEMENTED", status: 501, detail: "FIXTURE not built" }];
const REFUSED: [number, unknown] = [403, { code: "APPROVAL_POLICY_VIOLATION", status: 403, detail: "FIXTURE: the reviewer is the author" }];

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
    "/session": [200, { user_id: ME, tenant_id: PID, organisation_id: PID, display_name: "FIXTURE reviewer", auth_mode: "local" }] as Hit,
    "/memberships": [200, page([{ user_id: AUTHOR, display_name: "FIXTURE author", roles: ["AUTHOR"] },
      { user_id: ME, display_name: "FIXTURE reviewer", roles: ["AUTHOR", "REVIEWER"] },
      { user_id: PLAIN, display_name: "FIXTURE engineer", roles: [] }])] as Hit });
  const modeA = () => board({ compliance_profile: "GENERAL_PE", asil_level: null, release_blockers: [] });

  it("posts ReviewRoundIn and shows the 403 refusal with its meaning", async () => {
    const calls = serve({ ...base(), [`POST /revisions/${RID}/reviews`]: REFUSED });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    const submit = within(form).getByRole("button", { name: "Record review round" }) as HTMLButtonElement;
    expect(submit.disabled).toBe(true);                                  // author and verdict are not pre-chosen
    fireEvent.change(within(form).getByLabelText("Author of the work product"), { target: { value: ME } });
    expect(within(form).getByText(/Mode B needs an independent reviewer/)).toBeTruthy();
    fireEvent.change(within(form).getByLabelText("Verdict"), { target: { value: "REWORK_REQUIRED" } });
    fireEvent.click(within(form).getByRole("button", { name: "Add a finding" }));
    fireEvent.change(within(form).getByLabelText("Finding id"), { target: { value: "FND-001" } });
    fireEvent.change(within(form).getByLabelText("Severity"), { target: { value: "Major" } });
    fireEvent.change(within(form).getByLabelText("Statement"), { target: { value: "FIXTURE statement" } });
    fireEvent.click(submit);
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      round: 1, author_id: ME, verdict: "REWORK_REQUIRED",
      findings: [{ finding_id: "FND-001", severity: "Major", statement: "FIXTURE statement" }] }));
    expect(await within(form).findByText("APPROVAL_POLICY_VIOLATION")).toBeTruthy();
    expect(within(form).getByText(/refused this for independence or role reasons/)).toBeTruthy();
  });
  it("an accepting verdict with a Major finding cannot be sent", async () => {
    serve(base());
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    fireEvent.change(within(form).getByLabelText("Author of the work product"), { target: { value: AUTHOR } });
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
  });

  it("Mode B: the author picker offers only members who hold AUTHOR (FND-008)", async () => {
    serve(base());
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    const picker = within(form).getByLabelText("Author of the work product");
    expect(within(picker).queryByRole("option", { name: "FIXTURE engineer" })).toBeNull();
    expect(within(picker).getByRole("option", { name: "FIXTURE author" })).toBeTruthy();
  });
  it("Mode A: the author picker offers every member, also one without AUTHOR (FND-008)", async () => {
    const calls = serve({ ...base([], modeA()), [`POST /revisions/${RID}/reviews`]: [201, round({ author_id: PLAIN })] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    expect(await screen.findByText(/Mode A: self-approval is allowed; it never counts as an independent review/)).toBeTruthy();
    const form = await screen.findByRole("form", { name: "Record a review round" });
    const picker = within(form).getByLabelText("Author of the work product");
    expect(within(picker).getByRole("option", { name: "FIXTURE engineer" })).toBeTruthy();
    fireEvent.change(picker, { target: { value: PLAIN } });
    fireEvent.change(within(form).getByLabelText("Verdict"), { target: { value: "ACCEPT" } });
    fireEvent.click(within(form).getByRole("button", { name: "Record review round" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      round: 1, author_id: PLAIN, verdict: "ACCEPT", findings: [] }));
  });
  it("Mode A: a self-review is allowed with the note that it never satisfies an independent-review gate (FND-009, RK-17)", async () => {
    serve(base([], modeA()));
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    fireEvent.change(within(form).getByLabelText("Author of the work product"), { target: { value: ME } });
    fireEvent.change(within(form).getByLabelText("Verdict"), { target: { value: "ACCEPT" } });
    const note = within(form).getByRole("status");
    expect(note.textContent).toMatch(/recorded as not independent; it never satisfies an independent-review gate/);
    expect(within(form).queryByText(/Mode B needs an independent reviewer/)).toBeNull();
    expect((within(form).getByRole("button", { name: "Record review round" }) as HTMLButtonElement).disabled).toBe(false);
  });
  it("Mode A: self-approval is offered and posted (FND-009)", async () => {
    const calls = serve({ ...base([round({ author_id: ME, reviewer_id: ME, independent: false })], modeA()),
      [`POST /revisions/${RID}/approvals`]: [201, { id: REV1, revision_id: RID, subject_kind: "REQUIREMENT", subject_id: REQ,
        review_id: REV1, approver_id: ME, approval_role: "APPROVER", decision: "SELF_APPROVED", rationale: null, stale: false,
        decided_at: "2026-12-16T04:00:00Z" }] });
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Sign off" });
    const self = within(form).getByRole("option", { name: "Self-approved" }) as HTMLOptionElement;
    expect(self.disabled).toBe(false);
    expect(within(form).queryByText(/Mode B refuses an approver who is the author/)).toBeNull();
    fireEvent.change(within(form).getByLabelText("Signing as"), { target: { value: "APPROVER" } });
    fireEvent.change(within(form).getByLabelText("Decision"), { target: { value: "SELF_APPROVED" } });
    fireEvent.click(within(form).getByRole("button", { name: "Record sign-off" }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ subject_kind: "REQUIREMENT", subject_id: REQ,
      review_id: REV1, approval_role: "APPROVER", decision: "SELF_APPROVED" }));
    expect(await within(form).findByText("Sign-off recorded: Self-approved.")).toBeTruthy();
  });
});
