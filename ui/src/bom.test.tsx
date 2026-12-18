// S6-BOM (A-68) page tests against mocked bodies of BomOut / ValidationOut / SnapshotOut / DiffOut.cost
// (src/peep/api/models_bom.py). FIXTURE data only: every part, label and price below is test data.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Bom, BomCost, BomLine, BomValidation } from "./api";
import { BomPage, effectivityText } from "./pages/Bom";
import { parse } from "./route";

const RID = "11111111-1111-4111-8111-111111111111";
const OTHER = "22222222-2222-4222-8222-222222222222";
const SNAP = "33333333-3333-4333-8333-333333333333";

type Hit = [number, unknown];
function serve(routes: Record<string, Hit>): string[] {
  const calls: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const path = url.replace("/api/v1", "");
    calls.push(path);
    const hit = routes[path];
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    return new Response(JSON.stringify(hit[1]), { status: hit[0], headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}

const line = (over: Partial<BomLine> = {}): BomLine => ({ id: "l1", item_path: "sys/inverter[1]/leg[A]/S_hi", item_type: "PART",
  component_revision_id: "c1", component: "FIXTURE-MFR:FIXIGBT#A", quantity: "1", unit: "EA", quantity_rule: "PER_PARALLEL_COUNT",
  quantity_factor: 1, source: "ASSIGNMENT", assignment_path: "sys/inverter[1]/leg[A]/S_hi", note: null, effectivity: null,
  alternates: [], part_approval: "APPROVED_FOR_DESIGN", lifecycle: "UNKNOWN", lifecycle_since: null, fixture: true, ...over });
const alt = (status: "APPROVED" | "UNAPPROVED") => ({ id: "a1", line_id: "l1", component_revision_id: "c2", component: "FIXTURE-MFR:FIXALT#A",
  scope: "ALL", status, approval_record_id: status === "APPROVED" ? "r1" : null, impact_review_ref: null, proposal_id: null,
  part_approval: "APPROVED_FOR_DESIGN", lifecycle: "UNKNOWN" });
const bom = (lines: BomLine[], over: Partial<Bom> = {}): Bom => ({ id: "b1", revision_id: RID, kind: "ENGINEERING", root_path: "sys",
  inputs_hash: "0".repeat(64), stale: false, stale_reasons: [], generated_at: "2026-12-18T10:00:00Z", lines, ...over });
const valid = (over: Partial<BomValidation> = {}): BomValidation => ({ revision_id: RID, kind: "ENGINEERING", stale: false,
  blocks_release: false, findings: [], ...over });
const cost = (over: Partial<BomCost> = {}): BomCost => ({ snapshot_a: SNAP, currency: "EUR", build_quantity: 1, fixture: true,
  complete: true, unpriced_a: [], not_evaluated_a: [], stale_a: false, total_a: "120", ...over });
const summary = { items: [{ id: "b1", kind: "ENGINEERING", root_path: "sys", line_count: 1, stale: false }] };
const snaps = { items: [{ id: SNAP, label: "FIXTURE-1", provider: "MANUAL_CSV", retrieved_at: "2026-12-01T00:00:00Z", currency: "EUR",
  fixture: true, parts: 2 }] };
const routes = (b: Bom, v: BomValidation, extra: Record<string, Hit> = {}): Record<string, Hit> => ({
  [`/revisions/${RID}/boms`]: [200, summary],
  [`/revisions/${RID}/boms/ENGINEERING`]: [200, b],
  [`/revisions/${RID}/boms/ENGINEERING/validation`]: [200, v],
  "/sourcing-snapshots": [200, snaps], ...extra });

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("BOM page", () => {
  it("routes #/revisions/<id>/bom and nothing like it", () => {
    expect(parse(`#/revisions/${RID}/bom`)).toEqual({ page: "bom", id: RID });
    expect(parse(`#/revisions/${RID}/bom/${OTHER}`).page).toBe("unknown");
  });

  it("shows lines, FIXTURE labels, the approval state of alternates and effectivity", async () => {
    serve(routes(bom([line({ alternates: [alt("UNAPPROVED")], effectivity: { predicate: {}, truth: "U" } }),
      line({ id: "l2", item_path: "sys/c", component: "FIXTURE-MFR:FIXCAP#A", alternates: [{ ...alt("APPROVED"), id: "a2" }] })]), valid()));
    render(<BomPage id={RID} />);
    const table = await screen.findByRole("table", { name: "BOM lines" });
    expect(within(table).getAllByText("FIXTURE")).toHaveLength(2);
    expect(within(table).getByText("NOT APPROVED")).toBeTruthy();
    expect(within(table).getByText("APPROVED")).toBeTruthy();
    expect(within(table).getByText(/UNKNOWN \(an option it reads is not recorded\)/)).toBeTruthy();
    expect(effectivityText({ predicate: {}, truth: "F" })).toBe("not in this variant");
    expect(effectivityText({ predicate: {}, truth: "E" })).toMatch(/^error/);              // never "in this variant" (PR-S6-BOM-022)
    expect(effectivityText({ predicate: {}, truth: "T" })).toBe("in this variant");
    expect(effectivityText(null)).toBe("all variants");
  });

  it("states the validation result and what blocks a release", async () => {
    serve(routes(bom([line()]), valid({ blocks_release: true, findings: [{ code: "ALTERNATE_UNAPPROVED", severity: "ERROR",
      blocks_release: true, item_path: "sys/c", component: "X", message: "alternate X of Y has no approval record (H.10)" }] })));
    render(<BomPage id={RID} />);
    expect(await screen.findByText(/Blocks release: 1 finding/)).toBeTruthy();
    const t = screen.getByRole("table", { name: "Validation findings" });
    expect(within(t).getByText("ALTERNATE_UNAPPROVED")).toBeTruthy();
    expect(within(t).getByText("blocks")).toBeTruthy();
  });

  it("warns when the BOM is stale instead of showing it as current", async () => {
    serve(routes(bom([line()], { stale: true, stale_reasons: ["assignment sys/c is not in the BOM"] }), valid({ stale: true })));
    render(<BomPage id={RID} />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/out of date/);
    expect(screen.getByText(/assignment sys\/c is not in the BOM/)).toBeTruthy();
  });

  it("says so when the design has no BOM (empty), and shows a refusal as it is", async () => {
    serve({ [`/revisions/${RID}/boms`]: [200, { items: [] }] });
    render(<BomPage id={RID} />);
    expect((await screen.findByRole("note")).textContent).toMatch(/no BOM yet/);
    cleanup();
    serve({ [`/revisions/${RID}/boms`]: [404, { code: "REVISION_NOT_FOUND", status: 404, detail: "design revision not found" }] });
    render(<BomPage id={RID} />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/REVISION_NOT_FOUND/);
    expect(screen.queryByRole("table", { name: "BOM lines" })).toBeNull();
  });

  it("shows a total only when the cost is complete, and names the lines left out when it is not", async () => {
    const cost1 = cost({ complete: false, total_a: "100", not_evaluated_a: ["sys/c FIXTURE-MFR:FIXCAP#A"],
      unpriced_a: ["sys/x FIXTURE-MFR:NOPRICE#A"] });
    serve(routes(bom([line()]), valid(), { [`/bom-diff?revision_a=${RID}&revision_b=${RID}&kind=ENGINEERING&snapshot=${SNAP}`]:
      [200, { cost: cost1 }] }));
    render(<BomPage id={RID} />);
    fireEvent.change(await screen.findByLabelText("Sourcing snapshot"), { target: { value: SNAP } });
    const box = await screen.findByLabelText("Cost");
    expect(within(box).getByRole("alert").textContent).toMatch(/Incomplete: no total/);
    expect(within(box).getByText("sys/c FIXTURE-MFR:FIXCAP#A")).toBeTruthy();
    expect(within(box).getByText("sys/x FIXTURE-MFR:NOPRICE#A")).toBeTruthy();
    expect(within(box).getByText("FIXTURE")).toBeTruthy();
    expect(within(box).queryByText(/Every line is priced/)).toBeNull();
  });

  it("shows a line whose effectivity is an error as an error, not as in or UNKNOWN", async () => {
    serve(routes(bom([line({ effectivity: { predicate: {}, truth: "E" } })]), valid()));
    render(<BomPage id={RID} />);
    const table = await screen.findByRole("table", { name: "BOM lines" });
    expect(within(table).getByText(/^error \(the predicate cannot be evaluated\)/)).toBeTruthy();
    expect(within(table).queryByText("in this variant")).toBeNull();
    expect(within(table).queryByText(/^UNKNOWN \(/)).toBeNull();
  });

  it("says when the cost is of an out-of-date BOM", async () => {
    serve(routes(bom([line()]), valid(), { [`/bom-diff?revision_a=${RID}&revision_b=${RID}&kind=ENGINEERING&snapshot=${SNAP}`]:
      [200, { cost: cost({ complete: false, stale_a: true }) }] }));
    render(<BomPage id={RID} />);
    fireEvent.change(await screen.findByLabelText("Sourcing snapshot"), { target: { value: SNAP } });
    const box = await screen.findByLabelText("Cost");
    expect(within(box).getByText(/This BOM is out of date/)).toBeTruthy();
    expect(within(box).queryByText(/Every line is priced/)).toBeNull();
    expect(within(box).getByText(/Incomplete: no total/)).toBeTruthy();
  });

  it("shows the total with the FIXTURE label when every line is priced", async () => {
    serve(routes(bom([line()]), valid(), { [`/bom-diff?revision_a=${RID}&revision_b=${RID}&kind=ENGINEERING&snapshot=${SNAP}`]:
      [200, { cost: cost() }] }));
    render(<BomPage id={RID} />);
    fireEvent.change(await screen.findByLabelText("Sourcing snapshot"), { target: { value: SNAP } });
    const box = await screen.findByLabelText("Cost");
    expect(within(box).getByText(/120 EUR/)).toBeTruthy();
    expect(within(box).getByText("FIXTURE")).toBeTruthy();
  });

  it("does not keep the lines of another design on screen when the address changes", async () => {
    const calls = serve({ ...routes(bom([line()]), valid()),
      [`/revisions/${OTHER}/boms`]: [200, { items: [] }] });
    const { rerender } = render(<BomPage key={RID} id={RID} />);
    await screen.findByRole("table", { name: "BOM lines" });
    rerender(<BomPage key={OTHER} id={OTHER} />);
    await waitFor(() => expect(screen.queryByRole("table", { name: "BOM lines" })).toBeNull());
    expect(await screen.findByRole("note")).toBeTruthy();
    expect(calls.some((c) => c.startsWith(`/revisions/${OTHER}/boms`))).toBe(true);
  });
});
