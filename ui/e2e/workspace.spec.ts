// UI-01a browser test (packet §4 criterion 2, workspace part): sign in the way the launcher does, create a project,
// product, variant and design in the page, then see the version, the FIXTURE badge and the edit check. FIXTURE data only.
import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const KEY = process.env.PEEP_E2E_INSTALL_KEY
  ?? readFileSync(fileURLToPath(new URL("../../secrets/install_key", import.meta.url)), "utf8").trim();

async function signIn(page: Page) {
  const t = await page.request.post("/api/v1/session:ticket", { data: { install_key: KEY } });
  expect(t.status()).toBe(201);
  await page.goto((await t.json()).login_url);                 // the one-time link: 303 to the page with the cookie
  await expect(page).toHaveURL(/\/(#.*)?$/);
}

test("workspace flow, FIXTURE badge, edit check, sign out", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (m) => { if (m.type() === "error") problems.push(m.text()); });
  page.on("pageerror", (e) => problems.push(String(e)));

  const first = await page.request.get("/");
  expect(first.headers()["content-security-policy"]).toContain("script-src 'self'");
  await page.goto("/");
  await expect(page.getByText("You are not signed in.")).toBeVisible();

  await signIn(page);
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();
  await expect(page.getByText("Knowledge packages incomplete.")).toHaveCount(0);    // the install loaded all six

  const code = "E2E-" + Date.now().toString(36).toUpperCase();
  const project = page.getByRole("form", { name: "New project" });
  await project.getByLabel("Project code").fill(code);
  await project.getByLabel("Name").fill("FIXTURE e2e project");
  await project.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: code }).click();

  const product = page.getByRole("form", { name: "New product" });
  await product.getByLabel("Product code").fill("INV");
  await product.getByLabel("Name").fill("FIXTURE inverter");
  await product.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: "INV" }).click();

  const variant = page.getByRole("form", { name: "New variant" });
  await variant.getByLabel("Variant code").fill("V1");
  await variant.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: "V1" }).click();

  await page.getByRole("button", { name: "Start a new design" }).click();
  await expect(page).toHaveURL(/#\/revisions\/[0-9a-f-]{36}$/);
  const rid = page.url().split("/").pop() as string;
  await expect(page.getByText("DRAFT").first()).toBeVisible();
  await expect(page.locator(".titleblock")).toContainText("none pinned");

  // build a little structure through the API with the browser's own session (the structure pages come in UI-01b)
  const r1 = await page.request.get(`/api/v1/revisions/${rid}`);
  const etag = r1.headers()["etag"] as string;
  expect(etag).toBe('"rev-1"');
  const root = await page.request.post(`/api/v1/revisions/${rid}/system-root`, { headers: { "If-Match": etag },
    data: { root_type_key: "sys.product_root", package_ref: "sys.roots@1.0.0" } });
  expect(root.status()).toBe(201);
  const stage = await page.request.post(`/api/v1/revisions/${rid}/stages`, {
    headers: { "If-Match": root.headers()["etag"] as string, "Idempotency-Key": crypto.randomUUID() },
    data: { stage_path: "sys/dclink[1]", topology: "dcl/2w@1.0.0", configuration: {} } });
  expect(stage.status()).toBe(201);
  // a second tab still holding rev-1 is refused
  const stale = await page.request.post(`/api/v1/revisions/${rid}/contexts`, { headers: { "If-Match": etag },
    data: { context_type: "DESIGN_WIDE", key: "DESIGN_WIDE" } });
  expect(stale.status()).toBe(409);
  expect((await stale.json()).code).toBe("REVISION_CONFLICT");

  await page.getByRole("button", { name: "Reload" }).click();
  await expect(page.getByText(/Built on knowledge packages that contain FIXTURE/)).toBeVisible();
  await page.getByRole("tab", { name: /Lockfile/ }).click();
  await expect(page.getByRole("cell", { name: "topo.dclinks" })).toBeVisible();
  await expect(page.getByRole("group", { name: "Design" }).getByTitle(/Changes with every edit/)).toHaveText("3");  // version 3 after two edits

  await page.getByRole("link", { name: "Knowledge packages" }).click();
  // one row per shipped topo.inverters version (2.3.0 … 2.13.0 after S3); the count grows with every stage, so the
  // check is that the package family is listed, not a fixed number (same lesson as the CI stack count, d8b63bd)
  await expect(page.getByText("topo.inverters", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("methods.modulation", { exact: true })).toBeVisible();   // the first METHOD package

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByText("You are signed out.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("You are not signed in.")).toBeVisible();

  // the only console errors allowed are the expected 401 answers while signed out
  expect(problems.filter((p) => !/401/.test(p))).toEqual([]);
});
