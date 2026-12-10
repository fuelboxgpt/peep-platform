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
  await expect(select.locator("option").filter({ hasText: prefix }).first()).toBeAttached();     // the list may still be loading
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
  await expect(page.getByRole("status", { name: "Freeze result" })).toContainText("Freeze passed: frozen as WORKING; recorded assessment UNKNOWN");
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

/** Enter one value in the selected context with the entry form of the Parameters panel. */
async function enter(page: Page, o: { context?: string; element: string; parameter: string; status: string; value: string; unit?: string;
  source?: string; choose?: boolean }) {
  if (o.context) await page.locator("#parameters").getByLabel("Context").selectOption(o.context);
  const entry = page.getByRole("form", { name: "Enter a parameter value" });
  await entry.getByLabel("Element").selectOption({ label: o.element });
  await pick(entry.getByLabel("Parameter"), o.parameter);
  await entry.getByLabel("Status").selectOption(o.status);
  if (o.choose) await entry.getByLabel(/^Value/).selectOption(o.value);
  else await entry.getByLabel("Value", { exact: true }).fill(o.value);
  if (o.unit !== undefined) await entry.getByLabel("Unit", { exact: true }).fill(o.unit);
  if (o.source) await entry.getByLabel(/Source/).fill(o.source);
  await entry.getByRole("button", { name: "Save value" }).click();
  await done(page, "Parameter");
}

// UI-02 (finding PR-S2ST-011): the S2 chain through the page, against the real API. FIXTURE data only: the values are
// those of the API test of the same chain (tests/db/test_s2runb_api.py: 415 V required, SVPWM, headroom 0.05, lowest
// DC voltage 700 V and 650 V at two operating points); rule TC-05 and method dc.min_voltage_2l come from the shipped
// FIXTURE packages. The page shows what PEEP calculated; this test asserts no number of its own except those entered.
test("S2 chain through the page: requirement, allocation, plan, operating points, run, evidence, freeze, replay", async ({ page }) => {
  test.setTimeout(180_000);                                     // one long flow: about 120 page actions
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(String(e)));
  await signIn(page);
  await newDesign(page);
  const chain = page.getByRole("navigation", { name: "Design chain" });
  const step = (name: string) => chain.getByRole("button", { name: new RegExp(`^\\d\\. ${name}:`) });
  await expect(step("Requirements")).toHaveAccessibleName(/missing/);
  await expect(step("Run")).toHaveAccessibleName(/not known, no run known to this page/);

  // structure: the 2-level inverter (topology revision 1.3.0 offers the DC-link analysis and rule TC-05) and a DC link
  await page.getByRole("form", { name: "Add the system root" }).getByRole("button", { name: "Add system root" }).click();
  await done(page, "System root");
  const stage = page.getByRole("form", { name: "Add a stage" });
  await pick(stage.getByLabel("Topology"), "inv.vsi2l/3w@1.3.0");
  await stage.getByLabel("Stage name (slot)").fill("inverter");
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

  // 1. requirements: create with a value, create one UNKNOWN (never a default), edit, delete
  await step("Requirements").click();
  await page.getByRole("button", { name: "New requirement" }).click();
  let form = page.getByRole("form", { name: "New requirement" });
  await form.getByLabel(/Short reference/).fill("REQ-AC-01");
  await form.getByLabel(/What is required/).fill("FIXTURE: deliver the line-to-line RMS voltage at the AC output");
  await form.getByLabel(/Source/).fill("FIXTURE customer spec §3.1");
  await form.getByLabel("How it will be checked").selectOption("ANALYSIS");
  await form.getByLabel("The value must be").selectOption("MIN");
  await form.getByRole("button", { name: "Create requirement" }).click();                 // no value entered: refused by the page
  await expect(form.getByRole("alert")).toContainText("Enter a decimal number");
  await form.getByLabel("Value", { exact: true }).fill("0x190");                           // not a decimal number: never read as 400
  await form.getByRole("button", { name: "Create requirement" }).click();
  await expect(form.getByRole("alert")).toContainText("Enter a decimal number");
  await form.getByLabel("Value", { exact: true }).fill("400");
  await form.getByRole("button", { name: "Create requirement" }).click();                 // no unit: refused by the page (PR-UI02-005)
  await expect(form.getByRole("alert")).toContainText('Enter the unit, or tick "no unit"');
  await form.getByLabel("Unit", { exact: true }).fill("V");
  await form.getByRole("button", { name: "Create requirement" }).click();
  await done(page, "Requirement created");
  const reqs = page.getByRole("table", { name: "Requirements" });
  await expect(reqs).toContainText("at least 400 V");
  await page.getByRole("button", { name: "New requirement" }).click();
  form = page.getByRole("form", { name: "New requirement" });
  await form.getByLabel(/Short reference/).fill("REQ-TMP-02");
  await form.getByLabel(/What is required/).fill("FIXTURE: a requirement whose value is not known yet");
  await form.getByLabel(/Source/).fill("FIXTURE");
  await form.getByLabel("How it will be checked").selectOption("TEST");
  await form.getByLabel("The value must be").selectOption("MAX");
  await form.getByLabel(/The value is not known yet/).check();
  await form.getByLabel(/Why the value is not known yet/).fill("FIXTURE: waiting for the customer");
  await form.getByRole("button", { name: "Create requirement" }).click();
  await done(page, "Requirement created");
  const tmp = reqs.getByRole("row").filter({ hasText: "REQ-TMP-02" });
  await expect(tmp).toContainText("UNKNOWN");
  await expect(tmp).toContainText("waiting for the customer");
  await page.getByRole("button", { name: "Edit REQ-AC-01" }).click();
  form = page.getByRole("form", { name: "Edit requirement REQ-AC-01" });
  await expect(form.getByLabel("Value", { exact: true })).toHaveValue("400");
  await form.getByLabel("Value", { exact: true }).fill("415");
  await form.getByRole("button", { name: "Save requirement" }).click();
  await done(page, "Requirement saved");
  await expect(reqs).toContainText("at least 415 V");
  await page.getByRole("button", { name: "Delete REQ-TMP-02" }).click();
  await page.getByRole("button", { name: "Yes, delete" }).click();
  await done(page, "Requirement deleted");
  await expect(reqs).not.toContainText("REQ-TMP-02");
  await expect(step("Requirements")).toHaveAccessibleName(/done, 1 requirement/);

  // 2. allocation: DIRECT into rule TC-05; the same allocation again is refused by PEEP and the refusal is shown
  await step("Allocations").click();
  const alloc = page.getByRole("form", { name: "Allocate a requirement" });
  const allocate = async () => {
    await pick(alloc.getByLabel(/^Requirement/), "REQ-AC-01");
    await alloc.getByLabel("How it is used").selectOption("DIRECT");
    await alloc.getByLabel(/^Stage/).selectOption("sys/inverter[1]");
    await alloc.getByLabel(/Rule of the stage's topology/).fill("TC-05");
    await pick(alloc.getByLabel("Where the requirement applies"), "port AC_OUT");
    await pick(alloc.getByLabel("Rule input the requirement gives"), "port.ac_3ph.v_ll_rms_required");
    await alloc.getByRole("button", { name: "Allocate" }).click();
  };
  await allocate();
  await done(page, "Allocation");
  await expect(page.getByRole("table", { name: "Allocations" })).toContainText("input of rule TC-05");
  await allocate();
  await expect(alloc.getByRole("alert")).toContainText("RESOURCE_EXISTS");
  await expect(step("Allocations")).toHaveAccessibleName(/done, 1 allocation/);

  // 3. analysis plan: add the analysis the topology offers and let PEEP resolve its method
  await step("Analysis plan").click();
  const plan = page.getByRole("table", { name: "Analysis plan" });
  await plan.getByRole("button", { name: "Add to the plan: DC_LINK_MIN_VOLTAGE at sys/inverter[1]" }).click();
  await done(page, "Analysis added to the plan");
  await expect(step("Analysis plan")).toHaveAccessibleName(/needs attention, 1 analysis, 1 not resolved/);
  await plan.getByRole("button", { name: /Resolve the method: DC_LINK_MIN_VOLTAGE/ }).click();
  await done(page, "Method resolved");
  const row = plan.getByRole("row").filter({ hasText: "DC_LINK_MIN_VOLTAGE" });
  await expect(row).toContainText("dc.min_voltage_2l@1.0.0");
  await expect(row).toContainText("fixed by the topology");
  await expect(row).toContainText("Fidelity L1");
  await expect(row).toContainText("DRAFT");
  await expect(row).toContainText("FIXTURE");
  await expect(step("Analysis plan")).toHaveAccessibleName(/done/);

  // ...and a DERIVED allocation through that method: its result becomes the limit for the lowest DC voltage
  await step("Allocations").click();
  await pick(alloc.getByLabel(/^Requirement/), "REQ-AC-01");
  await alloc.getByLabel(/^How it is used/).selectOption("DERIVED");
  await alloc.getByLabel(/^Stage/).selectOption("sys/inverter[1]");
  await pick(alloc.getByLabel(/^Analysis whose method/), "DC_LINK_MIN_VOLTAGE");
  await pick(alloc.getByLabel(/^Method input the requirement gives/), "port.ac_3ph.v_ll_rms_required");
  await pick(alloc.getByLabel("Where the checked quantity is"), "port DC_IN");
  await pick(alloc.getByLabel(/^Quantity that is checked/), "port.dc_bus.v_dc_lo");
  await alloc.getByLabel(/^The checked quantity must be/).selectOption("GE");
  await alloc.getByLabel(/^If it does not hold/).selectOption("HARD");
  await alloc.getByRole("button", { name: "Allocate" }).click();
  await done(page, "Allocation");
  await expect(page.getByRole("table", { name: "Allocations" })).toContainText("must be at least that limit (HARD)");
  await expect(step("Allocations")).toHaveAccessibleName(/done, 2 allocations/);

  // 4. operating points and the values per point; design-wide inputs of the method
  await step("Operating points").click();
  await page.getByRole("button", { name: "Create the DESIGN_WIDE context" }).click();
  await done(page, "DESIGN_WIDE context");
  const env = page.getByRole("form", { name: "New operating points" });
  await env.getByLabel("Envelope name").fill("ENV-RUN");
  await env.getByLabel(/Operating point names/).fill("OP1, OP2");
  await env.getByRole("button", { name: "Create operating points" }).click();
  await done(page, "Operating points");
  await expect(page.getByRole("table", { name: "Operating points" })).toContainText("ENV-RUN/OP2");
  await expect(step("Operating points")).toHaveAccessibleName(/done, 2 operating points/);
  await enter(page, { context: "DESIGN_WIDE", element: "sys/inverter[1]:AC_OUT (AC_3PH_3W)", parameter: "port.ac_3ph.v_ll_rms", status: "SPECIFIED",
    value: "415", source: "FIXTURE: S1 worksheet" });
  await enter(page, { element: "sys/inverter[1] (inv.vsi2l.stage)", parameter: "inv.vsi2l.stage.f_sw", status: "ASSUMED", value: "20", unit: "kHz" });
  await enter(page, { element: "sys/inverter[1] (inv.vsi2l.stage)", parameter: "inv.vsi2l.stage.modulation", status: "SPECIFIED", value: "SVPWM",
    choose: true, source: "FIXTURE S2-RUN-b" });
  await enter(page, { element: "sys/inverter[1] (inv.vsi2l.stage)", parameter: "inv.vsi2l.stage.headroom", status: "SPECIFIED", value: "0.05",
    source: "FIXTURE S2-RUN-b" });
  await enter(page, { context: "ENV-RUN/OP1", element: "sys/inverter[1]:DC_IN (DC_BUS_2W)", parameter: "port.dc_bus.v_dc_lo", status: "SPECIFIED",
    value: "700", source: "FIXTURE S2-RUN-b" });
  const perPoint = page.getByRole("table", { name: "Values per operating point" });
  await expect(perPoint).toContainText("700 V");
  await expect(perPoint).toContainText("not entered");                                   // OP2 has no value yet: not assumed

  // 5. run with one operating value missing: the result is INCOMPLETE and the missing value is UNKNOWN, never a number
  await step("Run").click();
  await page.getByRole("button", { name: "Start a calculation run" }).click();
  const assessment = page.getByRole("status", { name: "Assessment" });
  const current = page.getByRole("status", { name: "Is the run current?" });
  await expect(assessment).toContainText("Assessment: INCOMPLETE");
  await expect(assessment).toContainText("UNKNOWN");
  await expect(current).toContainText("Design unchanged since this run");
  await expect(step("Run")).toHaveAccessibleName(/done, Completed with findings, INCOMPLETE/);

  // enter the missing value: the page says the shown run belongs to the earlier version (chain and panel agree); run again
  await step("Operating points").click();
  await enter(page, { context: "ENV-RUN/OP2", element: "sys/inverter[1]:DC_IN (DC_BUS_2W)", parameter: "port.dc_bus.v_dc_lo", status: "SPECIFIED",
    value: "650", source: "FIXTURE S2-RUN-b" });
  await expect(step("Run")).toHaveAccessibleName(/needs attention, .*design edited after this run/);
  await expect(step("Evidence")).toHaveAccessibleName(/needs attention, stored; design edited after this run/);
  await step("Run").click();
  await expect(current).toContainText("Design edited after this run");
  await page.getByRole("button", { name: "Run again" }).click();

  // The reference design as S1 builds it has six case-temperature terminals in no net. PEEP's verdict is INCOMPLETE and
  // names each one (AIB §6.2; tasks/S2/DECISIONS.md D-2). The rule itself passes; the verdict covers allocated rules only.
  const terminals = ["A", "B", "C"].flatMap((ph) => ["S_hi", "S_lo"].map((sw) => `sys/inverter[1]/leg[${ph}]/${sw}.TH_CASE`));
  await expect(assessment).toContainText("Assessment: INCOMPLETE");
  await expect(assessment).toContainText("Reasons (6):");
  for (const t of terminals) {
    await expect(assessment).toContainText(`STRUCTURAL FINDING: CV-02 ${t}: required terminal is in no net and not declared NOT_CONNECTED`);
  }
  await expect(assessment).not.toContainText("UNKNOWN:");                                 // the missing value is no longer a reason
  const covers = assessment.getByRole("note", { name: "What the verdict covers" });
  await expect(covers).toContainText("The verdict covers allocated rules only.");
  await expect(covers).toContainText("TC-06 at sys/inverter[1]");
  await expect(page.getByRole("table", { name: "Rule results" }).getByRole("row").filter({ hasText: "TC-05" })).toContainText("PASS");
  await expect(step("Run")).toHaveAccessibleName(/done, Completed with findings, INCOMPLETE/);

  // declare the six terminals "not connected" through the page, with the reason (FIXTURE: S2 models no thermal network)
  await assessment.getByRole("button", { name: "open the structure" }).click();
  await page.getByRole("button", { name: "Check the structure" }).click();
  await done(page, "Structure check");
  const declare = page.getByRole("form", { name: "Declare terminals not connected" });
  await expect(declare.getByRole("checkbox")).toHaveCount(6);
  await declare.getByRole("button", { name: "Select all" }).click();
  await expect(declare.getByRole("button", { name: "Declare 6 terminals not connected" })).toBeDisabled();   // no reason given yet
  await declare.getByLabel(/^Reason/).fill("FIXTURE: no thermal network modelled in S2");
  await declare.getByRole("button", { name: "Declare 6 terminals not connected" }).click();
  await done(page, "6 not-connected declarations");
  const declared = page.getByRole("table", { name: "Terminals declared not connected" });
  await expect(declared.getByRole("row")).toHaveCount(7);
  for (const t of terminals) await expect(declared.getByRole("row").filter({ hasText: t })).toContainText("FIXTURE: no thermal network modelled in S2");
  // the same terminal again: PEEP refuses, the refusal is shown next to the form, nothing changes
  await declare.getByLabel(/^Another terminal/).fill(terminals[0] as string);
  await declare.getByLabel(/^Reason/).fill("FIXTURE: a second reason");
  await declare.getByRole("button", { name: "Declare not connected" }).click();
  await expect(page.locator("#not-connected").getByRole("alert")).toContainText("RESOURCE_EXISTS");
  await expect(page.locator("#not-connected").getByRole("alert")).toContainText("is already declared NOT_CONNECTED");
  await expect(declared.getByRole("row")).toHaveCount(7);
  await page.getByRole("button", { name: "Check the structure" }).click();
  await done(page, "Structure check");
  await expect(page.locator("#structure").getByText(/^Structure check: /)).toBeVisible();
  await expect(page.locator("#structure .result").filter({ hasText: "Structure check:" })).not.toContainText("CV-02");
  await expect(declare.getByRole("checkbox")).toHaveCount(0);

  // a milestone, recorded through the page (S2-ST lock stages): asked once more, then listed
  await step("Freeze and release check").click();
  const milestone = page.getByRole("form", { name: "Record a milestone" });
  await milestone.getByLabel("Milestone to record").selectOption("PRODUCT_CONFIGURATION");
  await milestone.getByRole("button", { name: "Record milestone" }).click();
  await page.getByRole("alertdialog", { name: "Confirm the milestone" }).getByRole("button", { name: "Yes, record it" }).click();
  await expect(page.getByRole("table", { name: "Milestones" })).toContainText("Configuration locked");
  await milestone.getByLabel("Milestone to record").selectOption("PRODUCT_CONFIGURATION");            // again: PEEP refuses
  await milestone.getByRole("button", { name: "Record milestone" }).click();
  await page.getByRole("alertdialog", { name: "Confirm the milestone" }).getByRole("button", { name: "Yes, record it" }).click();
  await expect(page.locator("#milestones").getByRole("alert")).toContainText("LOCK_STAGE_PASSED");

  // run again: FEASIBLE, with PEEP's outputs per operating point and the rule results
  await step("Run").click();
  await expect(current).toContainText("Design edited after this run");
  await page.getByRole("button", { name: "Run again" }).click();
  await expect(assessment).toContainText("Assessment: FEASIBLE");
  await expect(assessment).not.toContainText("STRUCTURAL FINDING");
  await expect(covers).toContainText("The verdict covers allocated rules only.");          // FEASIBLE says what it covers, too
  await expect(covers).toContainText("TC-06 at sys/inverter[1]");
  await expect(current).toContainText("Design unchanged since this run");
  const outputs = page.getByRole("table", { name: "Method outputs" });
  for (const op of ["ENV-RUN/OP1", "ENV-RUN/OP2"]) {
    const r = outputs.getByRole("row").filter({ hasText: op });
    await expect(r).toContainText("v_dc_min");
    await expect(r).toContainText(/\d+(\.\d+)? V/);                                     // PEEP's number with its unit
    await expect(r).toContainText("OK");
    await expect(r).toContainText("dc.min_voltage_2l@1.0.0");
  }
  const rule = page.getByRole("table", { name: "Rule results" }).getByRole("row").filter({ hasText: "TC-05" });
  await expect(rule).toContainText("PASS");
  await expect(rule).toContainText("governing: ENV-RUN/OP2");
  await expect(rule).toContainText(/\d+(\.\d+)? V/);                                     // the margin, with its unit
  await expect(rule).toContainText("requirement REQ-AC-01");
  const derived = page.getByRole("table", { name: "Rule results" }).getByRole("row").filter({ hasText: "dc_link_min_voltage" });
  await expect(derived).toHaveCount(2);                                                  // the DERIVED rule, once per operating point
  for (const op of ["ENV-RUN/OP1", "ENV-RUN/OP2"]) {
    await expect(derived.filter({ hasText: op })).toContainText("PASS");
    await expect(derived.filter({ hasText: op })).toContainText("result of method dc.min_voltage_2l@1.0.0");
  }
  await expect(step("Run")).toHaveAccessibleName(/done, Completed, FEASIBLE/);

  // 6. evidence: metadata, the document, download
  await page.getByRole("button", { name: "Show the evidence of this run" }).click();
  const ev = page.locator("#evidence");
  await expect(ev.getByLabel("Evidence", { exact: true })).toContainText("CALCULATION");
  await expect(ev.getByLabel("Evidence", { exact: true })).toContainText(/[0-9a-f]{64}/);
  await expect(ev.getByLabel("Evidence", { exact: true })).toContainText(/\d+ bytes/);
  await ev.getByRole("button", { name: "View the document" }).click();
  await expect(ev.getByLabel("Evidence document")).toContainText('"output_hash"');
  const download = page.waitForEvent("download");
  await ev.getByRole("button", { name: "Download the document" }).click();
  expect((await download).suggestedFilename()).toMatch(/^peep-evidence-[0-9a-f-]{36}\.json$/);
  const links = ev.getByRole("table", { name: "Evidence links" });                        // S2-ST: what the evidence supports
  await expect(links.getByRole("row").filter({ hasText: "CONSTRAINT_RESULT" }).first()).toContainText("sys/inverter[1]");
  await expect(links.getByRole("row").filter({ hasText: "METHOD_OUTPUT" }).first()).toContainText("ENV-RUN/OP");
  await expect(ev).not.toContainText('{"target_kind"');
  await expect(step("Evidence")).toHaveAccessibleName(/done, stored/);

  // 7. submit; PEEP's own check P7 now says the run is current; RELEASE check P1–P9; WORKING freeze names the run
  await step("Freeze and release check").click();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await done(page, "Submit");
  await step("Run").click();
  await expect(current).toContainText("Current (PEEP check P7).");
  await expect(step("Run")).toHaveAccessibleName(/done, Completed, FEASIBLE/);
  await step("Freeze and release check").click();
  await page.getByRole("button", { name: "Check RELEASE conditions" }).click();
  const release = page.getByRole("status", { name: "RELEASE conditions" });
  for (const p of ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9"]) await expect(release).toContainText(new RegExp(`${p} .*: (met|NOT met)`));
  await expect(release).toContainText("P7 No stale calculation results: met");
  await expect(release).toContainText("P8 Assessment FEASIBLE (SOFT failures waived): met");
  await expect(release.getByRole("note", { name: "What the verdict covers" })).toContainText(/covers allocated rules only.*TC-06 at sys\/inverter\[1\]/);
  await page.getByRole("button", { name: "Freeze (WORKING)" }).click();
  const frozenBox = page.getByRole("status", { name: "Freeze result" });
  await expect(frozenBox).toContainText("Freeze passed: frozen as WORKING; recorded assessment PASS (the run is FEASIBLE and current).");
  await expect(frozenBox.getByRole("note", { name: "What the verdict covers" })).toContainText(/covers allocated rules only.*TC-06 at sys\/inverter\[1\]/);
  await expect(page.getByLabel("Run at the freeze")).toContainText("current");
  await expect(page.getByLabel("Run at the freeze")).toContainText("recorded assessment PASS");
  await expect(page.getByLabel("Run at the freeze")).toContainText("covers allocated rules only, not evaluated: TC-06 at sys/inverter[1]");
  await expect(step("Freeze and release check")).toHaveAccessibleName(/done, frozen \(WORKING\)/);
  await expect(step("Replay")).toHaveAccessibleName(/missing, not replayed yet/);

  // 8. replay. This design has three runs: the two INCOMPLETE ones were made with another plan (a value missing, then
  // six open structural findings), so PEEP cannot replay them from the frozen design and says so; the run the freeze
  // named gives exactly its stored result. The outcome is therefore "partly replayed", and the chain does not call
  // that "done". (The next test has one run only and is reproduced in full.)
  await page.getByRole("button", { name: "Replay and verify" }).click();
  const report = page.getByRole("status", { name: "Replay report" });
  await expect(report).toContainText("Partly replayed: at least one calculation could not be compared");
  await expect(report).toContainText("Stored results and evidence: matches");
  await expect(step("Replay")).toHaveAccessibleName(/needs attention, 1 replay, latest PARTLY_REPLAYED/);
  const replayed = page.getByRole("table", { name: "Replayed runs" });
  await expect(replayed.getByRole("row")).toHaveCount(4);                                 // header + the three runs of this design
  await expect(replayed.getByRole("row").filter({ hasText: "not replayable (its plan is not the frozen plan)" })).toHaveCount(2);
  await expect(replayed.getByRole("row").filter({ hasText: "named by the freeze" })).toContainText("same result");
  await replayed.getByRole("row").filter({ hasText: "named by the freeze" }).getByRole("button", { name: /^Open run / }).click();
  await expect(page.getByRole("status", { name: "Assessment" })).toContainText("Assessment: FEASIBLE");
  await expect(page.getByRole("status", { name: "Is the run current?" })).toContainText("Current at the freeze");
  await expect(page.getByRole("button", { name: /Run again|Start a calculation run/ })).toHaveCount(0);   // a frozen design takes no new run
  await expect(page.locator("#run")).toContainText("A frozen design takes no new run");
  await expect(page.getByRole("form", { name: "Declare terminals not connected" })).toHaveCount(0);

  // after a reload the page still finds the run (kept in this browser); the latest replay reproduced it
  await page.reload();
  for (const name of ["Requirements", "Allocations", "Analysis plan", "Operating points", "Run", "Evidence", "Freeze and release check"])
    await expect(step(name)).toHaveAccessibleName(/: done/);
  await expect(step("Replay")).toHaveAccessibleName(/needs attention, 1 replay, latest PARTLY_REPLAYED/);
  await step("Run").click();
  await expect(page.getByRole("status", { name: "Is the run current?" })).toContainText("Reproduced from the frozen design by the latest replay.");
  expect(problems).toEqual([]);
});

// UI-02 rework (PR-UI02-001, -002, -006; S2ST-N-04): the reference design with its six thermal terminals declared "not
// connected" BEFORE the first run. One run, FEASIBLE; freeze; replay REPRODUCED; every step of the chain done. Then the
// run's reference is typed into ANOTHER design: PEEP serves the run to the same user, and the page must show nothing of
// it there, must not ask for its evidence, and must not remember it for that design. FIXTURE data as in the test above.
test("declared first: FEASIBLE at the first run, replay reproduced, and the run is never shown under another design", async ({ page }) => {
  test.setTimeout(180_000);
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(String(e)));
  await signIn(page);
  const designUrl = await newDesign(page);
  const chain = page.getByRole("navigation", { name: "Design chain" });
  const step = (name: string) => chain.getByRole("button", { name: new RegExp(`^\\d\\. ${name}:`) });

  await page.getByRole("form", { name: "Add the system root" }).getByRole("button", { name: "Add system root" }).click();
  await done(page, "System root");
  const stage = page.getByRole("form", { name: "Add a stage" });
  await pick(stage.getByLabel("Topology"), "inv.vsi2l/3w@1.3.0");
  await stage.getByLabel("Stage name (slot)").fill("inverter");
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

  // the structure check lists the six unconnected terminals; they are declared with the reason
  await page.getByRole("button", { name: "Check the structure" }).click();
  await done(page, "Structure check");
  await expect(page.locator("#structure .result").filter({ hasText: "Structure check:" })).toContainText("CV-02");
  const declare = page.getByRole("form", { name: "Declare terminals not connected" });
  await declare.getByRole("button", { name: "Select all" }).click();
  await declare.getByLabel(/^Reason/).fill("FIXTURE: no thermal network modelled in S2");
  await declare.getByRole("button", { name: "Declare 6 terminals not connected" }).click();
  await done(page, "6 not-connected declarations");
  await expect(page.getByRole("table", { name: "Terminals declared not connected" }).getByRole("row")).toHaveCount(7);

  await step("Requirements").click();
  await page.getByRole("button", { name: "New requirement" }).click();
  const form = page.getByRole("form", { name: "New requirement" });
  await form.getByLabel(/Short reference/).fill("REQ-AC-01");
  await form.getByLabel(/What is required/).fill("FIXTURE: deliver the line-to-line RMS voltage at the AC output");
  await form.getByLabel(/Source/).fill("FIXTURE customer spec §3.1");
  await form.getByLabel("How it will be checked").selectOption("ANALYSIS");
  await form.getByLabel("The value must be").selectOption("MIN");
  await form.getByLabel("Value", { exact: true }).fill("415");
  await form.getByLabel("Unit", { exact: true }).fill("V");
  await form.getByRole("button", { name: "Create requirement" }).click();
  await done(page, "Requirement created");
  await step("Allocations").click();
  const alloc = page.getByRole("form", { name: "Allocate a requirement" });
  await pick(alloc.getByLabel(/^Requirement/), "REQ-AC-01");
  await alloc.getByLabel("How it is used").selectOption("DIRECT");
  await alloc.getByLabel(/^Stage/).selectOption("sys/inverter[1]");
  await alloc.getByLabel(/Rule of the stage's topology/).fill("TC-05");
  await pick(alloc.getByLabel("Where the requirement applies"), "port AC_OUT");
  await pick(alloc.getByLabel("Rule input the requirement gives"), "port.ac_3ph.v_ll_rms_required");
  await alloc.getByRole("button", { name: "Allocate" }).click();
  await done(page, "Allocation");
  await step("Analysis plan").click();
  const plan = page.getByRole("table", { name: "Analysis plan" });
  await plan.getByRole("button", { name: "Add to the plan: DC_LINK_MIN_VOLTAGE at sys/inverter[1]" }).click();
  await done(page, "Analysis added to the plan");
  await plan.getByRole("button", { name: /Resolve the method: DC_LINK_MIN_VOLTAGE/ }).click();
  await done(page, "Method resolved");
  await step("Operating points").click();
  await page.getByRole("button", { name: "Create the DESIGN_WIDE context" }).click();
  await done(page, "DESIGN_WIDE context");
  const env = page.getByRole("form", { name: "New operating points" });
  await env.getByLabel("Envelope name").fill("ENV-RUN");
  await env.getByLabel(/Operating point names/).fill("OP1, OP2");
  await env.getByRole("button", { name: "Create operating points" }).click();
  await done(page, "Operating points");
  await enter(page, { context: "DESIGN_WIDE", element: "sys/inverter[1] (inv.vsi2l.stage)", parameter: "inv.vsi2l.stage.modulation",
    status: "SPECIFIED", value: "SVPWM", choose: true, source: "FIXTURE S2-RUN-b" });
  await enter(page, { element: "sys/inverter[1] (inv.vsi2l.stage)", parameter: "inv.vsi2l.stage.headroom", status: "SPECIFIED", value: "0.05",
    source: "FIXTURE S2-RUN-b" });
  await enter(page, { context: "ENV-RUN/OP1", element: "sys/inverter[1]:DC_IN (DC_BUS_2W)", parameter: "port.dc_bus.v_dc_lo", status: "SPECIFIED",
    value: "700", source: "FIXTURE S2-RUN-b" });
  await enter(page, { context: "ENV-RUN/OP2", element: "sys/inverter[1]:DC_IN (DC_BUS_2W)", parameter: "port.dc_bus.v_dc_lo", status: "SPECIFIED",
    value: "650", source: "FIXTURE S2-RUN-b" });
  await page.getByRole("tab", { name: /Structure/ }).click();
  await page.getByRole("button", { name: "Check the structure" }).click();
  await done(page, "Structure check");

  // the first and only run is FEASIBLE
  await step("Run").click();
  await page.getByRole("button", { name: "Start a calculation run" }).click();
  const assessment = page.getByRole("status", { name: "Assessment" });
  await expect(assessment).toContainText("Assessment: FEASIBLE");
  await expect(assessment.getByRole("note", { name: "What the verdict covers" })).toContainText("The verdict covers allocated rules only.");
  const runId = (await page.getByLabel("Run", { exact: true }).locator("dd").first().innerText()).trim();
  expect(runId).toMatch(/^[0-9a-f-]{36}$/);
  const evidenceHash = (await page.locator("#evidence").getByLabel("Evidence", { exact: true }).locator("dd.mono").first().innerText()).trim();
  expect(evidenceHash).toMatch(/^[0-9a-f]{64}$/);
  await step("Freeze and release check").click();
  await page.getByRole("button", { name: "Submit for review" }).click();
  await done(page, "Submit");
  await page.getByRole("button", { name: "Freeze (WORKING)" }).click();
  await expect(page.getByRole("status", { name: "Freeze result" })).toContainText("recorded assessment PASS");
  await expect(page.getByLabel("Run at the freeze")).toContainText("recorded assessment PASS");
  await page.getByRole("button", { name: "Replay and verify" }).click();
  await expect(page.getByRole("status", { name: "Replay report" })).toContainText("Reproduced: every calculation gave exactly its stored result.");
  await expect(page.getByRole("table", { name: "Replayed runs" }).getByRole("row")).toHaveCount(2);
  await page.reload();
  for (const name of ["Requirements", "Allocations", "Analysis plan", "Operating points", "Run", "Evidence", "Freeze and release check", "Replay"])
    await expect(step(name)).toHaveAccessibleName(/: done/);
  await expect(step("Replay")).toHaveAccessibleName(/done, 1 replay, latest REPRODUCED/);

  // another design: the run reference of the first design typed by hand (PR-UI02-001, -006)
  await page.goto("/#/projects");
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();
  const otherUrl = await newDesign(page);
  expect(otherUrl).not.toBe(designUrl);
  const otherId = otherUrl.split("/").pop() as string;
  const asked: string[] = [];
  page.on("request", (r) => { if (r.url().includes("/api/v1/runs/")) asked.push(new URL(r.url()).pathname); });
  await page.getByRole("tab", { name: /Run and evidence/ }).click();
  const open = page.getByRole("form", { name: "Open a run" });
  await open.getByRole("textbox").fill(runId);
  await open.getByRole("button", { name: "Open" }).click();
  await expect(page.locator("#run").getByRole("alert")).toContainText(`Run ${runId} belongs to another design`);
  await expect(page.locator("#evidence")).toContainText("No run is shown yet.");
  await expect(page.locator("#panel-run")).not.toContainText(evidenceHash);
  await expect(page.locator("#panel-run")).not.toContainText("Assessment:");
  await expect(page.locator("#evidence").getByRole("button")).toHaveCount(0);            // no view, no download
  await expect(step("Run")).toHaveAccessibleName(/not known, no run known to this page/);
  await expect(step("Evidence")).toHaveAccessibleName(/missing, comes with a run/);
  expect(asked).toEqual([`/api/v1/runs/${runId}`]);                                      // its results and evidence were never asked for
  expect(await page.evaluate((k) => window.localStorage.getItem(k), `peep.run.${otherId}`)).toBeNull();
  await page.reload();
  await expect(step("Run")).toHaveAccessibleName(/not known, no run known to this page/);
  // and the first design still finds its own run
  await page.goto(designUrl);
  await expect(step("Run")).toHaveAccessibleName(/done, Completed, FEASIBLE/);
  expect(problems).toEqual([]);
});
