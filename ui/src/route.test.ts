import { describe, expect, it } from "vitest";
import { parse } from "./route";

const ID = "0f8fad5b-d9cb-469f-a165-70867728950e";

describe("hash routes", () => {
  it("maps each page", () => {
    expect(parse("")).toEqual({ page: "projects" });
    expect(parse("#/")).toEqual({ page: "projects" });
    expect(parse("#/packages")).toEqual({ page: "packages" });
    expect(parse("#/integration")).toEqual({ page: "integration" });                 // S6-INTEG
    expect(parse(`#/projects/${ID}`)).toEqual({ page: "project", id: ID });
    expect(parse(`#/products/${ID}`)).toEqual({ page: "product", id: ID });
    expect(parse(`#/variants/${ID}`)).toEqual({ page: "variant", id: ID });
    expect(parse(`#/revisions/${ID}`)).toEqual({ page: "revision", id: ID });
  });
  it("refuses anything else instead of guessing", () => {
    expect(parse("#/revisions/not-an-id").page).toBe("unknown");
    expect(parse(`#/revisions/${ID}/x`).page).toBe("unknown");
    expect(parse("#/../api/v1/projects").page).toBe("unknown");
  });
});
