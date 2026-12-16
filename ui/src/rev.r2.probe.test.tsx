// REV-WP-05-003-UI-R2: the reviewer's probes through the rendered pages (scratch branch, never merged). FIXTURE data only.
// Each probe prints what the page shows ("PROBE-n ...") so the review can quote real output; the few expectations are
// only anchors that the page finished loading.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { V_STAGES, type VModelBoard } from "./api";
import { MembersPage } from "./pages/Members";
import { ReviewsPage } from "./pages/Reviews";
import { VariantPage } from "./pages/Variant";
import { VModelPage } from "./pages/VModel";

const RID = "11111111-1111-4111-8111-111111111111";
const VID = "22222222-2222-4222-8222-222222222222";
const PID = "33333333-3333-4333-8333-333333333333";
const REQ = "44444444-4444-4444-8444-444444444444";
const ME = "abcdef88-8888-4888-8888-888888888888";
const OTHER = "99999999-9999-4999-8999-999999999999";
const R1 = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const R2 = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2";
const AOU = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";

type Call = { method: string; path: string; body: unknown; ifMatch: string | undefined };
type Hit = [number, unknown];
function serve(routes: Record<string, Hit>): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    calls.push({ method, path, body: init?.body ? JSON.parse(init.body as string) : undefined,
      ifMatch: (init?.headers as Record<string, string> | undefined)?.["If-Match"] });
    const hit = routes[`${method} ${path}`] ?? (method === "GET" ? routes[path] : undefined);
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    if (hit[0] === 204) return new Response(null, { status: 204 });
    return new Response(JSON.stringify(hit[1]), { status: hit[0], headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}
const page = (items: unknown[]) => ({ items, next_cursor: null });
const item = (over: Record<string, unknown> = {}) => ({ entity_id: REQ, entity_kind: "REQUIREMENT", label: "FIXTURE-REQ-7",
  process_group: null, asil: null, asil_basis: null, suspect_links_in: 0, suspect_links_out: 0, review_state: "NOT_REVIEWED",
  latest_round: null, ...over });
const board = (over: Partial<VModelBoard> = {}): VModelBoard => ({ revision_id: RID, compliance_profile: null, asil_level: null,
  suspect_link_count: 0, release_blockers: [], trace_gaps: [],
  stages: V_STAGES.map((v) => ({ v_stage: v, verified_by: null, items: v === "V-REQ" ? [item()] : [] })) as VModelBoard["stages"],
  ...over });
const round = (over: Record<string, unknown> = {}) => ({ id: R1, revision_id: RID, subject_kind: "REQUIREMENT", subject_id: REQ,
  subject_fingerprint: "0".repeat(64), round: 1, review_ref: null, author_ids: [OTHER], author_basis: "DERIVED", reviewer_id: ME,
  independent: true, verdict: "ACCEPT", summary: null, findings: [], reviewed_at: "2026-12-17T02:00:00Z", ...over });
const variant = (over: Record<string, unknown> = {}) => ({ variant_id: VID, product_id: PID, variant_code: "FIXTURE-V",
  compliance_profile: "GENERAL_PE", asil_level: null, profile_decision_ref: null, ...over });
const revision = (over: Record<string, unknown> = {}) => ({ revision_id: RID, variant_id: VID, parent_revision_id: null, state: "DRAFT",
  freeze_class: null, version: 9, etag: "\"FIXTURE-ETAG-9\"", created_at: "2026-12-17T00:00:00Z", created_by: OTHER, frozen_at: null,
  rejected_at: null, content_hash: null, lockfile_hash: null, fixture: true, packages: [], ...over });
// the session gives the user id in capitals, the member list in lower case
const session = { user_id: ME.toUpperCase(), tenant_id: PID, organisation_id: PID, display_name: "FIXTURE me", auth_mode: "local" };
const reviewsBase = (rounds: unknown[], b: VModelBoard, members: Hit) => ({ [`/revisions/${RID}/vmodel`]: [200, b] as Hit,
  [`/revisions/${RID}/reviews`]: [200, page(rounds)] as Hit, [`/revisions/${RID}/approvals`]: [200, page([])] as Hit,
  "/session": [200, session] as Hit, "/memberships": members });
const vBase = (b: VModelBoard, over: Record<string, Hit> = {}) => ({ [`/revisions/${RID}/vmodel`]: [200, b] as Hit,
  [`/revisions/${RID}/trace-links`]: [200, page([])] as Hit, "/standards": [200, page([])] as Hit,
  [`/revisions/${RID}`]: [200, revision()] as Hit, [`/variants/${VID}`]: [200, variant()] as Hit,
  [`/revisions/${RID}/requirements`]: [200, page([{ id: REQ.toUpperCase(), key: "FIXTURE-REQ-7", statement: "FIXTURE requirement" }])] as Hit,
  "/session": [200, session] as Hit, "/memberships": [200, page([])] as Hit, ...over });
const say = (n: string, what: string, v: unknown) => console.log(`PROBE-${n} ${what}: ${JSON.stringify(v)}`);
const text = (el: Element | null) => (el?.textContent ?? "<absent>").replace(/\s+/g, " ").trim();
const settle = () => new Promise((r) => setTimeout(r, 150));

afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.location.hash = ""; });

describe("reviewer probes", () => {
  it("PROBE-1 UNKNOWN design, variant never Mode B, single-user install (member list empty)", async () => {
    serve(vBase(board({ release_blockers: [] })));
    render(<VModelPage id={RID} />);
    const card = await screen.findByRole("group", { name: "Compliance profile of this design" });
    await settle();
    say("1a", "profile card", text(card));
    say("1a", "set form present", within(card).queryByRole("form") !== null);
    say("1a", "release blockers box", text(screen.queryByRole("alert", { name: "Release blockers" })));
    say("1a", "says 'no Mode B release blockers'", screen.queryByText(/reports no Mode B release blockers/) !== null);
    say("1a", "ASIL not set badges on the board", screen.queryAllByText("ASIL not set").length);
    cleanup();
    serve(reviewsBase([round({ author_ids: [ME], reviewer_id: ME, independent: false })], board(), [200, page([])]));
    render(<ReviewsPage id={RID} subject={REQ} />);
    const form = await screen.findByRole("form", { name: "Sign off" });
    await settle();
    const self = within(form).getByRole("option", { name: /Self-approved/ }) as HTMLOptionElement;
    say("1b", "self-approval option", { text: self.textContent, disabled: self.disabled });
    say("1b", "sign-off alerts", within(form).queryAllByRole("alert").map(text));
  });

  it("PROBE-2 Mode B without an ASIL level (variant and design)", async () => {
    serve({ [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: null })],
      [`/variants/${VID}/revisions`]: [200, page([])] });
    render(<VariantPage id={VID} />);
    const box = await screen.findByRole("group", { name: "Compliance mode" });
    say("2a", "variant mode card", text(box));
    cleanup();
    serve(vBase(board({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: null })));
    render(<VModelPage id={RID} />);
    const card = await screen.findByRole("group", { name: "Compliance profile of this design" });
    await settle();
    say("2b", "design profile card", text(card));
    say("2b", "set form present", within(card).queryByRole("form") !== null);
  });

  it("PROBE-3 round numbering and a derived, not independent latest round in Mode B", async () => {
    const b = board({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_C" });
    const calls = serve({ ...reviewsBase([round({ id: R2, round: 2, author_ids: [OTHER, ME], independent: false }), round({ verdict: "REWORK_REQUIRED" })], b,
      [200, page([{ user_id: ME, display_name: "FIXTURE me", roles: ["REVIEWER"] }])]),
      [`POST /revisions/${RID}/reviews`]: [409, { code: "REVIEW_ROUND_INVALID", status: 409, user_message: "Review round 3 is not the next round of FIXTURE-REQ-7" }] });
    render(<ReviewsPage id={RID} subject={REQ.toUpperCase()} />);
    const form = await screen.findByRole("form", { name: "Record a review round" });
    await settle();
    say("3", "review form heading", text(form.querySelector("h3")));
    fireEvent.change(within(form).getByLabelText("Verdict"), { target: { value: "REJECT" } });
    fireEvent.click(within(form).getByRole("button", { name: "Record review round" }));
    await waitFor(() => { if (!calls.some((c) => c.method === "POST")) throw new Error("no POST yet"); });
    say("3", "posted body", calls.find((c) => c.method === "POST")?.body);
    await settle();
    say("3", "refusal shown", text(form.querySelector(".error")) + " | " + text(form.querySelector(".policy")));
    const sign = screen.getByRole("form", { name: "Sign off" });
    say("3", "sign-off alerts", within(sign).queryAllByRole("alert").map(text));
    say("3", "round badges", screen.queryAllByText(/Independent \(I3\)|Not independent/).map((e) => `${text(e)} [${e.getAttribute("title")}]`));
    say("3", "authors line", screen.queryAllByText(/FIXTURE me|99999999/).map(text));
  });

  it("PROBE-4 set-profile form: decision record pattern, Mode B variant, ASIL kept out of Mode A", async () => {
    const calls = serve(vBase(board({ release_blockers: ["PROFILE_UNKNOWN: FIXTURE"] }), {
      [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "ASIL_D" })],
      "/memberships": [200, page([{ user_id: ME, display_name: "FIXTURE me", roles: ["APPROVER"] }])],
      [`PUT /revisions/${RID}/compliance-profile`]: [403, { code: "APPROVAL_POLICY_VIOLATION", status: 403, user_message: "Approval refused: FIXTURE rule" }] }));
    render(<VModelPage id={RID} />);
    const form = await screen.findByRole("form", { name: "Set the compliance profile of this design" });
    await settle();
    const save = within(form).getByRole("button", { name: "Set profile" }) as HTMLButtonElement;
    fireEvent.click(within(form).getByRole("radio", { name: /Mode B/ }));
    fireEvent.change(within(form).getByLabelText(/ASIL level or SEooC/), { target: { value: "ASIL_D" } });
    fireEvent.click(within(form).getByRole("radio", { name: /Mode A/ }));
    fireEvent.change(within(form).getByLabelText(/Rationale/), { target: { value: "  FIXTURE why  " } });
    say("4", "Mode A, no decision record: save disabled", save.disabled);
    for (const v of ["adr-092", "ADR-92", "DR-0611", "OWNER-ANSWERS-R1 A-23"]) {
      fireEvent.change(within(form).getByPlaceholderText("ADR-nnn or DR-nnn"), { target: { value: v } });
      say("4", `decision record ${v}: save disabled`, save.disabled);
    }
    fireEvent.change(within(form).getByPlaceholderText("ADR-nnn or DR-nnn"), { target: { value: "DR-0611" } });
    fireEvent.click(save);
    await waitFor(() => { if (!calls.some((c) => c.method === "PUT")) throw new Error("no PUT yet"); });
    say("4", "PUT body", calls.find((c) => c.method === "PUT")?.body);
    await settle();
    say("4", "refusal shown", text(form.querySelector(".error")) + " | " + text(form.querySelector(".policy")));
    say("4", "form still present after the refusal", screen.queryByRole("form", { name: "Set the compliance profile of this design" }) !== null);
  });

  it("PROBE-5 assumptions of use: edit and delete with If-Match; a frozen design is read-only", async () => {
    const seooc = board({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "SEooC" });
    const aou = { id: AOU, revision_id: RID, key: "AOU-FIXTURE-7", requirement_id: REQ, statement: "FIXTURE assumption",
      created_by: OTHER, created_at: "2026-12-17T05:00:00Z" };
    const calls = serve(vBase(seooc, { [`/revisions/${RID}/assumptions-of-use`]: [200, page([aou])],
      [`PUT /revisions/${RID}/assumptions-of-use/${AOU}`]: [200, { ...aou, statement: "FIXTURE changed" }],
      [`DELETE /revisions/${RID}/assumptions-of-use/${AOU}`]: [204, null] }));
    render(<VModelPage id={RID} />);
    const box = await screen.findByRole("group", { name: "Assumptions of use" });
    await within(box).findByRole("table", { name: "Assumptions of use" });
    await settle();
    say("5", "row (requirement id sent in capitals by the requirements route)", text(within(box).getByRole("table").querySelector("tbody tr")));
    fireEvent.click(within(box).getByRole("button", { name: "Edit" }));
    const form = within(box).getByRole("form", { name: "Edit AOU-FIXTURE-7" });
    say("5", "requirement pre-selected in the edit form", (within(form).getByLabelText("Requirement it supports") as HTMLSelectElement).value);
    fireEvent.change(within(form).getByLabelText("Statement"), { target: { value: "FIXTURE changed" } });
    say("5", "save disabled", (within(form).getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled);
    fireEvent.click(within(form).getByRole("button", { name: "Save" }));
    await settle();
    say("5", "PUT call", calls.find((c) => c.method === "PUT") ?? "none");
    const del = screen.queryByRole("button", { name: "Delete AOU-FIXTURE-7" });
    if (del) { fireEvent.click(del); await settle(); }
    say("5", "DELETE call", calls.find((c) => c.method === "DELETE") ?? "none");
    cleanup();
    serve(vBase(seooc, { [`/revisions/${RID}`]: [200, revision({ state: "FROZEN" })], [`/revisions/${RID}/assumptions-of-use`]: [200, page([aou])] }));
    render(<VModelPage id={RID} />);
    const frozen = await screen.findByRole("group", { name: "Assumptions of use" });
    await within(frozen).findByRole("table", { name: "Assumptions of use" });
    await settle();
    say("5", "frozen design: buttons in the card", within(frozen).queryAllByRole("button").map(text));
    say("5", "frozen design: note", text(frozen.querySelector("p")));
  });

  it("PROBE-6 members page: list refused, caller not listed, last holder", async () => {
    serve({ "/session": [200, session], "/memberships": [403, { code: "APPROVAL_POLICY_VIOLATION", status: 403, user_message: "Approval refused: FIXTURE rule" }] });
    render(<MembersPage />);
    await screen.findByText("APPROVAL_POLICY_VIOLATION");
    say("6a", "checkboxes when the list is refused", screen.queryAllByRole("checkbox").length);
    cleanup();
    const calls = serve({ "/session": [200, session],
      "/memberships": [200, page([{ user_id: ME, display_name: "FIXTURE me", roles: ["ADMINISTRATOR"] },
        { user_id: OTHER, display_name: "FIXTURE other", roles: ["APPROVER", "ADMINISTRATOR", "AUTHOR"] }])],
      [`PUT /memberships/${OTHER}/roles`]: [200, { user_id: OTHER, display_name: "FIXTURE other", roles: [] }] });
    render(<MembersPage />);
    const other = await screen.findByRole("group", { name: "Roles of FIXTURE other" });
    await waitFor(() => { if ((within(other).getByRole("checkbox", { name: "AUTHOR" }) as HTMLInputElement).disabled) throw new Error("not yet"); });
    const mine = screen.getByRole("group", { name: "Roles of FIXTURE me" });
    say("6b", "own row editable (session id in capitals)", within(mine).getAllByRole("checkbox").some((c) => !(c as HTMLInputElement).disabled));
    for (const r of ["APPROVER", "ADMINISTRATOR", "AUTHOR"]) fireEvent.click(within(other).getByRole("checkbox", { name: r }));
    fireEvent.click(within(other).getByRole("checkbox", { name: "SAFETY_MANAGER" }));
    fireEvent.click(within(other).getByRole("checkbox", { name: "REVIEWER" }));
    fireEvent.click(screen.getByRole("button", { name: "Save roles" }));
    await settle();
    say("6b", "PUT body (roles ticked out of order)", calls.find((c) => c.method === "PUT")?.body ?? "none");
  });

  it("PROBE-7 Mode A design that still carries blockers and gaps; design differs from its variant", async () => {
    serve(vBase(board({ compliance_profile: "GENERAL_PE", release_blockers: ["SUSPECT_LINK: FIXTURE", "not a contract line"],
      trace_gaps: [{ v_stage: "V-REQ", entity_id: REQ, entity_kind: "REQUIREMENT", label: "FIXTURE-REQ-7", missing: "SOURCE" }] }), {
      [`/variants/${VID}`]: [200, variant({ compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "QM" })] }));
    render(<VModelPage id={RID} />);
    const card = await screen.findByRole("group", { name: "Compliance profile of this design" });
    await settle();
    say("7", "release blockers box", text(screen.queryByRole("alert", { name: "Release blockers" })));
    say("7", "trace gaps table present", screen.queryByRole("table", { name: "Trace gaps" }) !== null);
    say("7", "profile card", text(card));
    say("7", "heading", text(document.querySelector("h1")));
  });
});
