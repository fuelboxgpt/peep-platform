import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { RevisionPage } from "./pages/Revision";
import { VariantPage } from "./pages/Variant";

const RID = "11111111-1111-4111-8111-111111111111";
const VID = "22222222-2222-4222-8222-222222222222";
const PID = "33333333-3333-4333-8333-333333333333";

function serve(routes: Record<string, [number, unknown]>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    const hit = routes[path];
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    return new Response(JSON.stringify(hit[1]), { status: hit[0], headers: { "Content-Type": "application/json" } });
  }));
}

const revision = (over: Record<string, unknown> = {}) => ({
  revision_id: RID, variant_id: VID, parent_revision_id: null, state: "DRAFT", freeze_class: null, version: 7,
  etag: '"rev-7"', created_at: "2026-12-08T01:00:00Z", created_by: PID, frozen_at: null, rejected_at: null,
  content_hash: null, lockfile_hash: null, fixture: true,
  packages: [{ package_id: "topo.inverters", version: "2.3.0", label: "FIXTURE topology (test data)", fixture: true }],
  ...over,
});

afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.location.hash = ""; });

describe("pages", () => {
  it("revision page shows state, version and the FIXTURE warning", async () => {
    serve({ [`/revisions/${RID}`]: [200, revision()], [`/variants/${VID}`]: [200, { variant_id: VID, product_id: PID, variant_code: "V1" }],
      [`/products/${PID}`]: [200, { product_id: PID, project_id: PID, product_code: "INV", name: "FIXTURE" }] });
    render(<RevisionPage id={RID} />);
    expect(await screen.findByText(/Built on knowledge packages that contain FIXTURE/)).toBeTruthy();
    expect(screen.getAllByText("FIXTURE").length).toBeGreaterThanOrEqual(1);         // the title block badge
    expect(within(screen.getByRole("group", { name: "Design" })).getByText("7")).toBeTruthy();   // version in the title block
    fireEvent.click(screen.getByRole("tab", { name: /Lockfile/ }));
    expect(await screen.findByText("topo.inverters")).toBeTruthy();
    const row = screen.getByText("topo.inverters").closest("tr") as HTMLElement;
    expect(row.textContent).toContain("FIXTURE");                                      // the package's own badge (PR-UI01B-018)
    expect(screen.getByTitle("FIXTURE topology (test data)")).toBeTruthy();            // full label kept as the tooltip
  });
  it("a frozen revision without a stored hash shows UNKNOWN, not a made-up value", async () => {
    serve({ [`/revisions/${RID}`]: [200, revision({ state: "FROZEN", freeze_class: "WORKING", frozen_at: "2026-12-08T02:00:00Z",
      fixture: false, packages: [] })] });
    render(<RevisionPage id={RID} />);
    fireEvent.click(await screen.findByRole("tab", { name: /Review and freeze/ }));
    expect((await screen.findAllByText("UNKNOWN")).length).toBe(2);
    expect(screen.queryByText(/Built on knowledge packages that contain/)).toBeNull();
  });
  it("variant page lists designs and offers a new design only when no draft is open", async () => {
    serve({ [`/variants/${VID}`]: [200, { variant_id: VID, product_id: PID, variant_code: "V1" }],
      [`/variants/${VID}/revisions`]: [200, { items: [revision({ state: "FROZEN", freeze_class: "WORKING" })], next_cursor: null }] });
    render(<VariantPage id={VID} />);
    expect(await screen.findByText("Start a new design")).toBeTruthy();
    expect(screen.getByText(`New design from ${RID.slice(0, 8)}`)).toBeTruthy();
  });
  it("a design pinning packages that are not FIXTURE is not called 'no packages pinned yet'", async () => {
    serve({ [`/variants/${VID}`]: [200, { variant_id: VID, product_id: PID, variant_code: "V1" }],
      [`/variants/${VID}/revisions`]: [200, { items: [revision({ fixture: false,
        packages: [{ package_id: "topo.x", version: "1.0.0", label: "sourced", fixture: false }] })], next_cursor: null }] });
    render(<VariantPage id={VID} />);
    expect(await screen.findByText("1 package")).toBeTruthy();
    expect(screen.queryByText("no packages pinned yet")).toBeNull();
    expect(screen.queryByText("FIXTURE")).toBeNull();
  });
  it("app says when the package state cannot be read, instead of hiding it", async () => {
    serve({ "/session": [200, { user_id: PID, tenant_id: PID, organisation_id: PID, display_name: "u", auth_mode: "LOCAL_SINGLE_USER" }],
      "/health": [503, { status: "degraded", database: false, identity_installed: false, packages_complete: null }],
      "/projects": [200, { items: [], next_cursor: null }] });
    render(<App />);
    expect(await screen.findByText(/could not be read right now/)).toBeTruthy();
  });
  it("app shows a failed sign-out instead of failing silently", async () => {
    serve({ "/session": [200, { user_id: PID, tenant_id: PID, organisation_id: PID, display_name: "u", auth_mode: "LOCAL_SINGLE_USER" }],
      "/health": [200, { status: "ok", database: true, identity_installed: true, packages_complete: true }],
      "/packages": [200, { items: [], next_cursor: null, shipped_complete: true, shipped_problems: [] }],
      "/projects": [200, { items: [], next_cursor: null }],
      "/session:logout": [403, { code: "FORBIDDEN", status: 403, user_message: "refused" }] });
    render(<App />);
    (await screen.findByText("Sign out")).click();
    expect(await screen.findByText("Sign-out failed.")).toBeTruthy();
  });
  it("app asks for the PEEP shortcut when not signed in", async () => {
    serve({ "/session": [401, { code: "UNAUTHENTICATED", status: 401 }] });
    render(<App />);
    expect(await screen.findByText("You are not signed in.")).toBeTruthy();
  });
  it("app warns when the shipped packages are incomplete", async () => {
    serve({ "/session": [200, { user_id: PID, tenant_id: PID, organisation_id: PID, display_name: "PC01\\fixture", auth_mode: "LOCAL_SINGLE_USER" }],
      "/health": [200, { status: "ok", database: true, identity_installed: true, packages_complete: false }],
      "/packages": [200, { items: [], next_cursor: null, shipped_complete: false,
        shipped_problems: [{ file: "topo.inverters@2.3.0.json", package: "topo.inverters@2.3.0", code: "PACKAGE_IMMUTABLE", message: "FIXTURE" }] }],
      "/projects": [200, { items: [], next_cursor: null }] });
    render(<App />);
    expect(await screen.findByText("Knowledge packages incomplete.")).toBeTruthy();
    expect(await screen.findByText(/PACKAGE_IMMUTABLE/)).toBeTruthy();
  });
});
