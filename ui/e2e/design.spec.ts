// UI-01b browser test (packet §4 criterion 2, full flow through the page): structure, parameters, submit, WORKING freeze,
// lockfile verify; and the two-tab conflict message (criterion 3). FIXTURE data only: the values are the S1 worksheet
// FIXTURE values used by the API tests (415 V line-to-line; 20 kHz switching frequency, ASSUMED).
import { expect, test, type Locator, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const KEY = process.env.PEEP_E2E_INSTALL_KEY
  ?? readFileSync(fileURLToPath(new URL("../../secrets/install_key", import.meta.url)), "utf8").trim();

async function signIn(page: Page) {
  const t = await page.request.post("/api/v1/session:ticket", { data: { install_key: KEY } });
  expect(t.status()).toBe(201);
  await page.goto((await t.json()).login_url);
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();
}

async function newDesign(page: Page): Promise<string> {
  const code = "E2E-D-" + Date.now().toString(36).toUpperCase();
  const f = page.getByRole("form", { name: "New project" });
  await f.getByLabel("Project code").fill(code);
  await f.getByLabel("Name").fill("FIXTURE design flow");
  await f.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: code }).click();
  const p = page.getByRole("form", { name: "New product" });
  await p.getByLabel("Product code").fill("INV");
  await p.getByLabel("Name").fill("FIXTURE inverter");
  await p.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: "INV" }).click();
  const v = page.getByRole("form", { name: "New variant" });
  await v.getByLabel("Variant code").fill("V1");
  await v.getByRole("button", { name: "Create" }).click();
  await page.getByRole("link", { name: "V1" }).click();
  await page.getByRole("button", { name: "Start a new design" }).click();
  await expect(page).toHaveURL(/#\/revisions\/[0-9a-f-]{36}$/);
  return page.url();
}

/** Select the option whose text starts with `prefix` (labels carry extra description after the reference). */
async function pick(select: Locator, prefix: string) {
  const texts = await select.locator("option").allTextContents();
  const i = texts.findIndex((t) => t.trim().startsWith(prefix));
  expect(i, `option starting with ${prefix} in ${JSON.stringify(texts)}`).toBeGreaterThanOrEqual(0);
  await select.selectOption({ index: i });
}

async function done(page: Page, what: string) {
  await expect(page.getByText(`${what}: done.`)).toBeVisible();
}

test("full design flow through the page: structure, parameters, submit, freeze, lockfile", async ({ page }) => {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(String(e)));
  await signIn(page);
  await newDesign(page);

  await page.getByRole("form", { name: "Add the system root" }).getByRole("button", { name: "Add system root" }).click();
  await done(page, "System root");

  const stage = page.getByRole("form", { name: "Add a stage" });
  await pick(stage.getByLabel("Topology"), "inv.vsi2l/3w@1.2.0");
  await stage.getByLabel("Stage name (slot)").fill("inverter");
  await expect(stage.getByLabel(/PHASE values/)).toHaveValue("A, B, C");          // the package default, shown
  await stage.getByLabel(/Option reverse_path_impl/).fill("CO_PACKED_DIODE");
  await stage.getByRole("button", { name: "Add stage" }).click();
  await done(page, "Stage");
  await pick(stage.getByLabel("Topology"), "dcl/2w@1.0.0");
  await stage.getByLabel("Stage name (slot)").fill("dclink");
  await stage.getByRole("button", { name: "Add stage" }).click();
  await done(page, "Stage");

  const bind = page.getByRole("form", { name: "Bind two ports" });
  await bind.getByLabel("First port").selectOption({ label: "sys/dclink[1]:DC_2W (DC_BUS_2W)" });
  await bind.getByLabel("Second port").selectOption({ label: "sys/inverter[1]:DC_IN (DC_BUS_2W)" });
  await bind.getByRole("button", { name: "Connect" }).click();
  await done(page, "Binding");
  await page.locator('.tree details[title="sys/inverter[1]/leg[C]"] > summary').click();     // leg[C] starts collapsed
  await expect(page.locator('.tree [title="sys/inverter[1]/leg[C]/S_lo"]')).toBeVisible();
  // F.11 counts of the inverter stage on the structure page (N-122): 10 objects, 56 terminals, 5 + 12 nets, 50, 6, 8
  const inverterRow = page.getByRole("table", { name: "Stage counts" }).getByRole("row").filter({ hasText: "sys/inverter[1]" });
  for (const [k, v] of [["design_objects", "10"], ["virtual_terminals", "56"], ["power_nets", "5"], ["gate_nets", "12"],
    ["net_memberships", "50"], ["terminals_in_no_net", "6"], ["ports", "8"]]) {
    await expect(inverterRow.locator(`td[data-count="${k}"]`)).toHaveText(v as string);
  }

  await page.getByRole("tab", { name: /Parameters/ }).click();
  await page.getByRole("button", { name: "Create the DESIGN_WIDE context" }).click();
  await done(page, "DESIGN_WIDE context");
  const entry = page.getByRole("form", { name: "Enter a parameter value" });
  await entry.getByLabel("Element").selectOption({ label: "sys/inverter[1]:AC_OUT (AC_3PH_3W)" });
  await pick(entry.getByLabel("Parameter"), "port.ac_3ph.v_ll_rms");
  await entry.getByLabel("Status").selectOption("SPECIFIED");
  await entry.getByLabel("Value", { exact: true }).fill("415");
  await expect(entry.getByLabel("Unit", { exact: true })).toHaveValue("V");                        // the definition's unit
  await entry.getByLabel(/Source/).fill("FIXTURE: S1 worksheet");
  await entry.getByRole("button", { name: "Save value" }).click();
  await done(page, "Parameter");
  await entry.getByLabel("Element").selectOption({ label: "sys/inverter[1] (inv.vsi2l.stage)" });
  await pick(entry.getByLabel("Parameter"), "inv.vsi2l.stage.f_sw");
  await entry.getByLabel("Status").selectOption("ASSUMED");
  await entry.getByLabel("Value", { exact: true }).fill("20");
  await entry.getByLabel("Unit", { exact: true }).fill("kHz");
  await entry.getByRole("button", { name: "Save value" }).click();
  await done(page, "Parameter");
  const grid = page.locator("#parameters table");
  await expect(grid).toContainText("415 V");
  await expect(grid).toContainText("20 kHz");

  await page.getByRole("tab", { name: /Structure/ }).click();
  await page.getByRole("button", { name: "Check the structure" }).click();
  await done(page, "Structure check");
  await expect(page.getByText(/^Structure check: (no findings|\d+ findings?)/)).toBeVisible();   // result tied to its version (PR-UI01B-015)
  await page.getByRole("tab", { name: /Review and freeze/ }).click();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await done(page, "Submit");
  await expect(page.getByText("In review: the design cannot change.")).toBeVisible();
  await page.getByRole("button", { name: "Check RELEASE conditions" }).click();                  // S2-REL: nothing stored
  await expect(page.getByRole("status", { name: "RELEASE conditions" })).toContainText("P9 Verification evidence");
  await page.getByRole("button", { name: "Freeze (WORKING)" }).click();
  await expect(page.getByText("Freeze passed.")).toBeVisible();
  await expect(page.getByRole("group", { name: "Design" })).toContainText("FROZEN");
  await page.getByRole("button", { name: "Replay and verify" }).click();                         // S2-REL replay
  await expect(page.getByRole("status", { name: "Replay report" })).toContainText("Nothing to replay");

  await page.getByRole("tab", { name: /Lockfile/ }).click();
  await page.getByRole("button", { name: "Verify lockfile" }).click();
  await expect(page.getByText("Lockfile verified.")).toBeVisible();
  await page.getByRole("button", { name: "Show lockfile" }).click();
  await expect(page.locator("pre.json")).toContainText("topo.inverters");
  expect(problems).toEqual([]);
});

test("a second tab with an old copy gets the conflict message and the latest version", async ({ page, context }) => {
  await signIn(page);
  const url = await newDesign(page);
  const other = await context.newPage();                       // same browser profile: same session
  await other.goto(url);
  await expect(other.getByRole("button", { name: "Add system root" })).toBeVisible();

  await page.getByRole("button", { name: "Add system root" }).click();
  await done(page, "System root");
  await other.getByRole("button", { name: "Add system root" }).click();             // still holds version 1
  await expect(other.getByText(/changed in another tab or window/)).toBeVisible();
  await expect(other.getByRole("form", { name: "Add a stage" })).toBeVisible();     // reloaded: the root now exists
});
