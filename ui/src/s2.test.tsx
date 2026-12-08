// UI-02 unit tests: the S2 chain screens against a stubbed fetch. Every panel has its error path and its UNKNOWN path.
// FIXTURE data only: keys and texts are those of the shipped FIXTURE packages or this test's own.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Context, Element, Revision } from "./api";
import type { Loaded } from "./common";
import { Allocations } from "./design/Allocations";
import { Chain, chainSteps } from "./design/Chain";
import { EvidencePanel } from "./design/Evidence";
import { Lifecycle } from "./design/Lifecycle";
import { OperatingPoints } from "./design/OperatingPoints";
import { Plan } from "./design/Plan";
import { Replay } from "./design/Replay";
import { Requirements, toBody } from "./design/Requirements";
import { recall, RunPanel } from "./design/Run";
import { extras, readAssessment, show, type Allocation, type Analysis, type Evidence, type Requirement, type Run } from "./design/s2";
import { RevisionPage } from "./pages/Revision";

const RID = "11111111-1111-4111-8111-111111111111";
const RUN = "22222222-2222-4222-8222-222222222222";
const STAGE = "sys/inverter[1]";
type Call = { url: string; init: RequestInit };
let calls: Call[] = [];
type Hit = [number, unknown, Record<string, string>?];
function serve(routes: Record<string, Hit | ((init: RequestInit) => Hit) | "network">) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, init });
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    const hit = routes[`${init.method ?? "GET"} ${path}`] ?? routes[path];
    if (hit === "network") throw new TypeError("Failed to fetch");
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404, detail: `no route ${path}` }), { status: 404 });
    const [status, body, headers] = typeof hit === "function" ? hit(init) : hit;
    return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...(headers ?? {}) } });
  }));
}
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.localStorage.clear(); });

const rev = (over: Partial<Revision> = {}): Revision => ({ revision_id: RID, variant_id: RID, parent_revision_id: null, state: "DRAFT",
  freeze_class: null, version: 4, etag: '"rev-4"', created_at: "2026-12-08T01:00:00Z", created_by: RID, frozen_at: null, rejected_at: null,
  content_hash: null, lockfile_hash: null, fixture: true, packages: [], ...over });
const page = (items: unknown[]) => ({ items, next_cursor: null });
const loaded = <T,>(data: T): Loaded<T> => ({ data, error: null, loading: false, reload: () => {} });
const failedLoad = <T,>(error: Error): Loaded<T> => ({ data: null, error, loading: false, reload: () => {} });
const w = { busy: false, error: null, notice: null, clear: () => {}, run: async <T,>(_: string, call: (m: string) => Promise<T>) => call('"rev-4"') };
const sent = (method: string) => calls.filter((c) => c.init.method === method);
const bodyOf = (c: Call) => JSON.parse(c.init.body as string);
const header = (c: Call, name: string) => (c.init.headers as Record<string, string>)[name];

const REQ: Requirement = { key: "REQ-AC-01", statement: "FIXTURE: deliver 400 V line-to-line", rationale: null, priority: null,
  acceptance_criterion: null, verification_method: "ANALYSIS", source: "FIXTURE spec §3.1", relation: "MIN", value: 400, lo: null, hi: null,
  unit: "V", unknown_reason: null };
const REQ_UNKNOWN: Requirement = { ...REQ, key: "REQ-TJ-02", statement: "FIXTURE: junction temperature limit", relation: "MAX", value: null,
  unit: "degC", unknown_reason: "FIXTURE: datasheet not chosen" };
const ALLOC: Allocation = { id: "33333333-3333-4333-8333-333333333333", requirement: "REQ-AC-01", kind: "DIRECT", stage_path: STAGE,
  input_definition: "port.ac_3ph.v_ll_rms_required", input_bind: "self:AC_OUT", constraint_key: "TC-05", analysis_key: null,
  checked_definition: null, checked_bind: null, comparator: null, severity: null,
  instance: { id: RID, constraint_key: "TC-05", definition: {}, inputs: {}, definition_hash: "h" }, findings: [], blocking: [] };
const ANALYSIS: Analysis = { stage_path: STAGE, topology: "inv.vsi2l/3w@1.3.0", analysis: "DC_LINK_MIN_VOLTAGE",
  binding_key: `${STAGE}::DC_LINK_MIN_VOLTAGE`, required: false, candidates: [{ method: "dc.min_voltage_2l", version: ">=1.0.0 <2.0.0" }],
  requested: true, resolution: { method: "dc.min_voltage_2l@1.0.0", resolution_mode: "FIXED_BY_TOPOLOGY", candidate_set_hash: "c", selected_by: null } };
const METHOD = { method: "dc.min_voltage_2l", version: "1.0.0", status: "DRAFT", kind: "SCALAR_EQUATION", fidelity: "L1",
  object_type: "inv.vsi2l.stage", package_id: "methods.modulation", package_version: "1.0.0", method_hash: "m", fixture: true,
  inputs: [{ name: "v_ll_req", definition: "port.ac_3ph.v_ll_rms_required", bind: "port:AC_OUT", form: "SCALAR", unit: "V", required: true },
    { name: "headroom", definition: "inv.vsi2l.stage.headroom", bind: "self", form: "SCALAR", unit: "", required: true }],
  outputs: [], assumptions: [], sources: [] };
const el = (kind: Element["kind"], path: string, type_key: string): Element => ({ kind, id: path, path, type_key, topology: null, merged_into: null });
const ELEMENTS = [el("DESIGN_OBJECT", STAGE, "inv.vsi2l.stage"), el("PORT_INSTANCE", `${STAGE}:AC_OUT`, "AC_3PH_3W"),
  el("PORT_INSTANCE", `${STAGE}:DC_IN`, "DC_BUS_2W"), el("PORT_INSTANCE", `${STAGE}/leg[A]:MID`, "AC_3PH_3W")];
const def = (key: string, kind: string, applies: string, unit = "V") => ({ key, package_id: "params.core", package_version: "1.1.0",
  bindable_kind: kind, applies_to: [applies], quantity_identity: key, unit, value_forms: ["SCALAR"], enum_values: null,
  contexts: ["DESIGN_WIDE", "OPERATING_POINT"], behaviour: "INPUT", configurability: "ENTERED", source: null });
const DEFS = [def("port.ac_3ph.v_ll_rms_required", "PORT_INSTANCE", "AC_3PH_3W"), def("port.dc_bus.v_dc_lo", "PORT_INSTANCE", "DC_BUS_2W"),
  def("inv.vsi2l.stage.headroom", "DESIGN_OBJECT", "inv.vsi2l.stage", "")];
const STAGES = [{ stage_path: STAGE, topology_revision: "inv.vsi2l/3w@1.3.0", outcome: "INSTANTIATED", structure_hash: "x",
  instantiated_structure_hash: "x", counts: {}, findings: [] }];
const ctx = (key: string, context_type: string, envelope_key: string | null = null): Context => ({ id: key, key, context_type,
  legacy_key: key.includes("/") ? key.split("/")[1] as string : null, envelope_key, variables: {} });
const RUN_OK: Run = { id: RUN, revision_id: RID, status: "COMPLETED", idempotency_key: "k", plan_hash: "p".repeat(64),
  input_snapshot_hash: "i".repeat(64), lockfile_hash: "l".repeat(64), output_hash: "o".repeat(64),
  runtime_manifest: { evaluator: "1.0", python: "3.13.1", kernels: { [`${STAGE}::DC_LINK_MIN_VOLTAGE`]: "abc" } }, findings: [],
  revision_state: "DRAFT", started_at: "2026-12-09T01:00:00Z", completed_at: "2026-12-09T01:00:01Z", assessment: "FEASIBLE",
  assessment_reasons: [], counts: { PASS: 1, FAIL: 0, UNKNOWN: 0, ERROR: 0, NOT_APPLICABLE: 0 } };
const out = (context_key: string, value: number | null, status: string) => ({ binding_key: `${STAGE}::DC_LINK_MIN_VOLTAGE`,
  method: "dc.min_voltage_2l@1.0.0", output: "v_dc_min", definition: "inv.vsi2l.stage.v_dc_min", context_key, value, unit: value === null ? null : "V", status });
const result = (over: Record<string, unknown> = {}) => ({ id: RID, constraint_instance_id: RID, constraint_key: "TC-05", stage_path: STAGE,
  severity: "HARD", context_key: null, result: "PASS", code: null, margin: 23.869412345678, margin_unit: "V", relative_margin: 0.054775,
  governing_context_key: "ENV-RUN/OP2", explanation: { trace: ["step 1", "step 2"], trace_truncated: false, rejected: false,
    inputs: { [`port.ac_3ph.v_ll_rms_required@${STAGE}:AC_OUT`]: { requirement: "REQ-AC-01" }, [`port.dc_bus.v_dc_lo@${STAGE}:DC_IN`]: { parameter: true } } },
  ...over });
const RESULTS = { run_id: RUN, method_outputs: [out("ENV-RUN/OP1", 616.2443210987, "OK"), out("ENV-RUN/OP2", 616.2443210987, "OK")], results: [result()] };

// ------------------------------------------------------------------ tolerant reading layer
describe("tolerant reading of run answers", () => {
  it("reads the assessment as a word, with reasons and counts", () => {
    expect(readAssessment({ assessment: "INCOMPLETE", assessment_reasons: ["UNKNOWN: TC-05 at sys/inverter[1]"], counts: { UNKNOWN: 1 } }))
      .toEqual({ verdict: "INCOMPLETE", reasons: ["UNKNOWN: TC-05 at sys/inverter[1]"], counts: { UNKNOWN: 1 }, more: [] });
  });
  it("reads an assessment shaped as an object and keeps every field it does not know", () => {
    const a = readAssessment({ assessment: { assessment: "FEASIBLE", reasons: ["r1"], coverage: "covers allocated rules only",
      unevaluated_rules: ["TC-01", "TC-02"] }, reasons: ["r1", "r2"] });
    expect(a.verdict).toBe("FEASIBLE");
    expect(a.reasons).toEqual(["r1", "r2"]);                                        // merged, no duplicate
    expect(a.more).toEqual([["coverage", "covers allocated rules only"], ["unevaluated_rules", ["TC-01", "TC-02"]]]);
  });
  it("a run without an assessment has no verdict (never a default)", () => {
    expect(readAssessment({ assessment: null }).verdict).toBeNull();
    expect(readAssessment({}).verdict).toBeNull();
  });
  it("extras lists unknown fields that carry something; show never throws", () => {
    expect(extras({ a: 1, b: null, c: [], d: {}, e: "x", known: 2 }, ["known"])).toEqual([["a", 1], ["e", "x"]]);
    expect(show(["a", { b: 1 }, null])).toBe('a; {"b":1}');
    expect(show(undefined)).toBe("");
  });
});

// ------------------------------------------------------------------ 1. requirements
describe("requirements screen", () => {
  const view = (r = rev(), reqs = [REQ, REQ_UNKNOWN], allocs = [ALLOC]) =>
    render(<Requirements rev={r} w={w} reqs={loaded(reqs)} allocs={loaded(allocs)} />);

  it("lists value and unit, shows an unknown value as UNKNOWN with its reason, and where each is used", () => {
    view();
    const rows = within(screen.getByRole("table", { name: "Requirements" })).getAllByRole("row");
    expect(rows[1]!.textContent).toContain("at least 400 V");
    expect(rows[1]!.textContent).toContain("rule TC-05 at sys/inverter[1]");
    expect(rows[2]!.textContent).toContain("UNKNOWN");
    expect(rows[2]!.textContent).toContain("FIXTURE: datasheet not chosen");
    expect(rows[2]!.textContent).not.toMatch(/at most \d/);                           // no number where none was given
    expect(rows[2]!.textContent).toContain("not allocated yet");
  });

  it("is read-only when the design is not in draft", () => {
    view(rev({ state: "IN_REVIEW" }));
    expect(screen.queryByText("New requirement")).toBeNull();
    expect(screen.queryByRole("button", { name: "Edit REQ-AC-01" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete REQ-AC-01" })).toBeNull();
    expect(screen.getByText(/requirements are read-only/)).toBeTruthy();
  });

  it("a value left empty is never sent as a default: the form asks for a value or UNKNOWN", () => {
    const d = { key: "REQ-X", statement: "s", source: "src", verification_method: "TEST", relation: "MIN", value: "", lo: "", hi: "", unit: "V",
      unknown: false, unknown_reason: "", rationale: "", priority: "", acceptance_criterion: "" };
    expect(toBody(d, true)).toEqual({ problem: "Enter a number, or mark the value as not known yet." });
    expect(toBody({ ...d, value: "abc" }, true).body).toBeUndefined();
    expect(toBody({ ...d, unknown: true }, true)).toEqual({ problem: "Say why the value is not known yet." });
    const unknown = toBody({ ...d, unknown: true, unknown_reason: "not decided", value: "12" }, true).body!;
    expect(unknown.unknown_reason).toBe("not decided");
    expect("value" in unknown).toBe(false);                                           // UNKNOWN carries a reason, not a number
    expect(toBody({ ...d, value: "0" }, true).body!.value).toBe(0);                    // a typed 0 is a value
    expect(toBody({ ...d, relation: "RANGE", lo: "1", hi: "" }, true).body).toBeUndefined();
    expect(toBody({ ...d, relation: "NONE", value: "5" }, false).body).toEqual({ statement: "s", source: "src", relation: "NONE",
      verification_method: "TEST", rationale: null, priority: null, acceptance_criterion: null });
  });

  it("creates a requirement with If-Match; without a value the page sends nothing", async () => {
    serve({ [`POST /revisions/${RID}/requirements`]: [201, REQ, { ETag: '"rev-5"' }] });
    view(rev(), [], []);
    fireEvent.click(screen.getByText("New requirement"));
    const form = screen.getByRole("form", { name: "New requirement" });
    fireEvent.change(within(form).getByLabelText(/Short reference/), { target: { value: "REQ-AC-01" } });
    fireEvent.change(within(form).getByLabelText(/What is required/), { target: { value: "FIXTURE: deliver 400 V" } });
    fireEvent.change(within(form).getByLabelText(/Source/), { target: { value: "FIXTURE spec" } });
    fireEvent.change(within(form).getByLabelText("How it will be checked"), { target: { value: "ANALYSIS" } });
    fireEvent.change(within(form).getByLabelText("The value must be"), { target: { value: "MIN" } });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert").textContent).toContain("Enter a number, or mark the value as not known yet.");
    expect(calls).toHaveLength(0);
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "400" } });
    fireEvent.change(within(form).getByLabelText("Unit"), { target: { value: "V" } });
    fireEvent.submit(form);
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    expect(bodyOf(sent("POST")[0]!)).toEqual({ key: "REQ-AC-01", statement: "FIXTURE: deliver 400 V", source: "FIXTURE spec", relation: "MIN",
      verification_method: "ANALYSIS", rationale: null, priority: null, acceptance_criterion: null, value: 400, unit: "V" });
    expect(header(sent("POST")[0]!, "If-Match")).toBe('"rev-4"');
  });

  it("shows PEEP's refusal with its code and text next to the form", async () => {
    serve({ [`POST /revisions/${RID}/requirements`]: [422, { code: "UNIT_AMBIGUOUS", status: 422,
      detail: "unit 'volts?' of REQ-AC-01 is not one the unit library reads unambiguously; it is never guessed", details: { unit: "volts?" } }] });
    view(rev(), [], []);
    fireEvent.click(screen.getByText("New requirement"));
    const form = screen.getByRole("form", { name: "New requirement" });
    for (const [label, value] of [[/Short reference/, "REQ-AC-01"], [/What is required/, "s"], [/Source/, "x"], ["How it will be checked", "TEST"],
      ["The value must be", "MAX"]] as const) fireEvent.change(within(form).getByLabelText(label), { target: { value } });
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "5" } });
    fireEvent.change(within(form).getByLabelText("Unit"), { target: { value: "volts?" } });
    fireEvent.submit(form);
    const alert = await within(form).findByRole("alert");
    expect(alert.textContent).toContain("UNIT_AMBIGUOUS");
    expect(alert.textContent).toContain("it is never guessed");
    expect(alert.textContent).toContain("Unit: volts?");                              // the refusal's details, shown generically
    expect(screen.getByRole("form", { name: "New requirement" })).toBeTruthy();        // the form stays open with the input
  });

  it("edits with PUT (the reference cannot change) and deletes after a confirmation that names the allocations", async () => {
    serve({ [`PUT /revisions/${RID}/requirements/REQ-AC-01`]: [200, REQ, { ETag: '"rev-5"' }],
      [`DELETE /revisions/${RID}/requirements/REQ-AC-01`]: [204, null, { ETag: '"rev-6"' }] });
    view();
    fireEvent.click(screen.getByRole("button", { name: "Edit REQ-AC-01" }));
    const form = screen.getByRole("form", { name: "Edit requirement REQ-AC-01" });
    expect(within(form).queryByLabelText(/Short reference/)).toBeNull();
    expect((within(form).getByLabelText("Value") as HTMLInputElement).value).toBe("400");
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "415" } });
    fireEvent.submit(form);
    await waitFor(() => expect(sent("PUT")).toHaveLength(1));
    expect(bodyOf(sent("PUT")[0]!).value).toBe(415);
    expect("key" in bodyOf(sent("PUT")[0]!)).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Delete REQ-AC-01" }));
    expect(sent("DELETE")).toHaveLength(0);                                            // nothing deleted before the confirmation
    expect(screen.getByText(/Delete REQ-AC-01 and its 1 allocation\?/)).toBeTruthy();
    fireEvent.click(screen.getByText("Yes, delete"));
    await waitFor(() => expect(sent("DELETE")).toHaveLength(1));
    expect(header(sent("DELETE")[0]!, "If-Match")).toBe('"rev-4"');
  });

  it("shows a list that could not be read as an error, not as an empty list", () => {
    render(<Requirements rev={rev()} w={w} reqs={failedLoad(new Error("boom"))} allocs={loaded([])} />);
    expect(screen.getByRole("alert").textContent).toContain("boom");
    expect(screen.queryByText("No requirement yet.")).toBeNull();
  });
});

// ------------------------------------------------------------------ 2. allocations
describe("allocations screen", () => {
  const routes = { [`/revisions/${RID}/stages`]: [200, page(STAGES)] as Hit, "/parameter-definitions": [200, page(DEFS)] as Hit,
    "/methods": [200, page([METHOD])] as Hit };
  const view = (r = rev(), allocs: Allocation[] = [], analyses: Analysis[] = [ANALYSIS]) => render(<Allocations rev={r} w={w}
    reqs={loaded([REQ])} allocs={loaded(allocs)} analyses={loaded(analyses)} elements={loaded(ELEMENTS)} />);
  const choose = async (form: HTMLElement, label: string | RegExp, value: string) => {
    const select = within(form).getByLabelText(label) as HTMLSelectElement;
    await waitFor(() => expect(Array.from(select.options).some((o) => o.value === value)).toBe(true));
    fireEvent.change(select, { target: { value } });
  };

  it("lists each allocation with its requirement, place, rule and findings (blocking or note)", () => {
    serve(routes);
    view(rev({ state: "FROZEN" }), [{ ...ALLOC, findings: ["rule TC-05 changed since the allocation", "unit converted"], blocking: [true, false] },
      { ...ALLOC, id: "44444444-4444-4444-8444-444444444444", kind: "DERIVED", constraint_key: null, analysis_key: "DC_LINK_MIN_VOLTAGE",
        checked_definition: "port.dc_bus.v_dc_lo", checked_bind: "self:DC_IN", comparator: "GE", severity: "HARD",
        instance: { id: RID, constraint_key: "req.ac_01.dc_link_min_voltage" } }]);
    const rows = within(screen.getByRole("table", { name: "Allocations" })).getAllByRole("row");
    expect(rows[1]!.textContent).toContain("FIXTURE: deliver 400 V line-to-line");
    expect(rows[1]!.textContent).toContain("sys/inverter[1], port AC_OUT");
    expect(rows[1]!.textContent).toContain("input of rule TC-05");
    expect(rows[1]!.textContent).toContain("Blocks the freeze: rule TC-05 changed since the allocation");
    expect(rows[1]!.textContent).toContain("Note: unit converted");
    expect(rows[2]!.textContent).toContain("must be at least that limit (HARD)");
    expect(rows[2]!.textContent).toContain("req.ac_01.dc_link_min_voltage");
    expect(screen.queryByRole("form", { name: "Allocate a requirement" })).toBeNull();            // frozen: read-only
    expect(screen.queryByText("Remove")).toBeNull();
  });

  it("DIRECT: offers the stage's own places and the quantities defined for them, and sends exactly what was chosen", async () => {
    serve({ ...routes, [`POST /revisions/${RID}/allocations`]: [201, ALLOC, { ETag: '"rev-5"' }] });
    view();
    const form = screen.getByRole("form", { name: "Allocate a requirement" });
    await choose(form, /^Requirement/, "REQ-AC-01");
    await choose(form, /^How it is used/, "DIRECT");
    await choose(form, /^Stage/, STAGE);
    fireEvent.change(within(form).getByLabelText(/Rule of the stage's topology/), { target: { value: "TC-05" } });
    const where = within(form).getByLabelText("Where the requirement applies") as HTMLSelectElement;
    expect(Array.from(where.options).map((o) => o.value)).toEqual(["", "self", "self:AC_OUT", "self:DC_IN"]);   // not the inner leg port
    fireEvent.change(where, { target: { value: "self:AC_OUT" } });
    const what = within(form).getByLabelText("Rule input the requirement gives") as HTMLSelectElement;
    await waitFor(() => expect(Array.from(what.options).map((o) => o.value)).toEqual(["", "port.ac_3ph.v_ll_rms_required"]));
    fireEvent.change(what, { target: { value: "port.ac_3ph.v_ll_rms_required" } });
    fireEvent.submit(form);
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    expect(bodyOf(sent("POST")[0]!)).toEqual({ requirement: "REQ-AC-01", kind: "DIRECT", stage_path: STAGE, constraint_key: "TC-05",
      input_definition: "port.ac_3ph.v_ll_rms_required", input_bind: "self:AC_OUT" });
    expect(header(sent("POST")[0]!, "If-Match")).toBe('"rev-4"');
  });

  it("DERIVED: offers the inputs of the resolved method and sends the check as chosen (no default comparator or severity)", async () => {
    serve({ ...routes, [`POST /revisions/${RID}/allocations`]: [201, ALLOC, { ETag: '"rev-5"' }] });
    view();
    const form = screen.getByRole("form", { name: "Allocate a requirement" });
    await choose(form, /^Requirement/, "REQ-AC-01");
    await choose(form, /^How it is used/, "DERIVED");
    await choose(form, /^Stage/, STAGE);
    await choose(form, /^Analysis whose method/, "DC_LINK_MIN_VOLTAGE");
    await choose(form, /^Method input the requirement gives/, "port.ac_3ph.v_ll_rms_required@self:AC_OUT");
    expect((within(form).getByLabelText(/^The checked quantity must be/) as HTMLSelectElement).value).toBe("");
    expect((within(form).getByLabelText(/^If it does not hold/) as HTMLSelectElement).value).toBe("");
    await choose(form, "Where the checked quantity is", "self:DC_IN");
    await choose(form, /^Quantity that is checked/, "port.dc_bus.v_dc_lo");
    await choose(form, /^The checked quantity must be/, "GE");
    await choose(form, /^If it does not hold/, "HARD");
    fireEvent.submit(form);
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    expect(bodyOf(sent("POST")[0]!)).toEqual({ requirement: "REQ-AC-01", kind: "DERIVED", stage_path: STAGE, analysis_key: "DC_LINK_MIN_VOLTAGE",
      input_definition: "port.ac_3ph.v_ll_rms_required", input_bind: "self:AC_OUT", checked_definition: "port.dc_bus.v_dc_lo",
      checked_bind: "self:DC_IN", comparator: "GE", severity: "HARD" });
  });

  it("says when the analysis has no resolved method yet", async () => {
    serve(routes);
    view(rev(), [], [{ ...ANALYSIS, requested: false, resolution: null }]);
    const form = screen.getByRole("form", { name: "Allocate a requirement" });
    await choose(form, /^How it is used/, "DERIVED");
    await choose(form, /^Stage/, STAGE);
    await choose(form, /^Analysis whose method/, "DC_LINK_MIN_VOLTAGE");
    expect(within(form).getByText(/This analysis has no resolved method yet/)).toBeTruthy();
  });

  it("shows PEEP's refusal: code, plain text and the details it names", async () => {
    serve({ ...routes, [`POST /revisions/${RID}/allocations`]: [409, { code: "REQUIREMENT_CONFLICT", status: 409, user_message: "Two requirements conflict",
      detail: "port.ac_3ph.v_ll_rms_required at sys/inverter[1] (self:AC_OUT) is already given by REQ-AC-00; resolve which requirement applies",
      details: { input: "port.ac_3ph.v_ll_rms_required@self:AC_OUT", requirements: ["REQ-AC-00", "REQ-AC-01"] } }] });
    view();
    const form = screen.getByRole("form", { name: "Allocate a requirement" });
    await choose(form, /^Requirement/, "REQ-AC-01");
    await choose(form, /^How it is used/, "DIRECT");
    await choose(form, /^Stage/, STAGE);
    fireEvent.change(within(form).getByLabelText(/Rule of the stage's topology/), { target: { value: "TC-05" } });
    await choose(form, "Where the requirement applies", "self:AC_OUT");
    await choose(form, "Rule input the requirement gives", "port.ac_3ph.v_ll_rms_required");
    fireEvent.submit(form);
    const alert = await within(form).findByRole("alert");
    expect(alert.textContent).toContain("PEEP refused this allocation.");
    expect(alert.textContent).toContain("REQUIREMENT_CONFLICT");
    expect(alert.textContent).toContain("Two requirements conflict");
    expect(alert.textContent).toContain("is already given by REQ-AC-00");
    expect(alert.textContent).toContain("REQ-AC-00");
    expect(alert.textContent).toContain("Requirements:");
  });

  it("removes an allocation with If-Match", async () => {
    serve({ ...routes, [`DELETE /revisions/${RID}/allocations/${ALLOC.id}`]: [204, null, { ETag: '"rev-5"' }] });
    view(rev(), [ALLOC]);
    fireEvent.click(screen.getByRole("button", { name: /Remove the allocation of REQ-AC-01/ }));
    await waitFor(() => expect(sent("DELETE")).toHaveLength(1));
    expect(header(sent("DELETE")[0]!, "If-Match")).toBe('"rev-4"');
  });
});

// ------------------------------------------------------------------ 3. analysis plan
describe("analysis plan screen", () => {
  const OTHER: Analysis = { ...ANALYSIS, analysis: "LOSS_ESTIMATE", binding_key: `${STAGE}::LOSS_ESTIMATE`, requested: false, resolution: null,
    candidates: [{ method: "loss.a" }, { method: "loss.b" }] };
  const view = (r = rev(), analyses = [ANALYSIS, OTHER]) => render(<Plan rev={r} w={w} analyses={loaded(analyses)} allocs={loaded([
    { ...ALLOC, kind: "DERIVED", constraint_key: null, analysis_key: "DC_LINK_MIN_VOLTAGE" }])} />);

  it("shows the resolved method with version, how it was chosen, fidelity, DRAFT and FIXTURE", async () => {
    serve({ "/methods": [200, page([METHOD])] });
    view();
    const row = (await screen.findByText("Fidelity L1", { exact: false })).closest("tr")!;
    expect(row.textContent).toContain("dc.min_voltage_2l@1.0.0");
    expect(row.textContent).toContain("Chosen: fixed by the topology");
    expect(row.textContent).toContain("status DRAFT");
    expect(row.textContent).toContain("FIXTURE");
    expect(row.textContent).toContain("from methods.modulation@1.0.0");
    expect(row.textContent).toContain("requirement REQ-AC-01");                      // which allocation uses the analysis
    const other = screen.getByText("LOSS_ESTIMATE").closest("tr")!;
    expect(other.textContent).toContain("not in the plan");
    expect(other.textContent).toContain("The topology names: loss.a, loss.b");
  });

  it("a method PEEP no longer lists is said so; fidelity and status are not made up", async () => {
    serve({ "/methods": [200, page([])] });
    view();
    expect(await screen.findByText(/Not in the method list PEEP gives now/)).toBeTruthy();
    expect(screen.queryByText(/Fidelity/)).toBeNull();
  });

  it("adding to the plan sends the whole plan with If-Match; removing leaves the other entries", async () => {
    serve({ "/methods": [200, page([METHOD])], [`PUT /revisions/${RID}/analyses`]: [200, { items: [] }, { ETag: '"rev-5"' }] });
    view();
    fireEvent.click(screen.getByRole("button", { name: `Add to the plan: LOSS_ESTIMATE at ${STAGE}` }));
    await waitFor(() => expect(sent("PUT")).toHaveLength(1));
    expect(bodyOf(sent("PUT")[0]!)).toEqual({ analyses: [{ stage_path: STAGE, analysis: "DC_LINK_MIN_VOLTAGE" }, { stage_path: STAGE, analysis: "LOSS_ESTIMATE" }] });
    expect(header(sent("PUT")[0]!, "If-Match")).toBe('"rev-4"');
    fireEvent.click(screen.getByRole("button", { name: `Remove from the plan: DC_LINK_MIN_VOLTAGE at ${STAGE}` }));
    await waitFor(() => expect(sent("PUT")).toHaveLength(2));
    expect(bodyOf(sent("PUT")[1]!)).toEqual({ analyses: [] });
  });

  it("when several methods fit, the engineer selects one from the candidates PEEP names", async () => {
    let n = 0;
    serve({ "/methods": [200, page([METHOD, { ...METHOD, method: "loss.a", version: "1.0.0", fidelity: "L2", status: "PUBLISHED", fixture: false }])],
      [`POST /revisions/${RID}/analyses:resolve`]: () => (n++ === 0
        ? [409, { code: "METHOD_BINDING_UNRESOLVED", status: 409, detail: `${STAGE}::LOSS_ESTIMATE has 2 candidates; select one`,
          details: { binding_key: `${STAGE}::LOSS_ESTIMATE`, candidates: ["loss.a@1.0.0", "loss.b@2.1.0"] } }]
        : [200, { ...OTHER, requested: true }, { ETag: '"rev-5"' }]) });
    view(rev(), [{ ...OTHER, requested: true }]);
    fireEvent.click(screen.getByRole("button", { name: `Resolve the method: LOSS_ESTIMATE at ${STAGE}` }));
    const select = await screen.findByLabelText(`Method for LOSS_ESTIMATE at ${STAGE}`) as HTMLSelectElement;
    expect(Array.from(select.options).map((o) => o.textContent)).toEqual(["choose…", "loss.a@1.0.0 (fidelity L2, PUBLISHED)", "loss.b@2.1.0"]);
    expect(select.value).toBe("");                                                    // nothing preselected
    expect((screen.getByText("Use this method") as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByRole("alert")).toBeNull();                                  // a choice to make, not an error
    fireEvent.change(select, { target: { value: "loss.b@2.1.0" } });
    fireEvent.click(screen.getByText("Use this method"));
    await waitFor(() => expect(sent("POST")).toHaveLength(2));
    expect(bodyOf(sent("POST")[0]!)).toEqual({ stage_path: STAGE, analysis: "LOSS_ESTIMATE" });
    expect(bodyOf(sent("POST")[1]!)).toEqual({ stage_path: STAGE, analysis: "LOSS_ESTIMATE", method: "loss.b@2.1.0" });
  });

  it("no method fits: PEEP's refusal is shown with its code", async () => {
    serve({ "/methods": [200, page([])], [`POST /revisions/${RID}/analyses:resolve`]: [409, { code: "METHOD_BINDING_UNRESOLVED", status: 409,
      detail: `no method answers ${STAGE}::LOSS_ESTIMATE`, details: { binding_key: `${STAGE}::LOSS_ESTIMATE`, candidates: [] } }] });
    view(rev(), [{ ...OTHER, requested: true }]);
    expect(screen.getByText("not resolved")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: `Resolve the method: LOSS_ESTIMATE at ${STAGE}` }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("METHOD_BINDING_UNRESOLVED");
    expect(alert.textContent).toContain("no method answers");
  });

  it("is read-only when the design is not in draft", async () => {
    serve({ "/methods": [200, page([METHOD])] });
    view(rev({ state: "FROZEN" }));
    await screen.findByText("Fidelity L1", { exact: false });
    expect(screen.queryByRole("button")).toBeNull();
  });
});

// ------------------------------------------------------------------ 4. operating points
describe("operating points screen", () => {
  const par = (context: string, value: unknown, status = "SPECIFIED") => ({ id: context, path: `${STAGE}:DC_IN`, bindable_kind: "PORT_INSTANCE",
    definition: "port.dc_bus.v_dc_lo", definition_version: "1.1.0", context, behaviour: "INPUT", configurability: "ENTERED", lock_stage: "NONE",
    status, provenance: "USER_ENTRY", source_ref: null, fixed_level: null, missing_data_reason: null, override_reason: null, value });
  const CTXS = [ctx("DESIGN_WIDE", "DESIGN_WIDE"), ctx("ENV-RUN/OP1", "OPERATING_POINT", "ENV-RUN"), ctx("ENV-RUN/OP2", "OPERATING_POINT", "ENV-RUN"),
    { ...ctx("ENV-RUN/OP3", "OPERATING_POINT", "ENV-RUN"), variables: { t_amb: "UNKNOWN", f_out: 50 } }];

  it("lists the points and the values per point: a value, UNKNOWN, or not entered (three different things)", async () => {
    serve({ [`/revisions/${RID}/parameters`]: [200, page([par("ENV-RUN/OP1", { form: "SCALAR", value: 700, unit: "V" }),
      par("ENV-RUN/OP2", null, "UNKNOWN"), par("DESIGN_WIDE", { form: "SCALAR", value: 1, unit: "V" })])] });
    render(<OperatingPoints rev={rev({ state: "IN_REVIEW" })} w={w} contexts={loaded(CTXS)} />);
    const points = screen.getByRole("table", { name: "Operating points" });
    expect(within(points).getAllByRole("row")).toHaveLength(4);
    expect(points.textContent).toContain("t_amb: UNKNOWN");
    expect(points.textContent).toContain("f_out: 50");
    const cells = within(await screen.findByRole("table", { name: "Values per operating point" })).getAllByRole("row")[1]!.querySelectorAll("td");
    expect(cells[2]!.textContent).toBe("700 VSPECIFIED");
    expect(cells[3]!.textContent).toBe("UNKNOWNUNKNOWN");                             // value UNKNOWN, status UNKNOWN: never a number
    expect(cells[4]!.textContent).toBe("not entered");
    expect(screen.queryByRole("form", { name: "New operating points" })).toBeNull();   // not in draft: read-only
  });

  it("creates the points as one envelope, with no operating variable and no value made up", async () => {
    serve({ [`/revisions/${RID}/parameters`]: [200, page([])], [`POST /revisions/${RID}/envelopes`]: [201, { contexts: [] }, { ETag: '"rev-5"' }] });
    render(<OperatingPoints rev={rev()} w={w} contexts={loaded([ctx("ENV-OLD/OP1", "OPERATING_POINT", "ENV-OLD")])} />);
    const form = screen.getByRole("form", { name: "New operating points" });
    fireEvent.change(within(form).getByLabelText("Envelope name"), { target: { value: "ENV-RUN" } });
    fireEvent.change(within(form).getByLabelText(/Operating point names/), { target: { value: "OP1, op2" } });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert").textContent).toContain('"op2" is not a valid point name');
    fireEvent.change(within(form).getByLabelText("Envelope name"), { target: { value: "ENV-OLD" } });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert").textContent).toContain("An envelope named ENV-OLD already exists in this design.");
    fireEvent.change(within(form).getByLabelText("Envelope name"), { target: { value: "env run" } });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert").textContent).toContain("The envelope name starts with a capital letter");
    expect(sent("POST")).toHaveLength(0);                                             // none of these reaches PEEP (it would answer 500)
    fireEvent.change(within(form).getByLabelText("Envelope name"), { target: { value: "ENV-RUN" } });
    fireEvent.change(within(form).getByLabelText(/Operating point names/), { target: { value: "OP1, OP2" } });
    fireEvent.submit(form);
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    expect(bodyOf(sent("POST")[0]!)).toEqual({ key: "ENV-RUN", variables: {}, named_points: { OP1: {}, OP2: {} } });
    expect(header(sent("POST")[0]!, "If-Match")).toBe('"rev-4"');
  });

  it("shows PEEP's refusal when the envelope cannot be created", async () => {
    serve({ [`/revisions/${RID}/parameters`]: [200, page([])], [`POST /revisions/${RID}/envelopes`]: [409, { code: "RESOURCE_EXISTS", status: 409,
      detail: "envelope ENV-RUN already exists" }] });
    render(<OperatingPoints rev={rev()} w={w} contexts={loaded([])} />);
    const form = screen.getByRole("form", { name: "New operating points" });
    fireEvent.change(within(form).getByLabelText("Envelope name"), { target: { value: "ENV-RUN" } });
    fireEvent.change(within(form).getByLabelText(/Operating point names/), { target: { value: "OP1" } });
    fireEvent.submit(form);
    const alert = await within(form).findByRole("alert");
    expect(alert.textContent).toContain("RESOURCE_EXISTS");
    expect(alert.textContent).toContain("envelope ENV-RUN already exists");
  });
});

// ------------------------------------------------------------------ 5. run
describe("run screen", () => {
  const view = (o: { r?: Revision; run?: Run | null; version?: number | null; error?: Error; onRun?: (x: unknown) => void; freeze?: unknown } = {}) => {
    const run = o.run === undefined ? RUN_OK : o.run;
    return render(<RunPanel rev={o.r ?? rev()} remembered={run || o.error ? { id: RUN, version: o.version === undefined ? 4 : o.version } : null}
      run={o.error ? failedLoad(o.error) : loaded(run)} onRun={o.onRun ?? (() => {})} freeze={o.freeze as never} />);
  };

  it("starts a run with an Idempotency-Key and no If-Match, and hands the run to the page", async () => {
    serve({ [`POST /revisions/${RID}/runs`]: [201, RUN_OK] });
    const onRun = vi.fn();
    view({ run: null, onRun });
    expect(screen.getByText(/No run is known to this page/)).toBeTruthy();
    fireEvent.click(screen.getByText("Start a calculation run"));
    await waitFor(() => expect(onRun).toHaveBeenCalledWith({ id: RUN, version: 4 }));
    expect(header(sent("POST")[0]!, "Idempotency-Key")).toMatch(/^[0-9a-f-]{36}$/);
    expect(header(sent("POST")[0]!, "If-Match")).toBeUndefined();
    expect(sent("POST")[0]!.init.body).toBeUndefined();
  });

  it("after a lost answer the retry carries the same key; after PEEP's answer the next run gets a new key", async () => {
    const routes: Record<string, Hit | "network"> = { [`POST /revisions/${RID}/runs`]: "network" };
    serve(routes);
    view({ run: null });
    fireEvent.click(screen.getByText("Start a calculation run"));
    expect((await screen.findByRole("alert")).textContent).toContain("The run was not started.");
    routes[`POST /revisions/${RID}/runs`] = [201, RUN_OK];
    fireEvent.click(screen.getByText("Start a calculation run"));
    await waitFor(() => expect(sent("POST")).toHaveLength(2));
    fireEvent.click(screen.getByText("Start a calculation run"));
    await waitFor(() => expect(sent("POST")).toHaveLength(3));
    const keys = sent("POST").map((c) => header(c, "Idempotency-Key"));
    expect(keys[1]).toBe(keys[0]);
    expect(keys[2]).not.toBe(keys[0]);
  });

  it("shows PEEP's refusal to run (code and text); a frozen design offers no run", async () => {
    serve({ [`POST /revisions/${RID}/runs`]: [409, { code: "REVISION_FROZEN", status: 409, detail: "revision is FROZEN; no new run" }] });
    view({ run: null });
    fireEvent.click(screen.getByText("Start a calculation run"));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("REVISION_FROZEN");
    expect(alert.textContent).toContain("revision is FROZEN; no new run");
    cleanup();
    view({ r: rev({ state: "FROZEN" }), run: null });
    expect((screen.getByText("Start a calculation run") as HTMLButtonElement).disabled).toBe(true);
  });

  it("shows status, assessment with counts, method outputs per operating point with units, and rule results with margin and governing point", async () => {
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    view();
    expect(screen.getByRole("status", { name: "Assessment" }).textContent).toContain("Assessment: FEASIBLE");
    expect(screen.getByRole("status", { name: "Assessment" }).textContent).toContain("PASS 1");
    expect(screen.getByLabelText("Run").textContent).toContain("Completed");
    const outs = within(await screen.findByRole("table", { name: "Method outputs" })).getAllByRole("row");
    expect(outs).toHaveLength(3);
    expect(outs[1]!.textContent).toContain("ENV-RUN/OP1");
    expect(outs[1]!.textContent).toContain("616.244 V");                              // shortened for reading…
    expect(within(outs[1]!).getByTitle("616.2443210987")).toBeTruthy();               // …the value PEEP gave is the tooltip
    expect(outs[1]!.textContent).toContain("OK");
    expect(outs[1]!.textContent).toContain("dc.min_voltage_2l@1.0.0");
    const rule = within(screen.getByRole("table", { name: "Rule results" })).getAllByRole("row")[1]!;
    expect(rule.textContent).toContain("TC-05");
    expect(rule.textContent).toContain("HARD");
    expect(rule.textContent).toContain("PASS");
    expect(rule.textContent).toContain("23.8694 V");
    expect(rule.textContent).toContain("relative 0.054775");
    expect(rule.textContent).toContain("governing: ENV-RUN/OP2");
    expect(rule.textContent).toContain("requirement REQ-AC-01");                     // how the rule relates to the requirement
    expect(rule.textContent).toContain("parameter value");
    expect(rule.textContent).toContain("Calculation steps (2)");
  });

  it("an unknown output is UNKNOWN, a range violation is shown with its status, never blank and never a number", async () => {
    serve({ [`/runs/${RUN}/results`]: [200, { run_id: RUN, method_outputs: [out("ENV-RUN/OP1", null, "UNKNOWN_INPUT"),
      out("ENV-RUN/OP2", null, "PARAM_RANGE_VIOLATION"), { ...out("ENV-RUN/OP3", null, "OK"), status: null }],
      results: [result({ result: "UNKNOWN", code: "UNKNOWN_INPUT", margin: null, margin_unit: null, relative_margin: null, governing_context_key: null,
        explanation: {} }), result({ id: "x", result: null, margin: null, explanation: null })] }] });
    view({ run: { ...RUN_OK, status: "COMPLETED_WITH_FINDINGS", assessment: "INCOMPLETE", assessment_reasons: ["UNKNOWN UNKNOWN_INPUT: TC-05 at sys/inverter[1]"],
      findings: ["sys/inverter[1]::DC_LINK_MIN_VOLTAGE: v_ll_req is UNKNOWN in ENV-RUN/OP1"], counts: { PASS: 0, UNKNOWN: 1 } } });
    const outs = within(await screen.findByRole("table", { name: "Method outputs" })).getAllByRole("row");
    const cell = (row: HTMLElement, i: number) => row.querySelectorAll("td")[i]!.textContent;
    expect(cell(outs[1]!, 2)).toBe("UNKNOWN");
    expect(cell(outs[1]!, 3)).toBe("UNKNOWN_INPUT");
    expect(cell(outs[2]!, 2)).toBe("no value");
    expect(cell(outs[2]!, 3)).toBe("PARAM_RANGE_VIOLATION");
    expect(cell(outs[3]!, 2)).toBe("UNKNOWN");                                        // no status given: UNKNOWN, not blank
    expect(cell(outs[3]!, 3)).toBe("UNKNOWN");
    for (const row of outs.slice(1)) expect(cell(row, 2)).not.toMatch(/\d/);
    const rules = within(screen.getByRole("table", { name: "Rule results" })).getAllByRole("row");
    expect(cell(rules[1]!, 2)).toBe("UNKNOWNUNKNOWN_INPUT");
    expect(cell(rules[1]!, 3)).toBe("no margin");
    expect(cell(rules[1]!, 4)).toBe("no explanation given");
    expect(cell(rules[2]!, 2)).toBe("UNKNOWN");                                       // no result given: UNKNOWN, not blank
    const a = screen.getByRole("status", { name: "Assessment" });
    expect(a.textContent).toContain("Assessment: INCOMPLETE");
    expect(a.textContent).toContain("UNKNOWN UNKNOWN_INPUT: TC-05 at sys/inverter[1]");
    expect(screen.getByRole("status", { name: "Run findings" }).textContent).toContain("v_ll_req is UNKNOWN in ENV-RUN/OP1");
    expect(screen.getByLabelText("Run").textContent).toContain("Completed with findings");
  });

  it("an INFEASIBLE assessment shows its reasons; a FAILED run has no assessment and says so", async () => {
    serve({ [`/runs/${RUN}/results`]: [200, { run_id: RUN, method_outputs: [], results: [] }] });
    view({ run: { ...RUN_OK, assessment: "INFEASIBLE", assessment_reasons: ["HARD FAIL: TC-05 at sys/inverter[1]"] } });
    expect(screen.getByRole("status", { name: "Assessment" }).textContent).toContain("Assessment: INFEASIBLE");
    expect(screen.getByRole("status", { name: "Assessment" }).textContent).toContain("HARD FAIL: TC-05 at sys/inverter[1]");
    cleanup();
    view({ run: { ...RUN_OK, status: "FAILED", assessment: null, output_hash: null, counts: {}, findings: ["FAILED: kernel hash mismatch"] } });
    expect(screen.getByRole("status", { name: "Assessment" }).textContent).toContain("none (PEEP gave no assessment for this run)");
    expect(screen.getByRole("status", { name: "Run findings" }).textContent).toContain("FAILED: kernel hash mismatch");
    expect(await screen.findByText(/The run stored no method output/)).toBeTruthy();
    expect(screen.getByText(/No rule was checked in this run/)).toBeTruthy();
  });

  it("shows fields the page does not know: a coverage note, unevaluated rules, new columns (no rework when the API adds them)", async () => {
    serve({ [`/runs/${RUN}/results`]: [200, { run_id: RUN, method_outputs: [{ ...out("ENV-RUN/OP1", 600, "OK"), validity_note: "inside the domain" }],
      results: [result({ evaluated_by: "evaluator 1.1" })], coverage_statement: "the verdict covers allocated rules only" }] });
    view({ run: { ...RUN_OK, assessment: { assessment: "INCOMPLETE", reasons: ["2 rules of the topology were not evaluated"],
      covers: "allocated rules only", unevaluated_rules: ["TC-01", "TC-02"] }, assessment_coverage: "covers allocated rules only",
      unevaluated_rules: [{ constraint_key: "TC-01", stage_path: STAGE }] } });
    const a = screen.getByRole("status", { name: "Assessment" });
    expect(a.textContent).toContain("Assessment: INCOMPLETE");
    expect(a.textContent).toContain("2 rules of the topology were not evaluated");
    expect(a.textContent).toContain("Covers: allocated rules only");
    expect(a.textContent).toContain("Unevaluated rules:");
    expect(a.textContent).toContain("TC-02");
    expect(a.textContent).toContain("Assessment coverage: covers allocated rules only");
    expect(a.textContent).toContain('{"constraint_key":"TC-01","stage_path":"sys/inverter[1]"}');
    const outs = await screen.findByRole("table", { name: "Method outputs" });
    expect(outs.textContent).toContain("Validity note");
    expect(outs.textContent).toContain("inside the domain");
    expect(screen.getByRole("table", { name: "Rule results" }).textContent).toContain("evaluator 1.1");
    expect(screen.getByText(/Coverage statement:/).parentElement!.textContent).toContain("the verdict covers allocated rules only");
  });

  it("draft: says whether the design's version moved since the run; never calls a run current on its own word", () => {
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    view({ version: 4 });
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Design unchanged since this run (design version 4)");
    cleanup();
    view({ version: 2 });
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("The design was edited after this run (version 2 then, 4 now)");
    cleanup();
    view({ version: null });                                                          // a run this page did not start
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Not known");
  });

  it("in review: current or stale is PEEP's check P7, shown with its findings", async () => {
    const check = (passed: boolean, findings: string[]) => ({ revision_id: RID, passed: false, preconditions: [{ precondition: "P7", passed, findings }] });
    const routes: Record<string, Hit> = { [`/runs/${RUN}/results`]: [200, RESULTS], [`/revisions/${RID}/release-check`]: [200, check(true, [`run ${RUN} is current`])] };
    serve(routes);
    view({ r: rev({ state: "IN_REVIEW" }) });
    await waitFor(() => expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Current: PEEP check P7"));
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain(`run ${RUN} is current`);
    cleanup();
    routes[`/revisions/${RID}/release-check`] = [200, check(false, [`STALE: input inv.vsi2l.stage.headroom@${STAGE} (DESIGN_WIDE) changed since run ${RUN}`])];
    view({ r: rev({ state: "IN_REVIEW", version: 5 }) });
    await waitFor(() => expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Not current (stale or missing)"));
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("headroom");
    cleanup();
    routes[`/revisions/${RID}/release-check`] = [200, check(true, ["run 99999999-9999-4999-8999-999999999999 is current"])];
    view({ r: rev({ state: "IN_REVIEW", version: 6 }) });
    await waitFor(() => expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Another run is the design's latest run"));
  });

  it("frozen: shows what the freeze recorded about this run, or says that PEEP does not offer it afterwards", () => {
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    view({ r: rev({ state: "FROZEN" }), freeze: { run_id: RUN, run_current: false } });
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("STALE at the freeze");
    cleanup();
    view({ r: rev({ state: "FROZEN" }) });
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("part of the freeze result");
  });

  it("a run of another design is never shown under this design", () => {
    serve({});
    view({ run: { ...RUN_OK, revision_id: "99999999-9999-4999-8999-999999999999" } });
    expect(screen.getByRole("alert").textContent).toContain("belongs to another design");
    expect(screen.queryByRole("status", { name: "Assessment" })).toBeNull();
    expect(calls).toHaveLength(0);                                                    // its results are not even read
  });

  it("a run that cannot be read shows PEEP's answer; opening a run needs a full reference", async () => {
    serve({});
    const { ApiError } = await import("./api");
    const onRun = vi.fn();
    view({ error: new ApiError({ status: 500, code: "INTERNAL_ERROR", detail: "database unavailable" }), onRun });
    expect(screen.getByRole("alert").textContent).toContain("INTERNAL_ERROR");
    expect(screen.getByRole("alert").textContent).toContain("database unavailable");
    const form = screen.getByRole("form", { name: "Open a run" });
    fireEvent.change(within(form).getByRole("textbox"), { target: { value: "not-a-run" } });
    expect((within(form).getByText("Open") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(within(form).getByRole("textbox"), { target: { value: RUN } });
    fireEvent.submit(form);
    expect(onRun).toHaveBeenCalledWith({ id: RUN, version: null });
  });
});

// ------------------------------------------------------------------ 6. evidence
describe("evidence screen", () => {
  const EV: Evidence = { id: RID, run_id: RUN, evidence_type: "CALCULATION", fidelity: "L1", status: "REVIEW_REQUIRED", artifact_id: RID,
    sha256: "a".repeat(64), size_bytes: 3278, media_type: "application/json", document: { output_hash: "o", outputs: { assessment: { assessment: "FEASIBLE" } } },
    retention: "kept with the design" };

  it("shows the artefact's hash and size as PEEP gives them, further fields generically, and the document on request", () => {
    render(<EvidencePanel runId={RUN} evidence={loaded(EV)} />);
    const facts = screen.getByLabelText("Evidence").textContent!;
    expect(facts).toContain("CALCULATION");
    expect(facts).toContain("L1");
    expect(facts).toContain("REVIEW_REQUIRED");
    expect(facts).toContain("a".repeat(64));
    expect(facts).toContain("3278 bytes");
    expect(screen.getByText(/Retention:/).parentElement!.textContent).toContain("kept with the design");
    expect(screen.queryByLabelText("Evidence document")).toBeNull();
    fireEvent.click(screen.getByText("View the document"));
    expect(screen.getByLabelText("Evidence document").textContent).toContain('"output_hash": "o"');
    expect(screen.getByText(/a hash taken of the downloaded file will differ/)).toBeTruthy();
  });

  it("downloads the document as a file named after the run, without another request", async () => {
    serve({});
    const blobs: Blob[] = [];
    const u = URL as unknown as Record<string, unknown>;                              // jsdom has no object URLs
    u.createObjectURL = (b: Blob) => { blobs.push(b); return "blob:x"; };
    u.revokeObjectURL = () => {};
    let name = "";
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) { name = this.download; });
    try {
      render(<EvidencePanel runId={RUN} evidence={loaded(EV)} />);
      fireEvent.click(screen.getByText("Download the document"));
      expect(click).toHaveBeenCalledTimes(1);
      expect(name).toBe(`peep-evidence-${RUN}.json`);
      const text = await new Promise<string>((done) => { const r = new FileReader(); r.onload = () => done(r.result as string); r.readAsText(blobs[0]!); });
      expect(JSON.parse(text)).toEqual(EV.document);
      expect(calls).toHaveLength(0);
    } finally {
      click.mockRestore();
      delete u.createObjectURL;
      delete u.revokeObjectURL;
    }
  });

  it("missing fields are UNKNOWN; a run without evidence and a hash mismatch are said plainly", async () => {
    const { ApiError } = await import("./api");
    render(<EvidencePanel runId={RUN} evidence={loaded({ document: {} })} />);
    expect(within(screen.getByLabelText("Evidence")).getAllByText("UNKNOWN")).toHaveLength(7);
    cleanup();
    render(<EvidencePanel runId={RUN} evidence={failedLoad(new ApiError({ status: 404, code: "RESOURCE_NOT_FOUND", detail: `run ${RUN} has no evidence (it FAILED)` }))} />);
    expect(screen.getByRole("status").textContent).toContain("This run has no evidence.");
    expect(screen.getByRole("status").textContent).toContain("it FAILED");
    cleanup();
    render(<EvidencePanel runId={RUN} evidence={failedLoad(new ApiError({ status: 409, code: "ARTIFACT_HASH_MISMATCH", detail: "artefact content does not match its hash" }))} />);
    expect(screen.getByRole("alert").textContent).toContain("ARTIFACT_HASH_MISMATCH");
    expect(screen.queryByText("View the document")).toBeNull();
    cleanup();
    render(<EvidencePanel runId={null} evidence={loaded(null)} />);
    expect(screen.getByText(/No run is shown yet/)).toBeTruthy();
  });
});

// ------------------------------------------------------------------ 7. release check and the links to the run
describe("freeze, release check and replay link to the run", () => {
  it("the freeze result names the design's latest run, says current or STALE, and opens it", async () => {
    serve({ [`POST /revisions/${RID}:freeze`]: [200, { revision_id: RID, freeze_class: "WORKING", passed: true, content_hash: "c", lockfile_hash: "l",
      preconditions: [{ precondition: "P7", passed: false, findings: ["STALE: plan changed"] }], assessment: "UNKNOWN", assessment_basis: "the latest run is stale",
      run_id: RUN, run_current: false }, { ETag: '"rev-5"' }] });
    const onOpenRun = vi.fn();
    const onFreeze = vi.fn();
    render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} onOpenRun={onOpenRun} onFreeze={onFreeze} />);
    fireEvent.click(screen.getByText("Freeze (WORKING)"));
    const line = await screen.findByLabelText("Run at the freeze");
    expect(line.textContent).toContain("22222222, STALE; recorded assessment UNKNOWN (the latest run is stale)");
    fireEvent.click(within(line).getByText("Open the run"));
    expect(onOpenRun).toHaveBeenCalledWith(RUN);
    expect(onFreeze).toHaveBeenCalledWith(expect.objectContaining({ run_id: RUN, run_current: false }));
  });

  it("a freeze of a design without a run says so", async () => {
    serve({ [`POST /revisions/${RID}:freeze`]: [200, { revision_id: RID, freeze_class: "WORKING", passed: true, content_hash: "c", lockfile_hash: "l",
      preconditions: [], run_id: null, run_current: null }, { ETag: '"rev-5"' }] });
    render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} />);
    fireEvent.click(screen.getByText("Freeze (WORKING)"));
    expect((await screen.findByLabelText("Run at the freeze")).textContent).toContain("none (the design had no run)");
  });

  it("the RELEASE check shows P1 to P9, each met or NOT met with its message", async () => {
    const pre = (i: number, passed: boolean) => ({ precondition: `P${i}`, passed, findings: [`message of P${i}`] });
    serve({ [`GET /revisions/${RID}/release-check`]: [200, { revision_id: RID, passed: false,
      preconditions: [1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => pre(i, i !== 1 && i !== 9)) }] });
    render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} />);
    fireEvent.click(screen.getByText("Check RELEASE conditions"));
    const items = (await screen.findByRole("status", { name: "RELEASE conditions" })).querySelectorAll("ul.conditions > li");
    expect(items).toHaveLength(9);
    items.forEach((li, i) => {
      expect(li.textContent).toContain(`P${i + 1} `);
      expect(li.textContent).toContain(i === 0 || i === 8 ? ": NOT met" : ": met");
      expect(li.textContent).toContain(`message of P${i + 1}`);
    });
  });

  it("each replayed run opens the run screen; a finished replay tells the page", async () => {
    serve({ [`POST /revisions/${RID}:replay`]: [201, { id: RID, revision_id: RID, outcome: "REPRODUCED", lockfile_hash: "l",
      integrity: { lockfile_hash_ok: true, package_hashes_ok: true, structure_hashes_ok: true, content_hash_ok: true, method_hashes_ok: true, mismatches: [] },
      runtime: { pinned: {}, now: {}, differences: [], information: [], note: null },
      runs: [{ run_id: RUN, idempotency_key: "k", result: "REPRODUCED", inputs_from: "frozen content", stored_output_hash: "h", replay_output_hash: "h",
        differences: [], named_by_freeze: true }], created_at: "2026-12-09T01:00:00Z" }] });
    const onOpenRun = vi.fn();
    const onReplayed = vi.fn();
    render(<Replay rev={rev({ state: "FROZEN", freeze_class: "WORKING" })} onOpenRun={onOpenRun} onReplayed={onReplayed} />);
    fireEvent.click(screen.getByText("Replay and verify"));
    fireEvent.click(await screen.findByRole("button", { name: "Open run 22222222" }));
    expect(onOpenRun).toHaveBeenCalledWith(RUN);
    expect(onReplayed).toHaveBeenCalledTimes(1);
  });
});

// ------------------------------------------------------------------ 8. the chain
describe("design chain", () => {
  const none = loaded(null);
  const base = { rev: rev(), reqs: loaded<Requirement[]>([]), allocs: loaded<Allocation[]>([]), analyses: loaded<Analysis[]>([]),
    contexts: loaded<Context[]>([]), runKnown: false, run: loaded<Run | null>(null), evidence: loaded<Evidence | null>(null), replays: none };
  const states = (steps: ReturnType<typeof chainSteps>) => steps.map((s) => `${s.name}=${s.state}`);

  it("an empty design: every step is missing, in the order of the chain", () => {
    const steps = chainSteps(base);
    expect(steps.map((s) => s.name)).toEqual(["Requirements", "Allocations", "Analysis plan", "Operating points", "Run", "Evidence",
      "Freeze and release check", "Replay"]);
    expect(new Set(steps.map((s) => s.state))).toEqual(new Set(["missing"]));
    expect(steps[4]!.detail).toBe("no run known to this page");
    expect(steps[7]!.detail).toBe("after the freeze");
  });

  it("a complete, frozen and replayed design: every step is done, with what PEEP holds", () => {
    const steps = chainSteps({ ...base, rev: rev({ state: "FROZEN", freeze_class: "WORKING" }), reqs: loaded([REQ, REQ_UNKNOWN]), allocs: loaded([ALLOC]),
      analyses: loaded([ANALYSIS]), contexts: loaded([ctx("DESIGN_WIDE", "DESIGN_WIDE"), ctx("ENV-RUN/OP1", "OPERATING_POINT", "ENV-RUN")]),
      runKnown: true, run: loaded<Run | null>(RUN_OK), evidence: loaded<Evidence | null>({ sha256: "x" }), replays: loaded([{ outcome: "REPRODUCED" }]) });
    expect(new Set(steps.map((s) => s.state))).toEqual(new Set(["done"]));
    expect(steps.map((s) => s.detail)).toEqual(["2 requirements, some UNKNOWN", "1 allocation", "1 analysis, resolved", "1 operating point",
      "Completed, FEASIBLE", "stored", "frozen (WORKING)", "1 replay, latest REPRODUCED"]);
  });

  it("steps that need attention: a blocking finding, an unresolved analysis, a failed run, a list that could not be read", () => {
    const steps = chainSteps({ ...base, reqs: failedLoad(new Error("x")), allocs: loaded([{ ...ALLOC, findings: ["f"], blocking: [true] }]),
      analyses: loaded([{ ...ANALYSIS, resolution: null }]), contexts: loaded([ctx("DESIGN_WIDE", "DESIGN_WIDE")]), runKnown: true,
      run: loaded<Run | null>({ ...RUN_OK, status: "FAILED", assessment: null }), evidence: failedLoad(new Error("none")) });
    expect(states(steps).slice(0, 6)).toEqual(["Requirements=attention", "Allocations=attention", "Analysis plan=attention",
      "Operating points=missing", "Run=attention", "Evidence=missing"]);
    expect(steps[0]!.detail).toBe("could not be read");                               // not "none yet": unread is not empty
    expect(steps[1]!.detail).toBe("1 allocation, 1 with a blocking finding");
    expect(steps[2]!.detail).toBe("1 analysis, 1 not resolved");
    expect(steps[5]!.detail).toBe("the run stored none");
  });

  it("each step is a button that names its state and opens its screen", () => {
    const onOpen = vi.fn();
    render(<Chain steps={chainSteps(base)} onOpen={onOpen} />);
    const nav = screen.getByRole("navigation", { name: "Design chain" });
    expect(within(nav).getAllByRole("listitem")).toHaveLength(8);
    fireEvent.click(within(nav).getByRole("button", { name: "3. Analysis plan: missing, no analysis offered" }));
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ tab: "plan", anchor: "plan" }));
  });
});

// ------------------------------------------------------------------ the design page as a whole
describe("design page with the S2 chain", () => {
  const routes = (): Record<string, Hit> => ({
    [`/revisions/${RID}`]: [200, rev()], [`/variants/${RID}`]: [200, { variant_id: RID, product_id: RID, variant_code: "V1" }],
    [`/products/${RID}`]: [200, { product_id: RID, project_id: RID, product_code: "INV", name: "FIXTURE" }],
    [`/revisions/${RID}/elements`]: [200, page(ELEMENTS)], [`/revisions/${RID}/stages`]: [200, page(STAGES)], "/topologies": [200, { ...page([]), system_root_types: [] }],
    [`/revisions/${RID}/requirements`]: [200, page([REQ])], [`/revisions/${RID}/allocations`]: [200, page([ALLOC])],
    [`/revisions/${RID}/analyses`]: [200, page([ANALYSIS])], [`/revisions/${RID}/contexts`]: [200, page([ctx("DESIGN_WIDE", "DESIGN_WIDE")])],
    [`/revisions/${RID}/parameters`]: [200, page([])], [`/revisions/${RID}/parameters?context=DESIGN_WIDE`]: [200, page([])],
    "/parameter-definitions": [200, page(DEFS)], "/methods": [200, page([METHOD])],
    [`POST /revisions/${RID}/runs`]: [201, RUN_OK], [`/runs/${RUN}`]: [200, RUN_OK], [`/runs/${RUN}/results`]: [200, RESULTS],
    [`/runs/${RUN}/evidence`]: [200, { sha256: "a".repeat(64), size_bytes: 10, document: {} }] });
  const count = (path: string) => calls.filter((c) => c.url.replace(/[?&]limit=200/, "") === "/api/v1" + path).length;
  const step = (name: RegExp) => within(screen.getByRole("navigation", { name: "Design chain" })).getByRole("button", { name });

  it("shows the chain with the state of each step, reads each list once, and builds a panel on its first visit only", async () => {
    serve(routes());
    render(<RevisionPage id={RID} />);
    expect(await screen.findByRole("button", { name: "1. Requirements: done, 1 requirement" })).toBeTruthy();
    await waitFor(() => expect(step(/^3\. Analysis plan: done, 1 analysis, resolved/)).toBeTruthy());
    expect(step(/^4\. Operating points: missing, none yet/)).toBeTruthy();
    expect(step(/^5\. Run: missing, no run known to this page/)).toBeTruthy();
    expect(step(/^7\. Freeze and release check: missing, not submitted/)).toBeTruthy();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["1Structure", "2Requirements", "3Allocations", "4Analysis plan",
      "5Parameters and operating points", "6Run and evidence", "7Review and freeze", "8Lockfile"]);
    expect(count(`/revisions/${RID}/elements`)).toBe(1);                              // one read for all panels (PR-UI01B-021)
    expect(count("/methods")).toBe(0);                                                 // the plan panel is not built yet
    expect(count("/parameter-definitions")).toBe(0);
    fireEvent.click(step(/^3\. Analysis plan/));
    expect(await screen.findByRole("table", { name: "Analysis plan" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: /Analysis plan/ }).getAttribute("aria-selected")).toBe("true");
    await waitFor(() => expect(count("/methods")).toBe(1));
    fireEvent.click(screen.getByRole("tab", { name: /Allocations/ }));
    fireEvent.click(screen.getByRole("tab", { name: /Parameters and operating points/ }));
    await screen.findByRole("form", { name: "New operating points" });
    expect(count(`/revisions/${RID}/elements`)).toBe(1);
    expect(count(`/revisions/${RID}/contexts`)).toBe(1);
    expect(count(`/revisions/${RID}/requirements`)).toBe(1);
  });

  it("a started run is kept for this design in the browser and found again after a reload of the page", async () => {
    serve(routes());
    const first = render(<RevisionPage id={RID} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Run and evidence/ }));
    fireEvent.click(await screen.findByText("Start a calculation run"));
    expect((await screen.findByRole("status", { name: "Assessment" })).textContent).toContain("Assessment: FEASIBLE");
    await waitFor(() => expect(step(/^5\. Run: done, Completed, FEASIBLE/)).toBeTruthy());
    await waitFor(() => expect(step(/^6\. Evidence: done, stored/)).toBeTruthy());
    expect(recall(RID)).toEqual({ id: RUN, version: 4 });
    first.unmount();
    render(<RevisionPage id={RID} />);
    await waitFor(() => expect(step(/^5\. Run: done, Completed, FEASIBLE/)).toBeTruthy());
    expect(sent("POST")).toHaveLength(1);                                             // found by reading, not by running again
  });

  it("a remembered run that PEEP does not know is not shown as a run", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: "99999999-9999-4999-8999-999999999999", version: 4 }));
    serve(routes());
    render(<RevisionPage id={RID} />);
    await waitFor(() => expect(step(/^5\. Run: missing, no run known to this page/)).toBeTruthy());
    expect(step(/^6\. Evidence: missing, comes with a run/)).toBeTruthy();
  });

  it("the tabs keep their keyboard handling with the new steps", async () => {
    serve(routes());
    render(<RevisionPage id={RID} />);
    const tabs = await screen.findByRole("tablist", { name: "Design steps" });
    fireEvent.keyDown(tabs, { key: "End" });
    expect(screen.getByRole("tab", { name: /Lockfile/ }).getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(tabs, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: /Structure/ }).getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(tabs, { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: /Requirements/ }).getAttribute("aria-selected")).toBe("true");
    expect(await screen.findByRole("table", { name: "Requirements" })).toBeTruthy();
  });
});

describe("carry-over PR-UI01B-022", () => {
  it("the shortened package label is not clipped a second time by the stylesheet", async () => {
    const { readFileSync } = await import("node:fs");
    const css = readFileSync(process.cwd() + "/src/styles.css", "utf8");                // vitest runs in ui/
    const rule = /\.label-short\s*\{([^}]*)\}/.exec(css);
    expect(rule).not.toBeNull();
    expect(rule![1]).not.toMatch(/text-overflow|max-width|nowrap|overflow:\s*hidden/);
  });
});

describe("refusal texts (sweep: every error box)", () => {
  it("the error box shows PEEP's specific text when the general message lacks the names", async () => {
    const { ApiError } = await import("./api");
    const { ErrorBox } = await import("./common");
    render(<ErrorBox error={new ApiError({ status: 409, code: "RESOURCE_EXISTS", user_message: "A ? with this code already exists",
      detail: "requirement REQ-A already exists in this revision" })} />);
    expect(screen.getByRole("alert").textContent).toContain("RESOURCE_EXISTS");
    expect(screen.getByRole("alert").textContent).toContain("requirement REQ-A already exists in this revision");
    cleanup();
    render(<ErrorBox error={new ApiError({ status: 409, code: "X", detail: "only a detail" })} />);
    expect(screen.getByRole("alert").textContent).toBe("X: only a detail");            // not repeated when it is the message
  });
});
