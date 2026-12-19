// S6-SCH: the read-only electrical design page (A-68) shows the server's answer, stale realisations and UNKNOWN values.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SchematicPage } from "./pages/Schematic";
import { href, parse } from "./route";

const RID = "11111111-1111-4111-8111-111111111111";
const EID = "44444444-4444-4444-8444-444444444444";

function serve(routes: Record<string, [number, unknown]>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const hit = routes[url.replace("/api/v1", "")];
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    return new Response(JSON.stringify(hit[1]), { status: hit[0], headers: { "Content-Type": "application/json" } });
  }));
}

const design = {
  id: EID, revision_id: RID, name: "GD_BOARD", assembly_ref: null, counts: { symbols: 1, nets: 1 },
  symbols: [{ id: "s1", refdes: "Q1", unit: 1, symbol_ref: "sym.fixture@1.0.0:SW_IGBT", component_revision_id: null,
    dnp: false, design_object_path: "sys/inverter[1]/leg[A]/S_hi", design_object_current: true, block_instance: null,
    pins: [] }],
  nets: [{ id: "n1", name: "DC_P", net_class: null, power_domain: "HV_DC", topology_net_path: "sys/inverter[1]#P",
    topology_net_current: false, members: ["Q1.3"] }],
};

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("electrical design page", () => {
  it("has its own route", () => {
    expect(parse(href.schematic(RID))).toEqual({ page: "schematic", id: RID });
    expect(parse(`#/revisions/${RID}/schematic/x`).page).toBe("unknown");
  });
  it("shows parts, nets, a stale realisation and UNKNOWN values, and the check report", async () => {
    serve({
      [`/revisions/${RID}/electrical-designs`]: [200, { items: [{ id: EID, revision_id: RID, name: "GD_BOARD", assembly_ref: null }] }],
      [`/electrical-designs/${EID}`]: [200, design],
      [`/electrical-designs/${EID}:check`]: [200, { status: "FINDINGS", ruleset: "peep-sch-rules/0.1", fidelity: "L0",
        note: "", rules: [{ rule: "SC-07", status: "NOT_EVALUATED", findings: 0, note: "S7-ALLOC" }],
        findings: [{ rule: "SC-04", code: "NET_REALISATION_MISMATCH", severity: "ERROR", message: "realisation stale",
          net: "DC_P", refdes: null, pin: null }] }],
    });
    render(<SchematicPage id={RID} />);
    expect(await screen.findByText("Q1")).toBeTruthy();
    expect(screen.getByText("DC_P")).toBeTruthy();
    expect(screen.getAllByText("UNKNOWN").length).toBeGreaterThanOrEqual(2);       // component revision, net class
    expect(screen.getByText(/stale/)).toBeTruthy();
    fireEvent.click(screen.getByText("Run SC-01…SC-10"));
    expect(await screen.findByText("FINDINGS")).toBeTruthy();
    expect(screen.getByText("realisation stale")).toBeTruthy();
  });
  it("says when the revision has no electrical design, and shows a refusal", async () => {
    serve({ [`/revisions/${RID}/electrical-designs`]: [200, { items: [] }] });
    render(<SchematicPage id={RID} />);
    expect(await screen.findByText(/no electrical design yet/)).toBeTruthy();
    cleanup();
    serve({});
    render(<SchematicPage id={RID} />);
    expect(await screen.findByText("RESOURCE_NOT_FOUND")).toBeTruthy();
  });
});
