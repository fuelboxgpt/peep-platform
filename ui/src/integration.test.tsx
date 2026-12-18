import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { IntegrationPage } from "./pages/Integration";

function serve(routes: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const path = url.replace("/api/v1", "").replace(/[?&]limit=200/, "");
    const hit = routes[path];
    if (hit === undefined) return new Response(JSON.stringify({ code: "RESOURCE_NOT_FOUND", status: 404 }), { status: 404 });
    return new Response(JSON.stringify(hit), { status: 200, headers: { "Content-Type": "application/json" } });
  }));
}

const upload = (over: Record<string, unknown>) => ({ id: "u1", operation: "kicad.erc_report", filename: "erc.json",
  sha256: "a".repeat(64), size_bytes: 10, detected_type: "JSON", status: "ACCEPTED", reason_code: null, reason: null,
  scan_status: "SCAN_NOT_CONFIGURED", scan_engine: null, sandbox: {}, parsed: {}, artifact_id: "a1",
  manual_package_id: null, uploaded_by: "p", created_at: "2026-12-18T10:00:00Z", ...over });

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("integration page (S6-INTEG, read only)", () => {
  it("says a file without a scanner was not scanned, never clean, and shows a refusal code", async () => {
    serve({ "/tools": { items: [{ id: "t1", key: "fixture-tool", name: "FIXTURE tool", licence_model: "OPEN_SOURCE",
      licence_status: "UNKNOWN", licence_observed_at: null, install_status: "UNAVAILABLE", installed_version: null,
      discovered_at: "2026-12-18T10:00:00Z", fixture: true, adapters: [] }], operations: [{ name: "kicad.erc_report",
      allowed_types: ["JSON"], max_bytes: 1, description: "" }] },
      "/uploads": { items: [upload({}), upload({ id: "u2", status: "REJECTED", reason_code: "UPLOAD_ARCHIVE_UNSAFE",
        scan_status: "NOT_RUN", artifact_id: null })], next_cursor: null } });
    render(<IntegrationPage />);
    expect(await screen.findByText("Not scanned (no scanner configured)")).toBeTruthy();
    expect(screen.queryByText("Clean")).toBeNull();
    expect(screen.getByText("Refused: UPLOAD_ARCHIVE_UNSAFE")).toBeTruthy();
    expect(screen.getByText("Not found")).toBeTruthy();
    expect(screen.getByText(/UNKNOWN/)).toBeTruthy();
    expect(screen.getAllByText("FIXTURE").length).toBe(1);
  });
});
