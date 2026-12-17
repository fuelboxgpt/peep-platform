// UI-02 unit tests: the S2 chain screens against a stubbed fetch. Every panel has its error path and its UNKNOWN path.
// FIXTURE data only: keys and texts are those of the shipped FIXTURE packages or this test's own.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, headline, type Context, type Element, type FreezeResult, type Problem, type ReleaseCheck, type Replay as ReplayReport,
  type Revision } from "./api";
import { ErrorBox, type Loaded } from "./common";
import { Allocations } from "./design/Allocations";
import { Chain, chainSteps } from "./design/Chain";
import { EvidencePanel } from "./design/Evidence";
import { Lifecycle } from "./design/Lifecycle";
import { OperatingPoints } from "./design/OperatingPoints";
import { Plan } from "./design/Plan";
import { Replay } from "./design/Replay";
import { Requirements, toBody } from "./design/Requirements";
import { Milestones } from "./design/Milestones";
import { ownRun, recall, runFit, RunPanel, type Fit } from "./design/Run";
import { extras, isDecimal, quantity, readAssessment, Refusal, show, type Allocation, type Analysis, type Evidence, type Requirement,
  type Run } from "./design/s2";
import { Structure } from "./design/Structure";
import { RevisionPage } from "./pages/Revision";
import { App } from "./App";

const RID = "11111111-1111-4111-8111-111111111111";
const RUN = "22222222-2222-4222-8222-222222222222";
const STAGE = "sys/inverter[1]";
type Call = { url: string; init: RequestInit };

// A refusal exactly as PEEP sends it (src/peep/api/errors.py `problem`): every field of the problem document, with the
// general message rendered from the real catalogue (contracts/errors/error_codes.json) by the catalogue's rule: a
// place that `details` does not fill is sent as "?" (PR-UI02-008). FIXTURE texts only in `detail`.
type Entry = { code: string; http_status: number; meaning: string; retryable: string; user_message: string };
const CATALOGUE = new Map((JSON.parse(readFileSync(process.cwd() + "/../contracts/errors/error_codes.json", "utf8")) as { codes: Entry[] })
  .codes.map((c) => [c.code, c]));
const CID = "44444444-4444-4444-8444-444444444444";
function problem(code: string, detail: string, details: Record<string, unknown> = {}, more: Partial<Problem> = {}): Problem & Record<string, unknown> {
  const e = CATALOGUE.get(code);
  if (!e) throw new Error(`${code} is not in the error catalogue`);
  const values: Record<string, unknown> = { ...details, correlation_id: CID };
  return { type: `urn:peep:error:${code}`, title: e.meaning, status: e.http_status, code, detail, correlation_id: CID, field_errors: [],
    retryable: e.retryable, user_message: e.user_message.replace(/\{([a-z_]+)\}/g, (_, k: string) => String(values[k] ?? "?")),
    ...(Object.keys(details).length ? { details } : {}), ...more };
}
/** [status, body] of a refusal, for `serve`. */
const refuse = (code: string, detail: string, details: Record<string, unknown> = {}, more: Partial<Problem> = {}): Hit => {
  const p = problem(code, detail, details, more);
  return [p.status, p];
};
const apiError = (code: string, detail: string, details: Record<string, unknown> = {}) => new ApiError(problem(code, detail, details));
let calls: Call[] = [];
type Hit = [number, unknown, Record<string, string>?];
function serve(routes: Record<string, Hit | ((init: RequestInit) => Hit) | "network">) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, init });
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    const hit = routes[`${init.method ?? "GET"} ${path}`] ?? routes[path];
    if (hit === "network") throw new TypeError("Failed to fetch");
    if (!hit) return new Response(JSON.stringify(problem("RESOURCE_NOT_FOUND", `no route ${path}`, { kind: "route", id: path })), { status: 404 });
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

const REQ: Requirement = { id: "0e0e0e0e-0e0e-4e0e-8e0e-0e0e0e0e0e01", key: "REQ-AC-01", statement: "FIXTURE: deliver 400 V line-to-line", rationale: null, priority: null,
  acceptance_criterion: null, verification_method: "ANALYSIS", source: "FIXTURE spec §3.1", relation: "MIN", value: 400, lo: null, hi: null,
  unit: "V", unknown_reason: null };
const REQ_UNKNOWN: Requirement = { ...REQ, id: "0e0e0e0e-0e0e-4e0e-8e0e-0e0e0e0e0e02", key: "REQ-TJ-02", statement: "FIXTURE: junction temperature limit", relation: "MAX", value: null,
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
      noUnit: false, unknown: false, unknown_reason: "", rationale: "", priority: "", acceptance_criterion: "" };
    expect(toBody(d, true)).toEqual({ problem: "Enter a decimal number (for example 415, 12.5 or 1e3), or mark the value as not known yet." });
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
    expect(within(form).getByRole("alert").textContent).toContain("Enter a decimal number");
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
    serve({ [`POST /revisions/${RID}/requirements`]: refuse("UNIT_AMBIGUOUS",
      "unit 'volts?' of REQ-AC-01 is not one the unit library reads unambiguously; it is never guessed", { unit: "volts?" }) });
    view(rev(), [], []);
    fireEvent.click(screen.getByText("New requirement"));
    const form = screen.getByRole("form", { name: "New requirement" });
    for (const [label, value] of [[/Short reference/, "REQ-AC-01"], [/What is required/, "s"], [/Source/, "x"], ["How it will be checked", "TEST"],
      ["The value must be", "MAX"]] as const) fireEvent.change(within(form).getByLabelText(label), { target: { value } });
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "5" } });
    fireEvent.change(within(form).getByLabelText("Unit"), { target: { value: "volts?" } });
    fireEvent.submit(form);
    const alert = await within(form).findByRole("alert");
    expect(alert.textContent).toContain("UNIT_AMBIGUOUS: Unit volts? cannot be read unambiguously");   // the filled general message first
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
    expect(header(sent("PUT")[0]!, "If-Match")).toBe('"rev-4"');                       // PR-UI02-007: the edit check on every edit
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
    serve({ ...routes, [`POST /revisions/${RID}/allocations`]: refuse("REQUIREMENT_CONFLICT",
      "port.ac_3ph.v_ll_rms_required at sys/inverter[1] (self:AC_OUT) is already given by REQ-AC-00; resolve which requirement applies",
      { input: "port.ac_3ph.v_ll_rms_required@self:AC_OUT", requirements: ["REQ-AC-00", "REQ-AC-01"] }) });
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
    expect(alert.textContent).toContain("is given by more than one requirement: REQ-AC-00,REQ-AC-01");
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
        ? refuse("METHOD_BINDING_UNRESOLVED", `${STAGE}::LOSS_ESTIMATE has 2 candidates; select one`,
          { binding_key: `${STAGE}::LOSS_ESTIMATE`, candidates: ["loss.a@1.0.0", "loss.b@2.1.0"] })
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
    expect(sent("POST").map((c) => header(c, "If-Match"))).toEqual(['"rev-4"', '"rev-4"']);   // PR-UI02-007: resolve is a design edit
  });

  it("no method fits: PEEP's refusal is shown with its code", async () => {
    serve({ "/methods": [200, page([])], [`POST /revisions/${RID}/analyses:resolve`]: refuse("METHOD_BINDING_UNRESOLVED",
      `no method answers ${STAGE}::LOSS_ESTIMATE`, { binding_key: `${STAGE}::LOSS_ESTIMATE`, candidates: [] }) });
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
    expect(sent("POST")).toHaveLength(0);                                             // none of these reaches PEEP (which refuses them too)
    fireEvent.change(within(form).getByLabelText("Envelope name"), { target: { value: "ENV-RUN" } });
    fireEvent.change(within(form).getByLabelText(/Operating point names/), { target: { value: "OP1, OP2" } });
    fireEvent.submit(form);
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    expect(bodyOf(sent("POST")[0]!)).toEqual({ key: "ENV-RUN", variables: {}, named_points: { OP1: {}, OP2: {} } });
    expect(header(sent("POST")[0]!, "If-Match")).toBe('"rev-4"');
  });

  it("shows PEEP's refusal when the envelope cannot be created", async () => {
    serve({ [`/revisions/${RID}/parameters`]: [200, page([])], [`POST /revisions/${RID}/envelopes`]: refuse("RESOURCE_EXISTS",
      "operating envelope ENV-RUN already exists in this revision", { kind: "operating envelope" }) });
    render(<OperatingPoints rev={rev()} w={w} contexts={loaded([])} />);
    const form = screen.getByRole("form", { name: "New operating points" });
    fireEvent.change(within(form).getByLabelText("Envelope name"), { target: { value: "ENV-RUN" } });
    fireEvent.change(within(form).getByLabelText(/Operating point names/), { target: { value: "OP1" } });
    fireEvent.submit(form);
    const alert = await within(form).findByRole("alert");
    expect(alert.textContent).toContain("RESOURCE_EXISTS");
    expect(alert.textContent).toContain("envelope ENV-RUN already exists");
    expect(alert.textContent).toContain("A operating envelope with this code already exists");
  });
});

// ------------------------------------------------------------------ 5. run
describe("run screen", () => {
  // the panel as the page gives it: PEEP's answer for the shown reference, and `runFit`'s word on whether it still fits
  const view = (o: { r?: Revision; run?: Run | null; version?: number | null; error?: Error; onRun?: (x: unknown) => void;
    freeze?: Partial<FreezeResult>; check?: Loaded<ReleaseCheck | null>; replays?: ReplayReport[]; onOpenStructure?: () => void } = {}) => {
    const run = o.run === undefined ? RUN_OK : o.run;
    const r = o.r ?? rev();
    const remembered = run || o.error ? { id: RUN, version: o.version === undefined ? 4 : o.version } : null;
    const check = o.check ?? loaded<ReleaseCheck | null>(null);
    const fit: Fit | null = run ? runFit({ rev: r, runId: RUN, remembered, check, freeze: (o.freeze ?? null) as FreezeResult | null,
      replays: o.replays ?? null }) : null;
    return render(<RunPanel rev={r} remembered={remembered} run={o.error ? failedLoad(o.error) : loaded(run)} onRun={o.onRun ?? (() => {})}
      fit={fit} check={check} onOpenStructure={o.onOpenStructure} />);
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
    serve({ [`POST /revisions/${RID}/runs`]: refuse("REVISION_FROZEN", `revision ${RID} is FROZEN`) });
    view({ run: null });
    fireEvent.click(screen.getByText("Start a calculation run"));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("REVISION_FROZEN");
    expect(alert.textContent).toContain(`revision ${RID} is FROZEN`);                 // PEEP's specific text: the general one has a "?"
    expect(alert.textContent).not.toContain("Revision ? is frozen");
    cleanup();
    for (const run of [null, { ...RUN_OK, revision_state: "FROZEN" }]) {              // PR-UI02-013 (a): no button that cannot be used
      view({ r: rev({ state: "FROZEN" }), run });
      expect(screen.queryByRole("button", { name: /Start a calculation run|Run again/ })).toBeNull();
      expect(screen.getByText(/A frozen design takes no new run/)).toBeTruthy();
      cleanup();
    }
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
    // PR-UI02-009: a list of objects is a small table (keys as columns), not a line of JSON
    const unknownList = within(a).getByRole("table", { name: "Unevaluated rules" });
    expect(within(unknownList).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Constraint key", "Stage path"]);
    expect(within(unknownList).getAllByRole("row")[1]!.textContent).toBe("TC-01sys/inverter[1]");
    expect(a.textContent).not.toContain("{");
    const outs = await screen.findByRole("table", { name: "Method outputs" });
    expect(outs.textContent).toContain("Validity note");
    expect(outs.textContent).toContain("inside the domain");
    expect(screen.getByRole("table", { name: "Rule results" }).textContent).toContain("evaluator 1.1");
    expect(screen.getByText(/Coverage statement:/).parentElement!.textContent).toContain("the verdict covers allocated rules only");
  });

  it("draft: says whether the design's version moved since the run; never calls a run current on its own word", () => {
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    view({ version: 4 });
    const unchanged = screen.getByRole("status", { name: "Is the run current?" }).textContent!;
    expect(unchanged).toContain("Design unchanged since this run (version 4).");
    // PR-UI02-011: the green line says what it compares and where PEEP's own check runs
    expect(unchanged).toContain("This compares the design's version number only.");
    expect(unchanged).toContain("PEEP's own check for stale results (P7) runs at the release check and at the freeze.");
    cleanup();
    view({ version: 2 });
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Design edited after this run (version 2 then, 4 now).");
    cleanup();
    view({ version: null });                                                          // a run this page did not start
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Not known");
  });

  it("in review: current or stale is PEEP's check P7, shown with its findings", () => {
    const check = (passed: boolean, findings: string[]) => loaded<ReleaseCheck | null>({ revision_id: RID, passed: false,
      preconditions: [{ precondition: "P7", passed, findings }] });
    const box = () => screen.getByRole("status", { name: "Is the run current?" }).textContent!;
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    view({ r: rev({ state: "IN_REVIEW" }), check: check(true, [`run ${RUN} is current`]) });
    expect(box()).toContain("Current (PEEP check P7).");
    expect(box()).toContain("PEEP check P7, No stale calculation results, is met");
    expect(box()).toContain(`run ${RUN} is current`);
    cleanup();
    view({ r: rev({ state: "IN_REVIEW" }), check: check(false, [`STALE: input inv.vsi2l.stage.headroom@${STAGE} (DESIGN_WIDE) changed since run ${RUN}`]) });
    expect(box()).toContain("PEEP check P7 is NOT met (stale or missing run).");
    expect(box()).toContain("headroom");
    cleanup();
    view({ r: rev({ state: "IN_REVIEW" }), check: check(true, ["run 99999999-9999-4999-8999-999999999999 is current"]) });
    expect(box()).toContain("Another run is the design's latest run (PEEP check P7).");
    cleanup();
    // PR-UI02-010: P7 met in words that name no run (a reworded backend) is never turned into "another run is the latest"
    view({ r: rev({ state: "IN_REVIEW" }), check: check(true, ["the latest run is current"]) });
    expect(box()).toContain("Not known: P7 is met; PEEP did not name the run.");
    expect(box()).not.toContain("Another run");
    cleanup();
    view({ r: rev({ state: "IN_REVIEW" }), check: failedLoad(apiError("INTERNAL_ERROR", "internal error")) });
    expect(box()).toContain("Not known: PEEP could not check whether the run is current.");
    cleanup();
    view({ r: rev({ state: "IN_REVIEW" }), check: { data: null, error: null, loading: true, reload: () => {} } });
    expect(box()).toContain("Asking PEEP whether the run is current");
    cleanup();
    view({ r: rev({ state: "IN_REVIEW" }), check: loaded<ReleaseCheck | null>({ revision_id: RID, passed: true, preconditions: [] }) });
    expect(box()).toContain("Not known: PEEP's release check did not report on stale results (no P7 in its answer).");
  });

  it("frozen: what the freeze recorded about this run, else what the latest replay found, else not known", () => {
    const box = () => screen.getByRole("status", { name: "Is the run current?" }).textContent!;
    const replay = (result: string) => [{ runs: [{ run_id: RUN, result }] }] as unknown as ReplayReport[];
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    view({ r: rev({ state: "FROZEN" }), freeze: { run_id: RUN, run_current: false } });
    expect(box()).toContain("STALE at the freeze.");
    cleanup();
    view({ r: rev({ state: "FROZEN" }), freeze: { run_id: RUN, run_current: true } });
    expect(box()).toContain("Current at the freeze.");
    cleanup();
    view({ r: rev({ state: "FROZEN" }) });
    expect(box()).toContain("Not known: not known whether it was current at the freeze");
    expect(box()).toContain("part of the freeze result");
    cleanup();
    view({ r: rev({ state: "FROZEN" }), replays: replay("REPRODUCED") });
    expect(box()).toContain("Reproduced from the frozen design by the latest replay.");
    cleanup();
    view({ r: rev({ state: "FROZEN" }), replays: replay("PLAN_NOT_IN_FROZEN_CONTENT") });
    expect(box()).toContain("Not confirmed by the latest replay (its result for this run: PLAN_NOT_IN_FROZEN_CONTENT).");
    cleanup();
    // a freeze result that names another run says nothing about this one
    view({ r: rev({ state: "FROZEN" }), freeze: { run_id: "99999999-9999-4999-8999-999999999999", run_current: true } });
    expect(box()).toContain("Not known");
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
    const onRun = vi.fn();
    view({ error: apiError("INTERNAL_ERROR", "internal error"), onRun });
    expect(screen.getByRole("alert").textContent).toContain(`INTERNAL_ERROR: Internal error; reference ${CID}`);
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
    render(<EvidencePanel runId={RUN} evidence={loaded({ run_id: RUN, document: {} })} />);
    expect(within(screen.getByLabelText("Evidence")).getAllByText("UNKNOWN")).toHaveLength(7);
    cleanup();
    render(<EvidencePanel runId={RUN} evidence={failedLoad(apiError("RESOURCE_NOT_FOUND", `run ${RUN} has no evidence (it FAILED)`))} />);
    expect(screen.getByRole("status").textContent).toContain("This run has no evidence.");
    expect(screen.getByRole("status").textContent).toContain("it FAILED");
    cleanup();
    render(<EvidencePanel runId={RUN} evidence={failedLoad(apiError("ARTIFACT_HASH_MISMATCH", "artefact content does not match its hash"))} />);
    expect(screen.getByRole("alert").textContent).toContain("ARTIFACT_HASH_MISMATCH");
    expect(screen.getByRole("alert").textContent).toContain("artefact content does not match its hash");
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
  const CURRENT: Fit = { fit: "current", note: "design unchanged since this run (version 4)" };
  const states = (steps: ReturnType<typeof chainSteps>) => steps.map((s) => `${s.name}=${s.state}`);

  it("an empty design: every step is missing, in the order of the chain; a run the page has no reference for is \"not known\"", () => {
    const steps = chainSteps(base);
    expect(steps.map((s) => s.name)).toEqual(["Requirements", "Allocations", "Analysis plan", "Operating points", "Run", "Evidence",
      "Freeze and release check", "Replay"]);
    expect(states(steps)).toEqual(["Requirements=missing", "Allocations=missing", "Analysis plan=missing", "Operating points=missing",
      "Run=unknown", "Evidence=missing", "Freeze and release check=missing", "Replay=missing"]);
    // PR-UI02-013 (b): PEEP may hold runs this browser never saw; "missing" would be a statement the page cannot make
    expect(steps[4]!.detail).toBe("no run known to this page");
    expect(steps[7]!.detail).toBe("after the freeze");
  });

  it("a complete, frozen and replayed design: every step is done, with what PEEP holds", () => {
    const steps = chainSteps({ ...base, rev: rev({ state: "FROZEN", freeze_class: "WORKING" }), reqs: loaded([REQ, REQ_UNKNOWN]), allocs: loaded([ALLOC]),
      analyses: loaded([ANALYSIS]), contexts: loaded([ctx("DESIGN_WIDE", "DESIGN_WIDE"), ctx("ENV-RUN/OP1", "OPERATING_POINT", "ENV-RUN")]),
      runKnown: true, run: loaded<Run | null>(RUN_OK), fit: { fit: "current", note: "reproduced from the frozen design by the latest replay" },
      evidence: loaded<Evidence | null>({ sha256: "x" }), replays: loaded([{ outcome: "REPRODUCED" }]) });
    expect(new Set(steps.map((s) => s.state))).toEqual(new Set(["done"]));
    expect(steps.map((s) => s.detail)).toEqual(["2 requirements, some UNKNOWN", "1 allocation", "1 analysis, resolved", "1 operating point",
      "Completed, FEASIBLE", "stored", "frozen (WORKING)", "1 replay, latest REPRODUCED"]);
  });

  it("steps that need attention: a blocking finding, an unresolved analysis, a failed run, a list that could not be read", () => {
    const steps = chainSteps({ ...base, reqs: failedLoad(new Error("x")), allocs: loaded([{ ...ALLOC, findings: ["f"], blocking: [true] }]),
      analyses: loaded([{ ...ANALYSIS, resolution: null }]), contexts: loaded([ctx("DESIGN_WIDE", "DESIGN_WIDE")]), runKnown: true,
      run: loaded<Run | null>({ ...RUN_OK, status: "FAILED", assessment: null }), fit: CURRENT,
      evidence: failedLoad(apiError("RESOURCE_NOT_FOUND", `run ${RUN} has no evidence (it FAILED)`)) });
    expect(states(steps).slice(0, 6)).toEqual(["Requirements=attention", "Allocations=attention", "Analysis plan=attention",
      "Operating points=missing", "Run=attention", "Evidence=missing"]);
    expect(steps[0]!.detail).toBe("could not be read");                               // not "none yet": unread is not empty
    expect(steps[1]!.detail).toBe("1 allocation, 1 with a blocking finding");
    expect(steps[2]!.detail).toBe("1 analysis, 1 not resolved");
    expect(steps[5]!.detail).toBe("the run stored none");
  });

  it("a replay that did not reproduce everything is not \"done\" (same rule as the run)", () => {
    const frozen = { ...base, rev: rev({ state: "FROZEN", freeze_class: "WORKING" }) };
    const replay = (outcome: string) => chainSteps({ ...frozen, replays: loaded([{ outcome }]) })[7]!;
    expect(replay("REPRODUCED")).toMatchObject({ state: "done", detail: "1 replay, latest REPRODUCED" });
    expect(replay("REPRODUCED_WITHIN_TOLERANCE").state).toBe("done");
    for (const outcome of ["PARTLY_REPLAYED", "NOT_REPRODUCED", "NOTHING_TO_REPLAY", "INTEGRITY_FAILURE", "SOMETHING_NEW"]) {
      expect(replay(outcome)).toMatchObject({ state: "attention", detail: `1 replay, latest ${outcome}` });
    }
  });

  it("each step is a button that names its state and opens its screen", () => {
    const onOpen = vi.fn();
    render(<Chain steps={chainSteps(base)} onOpen={onOpen} />);
    const nav = screen.getByRole("navigation", { name: "Design chain" });
    expect(within(nav).getAllByRole("listitem")).toHaveLength(8);
    expect(within(nav).getByRole("button", { name: "5. Run: not known, no run known to this page" })).toBeTruthy();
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
    [`/runs/${RUN}/evidence`]: [200, { run_id: RUN, sha256: "a".repeat(64), size_bytes: 10, document: {} }],
    [`/revisions/${RID}/not-connected`]: [200, []], [`/revisions/${RID}/milestones`]: [200, []] });
  const count = (path: string) => calls.filter((c) => c.url.replace(/[?&]limit=200/, "") === "/api/v1" + path).length;
  const step = (name: RegExp) => within(screen.getByRole("navigation", { name: "Design chain" })).getByRole("button", { name });

  it("shows the chain with the state of each step, reads each list once, and builds a panel on its first visit only", async () => {
    serve(routes());
    render(<RevisionPage id={RID} />);
    expect(await screen.findByRole("button", { name: "1. Requirements: done, 1 requirement" })).toBeTruthy();
    await waitFor(() => expect(step(/^3\. Analysis plan: done, 1 analysis, resolved/)).toBeTruthy());
    expect(step(/^4\. Operating points: missing, none yet/)).toBeTruthy();
    expect(step(/^5\. Run: not known, no run known to this page/)).toBeTruthy();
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

  it("a remembered run that PEEP does not know is not shown as a run, and its reference is removed from the browser (PR-UI02-006)", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: OTHER_RUN, version: 4 }));
    serve(routes());
    render(<RevisionPage id={RID} />);
    await waitFor(() => expect(recall(RID)).toBeNull());
    expect(step(/^5\. Run: not known, no run known to this page/)).toBeTruthy();
    expect(step(/^6\. Evidence: missing, comes with a run/)).toBeTruthy();
    expect(count(`/runs/${OTHER_RUN}/evidence`)).toBe(0);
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


// ================================================================== UI-02 rework (REVIEW_claude_UI02_r1.md)
const OTHER_RUN = "99999999-9999-4999-8999-999999999999";
const OTHER_DESIGN = "88888888-8888-4888-8888-888888888888";
const pageRoutes = (r: Revision = rev()): Record<string, Hit> => ({
  [`/revisions/${RID}`]: [200, r], [`/variants/${RID}`]: [200, { variant_id: RID, product_id: RID, variant_code: "V1" }],
  [`/products/${RID}`]: [200, { product_id: RID, project_id: RID, product_code: "INV", name: "FIXTURE" }],
  [`/revisions/${RID}/elements`]: [200, page(ELEMENTS)], [`/revisions/${RID}/stages`]: [200, page(STAGES)], "/topologies": [200, { ...page([]), system_root_types: [] }],
  [`/revisions/${RID}/requirements`]: [200, page([REQ])], [`/revisions/${RID}/allocations`]: [200, page([ALLOC])],
  [`/revisions/${RID}/analyses`]: [200, page([ANALYSIS])], [`/revisions/${RID}/contexts`]: [200, page([ctx("DESIGN_WIDE", "DESIGN_WIDE")])],
  [`/revisions/${RID}/not-connected`]: [200, []], [`/revisions/${RID}/milestones`]: [200, []],
  [`POST /revisions/${RID}/runs`]: [201, RUN_OK], [`/runs/${RUN}`]: [200, RUN_OK], [`/runs/${RUN}/results`]: [200, RESULTS],
  [`/runs/${RUN}/evidence`]: [200, { run_id: RUN, evidence_type: "CALCULATION", sha256: "a".repeat(64), size_bytes: 10, document: {} }],
  // a run of ANOTHER design, with its results and its evidence: PEEP serves them to the same user
  [`/runs/${OTHER_RUN}`]: [200, { ...RUN_OK, id: OTHER_RUN, revision_id: OTHER_DESIGN, assessment: "INFEASIBLE" }],
  [`/runs/${OTHER_RUN}/results`]: [200, { ...RESULTS, run_id: OTHER_RUN }],
  [`/runs/${OTHER_RUN}/evidence`]: [200, { run_id: OTHER_RUN, evidence_type: "CALCULATION", sha256: "f".repeat(64), size_bytes: 5193, document: { secret: "of the other design" } }] });
const asked = (path: string) => calls.filter((c) => c.url.replace(/[?&]limit=200/, "") === "/api/v1" + path).length;
const chainStep = (name: RegExp) => within(screen.getByRole("navigation", { name: "Design chain" })).getByRole("button", { name });
async function openRunByReference(id: string) {
  const form = await screen.findByRole("form", { name: "Open a run" });
  fireEvent.change(within(form).getByRole("textbox"), { target: { value: id } });
  fireEvent.submit(form);
}

describe("PR-UI02-001 / -006: a run of another design, on the whole design page", () => {
  it("is refused, its evidence and results are never read or shown, and this design's remembered run stays", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 4 }));
    serve(pageRoutes());
    render(<RevisionPage id={RID} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Run and evidence/ }));
    expect((await screen.findByLabelText("Evidence")).textContent).toContain("a".repeat(64));       // this design's own evidence
    await openRunByReference(OTHER_RUN);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(`Run ${OTHER_RUN} belongs to another design (${OTHER_DESIGN})`);
    // nothing of the other design's run is on the page
    const panel = document.getElementById("panel-run")!;
    expect(panel.textContent).not.toContain("f".repeat(64));
    expect(panel.textContent).not.toContain("5193 bytes");
    expect(panel.textContent).not.toContain("INFEASIBLE");
    expect(panel.textContent).not.toContain("a".repeat(64));                          // nor the earlier evidence under the new reference
    expect(screen.queryByLabelText("Evidence")).toBeNull();
    expect(screen.queryByText("View the document")).toBeNull();
    expect(screen.queryByText("Download the document")).toBeNull();
    expect(screen.getByText(/No run is shown yet/)).toBeTruthy();
    expect(screen.queryByRole("status", { name: "Assessment" })).toBeNull();
    // and PEEP was never asked for them
    expect(asked(`/runs/${OTHER_RUN}`)).toBe(1);
    expect(asked(`/runs/${OTHER_RUN}/evidence`)).toBe(0);
    expect(asked(`/runs/${OTHER_RUN}/results`)).toBe(0);
    // the chain does not count it, and the browser still remembers this design's own run (PR-UI02-006)
    expect(chainStep(/^5\. Run: not known, no run known to this page/)).toBeTruthy();
    expect(chainStep(/^6\. Evidence: missing, comes with a run/)).toBeTruthy();
    expect(recall(RID)).toEqual({ id: RUN, version: 4 });
    expect(recall(OTHER_DESIGN)).toBeNull();
    fireEvent.click(screen.getByText("Show this design's last run again"));
    expect((await screen.findByRole("status", { name: "Assessment" })).textContent).toContain("Assessment: FEASIBLE");
    await waitFor(() => expect(chainStep(/^5\. Run: done, Completed, FEASIBLE/)).toBeTruthy());
  });

  it("a reference PEEP does not know leaves the design's own remembered run in place", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 4 }));
    serve(pageRoutes());
    render(<RevisionPage id={RID} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Run and evidence/ }));
    await screen.findByRole("status", { name: "Assessment" });
    await openRunByReference("77777777-7777-4777-8777-777777777777");
    expect((await screen.findByRole("alert")).textContent).toContain("Run 77777777-7777-4777-8777-777777777777 could not be read.");
    expect(screen.getByText(/PEEP does not know this run, so the page does not keep its reference/)).toBeTruthy();
    expect(recall(RID)).toEqual({ id: RUN, version: 4 });
    expect(screen.queryByLabelText("Evidence")).toBeNull();
  });

  it("each design has its own remembered run (one design's run is never found under another)", async () => {
    serve(pageRoutes());
    render(<RevisionPage id={RID} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Run and evidence/ }));
    fireEvent.click(await screen.findByText("Start a calculation run"));
    await waitFor(() => expect(recall(RID)).toEqual({ id: RUN, version: 4 }));        // stored only after PEEP's GET answered for this design
    expect(recall(OTHER_DESIGN)).toBeNull();
    expect(Object.keys(window.localStorage)).toEqual([`peep.run.${RID}`]);
  });

  it("ownRun accepts only PEEP's answer for the shown reference that names this design", () => {
    expect(ownRun(RUN_OK, RUN, RID)).toBe(RUN_OK);
    expect(ownRun(RUN_OK, OTHER_RUN, RID)).toBeNull();                                // an answer for an earlier reference
    expect(ownRun({ ...RUN_OK, revision_id: OTHER_DESIGN }, RUN, RID)).toBeNull();
    expect(ownRun({ id: RUN }, RUN, RID)).toBeNull();                                 // PEEP did not say which design: not assumed to be this one
    expect(ownRun(null, RUN, RID)).toBeNull();
    expect(ownRun(RUN_OK, null, RID)).toBeNull();
  });

  it("the evidence panel shows nothing of an answer without a shown run, or of an answer for another run", () => {
    const other: Evidence = { run_id: OTHER_RUN, evidence_type: "CALCULATION", sha256: "f".repeat(64), size_bytes: 5193, document: { secret: 1 } };
    const first = render(<EvidencePanel runId={null} evidence={loaded(other)} />);
    expect(first.container.textContent).not.toContain("f".repeat(64));
    expect(screen.queryByLabelText("Evidence")).toBeNull();
    expect(screen.queryByText("Download the document")).toBeNull();
    expect(screen.getByText(/No run is shown yet/)).toBeTruthy();
    cleanup();
    const second = render(<EvidencePanel runId={RUN} evidence={loaded(other)} />);
    expect(second.container.textContent).not.toContain("f".repeat(64));
    expect(screen.getByRole("alert").textContent).toContain("PEEP's answer is not the evidence of this run");
    expect(screen.queryByText("View the document")).toBeNull();
  });

  it("a run PEEP gives without a design is not shown", () => {
    serve({});
    render(<RunPanel rev={rev()} remembered={{ id: RUN, version: 4 }} run={loaded<Run | null>({ id: RUN, status: "COMPLETED", assessment: "FEASIBLE" })}
      onRun={() => {}} />);
    expect(screen.getByRole("alert").textContent).toContain(`PEEP did not say which design run ${RUN} belongs to`);
    expect(screen.queryByRole("status", { name: "Assessment" })).toBeNull();
    expect(calls).toHaveLength(0);
  });
});

describe("PR-UI02-003 / -004: the chain says \"done\" only for a run that still fits the design", () => {
  const base = { rev: rev(), reqs: loaded<Requirement[]>([REQ]), allocs: loaded<Allocation[]>([ALLOC]), analyses: loaded<Analysis[]>([ANALYSIS]),
    contexts: loaded<Context[]>([ctx("ENV-RUN/OP1", "OPERATING_POINT", "ENV-RUN")]), runKnown: true, run: loaded<Run | null>(RUN_OK),
    evidence: loaded<Evidence | null>({ run_id: RUN }), replays: loaded(null) };
  const runAndEvidence = (fit?: Fit, over: Partial<typeof base> = {}) => chainSteps({ ...base, ...over, fit }).slice(4, 6).map((s) => `${s.state}: ${s.detail}`);

  it("current: done; edited after the run, or not known: needs attention, with the reason", () => {
    expect(runAndEvidence({ fit: "current", note: "design unchanged since this run (version 4)" })).toEqual(["done: Completed, FEASIBLE", "done: stored"]);
    expect(runAndEvidence({ fit: "stale", note: "design edited after this run (version 4 then, 6 now)" })).toEqual([
      "attention: Completed, FEASIBLE; design edited after this run (version 4 then, 6 now)",
      "attention: stored; design edited after this run (version 4 then, 6 now)"]);
    expect(runAndEvidence({ fit: "unknown", note: "not known whether it is current (this page did not start it)" })[0])
      .toBe("attention: Completed, FEASIBLE; not known whether it is current (this page did not start it)");
    expect(runAndEvidence(undefined)[0]).toBe("attention: Completed, FEASIBLE; not known whether it is current");   // no word given: never "done"
    expect(runAndEvidence({ fit: "reading", note: "" })).toEqual(["reading: Completed, FEASIBLE", "reading: stored"]);
  });

  it("only a 404 means the run stored no evidence; any other failure is \"could not be read\"", () => {
    const fit: Fit = { fit: "current", note: "x" };
    expect(runAndEvidence(fit, { evidence: failedLoad(apiError("RESOURCE_NOT_FOUND", "run has no evidence")) })[1]).toBe("missing: the run stored none");
    expect(runAndEvidence(fit, { evidence: failedLoad(apiError("ARTIFACT_HASH_MISMATCH", "artefact content does not match its hash")) })[1])
      .toBe("attention: could not be read");
    expect(runAndEvidence(fit, { evidence: failedLoad(apiError("INTERNAL_ERROR", "internal error")) })[1]).toBe("attention: could not be read");
    expect(runAndEvidence(fit, { evidence: failedLoad(new TypeError("Failed to fetch")) })[1]).toBe("attention: could not be read");
    // a run reference that could not be read (not a 404) is not "no run"
    expect(chainSteps({ ...base, runKnown: false, run: failedLoad(apiError("INTERNAL_ERROR", "internal error")), fit: null })[4])
      .toMatchObject({ state: "attention", detail: "could not be read" });
  });

  it("runFit in draft compares the version the page started the run at", () => {
    const at = (version: number | null, v = 4) => runFit({ rev: rev({ version: v }), runId: RUN, remembered: { id: RUN, version }, check: loaded(null),
      freeze: null, replays: null });
    expect(at(4)).toEqual({ fit: "current", note: "design unchanged since this run (version 4)" });
    expect(at(4, 6)).toEqual({ fit: "stale", note: "design edited after this run (version 4 then, 6 now)" });
    expect(at(null).fit).toBe("unknown");
    // the remembered version of ANOTHER run says nothing about this one
    expect(runFit({ rev: rev(), runId: RUN, remembered: { id: OTHER_RUN, version: 4 }, check: loaded(null), freeze: null, replays: null }).fit).toBe("unknown");
    expect(runFit({ rev: rev({ state: "REJECTED" }), runId: RUN, remembered: { id: RUN, version: 4 }, check: loaded(null), freeze: null, replays: null }))
      .toEqual({ fit: "unknown", note: "the design is rejected" });
  });

  it("on the page: a draft edited after its run shows Run and Evidence as needing attention, as the run panel does", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 4 }));
    serve(pageRoutes(rev({ version: 6, etag: '"rev-6"' })));
    render(<RevisionPage id={RID} />);
    await waitFor(() => expect(chainStep(/^5\. Run: needs attention, Completed, FEASIBLE; design edited after this run \(version 4 then, 6 now\)/)).toBeTruthy());
    await waitFor(() => expect(chainStep(/^6\. Evidence: needs attention, stored; design edited after this run/)).toBeTruthy());
    fireEvent.click(chainStep(/^5\. Run/));
    expect((await screen.findByRole("status", { name: "Is the run current?" })).textContent).toContain("Design edited after this run (version 4 then, 6 now).");
  });

  it("on the page: in review the chain follows PEEP's check P7", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 4 }));
    const p7 = (passed: boolean, finding: string) => [200, { revision_id: RID, passed: false, preconditions: [{ precondition: "P7", passed, findings: [finding] }] }] as Hit;
    const routes = pageRoutes(rev({ state: "IN_REVIEW", version: 5, etag: '"rev-5"' }));
    routes[`/revisions/${RID}/release-check`] = p7(false, `STALE: plan changed since run ${RUN}`);
    serve(routes);
    const first = render(<RevisionPage id={RID} />);
    await waitFor(() => expect(chainStep(/^5\. Run: needs attention, Completed, FEASIBLE; PEEP check P7 is NOT met/)).toBeTruthy());
    expect(asked(`/revisions/${RID}/release-check`)).toBe(1);
    first.unmount();
    routes[`/revisions/${RID}/release-check`] = p7(true, `run ${RUN} is current`);
    serve(routes);
    render(<RevisionPage id={RID} />);
    await waitFor(() => expect(chainStep(/^5\. Run: done, Completed, FEASIBLE/)).toBeTruthy());
    expect(chainStep(/^6\. Evidence: done, stored/)).toBeTruthy();
  });
});

describe("PR-UI02-005: the requirement form reads only a decimal number and never sends an empty unit by itself", () => {
  const d = { key: "REQ-X", statement: "s", source: "src", verification_method: "TEST", relation: "MAX", value: "16", lo: "", hi: "", unit: "V",
    noUnit: false, unknown: false, unknown_reason: "", rationale: "", priority: "", acceptance_criterion: "" };

  it("isDecimal: digits, sign, decimal point, exponent; nothing else", () => {
    for (const ok of ["0", "16", "-3", "+3", "12.5", ".5", "5.", "1e3", "1.5E-3", " 415 "]) expect(isDecimal(ok), ok).toBe(true);
    for (const bad of ["", " ", "0x10", "0b11", "0o7", "1e", "e3", "Infinity", "-Infinity", "NaN", "12 V", "1,5", "1 000", "--1", "1e400"]) {
      expect(isDecimal(bad), bad).toBe(false);
    }
  });

  it("0x10 is not sent as 16; the range ends are checked the same way", () => {
    expect(toBody({ ...d, value: "0x10" }, true).body).toBeUndefined();
    expect(toBody({ ...d, value: "0x10" }, true).problem).toContain("Enter a decimal number");
    expect(toBody({ ...d, relation: "RANGE", lo: "0x1", hi: "5" }, true).body).toBeUndefined();
    expect(toBody({ ...d, relation: "RANGE", lo: "1", hi: "1e" }, true).body).toBeUndefined();
    expect(toBody({ ...d, value: " 1.5e2 " }, true).body!.value).toBe(150);
  });

  it("a number without a unit is refused by the form until the engineer says \"no unit\"", () => {
    expect(toBody({ ...d, unit: "" }, true)).toEqual({ problem: 'Enter the unit, or tick "no unit" if the value is a pure number.' });
    expect(toBody({ ...d, unit: "  " }, true).body).toBeUndefined();
    expect(toBody({ ...d, relation: "RANGE", lo: "1", hi: "2", unit: "" }, true).body).toBeUndefined();
    expect(toBody({ ...d, unit: "", noUnit: true }, true).body).toMatchObject({ value: 16, unit: "" });
    expect(toBody({ ...d, unit: "V", noUnit: true }, true).body!.unit).toBe("");      // "no unit" wins over a leftover text
    expect(toBody({ ...d, relation: "RANGE", lo: "1", hi: "2", unit: "", noUnit: true }, true).body).toMatchObject({ lo: 1, hi: 2, unit: "" });
    // an UNKNOWN value still carries no unit unless one was typed
    expect("unit" in toBody({ ...d, unit: "", unknown: true, unknown_reason: "FIXTURE: not decided" }, true).body!).toBe(false);
  });

  it("through the form: nothing is sent for 0x10 or for an empty unit; \"no unit\" sends the empty unit as a choice", async () => {
    serve({ [`POST /revisions/${RID}/requirements`]: [201, REQ, { ETag: '"rev-5"' }] });
    render(<Requirements rev={rev()} w={w} reqs={loaded([])} allocs={loaded([])} />);
    fireEvent.click(screen.getByText("New requirement"));
    const form = screen.getByRole("form", { name: "New requirement" });
    for (const [label, value] of [[/Short reference/, "REQ-RATIO-01"], [/What is required/, "FIXTURE: ratio limit"], [/Source/, "FIXTURE spec"],
      ["How it will be checked", "TEST"], ["The value must be", "MAX"]] as const) fireEvent.change(within(form).getByLabelText(label), { target: { value } });
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "0x10" } });
    fireEvent.change(within(form).getByLabelText("Unit"), { target: { value: "V" } });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert").textContent).toContain("Enter a decimal number");
    fireEvent.change(within(form).getByLabelText("Value"), { target: { value: "16" } });
    fireEvent.change(within(form).getByLabelText("Unit"), { target: { value: "" } });
    fireEvent.submit(form);
    expect(within(form).getByRole("alert").textContent).toContain('Enter the unit, or tick "no unit"');
    expect(calls).toHaveLength(0);
    fireEvent.click(within(form).getByLabelText(/^No unit: the value is a pure number/));
    expect((within(form).getByLabelText("Unit") as HTMLInputElement).disabled).toBe(true);
    fireEvent.submit(form);
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    expect(bodyOf(sent("POST")[0]!)).toMatchObject({ key: "REQ-RATIO-01", value: 16, unit: "" });
  });

  it("an existing pure number opens with \"no unit\" ticked, so saving it again does not change what was stated", () => {
    render(<Requirements rev={rev()} w={w} reqs={loaded([{ ...REQ, unit: "" }])} allocs={loaded([])} />);
    fireEvent.click(screen.getByRole("button", { name: "Edit REQ-AC-01" }));
    const form = screen.getByRole("form", { name: "Edit requirement REQ-AC-01" });
    expect((within(form).getByLabelText(/^No unit/) as HTMLInputElement).checked).toBe(true);
  });
});

describe("PR-UI02-007: gaps found by planted defects", () => {
  it("a refusal shows the fields PEEP names (field_errors)", () => {
    render(<Refusal error={new ApiError(problem("REQ_SCHEMA_INVALID", "request does not match the schema", {},
      { field_errors: [{ path: "named_points", message: "Dictionary should have at least 1 item after validation, not 0" }] }))} what="Not saved." />);
    const alert = screen.getByRole("alert");
    expect(alert.textContent).toContain("REQ_SCHEMA_INVALID");
    expect(within(alert).getByRole("listitem").textContent).toBe("named_points: Dictionary should have at least 1 item after validation, not 0");
    expect(alert.textContent).toContain(`Reference ${CID}`);
  });

  it("a requirement PEEP gives without a value and without a reason is UNKNOWN, never \"at most 0\"", () => {
    const bare: Requirement = { ...REQ, relation: "MAX", value: null, unknown_reason: null };
    expect(quantity(bare)).toEqual({ text: null, unknown: true });
    expect(quantity({ ...REQ, relation: "RANGE", lo: 1, hi: null })).toEqual({ text: null, unknown: true });
    expect(quantity({ ...REQ, relation: "MIN", value: 0 })).toEqual({ text: "at least 0 V", unknown: false });   // a stated 0 is a value
    render(<Requirements rev={rev()} w={w} reqs={loaded([bare])} allocs={loaded([])} />);
    const row = within(screen.getByRole("table", { name: "Requirements" })).getAllByRole("row")[1]!;
    expect(row.querySelectorAll("td")[1]!.textContent).toBe("UNKNOWN");
    expect(row.textContent).not.toMatch(/at most/);
  });
});

describe("PR-UI02-008: refusals in the shape PEEP really sends", () => {
  it("the mock is the real shape: both texts, and \"?\" where the catalogue could not fill a place", () => {
    const p = problem("RESOURCE_EXISTS", "requirement REQ-AC-01 already exists in this revision");
    expect(p.user_message).toBe("A ? with this code already exists");
    expect(Object.keys(p).sort()).toEqual(["code", "correlation_id", "detail", "field_errors", "retryable", "status", "title", "type", "user_message"]);
    expect(problem("RESOURCE_NOT_FOUND", "x").user_message).toBe("? ? not found");
    expect(problem("ILLEGAL_TRANSITION", "x").user_message).toBe("Revision ? cannot move from ? to ?");
    expect(problem("CONTEXT_UNDEFINED", "x").user_message).toBe("Context ? is not defined in revision ?");
  });

  it("headline: the general message when it is whole; PEEP's specific text when the general one has unfilled places", () => {
    expect(headline(problem("RESOURCE_EXISTS", "requirement REQ-AC-01 already exists in this revision"))).toBe("requirement REQ-AC-01 already exists in this revision");
    expect(headline(problem("ILLEGAL_TRANSITION", "release_check needs a IN_REVIEW revision (state DRAFT)"))).toBe("release_check needs a IN_REVIEW revision (state DRAFT)");
    expect(headline(problem("RESOURCE_EXISTS", "d", { kind: "operating envelope" }))).toBe("A operating envelope with this code already exists");
    expect(headline(problem("REVISION_CONFLICT", "expected version 3, found 4"))).toBe("The revision changed since you loaded it, or another draft exists; reload and retry");
    // a question mark that is punctuation is not an unfilled place
    expect(headline({ status: 409, code: "X", user_message: "Is the unit right? Check it.", detail: "d" })).toBe("Is the unit right? Check it.");
    // with nothing more specific, the general message is all there is
    expect(headline({ status: 404, code: "RESOURCE_NOT_FOUND", user_message: "? ? not found" })).toBe("? ? not found");
    expect(headline({ status: 500, code: "INTERNAL_ERROR" })).toBe("INTERNAL_ERROR");
  });

  it("every error box leads with the usable sentence and never shows the broken one", () => {
    const e = apiError("RESOURCE_EXISTS", "requirement REQ-AC-01 already exists in this revision");
    render(<ErrorBox error={e} />);
    expect(screen.getByRole("alert").textContent).toBe(`RESOURCE_EXISTS: requirement REQ-AC-01 already exists in this revision` + `Reference ${CID}`);
    cleanup();
    render(<Refusal error={e} what="The requirement was not saved." />);
    expect(screen.getByRole("alert").textContent).toContain("RESOURCE_EXISTS: requirement REQ-AC-01 already exists in this revision");
    expect(screen.getByRole("alert").textContent).not.toContain("A ? with");
    cleanup();
    // a whole general message stays first, with the specific text under it
    render(<ErrorBox error={apiError("REVISION_NOT_EDITABLE", `revision ${RID} is IN_REVIEW`, { revision: RID, state: "IN_REVIEW" })} />);
    expect(screen.getByRole("alert").textContent).toContain(`REVISION_NOT_EDITABLE: Revision ${RID} is IN_REVIEW; only a DRAFT can be changed`);
    expect(screen.getByRole("alert").textContent).toContain(`revision ${RID} is IN_REVIEW`);
    cleanup();
    render(<ErrorBox error={new ApiError({ status: 409, code: "X", detail: "only a detail" })} />);
    expect(screen.getByRole("alert").textContent).toBe("X: only a detail");            // not repeated when it is the message
  });
});

describe("PR-UI02-009 and S2-ST: evidence links, assessment reasons and what the verdict covers", () => {
  const LINKS = [{ target_kind: "METHOD_OUTPUT", result_id: null, binding_key: `${STAGE}::DC_LINK_MIN_VOLTAGE`, output: "v_dc_min",
    definition: "inv.vsi2l.stage.v_dc_min", element_path: STAGE, element_kind: "DESIGN_OBJECT", context_key: "ENV-RUN/OP1", governing_context_key: null },
  { target_kind: "CONSTRAINT_RESULT", result_id: "23eaa27b-0000-4000-8000-000000000000", binding_key: null, output: null, definition: null,
    element_path: STAGE, element_kind: "DESIGN_OBJECT", context_key: null, governing_context_key: "ENV-RUN/OP2" }];
  const CV02 = (t: string) => `STRUCTURAL FINDING: CV-02 ${t}: required terminal is in no net and not declared NOT_CONNECTED`;
  const COVERAGE = { scope: "ALLOCATED_RULES_ONLY", unevaluated_hard_rules: [`TC-06 at ${STAGE}`] };
  const COV_LINE = `COVERAGE: the verdict covers allocated rules only; HARD rules of the pinned topologies that were not evaluated: TC-06 at ${STAGE}`;

  it("the evidence links are a table with one row per link, not raw JSON; an empty cell says none", () => {
    render(<EvidencePanel runId={RUN} evidence={loaded({ run_id: RUN, evidence_type: "CALCULATION", document: {}, links: LINKS })} />);
    const table = screen.getByRole("table", { name: "Evidence links" });
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Target kind", "Result id", "Binding key", "Output",
      "Definition", "Element path", "Element kind", "Context key", "Governing context key"]);
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(3);
    expect(Array.from(rows[1]!.querySelectorAll("td")).map((c) => c.textContent)).toEqual(["METHOD_OUTPUT", "none", `${STAGE}::DC_LINK_MIN_VOLTAGE`,
      "v_dc_min", "inv.vsi2l.stage.v_dc_min", STAGE, "DESIGN_OBJECT", "ENV-RUN/OP1", "none"]);
    expect(rows[2]!.textContent).toContain("CONSTRAINT_RESULT");
    expect(rows[2]!.textContent).toContain("ENV-RUN/OP2");
    expect(table.textContent).toContain("What this evidence supports (2 links)");
    expect(document.body.textContent).not.toContain('{"target_kind"');
    cleanup();
    render(<EvidencePanel runId={RUN} evidence={loaded({ run_id: RUN, document: {}, links: [] })} />);
    expect(screen.getByText(/PEEP lists no link for this evidence/)).toBeTruthy();
  });

  it("an INCOMPLETE run shows every STRUCTURAL FINDING reason, the way to close them, and what the verdict covers", async () => {
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    const onOpenStructure = vi.fn();
    const reasons = [`${STAGE}/leg[A]/S_hi.TH_CASE`, `${STAGE}/leg[A]/S_lo.TH_CASE`].map(CV02);
    render(<RunPanel rev={rev()} remembered={{ id: RUN, version: 4 }} onRun={() => {}} onOpenStructure={onOpenStructure}
      run={loaded<Run | null>({ ...RUN_OK, status: "COMPLETED_WITH_FINDINGS", assessment: "INCOMPLETE", assessment_reasons: reasons,
        assessment_coverage: COVERAGE, findings: ["NOTE: " + COV_LINE] })} />);
    const a = screen.getByRole("status", { name: "Assessment" });
    expect(a.textContent).toContain("Assessment: INCOMPLETE");
    expect(a.textContent).toContain("Reasons (2):");
    for (const r of reasons) expect(a.textContent).toContain(r);
    fireEvent.click(within(a).getByRole("button", { name: "open the structure" }));
    expect(onOpenStructure).toHaveBeenCalledTimes(1);
    const note = within(a).getByRole("note", { name: "What the verdict covers" });
    expect(note.textContent).toContain("The verdict covers allocated rules only.");
    expect(note.textContent).toContain("were not evaluated, so the verdict says nothing about them (1):");
    expect(within(note).getByRole("listitem").textContent).toBe(`TC-06 at ${STAGE}`);
    expect(a.textContent).not.toContain("ALLOCATED_RULES_ONLY");                      // said in words, not as a keyword
    expect(screen.getByRole("status", { name: "Run findings" }).textContent).toContain(COV_LINE);
  });

  it("a FEASIBLE run still says that the verdict covers allocated rules only; other coverage answers are shown as given", () => {
    serve({ [`/runs/${RUN}/results`]: [200, RESULTS] });
    const view = (assessment_coverage: unknown) => render(<RunPanel rev={rev()} remembered={{ id: RUN, version: 4 }} onRun={() => {}}
      run={loaded<Run | null>({ ...RUN_OK, assessment_coverage })} />);
    view(COVERAGE);
    const a = () => screen.getByRole("status", { name: "Assessment" });
    expect(a().textContent).toContain("Assessment: FEASIBLE");
    expect(a().textContent).toContain("The verdict covers allocated rules only.");
    expect(a().textContent).toContain(`TC-06 at ${STAGE}`);
    expect(within(a()).queryByRole("button", { name: "open the structure" })).toBeNull();          // no structural reason, no hint
    cleanup();
    view({ scope: "ALLOCATED_RULES_ONLY", unevaluated_hard_rules: [] });
    expect(a().textContent).toContain("PEEP lists no mandatory rule of the topologies as not evaluated.");
    cleanup();
    view({ scope: "ALL_HARD_RULES", unevaluated_hard_rules: [], waived: ["TC-09"] });   // a scope the page does not know: nothing is worded
    expect(a().textContent).not.toContain("The verdict covers allocated rules only.");
    expect(a().textContent).toContain("Scope: ALL_HARD_RULES");
    expect(a().textContent).toContain("Waived: TC-09");
    cleanup();
    view(null);                                                                        // a FAILED or older run: PEEP gave none
    expect(within(a()).queryByRole("note")).toBeNull();
  });

  it("the freeze result and the release check show PEEP's coverage line on its own, and keep it in the condition it came from", async () => {
    serve({ [`POST /revisions/${RID}:freeze`]: [200, { revision_id: RID, freeze_class: "WORKING", passed: true, content_hash: "c", lockfile_hash: "l",
      preconditions: [{ precondition: "P5", passed: true, findings: [`RUN: run ${RUN} COMPLETED`, COV_LINE] }], assessment: "PASS",
      assessment_basis: `run ${RUN} assessment FEASIBLE (current); covers allocated rules only, not evaluated: TC-06 at ${STAGE}`,
      run_id: RUN, run_current: true }, { ETag: '"rev-5"' }],
    [`GET /revisions/${RID}/release-check`]: [200, { revision_id: RID, passed: false, preconditions: [
      { precondition: "P8", passed: true, findings: [`assessment FEASIBLE and current (run ${RUN})`, COV_LINE] },
      { precondition: "P9", passed: false, findings: ["no verification plan"] }] }] });
    render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} />);
    fireEvent.click(screen.getByText("Freeze (WORKING)"));
    const frozen = await screen.findByRole("status", { name: "Freeze result" });
    expect(frozen.querySelector("strong")!.textContent).toBe("Freeze passed: frozen as WORKING; recorded assessment PASS (the run is FEASIBLE and current).");
    expect(frozen.className).toBe("result ok");
    const note = within(frozen).getByRole("note", { name: "What the verdict covers" });
    expect(note.textContent).toContain(`the verdict covers allocated rules only; HARD rules of the pinned topologies that were not evaluated: TC-06 at ${STAGE}`);
    expect(frozen.querySelector("ul.conditions")!.textContent).toContain(COV_LINE);
    expect(within(frozen).getByLabelText("Run at the freeze").textContent).toContain(`covers allocated rules only, not evaluated: TC-06 at ${STAGE}`);
    fireEvent.click(screen.getByText("Check RELEASE conditions"));
    const release = await screen.findByRole("status", { name: "RELEASE conditions" });
    expect(within(release).getByRole("note", { name: "What the verdict covers" }).textContent).toContain(`not evaluated: TC-06 at ${STAGE}`);
    expect(release.querySelector("ul.conditions")!.textContent).toContain(COV_LINE);
  });

  it("no coverage note where PEEP wrote none", async () => {
    serve({ [`GET /revisions/${RID}/release-check`]: [200, { revision_id: RID, passed: false,
      preconditions: [{ precondition: "P8", passed: false, findings: ["no calculation run for this revision"] }] }] });
    render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} />);
    fireEvent.click(screen.getByText("Check RELEASE conditions"));
    const release = await screen.findByRole("status", { name: "RELEASE conditions" });
    expect(within(release).queryByRole("note")).toBeNull();
  });
});

describe("terminals declared \"not connected\" (S2ST-N-04 option a)", () => {
  const T = ["A", "B", "C"].flatMap((ph) => ["S_hi", "S_lo"].map((sw) => `${STAGE}/leg[${ph}]/${sw}.TH_CASE`));
  const cv02 = (t: string) => ({ code: "CV-02", severity: "ERROR", element_path: t, message: "required terminal is in no net and not declared NOT_CONNECTED" });
  const FINDINGS = [...T.map(cv02), { code: "PORT_UNBOUND", severity: "ERROR", element_path: `${STAGE}:AC_OUT`, message: "required port is not bound" }];
  const REASON = "FIXTURE: no thermal network modelled in S2";
  const ROOT = [el("DESIGN_OBJECT", "sys", "sys.root"), ...ELEMENTS];
  const nc = (t: string, i: number) => ({ id: `nc-${i}`, revision_id: RID, terminal_path: t, reason: REASON, declared_by: RID });
  const base = (declared: unknown[] = []): Record<string, Hit | ((init: RequestInit) => Hit)> => ({ "/topologies": [200, { ...page([]), system_root_types: [] }],
    [`/revisions/${RID}/stages`]: [200, page(STAGES)], [`/revisions/${RID}/not-connected`]: [200, declared],
    [`POST /revisions/${RID}/structure:validate`]: [200, { revision_id: RID, findings: FINDINGS }, { ETag: '"rev-5"' }] });
  const w4 = { ...w, run: async <X,>(_: string, call: (m: string) => Promise<X>) => call('"rev-4"') };
  const w5 = { ...w, run: async <X,>(_: string, call: (m: string) => Promise<X>) => call('"rev-5"') };
  /** The structure panel after "Check the structure" answered at version 5. */
  async function checked(routes: Record<string, Hit | ((init: RequestInit) => Hit)>) {
    serve(routes);
    const view = render(<Structure rev={rev()} w={w4} version={4} elements={loaded(ROOT)} />);
    fireEvent.click(await screen.findByText("Check the structure"));
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    view.rerender(<Structure rev={rev({ version: 5, etag: '"rev-5"' })} w={w5} version={5} elements={loaded(ROOT)} />);
    return screen.findByRole("form", { name: "Declare terminals not connected" });
  }

  it("lists the declarations PEEP holds with their reasons; none is \"None declared\"; an unread list is an error", async () => {
    serve(base([nc(T[0]!, 0), nc(T[1]!, 1)]));
    render(<Structure rev={rev()} w={w} version={4} elements={loaded(ROOT)} />);
    const rows = within(await screen.findByRole("table", { name: "Terminals declared not connected" })).getAllByRole("row");
    expect(rows).toHaveLength(3);
    expect(rows[1]!.textContent).toBe(T[0] + REASON);
    cleanup();
    serve(base([]));
    render(<Structure rev={rev()} w={w} version={4} elements={loaded(ROOT)} />);
    expect(await screen.findByText("None declared.")).toBeTruthy();
    expect(screen.getByText(/Run "Check the structure" above to list the required terminals/)).toBeTruthy();
    cleanup();
    serve({ ...base(), [`/revisions/${RID}/not-connected`]: refuse("INTERNAL_ERROR", "internal error") });
    render(<Structure rev={rev()} w={w} version={4} elements={loaded(ROOT)} />);
    expect((await screen.findByRole("alert")).textContent).toContain("INTERNAL_ERROR");
    expect(screen.queryByText("None declared.")).toBeNull();
  });

  it("offers the CV-02 terminals of the structure check that have no declaration; other findings are not offered", async () => {
    const form = await checked(base([nc(T[0]!, 0)]));
    const boxes = within(form).getAllByRole("checkbox");
    expect(boxes.map((b) => b.parentElement!.textContent)).toEqual(T.slice(1));       // T[0] is declared already; the unbound port is no terminal
    expect(boxes.every((b) => !(b as HTMLInputElement).checked)).toBe(true);          // nothing preselected
    expect(within(form).getByText(/Unconnected required terminals from the structure check \(5\)/)).toBeTruthy();
  });

  it("nothing is sent without a terminal or without a reason; the reason is never filled in by the page", async () => {
    const form = await checked(base());
    const button = () => within(form).getByRole("button", { name: /^Declare/ }) as HTMLButtonElement;
    expect((within(form).getByLabelText(/^Reason/) as HTMLInputElement).value).toBe("");
    expect(button().disabled).toBe(true);
    fireEvent.click(within(form).getAllByRole("checkbox")[0]!);
    expect(button().disabled).toBe(true);
    expect(within(form).getByText("Give the reason first.")).toBeTruthy();
    fireEvent.change(within(form).getByLabelText(/^Reason/), { target: { value: "   " } });
    expect(button().disabled).toBe(true);
    fireEvent.submit(form);
    expect(sent("POST")).toHaveLength(1);                                             // only the structure check
    fireEvent.change(within(form).getByLabelText(/^Reason/), { target: { value: REASON } });
    fireEvent.click(within(form).getAllByRole("checkbox")[0]!);                        // terminal taken away again
    expect(button().disabled).toBe(true);
  });

  it("declares every selected terminal with the same reason, each with the If-Match of the edit before it", async () => {
    let n = 5;
    const routes = base();
    routes[`POST /revisions/${RID}/not-connected`] = (init) => {
      const b = JSON.parse(init.body as string);
      n += 1;
      return [201, { id: `nc-${n}`, revision_id: RID, terminal_path: b.terminal_path, reason: b.reason, declared_by: RID }, { ETag: `"rev-${n}"` }];
    };
    const form = await checked(routes);
    fireEvent.click(within(form).getByText("Select all"));
    fireEvent.change(within(form).getByLabelText(/^Reason/), { target: { value: `  ${REASON} ` } });
    fireEvent.click(within(form).getByRole("button", { name: "Declare 6 terminals not connected" }));
    await waitFor(() => expect(sent("POST")).toHaveLength(7));
    const posts = sent("POST").slice(1);
    expect(posts.map((c) => c.url)).toEqual(T.map(() => `/api/v1/revisions/${RID}/not-connected`));
    expect(posts.map(bodyOf)).toEqual(T.map((t) => ({ terminal_path: t, reason: REASON })));
    expect(posts.map((c) => header(c, "If-Match"))).toEqual(['"rev-5"', '"rev-6"', '"rev-7"', '"rev-8"', '"rev-9"', '"rev-10"']);
    expect(posts.every((c) => header(c, "Idempotency-Key") === undefined)).toBe(true);
    await waitFor(() => expect((within(form).getByLabelText(/^Reason/) as HTMLInputElement).value).toBe(""));
  });

  it("one terminal by its path; PEEP's refusal is shown with what was declared before it, and the rest is not sent", async () => {
    const routes = base();
    routes[`POST /revisions/${RID}/not-connected`] = (init) => {
      const t = JSON.parse(init.body as string).terminal_path as string;
      return t === "sys/nowhere.X" ? refuse("TERMINAL_NOT_FOUND", "terminal sys/nowhere.X not found", {}, { element_path: t } as Partial<Problem>)
        : [201, nc(t, 9), { ETag: '"rev-6"' }];
    };
    const form = await checked(routes);
    fireEvent.click(within(form).getAllByRole("checkbox")[0]!);
    fireEvent.change(within(form).getByLabelText(/^Another terminal/), { target: { value: "sys/nowhere.X" } });
    fireEvent.change(within(form).getByLabelText(/^Reason/), { target: { value: REASON } });
    fireEvent.click(within(form).getByRole("button", { name: "Declare 2 terminals not connected" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Terminal sys/nowhere.X was not declared.");
    expect(alert.textContent).toContain("TERMINAL_NOT_FOUND");
    expect(alert.textContent).toContain("terminal sys/nowhere.X not found");
    expect(screen.getByText(`Declared before the refusal (1): ${T[0]}. The terminals after it were not sent.`)).toBeTruthy();
    expect(sent("POST")).toHaveLength(3);
    expect((within(form).getByLabelText(/^Reason/) as HTMLInputElement).value).toBe(REASON);      // the input stays for a correction
  });

  it("a version conflict goes to the page's conflict handling, not to the form", async () => {
    const caught: unknown[] = [];
    const run = async <X,>(_: string, call: (m: string) => Promise<X>) => { try { return await call('"rev-5"'); } catch (e) { caught.push(e); return undefined; } };
    serve({ ...base(), [`POST /revisions/${RID}/not-connected`]: refuse("REVISION_CONFLICT", "expected version 5, found 6") });
    render(<Structure rev={rev({ version: 5 })} w={{ ...w, run }} version={5} elements={loaded(ROOT)} />);
    const form = await screen.findByRole("form", { name: "Declare terminals not connected" });
    fireEvent.change(within(form).getByLabelText(/^Another terminal/), { target: { value: T[0] } });
    fireEvent.change(within(form).getByLabelText(/^Reason/), { target: { value: REASON } });
    fireEvent.click(within(form).getByRole("button", { name: "Declare not connected" }));
    await waitFor(() => expect(caught).toHaveLength(1));
    expect((caught[0] as ApiError).code).toBe("REVISION_CONFLICT");                    // the writer shows the conflict notice and reloads
    expect(screen.queryByText(/was not declared/)).toBeNull();
  });

  it("outside draft the declarations are read-only", async () => {
    serve(base([nc(T[0]!, 0)]));
    render(<Structure rev={rev({ state: "FROZEN" })} w={w} version={4} elements={loaded(ROOT)} />);
    expect(await screen.findByRole("table", { name: "Terminals declared not connected" })).toBeTruthy();
    expect(screen.queryByRole("form", { name: "Declare terminals not connected" })).toBeNull();
  });
});

describe("milestones (lock stages, S2-ST)", () => {
  const M = (lock_stage: string) => ({ revision_id: RID, lock_stage, recorded_by: RID, recorded_at: "2026-12-09T02:00:00Z" });
  const path = `/revisions/${RID}/milestones`;

  it("lists the recorded milestones in plain words; none says so; an unread list is an error, not \"none\"", async () => {
    serve({ [path]: [200, [M("PRODUCT_CONFIGURATION"), M("REQUIREMENTS_BASELINE")]] });
    render(<Milestones rev={rev()} w={w} />);
    const rows = within(await screen.findByRole("table", { name: "Milestones" })).getAllByRole("row");
    expect(rows.slice(1).map((r) => r.querySelector("td")!.textContent)).toEqual(["Configuration lockedPRODUCT_CONFIGURATION",
      "Requirements baselinedREQUIREMENTS_BASELINE"]);
    cleanup();
    serve({ [path]: [200, []] });
    render(<Milestones rev={rev()} w={w} />);
    expect(await screen.findByText("No milestone recorded.")).toBeTruthy();
    cleanup();
    serve({ [path]: refuse("INTERNAL_ERROR", "internal error") });
    render(<Milestones rev={rev()} w={w} />);
    expect((await screen.findByRole("alert")).textContent).toContain("INTERNAL_ERROR");
    expect(screen.queryByText("No milestone recorded.")).toBeNull();
    expect(screen.queryByRole("form", { name: "Record a milestone" })).toBeNull();     // no recording on a list that was not read
  });

  it("records a milestone only after a confirmation, with If-Match and exactly the chosen stage", async () => {
    serve({ [path]: [200, []], [`POST ${path}`]: [201, [M("REQUIREMENTS_BASELINE")], { ETag: '"rev-5"' }] });
    render(<Milestones rev={rev()} w={w} />);
    const form = await screen.findByRole("form", { name: "Record a milestone" });
    const select = within(form).getByLabelText("Milestone to record") as HTMLSelectElement;
    expect(select.value).toBe("");                                                    // nothing preselected
    expect(Array.from(select.options).map((o) => o.textContent)).toEqual(["choose…", "Configuration locked", "Requirements baselined",
      "Architecture selected", "Design frozen"]);
    expect((within(form).getByText("Record milestone") as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(select, { target: { value: "REQUIREMENTS_BASELINE" } });
    fireEvent.submit(form);
    expect(sent("POST")).toHaveLength(0);                                             // asked first: it cannot be withdrawn
    const ask = screen.getByRole("alertdialog", { name: "Confirm the milestone" });
    expect(ask.textContent).toContain('Record "Requirements baselined"? It cannot be withdrawn on this design.');
    fireEvent.click(within(ask).getByText("Cancel"));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(sent("POST")).toHaveLength(0);
    fireEvent.submit(form);
    fireEvent.click(within(screen.getByRole("alertdialog")).getByText("Yes, record it"));
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    expect(bodyOf(sent("POST")[0]!)).toEqual({ lock_stage: "REQUIREMENTS_BASELINE" });
    expect(header(sent("POST")[0]!, "If-Match")).toBe('"rev-4"');
  });

  it("PEEP's refusal (a milestone already passed) is shown with its code and text", async () => {
    serve({ [path]: [200, [M("REQUIREMENTS_BASELINE")]], [`POST ${path}`]: refuse("LOCK_STAGE_PASSED",
      `milestone REQUIREMENTS_BASELINE is already recorded on revision ${RID}; PRODUCT_CONFIGURATION is at or before it`,
      { definition: "milestone PRODUCT_CONFIGURATION", lock_stage: "REQUIREMENTS_BASELINE", milestone: "REQUIREMENTS_BASELINE" }) });
    render(<Milestones rev={rev()} w={w} />);
    const form = await screen.findByRole("form", { name: "Record a milestone" });
    expect(within(form).getByRole("option", { name: "Requirements baselined (recorded)" })).toBeTruthy();
    fireEvent.change(within(form).getByLabelText("Milestone to record"), { target: { value: "PRODUCT_CONFIGURATION" } });
    fireEvent.submit(form);
    fireEvent.click(within(screen.getByRole("alertdialog")).getByText("Yes, record it"));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("The milestone was not recorded.");
    expect(alert.textContent).toContain("LOCK_STAGE_PASSED: milestone PRODUCT_CONFIGURATION was locked at REQUIREMENTS_BASELINE; a change request is needed");
    expect(alert.textContent).toContain("PRODUCT_CONFIGURATION is at or before it");
  });

  it("outside draft nothing can be recorded; a stage word the page does not know is shown as given", async () => {
    serve({ [path]: [200, [M("SOMETHING_NEW")]] });
    render(<Milestones rev={rev({ state: "IN_REVIEW" })} w={w} />);
    expect((await screen.findByRole("table", { name: "Milestones" })).textContent).toContain("SOMETHING_NEW");
    expect(screen.queryByRole("form", { name: "Record a milestone" })).toBeNull();
    expect(screen.getByText(/The design is not in draft, so no milestone can be recorded/)).toBeTruthy();
  });
});


// ================================================================== review round 2 (REVIEW_claude_UI02_r2.md)
describe("PR-UI02-014: changing the address to another design", () => {
  afterEach(() => { window.location.hash = ""; });
  it("shows and requests nothing of the previous design while the next one loads", async () => {
    const SECOND = "66666666-6666-4666-8666-666666666666";
    let release: () => void = () => {};
    const slow = new Promise<void>((r) => { release = r; });
    const routes = pageRoutes();
    const seen: string[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
      const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
      seen.push(path);
      if (path === "/session") return new Response(JSON.stringify({ user_id: RID, tenant_id: RID, organisation_id: RID, display_name: "u",
        auth_mode: "LOCAL_SINGLE_USER" }), { status: 200 });
      if (path === `/revisions/${SECOND}`) { await slow; return new Response(JSON.stringify(rev({ revision_id: SECOND })), { status: 200 }); }
      const hit = routes[`${init.method ?? "GET"} ${path}`] ?? routes[path];
      if (!hit || typeof hit === "function") return new Response(JSON.stringify(problem("RESOURCE_NOT_FOUND", path)), { status: 404 });
      return new Response(JSON.stringify(hit[1]), { status: hit[0] });
    }));
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 4 }));
    window.location.hash = `#/revisions/${RID}`;
    render(<App />);
    await waitFor(() => expect(chainStep(/^5\. Run: done, Completed, FEASIBLE/)).toBeTruthy());
    expect(screen.getByRole("group", { name: "Design" }).textContent).toContain(RID.slice(0, 8));
    seen.length = 0;
    window.location.hash = `#/revisions/${SECOND}`;
    window.dispatchEvent(new HashChangeEvent("hashchange"));
    await waitFor(() => expect(seen).toContain(`/revisions/${SECOND}`));
    // the previous design is gone at once: no title block, no chain, no run; nothing of it is asked for
    expect(screen.queryByRole("group", { name: "Design" })).toBeNull();
    expect(screen.queryByRole("navigation", { name: "Design chain" })).toBeNull();
    expect(screen.queryByRole("status", { name: "Assessment" })).toBeNull();
    expect(document.body.textContent).not.toContain(RID.slice(0, 8));
    expect(seen.filter((x) => x.includes(RID))).toEqual([]);
    release();
    await waitFor(() => expect(screen.getByRole("group", { name: "Design" }).textContent).toContain(SECOND.slice(0, 8)));
  });
});

describe("PR-UI02-015 / -019 / -021: batch banner, own reference, settled answers", () => {
  it("a batch with a refusal shows no \"done\" banner: the refusal and what was declared before it", async () => {
    const T = ["A", "B"].map((ph) => `${STAGE}/leg[${ph}]/S_hi.TH_CASE`);
    const notices: string[] = [];
    const writer = { ...w, run: async <X,>(what: string, call: (m: string) => Promise<X>) => {
      const out = await call('"rev-5"');
      if (out !== undefined) notices.push(what + ": done.");                     // the page writer's rule
      return out;
    } };
    serve({ "/topologies": [200, { ...page([]), system_root_types: [] }], [`/revisions/${RID}/stages`]: [200, page(STAGES)],
      [`/revisions/${RID}/not-connected`]: [200, []],
      [`POST /revisions/${RID}/not-connected`]: (init) => {
        const t = JSON.parse(init.body as string).terminal_path as string;
        return t === "sys/nowhere.X" ? refuse("TERMINAL_NOT_FOUND", "terminal sys/nowhere.X not found")
          : [201, { id: t, revision_id: RID, terminal_path: t, reason: "r", declared_by: RID }, { ETag: '"rev-6"' }];
      } });
    render(<Structure rev={rev()} w={writer} version={4} elements={loaded([el("DESIGN_OBJECT", "sys", "sys.root"), ...ELEMENTS])} />);
    const form = await screen.findByRole("form", { name: "Declare terminals not connected" });
    for (const t of [...T, "sys/nowhere.X"]) {
      fireEvent.change(within(form).getByLabelText(/^Another terminal/), { target: { value: t } });
      fireEvent.change(within(form).getByLabelText(/^Reason/), { target: { value: "FIXTURE: r" } });
      fireEvent.click(within(form).getByRole("button", { name: "Declare not connected" }));
      await waitFor(() => expect(sent("POST").length).toBeGreaterThan(0));
    }
    await screen.findByText(/Terminal sys\/nowhere\.X was not declared\./);
    expect(notices).toEqual(["Not-connected declaration: done.", "Not-connected declaration: done."]);   // the third gave no banner
    expect(screen.getByText("Nothing was declared.")).toBeTruthy();
    expect((within(form).getByLabelText(/^Reason/) as HTMLInputElement).maxLength).toBe(2000);
  });

  it("a batch of three with the last refused gives no banner and names the two declared", async () => {
    const notices: string[] = [];
    const writer = { ...w, run: async <X,>(what: string, call: (m: string) => Promise<X>) => {
      const out = await call('"rev-5"'); if (out !== undefined) notices.push(what + ": done."); return out; } };
    const T = ["A", "B"].map((ph) => `${STAGE}/leg[${ph}]/S_hi.TH_CASE`);
    const findings = T.map((t) => ({ code: "CV-02", severity: "ERROR", element_path: t, message: "m" }));
    serve({ "/topologies": [200, { ...page([]), system_root_types: [] }], [`/revisions/${RID}/stages`]: [200, page(STAGES)],
      [`/revisions/${RID}/not-connected`]: [200, []],
      [`POST /revisions/${RID}/structure:validate`]: [200, { revision_id: RID, findings }, { ETag: '"rev-5"' }],
      [`POST /revisions/${RID}/not-connected`]: (init) => {
        const t = JSON.parse(init.body as string).terminal_path as string;
        return t === "sys/nowhere.X" ? refuse("TERMINAL_NOT_FOUND", "terminal sys/nowhere.X not found")
          : [201, { id: t, revision_id: RID, terminal_path: t, reason: "r", declared_by: RID }, { ETag: '"rev-6"' }];
      } });
    const roots = loaded([el("DESIGN_OBJECT", "sys", "sys.root"), ...ELEMENTS]);
    const view = render(<Structure rev={rev()} w={writer} version={4} elements={roots} />);
    fireEvent.click(await screen.findByText("Check the structure"));
    await waitFor(() => expect(sent("POST")).toHaveLength(1));
    notices.length = 0;
    view.rerender(<Structure rev={rev({ version: 5 })} w={writer} version={5} elements={roots} />);
    const form = await screen.findByRole("form", { name: "Declare terminals not connected" });
    fireEvent.click(within(form).getByText("Select all"));
    fireEvent.change(within(form).getByLabelText(/^Another terminal/), { target: { value: "sys/nowhere.X" } });
    fireEvent.change(within(form).getByLabelText(/^Reason/), { target: { value: "FIXTURE: r" } });
    fireEvent.click(within(form).getByRole("button", { name: "Declare 3 terminals not connected" }));
    await screen.findByText(/Terminal sys\/nowhere\.X was not declared\./);
    expect(notices).toEqual([]);                                                     // was "3 not-connected declarations: done."
    expect(screen.getByText(`Declared before the refusal (2): ${T.join(", ")}. The terminals after it were not sent.`)).toBeTruthy();
  });

  it("typing the design's own run reference keeps the version the page started it at", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 4 }));
    serve(pageRoutes());
    render(<RevisionPage id={RID} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Run and evidence/ }));
    await screen.findByRole("status", { name: "Assessment" });
    await openRunByReference(RUN);
    await waitFor(() => expect(chainStep(/^5\. Run: done, Completed, FEASIBLE/)).toBeTruthy());
    expect(recall(RID)).toEqual({ id: RUN, version: 4 });
    expect(screen.getByRole("status", { name: "Is the run current?" }).textContent).toContain("Design unchanged since this run (version 4).");
  });

  it("U2: while a newly opened run loads, the earlier reference's refusal is not shown under it", async () => {
    const SLOW = "55555555-5555-4555-8555-555555555555";
    const routes = pageRoutes();
    routes[`/runs/${RUN}`] = refuse("INTERNAL_ERROR", "internal error");
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
      const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
      if (path === `/runs/${SLOW}`) return new Promise<Response>(() => {});           // never answers
      const hit = routes[`${init.method ?? "GET"} ${path}`] ?? routes[path];
      if (!hit || typeof hit === "function") return new Response(JSON.stringify(problem("RESOURCE_NOT_FOUND", path)), { status: 404 });
      return new Response(JSON.stringify(hit[1]), { status: hit[0] });
    }));
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 4 }));
    render(<RevisionPage id={RID} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Run and evidence/ }));
    expect((await screen.findByRole("alert")).textContent).toContain(`Run ${RUN} could not be read.`);
    await openRunByReference(SLOW);
    await waitFor(() => expect(screen.getByText("Loading the run…")).toBeTruthy());
    expect(screen.queryByText(new RegExp(`Run ${SLOW} could not be read`))).toBeNull();
    expect(document.getElementById("run")!.textContent).not.toContain("INTERNAL_ERROR");
  });

  it("U17: in review, a new design version asks P7 again and the chain follows the new answer", async () => {
    window.localStorage.setItem(`peep.run.${RID}`, JSON.stringify({ id: RUN, version: 5 }));
    let version = 5;
    let checks = 0;
    const routes = pageRoutes() as Record<string, Hit | ((init: RequestInit) => Hit)>;
    routes[`/revisions/${RID}`] = () => [200, rev({ state: "IN_REVIEW", version, etag: `"rev-${version}"` })];
    routes[`/revisions/${RID}/release-check`] = () => {
      checks += 1;
      return [200, { revision_id: RID, passed: false, preconditions: [{ precondition: "P7", passed: version === 5,
        findings: [version === 5 ? `run ${RUN} is current` : `STALE: plan changed since run ${RUN}`] }] }];
    };
    serve(routes);
    render(<RevisionPage id={RID} />);
    await waitFor(() => expect(chainStep(/^5\. Run: done, Completed, FEASIBLE/)).toBeTruthy());
    expect(checks).toBe(1);
    version = 6;                                                                     // same state, new version
    fireEvent.click(await screen.findByText("Reload"));
    await waitFor(() => expect(chainStep(/^5\. Run: needs attention, Completed, FEASIBLE; PEEP check P7 is NOT met/)).toBeTruthy());
    expect(checks).toBe(2);
  });
});

describe("PR-UI02-018: the freeze headline carries the recorded assessment", () => {
  const freezeWith = (assessment: string | null, basis: string) => serve({ [`POST /revisions/${RID}:freeze`]: [200, { revision_id: RID,
    freeze_class: "WORKING", passed: true, content_hash: "c", lockfile_hash: "l", preconditions: [{ precondition: "P1", passed: true, findings: [] }],
    assessment, assessment_basis: basis, run_id: RUN, run_current: true }, { ETag: '"rev-5"' }] });

  it("an INCOMPLETE run: headline says recorded assessment UNKNOWN, amber, never green", async () => {
    freezeWith("UNKNOWN", `run ${RUN} assessment INCOMPLETE (current)`);
    render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} />);
    fireEvent.click(screen.getByText("Freeze (WORKING)"));
    const box = await screen.findByRole("status", { name: "Freeze result" });
    expect(box.querySelector("strong")!.textContent).toBe(
      "Freeze passed: frozen as WORKING; recorded assessment UNKNOWN (the run is INCOMPLETE, stale or missing; see the basis below).");
    expect(box.className).toBe("result open");
    expect(box.textContent).toContain("A WORKING freeze does not need a FEASIBLE assessment");
    expect(within(box).getByLabelText("Run at the freeze").textContent).toContain("assessment INCOMPLETE (current)");
  });

  it("FAIL and a word the page does not know are amber too; only PASS is green", async () => {
    for (const [a, cls] of [["FAIL", "result open"], ["SOMETHING", "result open"], [null, "result open"], ["PASS", "result ok"]] as const) {
      freezeWith(a, "b");
      render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} />);
      fireEvent.click(screen.getByText("Freeze (WORKING)"));
      const box = await screen.findByRole("status", { name: "Freeze result" });
      expect(box.className, String(a)).toBe(cls);
      expect(box.querySelector("strong")!.textContent).toContain(`recorded assessment ${a ?? "none"}`);
      cleanup();
    }
  });
});
