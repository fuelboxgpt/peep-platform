// PH-05-STAGE-R1-FIX1 (stage review R1 FND-001; owner answer A-52 "Build it", 2026-12-18): the PH-05 pages against the
// real server — the compliance-mode selector, members and roles, the V-model board with its suspect badges and release
// blockers, review and sign-off with the independence refusals, and the assumptions of use of a former SEooC (FND-005,
// A-32). FIXTURE data only: every code, key, statement and name below is test data, not a standard or manufacturer value.
//
// Set-up (CI job `stack`, before `npx playwright test`; see .github/workflows/ci.yml and tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md
// N-01): the install's account is made a PERSON holding all five roles with the install commands, then a second FIXTURE
// person is started as a second API process of the same install (`tools/ci/e2e-second-person.compose.yml`, the same way the
// database tests run one API app per user). Its address is PEEP_E2E_SECOND_URL (default http://127.0.0.1:8081). The
// second account becomes a member through the members route, as the install's ADMINISTRATOR adds it.
import { expect, test, type Browser, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const KEY = process.env.PEEP_E2E_INSTALL_KEY
  ?? readFileSync(fileURLToPath(new URL("../../secrets/install_key", import.meta.url)), "utf8").trim();
const SECOND = process.env.PEEP_E2E_SECOND_URL ?? "http://127.0.0.1:8081";
const MODE_B = "AUTOMOTIVE_ISO26262_ASPICE";
const SIGNING = ["REVIEWER", "SAFETY_MANAGER", "APPROVER"];

type Json = Record<string, unknown> & { items?: Record<string, unknown>[] };

async function signIn(page: Page) {
  const t = await page.request.post("/api/v1/session:ticket", { data: { install_key: KEY } });
  expect(t.status(), await t.text()).toBe(201);
  await page.goto((await t.json()).login_url);
  await expect(page.getByRole("heading", { name: "Projects" })).toBeVisible();
}

/** One API call in the page's session (its cookie); fails the test on an unexpected status. */
async function api(page: Page, method: string, path: string, data?: unknown, status?: number,
  headers?: Record<string, string>): Promise<Json> {
  const r = await page.request.fetch("/api/v1" + path, { method, data: data as object | undefined, headers });
  expect(r.status(), `${method} ${path}: ${await r.text()}`).toBe(status ?? (method === "POST" ? 201 : 200));
  return r.status() === 204 ? {} : (await r.json()) as Json;
}

const userId = async (page: Page) => (await api(page, "GET", "/session")).user_id as string;
const stamp = () => Date.now().toString(36).toUpperCase();

/** Project, product and variant through the routes (the page flow of these is design.spec.ts's). */
async function variant(page: Page, code: string, profile?: { compliance_profile: string; asil_level: string }): Promise<string> {
  const prj = await api(page, "POST", "/projects", { project_code: code, name: "FIXTURE PH-05 browser test" });
  const prd = await api(page, "POST", "/products", { project_id: prj.project_id, product_code: "INV", name: "FIXTURE inverter" });
  const v = await api(page, "POST", `/products/${prd.product_id}/variants`, { variant_code: "V1", ...(profile ?? {}) });
  return v.variant_id as string;
}

/** "Start a new design" on the variant page; returns the new design's id. */
async function startDesign(page: Page, variantId: string, button = "Start a new design"): Promise<string> {
  await page.goto(`/#/variants/${variantId}`);
  await page.getByRole("button", { name: button }).click();
  await expect(page).toHaveURL(/#\/revisions\/[0-9a-f-]{36}$/);
  return /#\/revisions\/([0-9a-f-]{36})$/.exec(page.url())![1] as string;
}

const reqBody = (key: string, statement: string) =>
  ({ key, statement, verification_method: "TEST", source: "FIXTURE", relation: "NONE" });

async function requirement(page: Page, rev: string, key: string, statement = "FIXTURE requirement"): Promise<string> {
  return (await api(page, "POST", `/revisions/${rev}/requirements`, reqBody(key, statement))).id as string;
}

async function tag(page: Page, rev: string, item: string, asil: string) {
  await api(page, "PUT", `/revisions/${rev}/work-products/${item}/tag`, { entity_kind: "REQUIREMENT_REVISION", v_stage: "V-REQ", asil });
}

/** A structure a WORKING freeze accepts, through the routes (the values of design.spec.ts and tests/db/test_api.py:
 *  FIXTURE S1 worksheet values, 415 V line-to-line, 20 kHz switching frequency ASSUMED). */
async function freezableStructure(page: Page, rev: string) {
  const key = () => ({ "Idempotency-Key": crypto.randomUUID() });
  await api(page, "POST", `/revisions/${rev}/system-root`, { root_type_key: "sys.product_root", package_ref: "sys.roots@1.0.0" });
  await api(page, "POST", `/revisions/${rev}/stages`, { stage_path: "sys/inverter[1]", topology: "inv.vsi2l/3w@1.2.0",
    configuration: { PHASE: ["A", "B", "C"], reverse_path_impl: "CO_PACKED_DIODE" } }, 201, key());
  await api(page, "POST", `/revisions/${rev}/stages`, { stage_path: "sys/dclink[1]", topology: "dcl/2w@1.0.0", configuration: {} },
    201, key());
  const element = async (path: string) =>
    ((await api(page, "GET", `/revisions/${rev}/elements?path=${encodeURIComponent(path)}`)).items ?? [])[0]?.id;
  await api(page, "POST", `/revisions/${rev}/port-bindings`,
    { port_a: await element("sys/dclink[1]:DC_2W"), port_b: await element("sys/inverter[1]:DC_IN") });
  await api(page, "POST", `/revisions/${rev}/contexts`, { context_type: "DESIGN_WIDE", key: "DESIGN_WIDE" });
  await api(page, "PUT", `/revisions/${rev}/parameters`, { values: [
    { path: "sys/inverter[1]:AC_OUT", definition: "port.ac_3ph.v_ll_rms", context: "DESIGN_WIDE", behaviour: "INPUT",
      configurability: "ENTERED", lock_stage: "NONE", status: "SPECIFIED", value: { form: "SCALAR", value: 415, unit: "V" },
      provenance: { kind: "USER_ENTRY", ref: "FIXTURE: S1 worksheet" } },
    { path: "sys/inverter[1]", definition: "inv.vsi2l.stage.f_sw", context: "DESIGN_WIDE", behaviour: "DESIGN_VARIABLE",
      configurability: "ENTERED", lock_stage: "NONE", status: "ASSUMED", value: { form: "SCALAR", value: 20, unit: "kHz" },
      provenance: { kind: "USER_ENTRY" } }] });
  await api(page, "POST", `/revisions/${rev}/structure:validate`, undefined, 200);
}

/** The second FIXTURE person, signed in on its own API process in a browser context of its own (own cookie jar). */
async function secondPerson(browser: Browser): Promise<Page> {
  const ctx = await browser.newContext({ baseURL: SECOND });
  const page = await ctx.newPage();
  await signIn(page);
  return page;
}

async function isMember(page: Page, user: string): Promise<boolean> {
  return ((await api(page, "GET", "/memberships?limit=200")).items ?? []).some((m) => m.user_id === user);
}

/** Record a review round on the open review page. */
async function review(page: Page, verdict: string) {
  const form = page.getByRole("form", { name: "Record a review round" });
  await form.getByLabel("Verdict").selectOption({ label: verdict });
  await form.getByRole("button", { name: "Record review round" }).click();
  return form;
}

async function signOff(page: Page, role: string, decision: string) {
  const form = page.getByRole("form", { name: "Sign off" });
  await form.getByLabel("Signing as").selectOption(role);
  await form.getByLabel("Decision").selectOption({ label: decision });
  await form.getByRole("button", { name: "Record sign-off" }).click();
  return form;
}

test("Mode A: board with suspect badges, author's own review and self-approval as built", async ({ page }) => {
  test.setTimeout(120_000);
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(String(e)));
  await signIn(page);
  const rev = await startDesign(page, await variant(page, "E2E-A-" + stamp()));
  const a = await requirement(page, rev, "REQ-E2E-A1", "FIXTURE upstream");
  const b = await requirement(page, rev, "REQ-E2E-A2", "FIXTURE downstream");
  await tag(page, rev, a, "QM");
  await tag(page, rev, b, "QM");
  await api(page, "POST", `/revisions/${rev}/trace-links`, { link_type: "DERIVES_FROM", source_kind: "REQUIREMENT_REVISION",
    source_id: a, target_kind: "REQUIREMENT_REVISION", target_id: b });
  await api(page, "PUT", `/revisions/${rev}/requirements/REQ-E2E-A1`, reqBody("REQ-E2E-A1", "FIXTURE upstream, changed"));

  await page.goto(`/#/revisions/${rev}/vmodel`);
  await expect(page.getByRole("heading", { name: /V-model board/ })).toContainText("Mode A · GENERAL_PE");
  await expect(page.getByText(/Mode A: suspect links and reviews are shown for information/)).toBeVisible();
  await expect(page.getByRole("alert", { name: "Release blockers" })).toHaveCount(0);          // Mode A: no gate
  const req = page.getByRole("list", { name: "V-model stages" }).getByRole("listitem", { name: "V-REQ" });
  await expect(req).toContainText("⚠ suspect");
  await expect(req.getByRole("listitem").filter({ hasText: "REQ-E2E-A1" })).toContainText("⚠ 1 suspect out");
  await expect(req.getByRole("listitem").filter({ hasText: "REQ-E2E-A2" })).toContainText("⚠ 1 suspect in");
  await expect(page.getByRole("heading", { name: /Trace link matrix/ })).toContainText("⚠ 1 suspect");

  // the author reviews and signs their own work product: allowed in Mode A, never independent (RK-17)
  await req.getByRole("listitem").filter({ hasText: "REQ-E2E-A2" }).getByRole("link", { name: "Review and sign-off" }).click();
  await expect(page).toHaveURL(new RegExp(`#/revisions/${rev}/reviews/${b}$`));
  const form = await review(page, "Accept");
  await expect(form.getByRole("status")).toHaveText("Round 1 recorded.");
  await expect(page.getByText("Not independent", { exact: true })).toBeVisible();
  let sign = await signOff(page, "APPROVER", "Approved");
  await expect(sign.getByRole("alert").filter({ hasText: "APPROVAL_POLICY_VIOLATION" })).toContainText("SELF_APPROVED");
  sign = await signOff(page, "APPROVER", "Self-approved");
  await expect(sign.getByRole("status")).toHaveText("Sign-off recorded: Self-approved.");
  await page.goto(`/#/revisions/${rev}/vmodel`);
  await expect(req.getByRole("listitem").filter({ hasText: "REQ-E2E-A2" })).toContainText("Self-approved");
  expect(problems).toEqual([]);
});

test("Mode B: mode selector, roles, independence refusals, review and sign-off by a second person", async ({ page, browser }) => {
  test.setTimeout(180_000);
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(String(e)));
  await signIn(page);
  const me = await userId(page);
  const other = await secondPerson(browser);
  const second = await userId(other);
  expect(second).not.toBe(me);
  const variantId = await variant(page, "E2E-B-" + stamp());

  // the mode selector: Mode B is refused while the tenant has one member who is a person (A-19, A-22)
  await page.goto(`/#/variants/${variantId}`);
  const box = page.getByRole("group", { name: "Compliance mode" });
  const toModeB = async (level: string) => {
    await box.getByRole("button", { name: "Change mode" }).click();
    await box.getByRole("radio", { name: /Mode B/ }).check();
    await box.getByLabel(/ASIL level or SEooC/).selectOption({ label: level });
    await box.getByRole("button", { name: "Save mode" }).click();
  };
  if (!(await isMember(page, second))) {          // a fresh stack (CI): the second person is not a member yet
    await toModeB("ASIL D");
    await expect(box.getByRole("alert")).toContainText("MODE_B_NEEDS_TWO_MEMBERS");
    await expect(box.getByText(/Mode B needs at least two members who are people/)).toBeVisible();
    await box.getByRole("button", { name: "Cancel" }).click();
    // no page lists an account that is not a member yet: the ADMINISTRATOR adds it through the members route
    await api(page, "PUT", `/memberships/${second}/roles`, { roles: ["AUTHOR"] });
  } else {
    test.info().annotations.push({ type: "note", description: "second person already a member: refusal step skipped (not a fresh stack)" });
  }

  // members and roles: the ADMINISTRATOR gives the second person the signing roles and AUTHOR (used at the end to write the
  // ASIL); nobody changes their own roles
  await page.goto("/#/members");
  const rows = page.getByRole("table", { name: "Members" }).getByRole("row");
  const mine = rows.filter({ hasText: me });
  await expect(mine).toContainText("you");
  await expect(mine.getByRole("button", { name: "Save roles" })).toHaveCount(0);
  const theirs = rows.filter({ hasText: second });
  let changed = false;
  for (const r of [...SIGNING, "AUTHOR"]) {
    const box = theirs.getByRole("checkbox", { name: r });
    if (!(await box.isChecked())) { await box.check(); changed = true; }
  }
  if (changed) {                                  // on a stack where an earlier run set them already, nothing to save
    await theirs.getByRole("button", { name: "Save roles" }).click();
    await expect(theirs.getByRole("status")).toHaveText("Roles saved.");
  }
  await page.reload();
  for (const r of [...SIGNING, "AUTHOR"]) await expect(theirs.getByRole("checkbox", { name: r })).toBeChecked();

  await page.goto(`/#/variants/${variantId}`);
  await toModeB("ASIL D");
  await expect(box.getByRole("status")).toHaveText("Compliance mode saved.");
  await expect(box).toContainText(`Mode B · ${MODE_B}`);

  const rev = await startDesign(page, variantId);
  const a = await requirement(page, rev, "REQ-E2E-B1", "FIXTURE safety requirement");
  await tag(page, rev, a, "ASIL_D");
  await page.goto(`/#/revisions/${rev}/vmodel`);
  const heading = page.getByRole("heading", { name: /V-model board/ });
  await expect(heading).toContainText(`Mode B · ${MODE_B}`);
  await expect(heading).toContainText("ASIL D");
  const blockers = page.getByRole("alert", { name: "Release blockers" });
  await expect(blockers).toContainText("NOT_REVIEWED");
  await expect(blockers).toContainText("REQ-E2E-B1");

  // the author is refused as reviewer and as approver, with PEEP's text and its meaning (I3, A-02)
  await page.goto(`/#/revisions/${rev}/reviews/${a}`);
  let form = await review(page, "Accept");
  await expect(form.getByRole("alert")).toContainText("REVIEW_INDEPENDENCE_VIOLATION");
  await expect(form.getByRole("alert")).toContainText("cannot review it");
  await expect(form.getByText(/nobody who created or changed a work product may review or approve it/)).toBeVisible();

  // the second person reviews and signs both roles on their own server, in their own browser session
  await other.goto(`/#/revisions/${rev}/reviews/${a}`);
  await expect(other.getByRole("heading", { name: /Review and sign-off/ })).toContainText(`Mode B · ${MODE_B}`);
  form = await review(other, "Accept");
  await expect(form.getByRole("status")).toHaveText("Round 1 recorded.");
  await expect(other.getByText("Independent (I3)")).toBeVisible();
  const decision = other.getByRole("form", { name: "Sign off" }).getByLabel("Decision");
  await expect(decision.getByRole("option", { name: /Self-approved \(not accepted in Mode B\)/ })).toHaveAttribute("disabled", "");
  let sign = await signOff(other, "APPROVER", "Approved");
  await expect(sign.getByRole("status")).toHaveText("Sign-off recorded: Approved.");
  sign = await signOff(other, "SAFETY_MANAGER", "Approved");
  await expect(sign.getByRole("status")).toHaveText("Sign-off recorded: Approved.");

  // the author, now on the accepted round: warned, then refused by PEEP
  await page.reload();
  await expect(page.getByText(/You are among the authors PEEP recorded in the latest round/)).toBeVisible();
  sign = await signOff(page, "APPROVER", "Approved");
  await expect(sign.getByRole("alert").filter({ hasText: "cannot approve it" })).toContainText("REVIEW_INDEPENDENCE_VIOLATION");

  await page.goto(`/#/revisions/${rev}/vmodel`);
  await expect(page.getByRole("status").filter({ hasText: "PEEP reports no Mode B release blockers on this design." })).toBeVisible();
  await expect(page.getByRole("listitem", { name: "V-REQ" })).toContainText("Approved");
  await expect(page.getByRole("listitem", { name: "V-REQ" })).not.toContainText("Not independent now");
  await expect(page.getByRole("listitem", { name: "V-REQ" })).not.toContainText("Sign-off does not count now");

  // task review r1 PR-002 (owner 2026-12-18): the reviewer, who also holds AUTHOR and APPROVER, lowers the ASIL and sets it
  // back, so the round is current again; the gate counts it out (A-53) and the board and review page say why
  await tag(other, rev, a, "ASIL_C");
  await tag(other, rev, a, "ASIL_D");
  await page.reload();
  await expect(blockers).toContainText("NO_INDEPENDENT_APPROVAL");
  await expect(blockers).toContainText("now among the authors");
  const wp = page.getByRole("listitem", { name: "V-REQ" }).getByRole("listitem").filter({ hasText: "REQ-E2E-B1" });
  await expect(wp).toContainText("Approved");
  await expect(wp).toContainText("Not independent now");
  // N-15 (owner 2026-12-18): the same person signed both roles, so neither sign-off counts now either
  await expect(wp).toContainText("Sign-off does not count now");
  await page.goto(`/#/revisions/${rev}/reviews/${a}`);
  const listed = page.getByRole("table", { name: "Work products" }).getByRole("row").filter({ hasText: "REQ-E2E-B1" });
  await expect(listed).toContainText("Not independent now");
  await expect(listed).toContainText("Sign-off does not count now");
  await expect(page.getByText("Independent when recorded")).toBeVisible();
  await expect(page.getByText("Independent (I3)")).toHaveCount(0);
  const signOffs = page.getByRole("table", { name: "Sign-offs" }).getByRole("row");
  await expect(signOffs.filter({ hasText: "APPROVER" })).toContainText("Sign-off does not count now");
  await expect(signOffs.filter({ hasText: "SAFETY_MANAGER" })).toContainText("Sign-off does not count now");
  expect(problems).toEqual([]);
});

test("Mode B SEooC: a child draft of a former SEooC shows its flagged assumptions of use, for deletion only (A-32)", async ({ page, browser }) => {
  test.setTimeout(180_000);
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(String(e)));
  await signIn(page);
  const second = await userId(await secondPerson(browser));
  if (!(await isMember(page, second))) await api(page, "PUT", `/memberships/${second}/roles`, { roles: SIGNING });
  const variantId = await variant(page, "E2E-S-" + stamp(), { compliance_profile: MODE_B, asil_level: "SEooC" });
  const parent = await startDesign(page, variantId);
  await requirement(page, parent, "REQ-E2E-S1", "FIXTURE assumed-context requirement");

  // an assumption of use through the card of the SEooC design
  await page.goto(`/#/revisions/${parent}/vmodel`);
  const card = page.getByRole("group", { name: "Assumptions of use" });
  await card.getByRole("button", { name: "Add an assumption of use" }).click();
  const add = card.getByRole("form", { name: "Record an assumption of use" });
  await add.getByLabel("Key").fill("AOU-E2E-1");
  await add.getByLabel("Requirement it supports").selectOption({ label: "REQ-E2E-S1" });
  await add.getByLabel("Statement").fill("FIXTURE: the element is supplied from a protected low-voltage rail");
  await add.getByRole("button", { name: "Record" }).click();
  await expect(card.getByRole("status")).toHaveText("Assumption AOU-E2E-1 recorded: done.");
  await expect(card.getByRole("table", { name: "Assumptions of use" })).toContainText("AOU-E2E-1");
  await expect(card.getByText("Flagged for review")).toHaveCount(0);

  // the parent is frozen (WORKING), the variant leaves SEooC, a child draft copies the assumption flagged for review
  await freezableStructure(page, parent);
  await api(page, "POST", `/revisions/${parent}:submit`, undefined, 200);
  const frozen = await api(page, "POST", `/revisions/${parent}:freeze`, { freeze_class: "WORKING" }, 200,
    { "Idempotency-Key": crypto.randomUUID() });
  expect(frozen.passed, JSON.stringify(frozen.preconditions)).toBe(true);
  await page.goto(`/#/variants/${variantId}`);
  const box = page.getByRole("group", { name: "Compliance mode" });
  await box.getByRole("button", { name: "Change mode" }).click();
  await box.getByLabel(/ASIL level or SEooC/).selectOption({ label: "ASIL B" });
  await box.getByRole("button", { name: "Save mode" }).click();
  await expect(box.getByRole("status")).toHaveText("Compliance mode saved.");
  const child = await startDesign(page, variantId, `New design from ${parent.slice(0, 8)}`);
  expect(child).not.toBe(parent);

  await page.goto(`/#/revisions/${child}/vmodel`);
  await expect(page.getByRole("heading", { name: /V-model board/ })).toContainText("ASIL B");
  await expect(card).toBeVisible();                                     // not hidden although the design is not SEooC
  await expect(card).toContainText(/no longer SEooC/);
  const table = card.getByRole("table", { name: "Assumptions of use" });
  await expect(table).toContainText("AOU-E2E-1");
  await expect(table).toContainText("Flagged for review");
  await expect(card.getByRole("button", { name: "Edit" })).toHaveCount(0);
  await expect(card.getByRole("button", { name: "Add an assumption of use" })).toHaveCount(0);
  await card.getByRole("button", { name: "Delete AOU-E2E-1" }).click();
  await expect(page.getByRole("group", { name: "Assumptions of use" })).toHaveCount(0);  // deleted: nothing left to show
  expect((await api(page, "GET", `/revisions/${child}/assumptions-of-use`)).items).toEqual([]);
  expect(problems).toEqual([]);
});
