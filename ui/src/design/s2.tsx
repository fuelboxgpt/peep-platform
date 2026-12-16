// S2 engineering chain (task UI-02): response types and a tolerant reading layer.
// The page shows what the API answers and nothing else. Fields the page knows get a plain label; fields it does not
// know (the API may add some, e.g. a coverage note on the assessment) are still shown, generically, never dropped.
import { useCallback, useState, type ReactNode } from "react";
import { ApiError } from "../api";
import type { Writer } from "./writer";

export type Loose = Record<string, unknown>;

// ------------------------------------------------------------------ response types (src/peep/api/models.py)
// `id`: the requirement's entity id (PH-05 amendment A1, ADR-092 §2.6, OWNER-ANSWERS-R1 A-06)
export type Requirement = { id: string; key: string; statement: string; rationale: string | null; priority: string | null;
  acceptance_criterion: string | null; verification_method: string; source: string; relation: string;
  value: number | null; lo: number | null; hi: number | null; unit: string | null; unknown_reason: string | null };
export type Allocation = { id: string; requirement: string; kind: string; stage_path: string; input_definition: string;
  input_bind: string; constraint_key: string | null; analysis_key: string | null; checked_definition: string | null;
  checked_bind: string | null; comparator: string | null; severity: string | null;
  instance?: { id: string; constraint_key: string; definition?: Loose; inputs?: Loose; definition_hash?: string } | null;
  findings?: string[]; blocking?: boolean[] };
export type Resolution = { method: string; resolution_mode: string; candidate_set_hash?: string; selected_by?: string | null };
export type Analysis = { stage_path: string; topology: string; analysis: string; binding_key: string; required: boolean;
  candidates: Loose[]; requested: boolean; resolution: Resolution | null };
export type MethodInput = { name?: string; definition?: string; bind?: string; form?: string; unit?: string; required?: boolean };
export type Method = { method: string; version: string; status: string; kind: string; fidelity: string; object_type: string;
  package_id: string; package_version: string; method_hash: string; fixture: boolean; inputs: MethodInput[];
  outputs: MethodInput[]; assumptions: string[]; sources: string[] };
/** A calculation run. Only `id` is relied on; everything else is read through the helpers below. */
export type Run = Loose & { id: string };
export type RunResults = Loose & { method_outputs?: Loose[]; results?: Loose[] };
export type Evidence = Loose & { document?: unknown };

// ------------------------------------------------------------------ tolerant readers
/** A scalar as text; null for null, undefined, "" and for non-scalars. */
export function text(v: unknown): string | null {
  if (typeof v === "string") return v === "" ? null : v;
  if (typeof v === "number" || typeof v === "boolean") return String(v);
  return null;
}

export function rec(v: unknown): Loose | null {
  return v !== null && typeof v === "object" && !Array.isArray(v) ? (v as Loose) : null;
}

/** Anything as display text: scalars as they are, lists joined, objects as compact JSON. Never throws. */
export function show(v: unknown): string {
  const t = text(v);
  if (t !== null) return t;
  if (v === null || v === undefined || v === "") return "";
  if (Array.isArray(v)) return v.map(show).filter((x) => x !== "").join("; ");
  try { return JSON.stringify(v); } catch { return String(v); }
}

/** A list of display lines from a list (of anything) or a single string; [] for anything else. */
export function lines(v: unknown): string[] {
  if (Array.isArray(v)) return v.map(show).filter((x) => x !== "");
  const t = text(v);
  return t === null ? [] : [t];
}

export function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

/** Text that is one decimal number: digits, a sign, a decimal point, an exponent. Nothing else is read as a number, so
 *  "0x10", "1e", "Infinity" or "12 V" are not silently turned into one (PR-UI02-005). */
const DECIMAL = /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;
export function isDecimal(s: string): boolean {
  return DECIMAL.test(s.trim()) && Number.isFinite(Number(s.trim()));
}

/** A number as the API gave it, shortened to 6 significant digits for reading (the full value is the tooltip).
 *  Display only: nothing is calculated from it. */
export function shortNumber(n: number): string {
  return String(Number(n.toPrecision(6)));
}

/** "field_name" → "Field name" for fields the page has no plain label for. */
export function label(key: string): string {
  const s = key.replace(/_/g, " ").trim();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** The fields of `o` not in `known` that carry something (not null, "", [] or {}). */
export function extras(o: Loose | null, known: readonly string[]): [string, unknown][] {
  if (!o) return [];
  return Object.entries(o).filter(([k, v]) => !known.includes(k) && v !== null && v !== undefined && v !== ""
    && !(Array.isArray(v) && v.length === 0) && !(rec(v) && Object.keys(v as Loose).length === 0));
}

/** What a run says about feasibility, whichever way the API shapes it: `assessment` as a word or as an object with its
 *  own verdict, reasons and further fields (coverage note, unevaluated rules, …). */
export type Assessment = { verdict: string | null; reasons: string[]; counts: Loose | null; more: [string, unknown][] };
const VERDICT_KEYS = ["assessment", "verdict", "result", "status"];
export function readAssessment(run: Loose): Assessment {
  const obj = rec(run.assessment);
  const verdict = text(run.assessment) ?? (obj ? VERDICT_KEYS.map((k) => text(obj[k])).find((x) => x !== null) ?? null : null);
  const reasons = [...lines(run.assessment_reasons), ...lines(run.reasons), ...(obj ? lines(obj.reasons) : [])];
  const counts = rec(run.counts) ?? (obj ? rec(obj.counts) : null);
  const more = obj ? extras(obj, [...VERDICT_KEYS, "reasons", "counts"]) : [];
  return { verdict, reasons: Array.from(new Set(reasons)), counts, more };
}

// ------------------------------------------------------------------ small display parts
/** A list of objects as a small table: the keys are the columns, in the order they first appear. A cell PEEP left
 *  empty says "none"; nothing is interpreted (PR-UI02-009). */
export function ObjectTable({ rows, caption, name }: { rows: Loose[]; caption?: string; name?: string }) {
  const cols: string[] = [];
  for (const r of rows) for (const k of Object.keys(r)) if (!cols.includes(k)) cols.push(k);
  return (
    <div className="hscroll"><table className="list compact" aria-label={name ?? caption}>
      {caption && <caption className="small muted">{caption}</caption>}
      <thead><tr>{cols.map((k) => <th key={k}>{label(k)}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => (
        <tr key={i}>{cols.map((k) => <td key={k} className="small">{show(r[k]) || <span className="muted">none</span>}</td>)}</tr>
      ))}</tbody>
    </table></div>
  );
}

/** Unknown fields of an API answer, each as "Label: value"; lists as lists, lists of objects as a table. Nothing is
 *  hidden, nothing interpreted. */
export function Extras({ items, title }: { items: [string, unknown][]; title?: string }) {
  if (items.length === 0) return null;
  return (
    <div className="extras" aria-label={title ?? "Further information from PEEP"}>
      {items.map(([k, v]) => {
        const objects = Array.isArray(v) && v.length > 0 && v.every((x) => rec(x) !== null) ? (v as Loose[]) : null;
        const list = Array.isArray(v) ? lines(v) : null;
        const o = rec(v);
        return (
          <div key={k} className="extra">
            <span className="extra-k">{label(k)}:</span>{" "}
            {objects ? <ObjectTable rows={objects} name={label(k)} />
              : list ? (list.length === 1 ? list[0] : <ul>{list.map((x, i) => <li key={i}>{x}</li>)}</ul>)
              : o ? <ul>{Object.entries(o).map(([kk, vv]) => <li key={kk}>{label(kk)}: {show(vv) || "none"}</li>)}</ul>
              : show(v)}
          </div>
        );
      })}
    </div>
  );
}

/** What a verdict covers, as PEEP states it on a run (`assessment_coverage`; S2-ST, D-2 option b). The page words only
 *  the one scope it knows; any other answer is shown as given. */
export function CoverageNote({ coverage }: { coverage: unknown }) {
  const c = rec(coverage);
  if (!c) return coverage === null || coverage === undefined ? null : <Extras items={[["assessment_coverage", coverage]]} />;
  const rules = lines(c.unevaluated_hard_rules);
  const more = extras(c, ["scope", "unevaluated_hard_rules"]);
  if (text(c.scope) !== "ALLOCATED_RULES_ONLY") return <Extras items={[["assessment_coverage", coverage]]} title="What the verdict covers" />;
  return (
    <div className="coverage" role="note" aria-label="What the verdict covers">
      <strong>The verdict covers allocated rules only.</strong>{" "}
      {rules.length === 0 ? "PEEP lists no mandatory rule of the topologies as not evaluated."
        : <>Mandatory rules of the topologies that were not evaluated, so the verdict says nothing about them ({rules.length}):
          <ul>{rules.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
      <Extras items={more} />
    </div>
  );
}

/** Lines in which PEEP states what a verdict covers, in a freeze result or a release check (they begin "COVERAGE:").
 *  Shown as PEEP wrote them; they also stay in the list they came from. */
export function coverageLines(findings: string[]): string[] {
  return Array.from(new Set(findings.filter((f) => f.startsWith("COVERAGE:")).map((f) => f.slice("COVERAGE:".length).trim())));
}

/** A refusal by the API: its code, its plain text, the fields it names and whatever details it gives. */
export function Refusal({ error, what }: { error: Error | null; what?: string }) {
  if (!error) return null;
  const p = error instanceof ApiError ? error.problem : null;
  const details = p ? extras(rec(p.details), []) : [];
  return (
    <div className="error" role="alert">
      {what && <div><strong>{what}</strong></div>}
      <strong>{p ? p.code : "Error"}</strong>: {error.message}
      {/* the general message first, then PEEP's specific text when it gives one */}
      {p?.detail && p.detail !== error.message && <div>{p.detail}</div>}
      {p?.field_errors && p.field_errors.length > 0 && <ul>{p.field_errors.map((f, i) => <li key={i}>{f.path}: {f.message}</li>)}</ul>}
      <Extras items={details} title="Details of the refusal" />
      {p?.correlation_id && <div className="muted small">Reference {p.correlation_id}</div>}
    </div>
  );
}

/** A design edit whose refusal is shown next to the form that caused it. A version conflict still goes to the page's
 *  writer (message and reload, N-115). */
export function useAttempt(w: Writer): { refused: Error | null; clear: () => void;
  run: <T>(what: string, call: (ifMatch: string) => Promise<T>) => Promise<T | undefined> } {
  const [refused, setRefused] = useState<Error | null>(null);
  const run = useCallback(<T,>(what: string, call: (ifMatch: string) => Promise<T>) => {
    setRefused(null);
    return w.run<T>(what, async (ifMatch) => {
      try {
        return await call(ifMatch);
      } catch (e) {
        if (e instanceof ApiError && e.code === "REVISION_CONFLICT") throw e;
        setRefused(e as Error);
        return undefined as T;
      }
    });
  }, [w]);
  const clear = useCallback(() => setRefused(null), []);
  return { refused, clear, run };
}

export function Unknown({ children }: { children?: ReactNode }) {
  return <span className="unknown">{children ?? "UNKNOWN"}</span>;
}

/** Plain words for the API's keywords. A keyword without an entry is shown as it is. */
export const RELATION: Record<string, string> = { MIN: "at least", MAX: "at most", NOMINAL: "nominal", RANGE: "between",
  NONE: "no number (text only)" };
export const VERIFICATION: Record<string, string> = { ANALYSIS: "Analysis", SIMULATION: "Simulation", TEST: "Test",
  INSPECTION: "Inspection", DEMONSTRATION: "Demonstration" };
export const RUN_STATUS: Record<string, string> = { COMPLETED: "Completed", COMPLETED_WITH_FINDINGS: "Completed with findings", FAILED: "FAILED" };
export const COMPARATOR: Record<string, string> = { GE: "at least", LE: "at most" };
export const MODE: Record<string, string> = { FIXED_BY_TOPOLOGY: "fixed by the topology", AUTO_SINGLE_CANDIDATE: "only one method fits",
  ENGINEER_SELECTED: "selected by the engineer" };

/** A requirement's quantity in words: "at least 400 V", "between 10 … 20 A", UNKNOWN with its reason. */
export function quantity(r: Requirement): { text: string | null; unknown: boolean } {
  if (r.relation === "NONE") return { text: RELATION.NONE as string, unknown: false };
  if (r.unknown_reason !== null && r.unknown_reason !== undefined) return { text: null, unknown: true };
  const rel = RELATION[r.relation] ?? r.relation;
  if (r.relation === "RANGE") return r.lo === null || r.hi === null ? { text: null, unknown: true }
    : { text: `${rel} ${r.lo} … ${r.hi} ${r.unit ?? ""}`.trim(), unknown: false };
  return r.value === null ? { text: null, unknown: true } : { text: `${rel} ${r.value} ${r.unit ?? ""}`.trim(), unknown: false };
}

/** Method manifests write `port:X`; allocations write `self:X` (same place, two spellings; OI-065). */
export function methodBind(bind: string): string {
  return bind.startsWith("port:") ? "self:" + bind.slice(5) : bind;
}

/** Where a bind points, in words. */
export function bindText(stage: string, bind: string | null): string {
  if (!bind) return stage;
  return bind === "self" ? `${stage} (the stage itself)` : `${stage}, port ${bind.replace(/^self:/, "")}`;
}
