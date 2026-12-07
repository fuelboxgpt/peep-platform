import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, getAll, send, toError } from "./api";

afterEach(() => vi.unstubAllGlobals());

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });

describe("api", () => {
  it("turns an N.7 problem document into an ApiError with the catalogue code", async () => {
    const e = await toError(json(409, { code: "REVISION_CONFLICT", user_message: "Reload the design", status: 409 }));
    expect(e).toBeInstanceOf(ApiError);
    expect([e.code, e.status, e.message]).toEqual(["REVISION_CONFLICT", 409, "Reload the design"]);
  });
  it("keeps a usable error when the body is not a problem document", async () => {
    const e = await toError(new Response("<html>bad gateway</html>", { status: 502, statusText: "Bad Gateway" }));
    expect([e.code, e.status]).toEqual(["INTERNAL_ERROR", 502]);
  });
  it("sends If-Match and Idempotency-Key and returns the ETag", async () => {
    const f = vi.fn(async () => json(201, { ok: true }, { ETag: '"rev-4"' }));
    vi.stubGlobal("fetch", f);
    const r = await send("POST", "/revisions/x/stages", { body: { a: 1 }, ifMatch: '"rev-3"', idempotencyKey: "k1" });
    expect(r.etag).toBe('"rev-4"');
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/revisions/x/stages");
    expect(init.headers).toMatchObject({ "If-Match": '"rev-3"', "Idempotency-Key": "k1", "Content-Type": "application/json" });
    expect(init.credentials).toBe("same-origin");
  });
  it("follows next_cursor until the last page", async () => {
    const f = vi.fn()
      .mockResolvedValueOnce(json(200, { items: [1, 2], next_cursor: "c1" }))
      .mockResolvedValueOnce(json(200, { items: [3], next_cursor: null }));
    vi.stubGlobal("fetch", f);
    expect(await getAll<number>("/projects")).toEqual([1, 2, 3]);
    expect((f.mock.calls[1] as unknown as [string])[0]).toBe("/api/v1/projects?limit=200&cursor=c1");
  });
});
