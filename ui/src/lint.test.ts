// @vitest-environment node
// Probe for the "text only" lint rule (PR-UI01A-004): planted raw-HTML uses must be reported.
import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const eslint = new ESLint({ cwd: process.cwd() });
const probe = async (code: string) => (await eslint.lintText(code, { filePath: "src/probe.tsx" }))[0]!.messages
  .filter((m) => m.ruleId === "no-restricted-syntax");

describe("lint rule: API values as text only", () => {
  it("reports innerHTML, outerHTML, insertAdjacentHTML, dangerouslySetInnerHTML and document.write", async () => {
    expect(await probe("export function f(d: HTMLElement, s: string) { d.innerHTML = s; }")).toHaveLength(1);
    expect(await probe("export function f(d: HTMLElement, s: string) { d.outerHTML = s; }")).toHaveLength(1);
    expect(await probe("export function f(d: HTMLElement, s: string) { d.insertAdjacentHTML('beforeend', s); }")).toHaveLength(1);
    expect(await probe("export const X = (p: { s: string }) => <div dangerouslySetInnerHTML={{ __html: p.s }} />;")).toHaveLength(1);
    expect(await probe("export function f(s: string) { document.write(s); }")).toHaveLength(1);
    expect(await probe("export function f(s: string) { document.writeln(s); }")).toHaveLength(1);           // PR-UI01A-014
    expect(await probe('export function f(d: HTMLElement, s: string) { d["innerHTML"] = s; }')).toHaveLength(1);
  });
  it("accepts text", async () => {
    expect(await probe("export function f(d: HTMLElement, s: string) { d.textContent = s; }")).toHaveLength(0);
  });
});
