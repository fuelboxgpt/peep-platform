// @vitest-environment node
// PH-05 amendment A1 (ADR-092): the UI's value sets, blocker codes and refusal texts against the machine contracts
// (contracts/openapi/peep-api.v1.json, contracts/errors/error_codes.json), and the pure helpers of the A1 screens.
// DOM-free on purpose: these cases also run on Node 20, where jsdom does not start (OWNER-ANSWERS-R1 A-12).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { ASIL_LEVELS, parseBlocker, RELEASE_BLOCKER_CODES, ROLES, type VModelBoard } from "./api";
import { BLOCKER_TEXT, GAP_TEXT } from "./components/ph05/Gate";
import { wasModeB } from "./components/ph05/RevisionProfile";
import { names } from "./components/ph05/TraceMatrix";
import { EXPLAIN, rulesOf } from "./components/ph05/shared";
import { href, parse } from "./route";

type Schema = { properties?: Record<string, Schema>; items?: Schema; enum?: string[]; pattern?: string; required?: string[]; type?: string;
  anyOf?: Schema[]; additionalProperties?: boolean };
const root = resolve(process.cwd(), "..");
const openapi = JSON.parse(readFileSync(resolve(root, "contracts/openapi/peep-api.v1.json"), "utf-8")) as
  { components: { schemas: Record<string, Schema> } };
const catalogue = JSON.parse(readFileSync(resolve(root, "contracts/errors/error_codes.json"), "utf-8")) as
  { codes: { code: string; user_message: string }[] };
const schema = (name: string): Schema => openapi.components.schemas[name] as Schema;
const prop = (name: string, field: string): Schema => schema(name).properties?.[field] as Schema;
const enumOf = (s: Schema): string[] => s.enum ?? s.anyOf?.find((x) => x.enum)?.enum ?? [];

describe("A1 value sets equal the OpenAPI contract", () => {
  it("release blocker codes equal the pattern of VModelBoardOut.release_blockers", () => {
    const pattern = prop("VModelBoardOut", "release_blockers").items?.pattern ?? "";
    const m = /^\^\(([A-Z_|]+)\): /.exec(pattern);
    expect(m?.[1]?.split("|")).toEqual([...RELEASE_BLOCKER_CODES]);
  });
  it("roles equal MembershipRolesIn and MembershipOut (ADMINISTRATOR added)", () => {
    expect(enumOf(prop("MembershipRolesIn", "roles").items as Schema)).toEqual(ROLES);
    expect(enumOf(prop("MembershipOut", "roles").items as Schema)).toEqual(ROLES);
  });
  it("ASIL levels equal RevisionComplianceIn; its required fields are profile and rationale", () => {
    expect(enumOf(prop("RevisionComplianceIn", "asil_level"))).toEqual(ASIL_LEVELS);
    expect(schema("RevisionComplianceIn").required).toEqual(["compliance_profile", "rationale"]);
  });
  it("ReviewRoundIn names no author and forbids unknown fields (A-02); ReviewRoundOut carries author_ids and author_basis", () => {
    expect(Object.keys(schema("ReviewRoundIn").properties ?? {})).not.toContain("author_id");
    expect(schema("ReviewRoundIn").additionalProperties).toBe(false);
    expect(schema("ReviewRoundOut").required).toEqual(expect.arrayContaining(["author_ids", "author_basis"]));
    expect(schema("ReviewRoundOut").required).not.toContain("author_id");
  });
  it("ReviewRoundOut carries independent and independent_now (task review PH-05-STAGE-R1-FIX1 r1 PR-002, owner 2026-12-18)", () => {
    expect(schema("ReviewRoundOut").required).toEqual(expect.arrayContaining(["independent", "independent_now"]));
  });
  it("ApprovalOut carries stale and counts_now (PH-05-STAGE-R1-FIX1 N-15, owner 2026-12-18)", () => {
    expect(schema("ApprovalOut").required).toEqual(expect.arrayContaining(["stale", "counts_now"]));
  });
  it("ApprovalOut carries needed_for_release (task review PH-05-STAGE-R1-FIX1 r2 PR-007, owner answer (a) 2026-12-18)", () => {
    expect(schema("ApprovalOut").required).toContain("needed_for_release");
    expect(prop("ApprovalOut", "needed_for_release").type).toBe("boolean");
  });
  it("RequirementOut carries its entity id (A-06); AssumptionOfUseIn names the requirement by it", () => {
    expect(schema("RequirementOut").required).toContain("id");
    expect(schema("AssumptionOfUseIn").required).toEqual(["key", "requirement_id", "statement"]);
  });
  it("every blocker code and every trace-gap kind has plain words", () => {
    expect(Object.keys(BLOCKER_TEXT).sort()).toEqual([...RELEASE_BLOCKER_CODES].sort());
    expect(Object.keys(GAP_TEXT).sort()).toEqual(enumOf(prop("TraceGapOut", "missing")).sort());
  });
});

describe("refusal texts against the error catalogue", () => {
  const codes = new Set(catalogue.codes.map((c) => c.code));
  it("every explained code is a catalogue code", () => {
    expect(Object.keys(EXPLAIN).filter((c) => !codes.has(c))).toEqual([]);
  });
  it("explains the five A1 codes and the amended COMPLIANCE_PROFILE_CHANGE_REFUSED", () => {
    for (const c of ["REVIEW_INDEPENDENCE_VIOLATION", "REVIEW_AUTHOR_UNKNOWN", "ROLE_CHANGE_REFUSED", "SEOOC_ASSUMPTION_REFUSED",
      "MODE_B_NEEDS_TWO_MEMBERS", "COMPLIANCE_PROFILE_CHANGE_REFUSED"]) {
      expect(codes.has(c), c).toBe(true);
      expect(EXPLAIN[c], c).toBeTruthy();
    }
    expect(EXPLAIN.COMPLIANCE_PROFILE_CHANGE_REFUSED).toMatch(/only while it is UNKNOWN/);
  });
});

describe("A1 helpers", () => {
  it("the members page has its own address", () => {
    expect(parse(href.members())).toEqual({ page: "members" });
    expect(parse("#/members/x").page).toBe("unknown");
  });
  it("parseBlocker keeps the code of a contract line and never guesses one", () => {
    expect(parseBlocker("PROFILE_UNKNOWN: FIXTURE design")).toEqual({ code: "PROFILE_UNKNOWN", text: "FIXTURE design" });
    expect(parseBlocker("NO_SAFETY_APPROVAL: FIXTURE-REQ-1: second colon")).toEqual({ code: "NO_SAFETY_APPROVAL",
      text: "FIXTURE-REQ-1: second colon" });
    expect(parseBlocker("FIXTURE_CODE: not in the contract")).toEqual({ code: null, text: "FIXTURE_CODE: not in the contract" });
    expect(parseBlocker("UNTAGGED:no space")).toEqual({ code: null, text: "UNTAGGED:no space" });
    expect(parseBlocker("UNTAGGED: two\nlines")).toEqual({ code: null, text: "UNTAGGED: two\nlines" });
    expect(parseBlocker("FIXTURE free text")).toEqual({ code: null, text: "FIXTURE free text" });
  });
  it("rulesOf: a missing profile is UNKNOWN, never Mode A", () => {
    expect(rulesOf(null)).toBe("UNKNOWN");
    expect(rulesOf(undefined)).toBe("UNKNOWN");
    expect(rulesOf("GENERAL_PE")).toBe("A");
    expect(rulesOf("AUTOMOTIVE_ISO26262_ASPICE")).toBe("B");
  });
  it("wasModeB: Mode B now, or Mode A with a decision record; unknown when the variant was not read", () => {
    const v = { variant_id: "v", product_id: "p", variant_code: "FIXTURE" };
    expect(wasModeB(null)).toBeNull();
    expect(wasModeB(v)).toBeNull();                                      // API without the profile: UNKNOWN
    expect(wasModeB({ ...v, compliance_profile: "GENERAL_PE", profile_decision_ref: null })).toBe(false);
    expect(wasModeB({ ...v, compliance_profile: "GENERAL_PE", profile_decision_ref: "ADR-091" })).toBe(true);
    expect(wasModeB({ ...v, compliance_profile: "AUTOMOTIVE_ISO26262_ASPICE", asil_level: "QM" })).toBe(true);
  });
  it("names joins requirements by RequirementOut.id, whatever the case; a board label wins", () => {
    const ID = "ABCDEF01-0000-4000-8000-000000000001";
    const b = { stages: [{ v_stage: "V-REQ", verified_by: "V-SYS", items: [{ entity_id: ID, label: "FIXTURE board label" }] }] } as
      unknown as VModelBoard;
    const reqs = [{ id: ID.toLowerCase(), key: "FIXTURE-REQ-1", statement: "s" }, { id: "00000000-0000-4000-8000-000000000002",
      key: "FIXTURE-REQ-2", statement: "s" }];
    const m = names(b, reqs);
    expect(m.get(ID.toLowerCase())?.label).toBe("FIXTURE board label");
    expect(m.get("00000000-0000-4000-8000-000000000002")).toEqual({ label: "FIXTURE-REQ-2", stage: "not on the board" });
    expect(names(null, reqs).get(ID.toLowerCase())?.label).toBe("FIXTURE-REQ-1");
    // an id sent in capitals is still found by the lower-case lookup of a link end (planted defect P-08)
    expect(names(null, [{ id: ID, key: "FIXTURE-REQ-1", statement: "s" }]).get(ID.toLowerCase())?.label).toBe("FIXTURE-REQ-1");
  });
});
