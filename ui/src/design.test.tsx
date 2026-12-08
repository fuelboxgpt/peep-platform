import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Element, Revision } from "./api";
import { Lifecycle } from "./design/Lifecycle";
import { Parameters, showValue } from "./design/Parameters";
import { Structure, Tree } from "./design/Structure";
import { CONFLICT_NOTICE, useWriter } from "./design/writer";

const RID = "11111111-1111-4111-8111-111111111111";
type Call = { url: string; init: RequestInit };
let calls: Call[] = [];

type Hit = [number, unknown, Record<string, string>?];
function serve(routes: Record<string, Hit | ((init: RequestInit) => Hit)>) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, init });
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    const hit = routes[`${init.method ?? "GET"} ${path}`] ?? routes[path];
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    const [status, body, headers] = typeof hit === "function" ? hit(init) : hit;
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...(headers ?? {}) } });
  }));
}
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const rev = (over: Partial<Revision> = {}): Revision => ({ revision_id: RID, variant_id: RID, parent_revision_id: null, state: "DRAFT",
  freeze_class: null, version: 4, etag: '"rev-4"', created_at: "2026-12-08T01:00:00Z", created_by: RID, frozen_at: null, rejected_at: null,
  content_hash: null, lockfile_hash: null, fixture: true, packages: [], ...over });
const el = (kind: Element["kind"], path: string, type_key: string, extra: Partial<Element> = {}): Element =>
  ({ kind, id: path, path, type_key, topology: null, merged_into: null, ...extra });
const page = (items: unknown[]) => ({ items, next_cursor: null });

function WriterProbe({ reload }: { reload: () => void }) {
  const w = useWriter('"rev-4"', reload);
  return <div><button onClick={() => w.run("Edit", async (ifMatch) => {
    const r = await fetch("/api/v1/x", { method: "POST", headers: { "If-Match": ifMatch } });
    if (!r.ok) { const { toError } = await import("./api"); throw await toError(r); }
    return r;
  })}>go</button><span>{w.notice}</span></div>;
}

describe("design screens", () => {
  it("a 409 REVISION_CONFLICT tells the user and reloads; the call carried If-Match", async () => {
    serve({ "POST /x": [409, { code: "REVISION_CONFLICT", status: 409 }] });
    const reload = vi.fn();
    render(<WriterProbe reload={reload} />);
    fireEvent.click(screen.getByText("go"));
    expect(await screen.findByText(CONFLICT_NOTICE)).toBeTruthy();
    expect(reload).toHaveBeenCalled();
    expect((calls[0]!.init.headers as Record<string, string>)["If-Match"]).toBe('"rev-4"');
  });

  it("tree shows objects by path with their ports, nets and counts (merged nets counted apart)", () => {
    render(<Tree loading={false} elements={[
      el("DESIGN_OBJECT", "sys", "sys.product_root"),
      el("DESIGN_OBJECT", "sys/inverter[1]", "inv.vsi2l.stage", { topology: "inv.vsi2l/3w@1.2.0" }),
      el("PORT_INSTANCE", "sys/inverter[1]:AC_OUT", "AC_3PH_3W"),
      el("NET_INSTANCE", "sys/inverter[1]#P", "POWER"),
      el("NET_INSTANCE", "sys/dclink[1]#P", "POWER", { merged_into: "sys/inverter[1]#P" }),
    ]} />);
    expect(screen.getByText(/^2 objects, 1 ports, 1 nets \(\+1 merged by bindings\)/)).toBeTruthy();
    expect(screen.getByText("inverter[1]")).toBeTruthy();                       // shown under its parent, by last segment
    expect(screen.getByText("AC_OUT")).toBeTruthy();
    expect(screen.getByText(/inv\.vsi2l\/3w@1\.2\.0/)).toBeTruthy();
  });

  it("add-stage form sends the package defaults and leaves an undecided option out (nothing invented)", async () => {
    serve({
      [`/revisions/${RID}/elements`]: [200, page([el("DESIGN_OBJECT", "sys", "sys.product_root")])],
      "/topologies": [200, { ...page([{ ref: "inv.vsi2l/3w@1.2.0", key: "inv.vsi2l", variant: "3w", revision: "1.2.0", conversion_function: "DC_AC",
        family: "VSI", level_count: 2, isolation: "NONE", power_flow_capability: "BI", root_type: "inv.vsi2l.stage", package_ref: "topo.inverters@2.3.0",
        label: "FIXTURE", fixture: true, index_domains: [{ key: "PHASE", default_values: ["A", "B", "C"] }],
        config_options: [{ name: "reverse_path_impl", values_named: ["DISCRETE"] }] }]), system_root_types: [] }],
      [`POST /revisions/${RID}/stages`]: [201, {}, { ETag: '"rev-5"' }],
    });
    const w = { busy: false, error: null, notice: null, clear: () => {}, run: async <T,>(_: string, call: (m: string) => Promise<T>) => call('"rev-4"') };
    render(<Structure rev={rev()} w={w} version={4} />);
    fireEvent.change(await screen.findByPlaceholderText("e.g. inverter"), { target: { value: "inverter" } });
    fireEvent.click(screen.getByText("Add stage"));
    await waitFor(() => expect(calls.some((c) => c.init.method === "POST")).toBe(true));
    const post = calls.find((c) => c.init.method === "POST")!;
    expect(JSON.parse(post.init.body as string)).toEqual({ stage_path: "sys/inverter[1]", topology: "inv.vsi2l/3w@1.2.0",
      configuration: { PHASE: ["A", "B", "C"] } });
    expect((post.init.headers as Record<string, string>)["Idempotency-Key"]).toBeTruthy();
  });

  it("parameter grid shows UNKNOWN for a value that is not known, never a number", async () => {
    serve({
      [`/revisions/${RID}/contexts`]: [200, page([{ id: RID, key: "DESIGN_WIDE", context_type: "DESIGN_WIDE", legacy_key: null, envelope_key: null, variables: {} }])],
      [`/revisions/${RID}/parameters?context=DESIGN_WIDE`]: [200, page([{ id: RID, path: "sys/inverter[1]", bindable_kind: "DESIGN_OBJECT",
        definition: "inv.vsi2l.stage.f_sw", definition_version: "1.0.0", context: "DESIGN_WIDE", behaviour: "DESIGN_VARIABLE",
        configurability: "ENTERED", lock_stage: "NONE", status: "UNKNOWN", provenance: "USER_ENTRY", source_ref: null, fixed_level: null,
        missing_data_reason: "not decided", override_reason: null, value: null }])],
    });
    render(<Parameters rev={rev({ state: "IN_REVIEW" })} w={{ busy: false, error: null, notice: null, clear: () => {}, run: async () => undefined }} version={4} />);
    expect(await screen.findByText("inv.vsi2l.stage.f_sw")).toBeTruthy();
    expect(screen.getAllByText("UNKNOWN").length).toBeGreaterThanOrEqual(2);       // value cell and status cell
    expect(showValue({ form: "SCALAR", value: 415, unit: "V" })).toBe("415 V");
    expect(showValue({ form: "SCALAR", value: null })).toBeNull();
  });

  it("the entry form offers only definitions the context type allows (PR-UI01B-003)", async () => {
    const def = (key: string, contexts: string[]) => ({ key, package_id: "params.core", package_version: "1.0.0", bindable_kind: "PORT_INSTANCE",
      applies_to: ["AC_3PH_3W"], quantity_identity: key, unit: "V", value_forms: ["SCALAR"], enum_values: null, contexts,
      behaviour: "INPUT", configurability: "ENTERED", source: null });
    serve({
      [`/revisions/${RID}/contexts`]: [200, page([{ id: RID, key: "DESIGN_WIDE", context_type: "DESIGN_WIDE", legacy_key: null, envelope_key: null, variables: {} }])],
      [`/revisions/${RID}/parameters?context=DESIGN_WIDE`]: [200, page([])],
      "/parameter-definitions": [200, page([def("port.ac_3ph.v_ll_rms", ["DESIGN_WIDE", "OPERATING_POINT"]), def("port.ac_3ph.pf", ["OPERATING_POINT"])])],
      [`/revisions/${RID}/elements`]: [200, page([el("PORT_INSTANCE", "sys/inverter[1]:AC_OUT", "AC_3PH_3W")])],
    });
    render(<Parameters rev={rev()} w={{ busy: false, error: null, notice: null, clear: () => {}, run: async () => undefined }} version={4} />);
    const element = await screen.findByLabelText("Element");
    await waitFor(() => expect(element.querySelectorAll("option").length).toBe(2));
    fireEvent.change(element, { target: { value: "sys/inverter[1]:AC_OUT" } });
    const options = Array.from((await screen.findByLabelText("Parameter")).querySelectorAll("option")).map((o) => o.textContent);
    expect(options.some((t) => t?.startsWith("port.ac_3ph.v_ll_rms"))).toBe(true);
    expect(options.some((t) => t?.startsWith("port.ac_3ph.pf"))).toBe(false);
  });

  it("stage counts are shown as recorded (N-122)", async () => {
    serve({
      [`/revisions/${RID}/elements`]: [200, page([el("DESIGN_OBJECT", "sys", "sys.product_root")])],
      [`/revisions/${RID}/stages`]: [200, page([{ revision: RID, stage_path: "sys/inverter[1]", topology_revision: "inv.vsi2l/3w@1.2.0",
        outcome: "INSTANTIATED", structure_hash: "x", instantiated_structure_hash: null, findings: [],
        counts: { design_objects: 10, virtual_terminals: 56, power_nets: 5, gate_nets: 12, net_memberships: 50, terminals_in_no_net: 6, ports: 8 } }])],
      "/topologies": [200, { ...page([]), system_root_types: [] }],
    });
    render(<Structure rev={rev({ state: "FROZEN" })} w={{ busy: false, error: null, notice: null, clear: () => {}, run: async () => undefined }} version={4} />);
    const table = await screen.findByRole("table", { name: "Stage counts" });
    const cells = Array.from(table.querySelectorAll("td.num")).map((c) => c.textContent);
    expect(cells).toEqual(["10", "56", "5", "12", "50", "6", "8"]);
  });

  it("a stage that was not built shows no counts, never 0 (PR-UI01B-013)", async () => {
    serve({
      [`/revisions/${RID}/elements`]: [200, page([el("DESIGN_OBJECT", "sys", "sys.product_root")])],
      [`/revisions/${RID}/stages`]: [200, page([{ stage_path: "sys/inverter[1]", topology_revision: "inv.vsi2l/3w@1.2.0",
        outcome: "UNDETERMINED", structure_hash: "x", instantiated_structure_hash: null, counts: null,
        findings: [{ code: "APPLICABILITY_UNDETERMINED", severity: "ERROR", element_path: null, message: "option not decided" }] }])],
      "/topologies": [200, { ...page([]), system_root_types: [] }],
    });
    render(<Structure rev={rev({ state: "FROZEN" })} w={{ busy: false, error: null, notice: null, clear: () => {}, run: async () => undefined }} version={4} />);
    const table = await screen.findByRole("table", { name: "Stage counts" });
    expect(table.textContent).toContain("not built");
    expect(table.textContent).toContain("APPLICABILITY_UNDETERMINED");
    expect(Array.from(table.querySelectorAll("td.num")).map((c) => c.textContent)).toEqual(Array(7).fill("—"));
  });

  it("a refused freeze is shown as a result with the failed checks, not as an error", async () => {
    serve({ [`POST /revisions/${RID}:freeze`]: [409, { code: "FREEZE_POLICY_UNMET", status: 409, detail: "freeze refused: P3: stale",
      details: { failed: ["P3"], freeze_evaluation_id: RID } }] });
    const w = { busy: false, error: null, notice: null, clear: () => {}, run: async <T,>(_: string, call: (m: string) => Promise<T>) => call('"rev-4"') };
    render(<Lifecycle rev={rev({ state: "IN_REVIEW" })} w={w} />);
    fireEvent.click(screen.getByText("Freeze (WORKING)"));
    expect(await screen.findByText("Freeze refused.")).toBeTruthy();
    expect(screen.getByText(/Failed: P3/)).toBeTruthy();
    expect((calls[0]!.init.headers as Record<string, string>)["Idempotency-Key"]).toBeTruthy();
  });
});

describe("package labels", () => {
  it("are shortened to a full sentence or cut with an ellipsis, never to a fragment ending in a colon (PR-UI01B-017)", async () => {
    const { shortLabel } = await import("./pages/Revision");
    const { readFileSync, readdirSync } = await import("node:fs");
    const dir = process.cwd() + "/../packages/fixtures/";              // vitest runs in ui/
    for (const f of readdirSync(dir).filter((x) => x.endsWith(".json"))) {
      const label = JSON.parse(readFileSync(dir + f, "utf8")).label as unknown;
      if (typeof label !== "string") continue;                       // not every fixture file is a package
      const s = shortLabel(label);
      expect(s, f).not.toMatch(/[:;]$/);
      expect(s.length, f).toBeLessThanOrEqual(92);
      expect(label.startsWith(s.replace(/ …$/, "")), f).toBe(true);                 // real package text, only shortened
    }
  });
});
