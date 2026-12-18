// S7-CAT: the read-only MCU catalogue page (A-68) shows devices, one revision's errata, FIXTURE labels and UNKNOWN values.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { McuCataloguePage } from "./pages/McuCatalogue";
import { href, parse } from "./route";

function serve(routes: Record<string, [number, unknown]>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const hit = routes[url.replace("/api/v1", "")];
    if (!hit) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    return new Response(JSON.stringify(hit[1]), { status: hit[0], headers: { "Content-Type": "application/json" } });
  }));
}
const FIX = { label: "FIXTURE", status: "REVIEW_REQUIRED" };
const dev = { package_id: "mcu.fix", version: "1.0.0", content_hash: "0".repeat(64), fixture: true, family_key: "F",
  vendor: "ST", family_name: "STM32G4", device_key: "FIXTURE-DEV-1", part_number: null, silicon_revisions: ["FIXREV-A", "FIXREV-B"] };
const detail = { ...dev, revision: { revision: "FIXREV-B", prov: FIX, errata: [{ id: "FIXERR-9", peripheral: "FIX_ADC0",
  condition: "FIXTURE condition", workaround: "FIXTURE workaround", severity: "HIGH", prov: FIX }] },
  device: { core: { type: { unknown: true } }, temperature_grade: { value: "FIXTURE-GRADE", prov: FIX },
    peripherals: [{ key: "FIX_ADC0", type: "ADC", capabilities: { channels: { value: 4, prov: FIX }, resolution_bits: { unknown: true } } }],
    memory: [{ key: "FIX_FLASH0", kind: "FLASH", size_bytes: { value: 1111, prov: FIX } }] } };
const tc = { toolchain_id: "t1", name: "FIXTURE-CC", version: "0.0.1", target: "FIXTURE-TARGET", flags: ["-O1", "-Wall"],
  flags_hash: "0".repeat(64), linker: null, sdk_version: null, container_image_digest: null, licence_status: "UNKNOWN",
  fixture: true, registered_at: "2026-12-18T00:00:00Z" };

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("MCU catalogue page", () => {
  it("has its own route", () => {
    expect(parse(href.mcu())).toEqual({ page: "mcu" });
    expect(parse("#/mcu-catalogue/x").page).toBe("unknown");
  });
  it("lists devices and toolchains, and shows one revision's errata with FIXTURE labels and UNKNOWN values", async () => {
    const url = "/mcu-devices/mcu.fix/1.0.0/FIXTURE-DEV-1?revision=FIXREV-B";
    serve({ "/mcu-devices?limit=200": [200, { items: [dev], next_cursor: null }], [url]: [200, detail],
      "/toolchains?limit=200": [200, { items: [tc], next_cursor: null }] });
    render(<McuCataloguePage />);
    expect(await screen.findByText("FIXTURE-DEV-1")).toBeTruthy();
    expect(await screen.findByText("FIXTURE-CC")).toBeTruthy();
    expect(screen.getAllByText("FIXTURE").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("UNKNOWN").length).toBeGreaterThanOrEqual(1);              // part number
    fireEvent.click(screen.getByText("FIXREV-B"));
    expect(await screen.findByText("FIXTURE condition")).toBeTruthy();
    expect(screen.getByText("FIXERR-9", { exact: false })).toBeTruthy();
    expect(screen.getByText(/resolution_bits:/).textContent).toBe("resolution_bits: UNKNOWN");   // never "undefined"
    expect(screen.getByText(/^Core:/).textContent).toMatch(/Core: UNKNOWN/);
    expect(screen.getByText(/channels:/).textContent).toBe("channels: 4 FIXTURE");
    expect(screen.getByText(/FLASH FIX_FLASH0/)).toBeTruthy();
  });
  it("says when nothing is loaded and shows a refusal", async () => {
    serve({ "/mcu-devices?limit=200": [200, { items: [], next_cursor: null }], "/toolchains?limit=200": [200, { items: [], next_cursor: null }] });
    render(<McuCataloguePage />);
    expect(await screen.findByText("No MCU catalogue is loaded.")).toBeTruthy();
    expect(await screen.findByText("No toolchain is registered.")).toBeTruthy();
    cleanup();
    serve({});
    render(<McuCataloguePage />);
    expect((await screen.findAllByText("RESOURCE_NOT_FOUND")).length).toBeGreaterThan(0);
  });
});
