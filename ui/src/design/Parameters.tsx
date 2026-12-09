import { useMemo, useState } from "react";
import { getAll, send, type Context, type Definition, type Element, type Parameter, type Revision } from "../api";
import { ErrorBox, Value, useLoad, type Loaded } from "../common";
import { isDecimal } from "./s2";
import type { Writer } from "./writer";

// E.8 statuses a person can enter today. CALCULATED, SIMULATED, MEASURED and VERIFIED need a run or evidence record (S2),
// so the API refuses them; the page does not offer them. DERIVED values need a run, or ASSUMED with an override reason.
const ENTERABLE: Record<string, string[]> = {
  INPUT: ["SPECIFIED", "ASSUMED", "UNKNOWN"],
  DESIGN_VARIABLE: ["SPECIFIED", "ASSUMED", "UNKNOWN"],
  CONSTRAINT: ["SPECIFIED", "ASSUMED"],
  DERIVED: ["UNKNOWN", "ASSUMED"],
  MEASURED: ["UNKNOWN"],
};

export function showValue(v: Parameter["value"]): string | null {
  if (!v) return null;
  if (v.form === "INTERVAL") return `${v.lo ?? "?"} … ${v.hi ?? "?"} ${v.unit ?? ""}`.trim();
  if (v.form === "BOOLEAN") return v.value === true ? "true" : v.value === false ? "false" : null;
  if (v.value === null || v.value === undefined) return null;
  return `${v.value}${v.unit ? " " + v.unit : ""}`;
}

/** Contexts and the parameter grid of the selected context; entry form offers only definitions valid for the element.
 *  `contexts` and `elements` may be given by the page, which then reads each list once for all panels (PR-UI01B-021). */
export function Parameters({ rev, w, version, contexts, elements }: { rev: Revision; w: Writer; version: number;
  contexts?: Loaded<Context[]>; elements?: Loaded<Element[]> }) {
  const own = useLoad(() => (contexts ? Promise.resolve([] as Context[]) : getAll<Context>(`/revisions/${rev.revision_id}/contexts`)),
    `ctx:${rev.revision_id}:${version}:${contexts ? "shared" : "own"}`);
  const ctxs = contexts ?? own;
  const [sel, setSel] = useState<string | null>(null);
  const current = sel ?? ctxs.data?.[0]?.key ?? null;
  const params = useLoad(() => (current ? getAll<Parameter>(`/revisions/${rev.revision_id}/parameters?context=${encodeURIComponent(current)}`)
    : Promise.resolve([] as Parameter[])), `par:${rev.revision_id}:${version}:${current}`);
  // only values of the selected context: while another context is being read, the earlier context's rows are not shown
  // under the new name (same class as PR-UI02-001)
  const shownParams = params.data && params.data.every((p) => p.context === current) ? params.data : null;
  const editable = rev.state === "DRAFT";
  const hasDesignWide = ctxs.data?.some((c) => c.context_type === "DESIGN_WIDE") ?? false;

  return (
    <div className="card" id="parameters">
      <h3>Parameters</h3>
      <ErrorBox error={ctxs.error ?? params.error} />
      {ctxs.data && ctxs.data.length === 0 && <p className="muted small">No operating context yet. Parameters are entered per context;
        DESIGN_WIDE holds values that apply to the whole design.</p>}
      {editable && ctxs.data && !hasDesignWide && (
        <button disabled={w.busy} onClick={() => w.run("DESIGN_WIDE context", (ifMatch) => send("POST", `/revisions/${rev.revision_id}/contexts`,
          { ifMatch, body: { context_type: "DESIGN_WIDE", key: "DESIGN_WIDE" } }))}>Create the DESIGN_WIDE context</button>
      )}
      {ctxs.data && ctxs.data.length > 0 && (
        <label className="stack narrow-label"><span className="small muted">Context</span>
          <select value={current ?? ""} onChange={(e) => setSel(e.target.value)}>
            {ctxs.data.map((c) => <option key={c.id} value={c.key}>{c.key} ({c.context_type})</option>)}
          </select>
        </label>
      )}
      {current && shownParams && (
        shownParams.length === 0 ? <p className="muted small">No values in {current} yet.</p> : (
          <div className="hscroll"><table className="list">
            <thead><tr><th>Element</th><th>Parameter</th><th>Value</th><th>Status</th><th>Source / reason</th></tr></thead>
            <tbody>
              {shownParams.map((p) => (
                <tr key={p.id}>
                  <td><code><Value v={p.path} /></code></td>
                  <td>{p.definition}<div className="small muted">{p.behaviour}</div></td>
                  <td><Value v={showValue(p.value)} /></td>
                  <td>{p.status}</td>
                  <td className="small">{p.source_ref ?? p.missing_data_reason ?? p.override_reason
                    ?? <span className="muted">none given ({p.provenance})</span>}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        )
      )}
      {editable && current && <EntryForm rev={rev} w={w} context={current} version={version} elements={elements}
        contextType={ctxs.data?.find((c) => c.key === current)?.context_type ?? ""} existing={params.data ?? []} />}
    </div>
  );
}

function EntryForm({ rev, w, context, contextType, version, existing, elements: shared }: { rev: Revision; w: Writer; context: string;
  contextType: string; version: number; existing: Parameter[]; elements?: Loaded<Element[]> }) {
  const defs = useLoad(() => getAll<Definition>("/parameter-definitions"), "definitions");
  const ownEls = useLoad(() => (shared ? Promise.resolve([] as Element[]) : getAll<Element>(`/revisions/${rev.revision_id}/elements`)),
    `pel:${rev.revision_id}:${version}:${shared ? "shared" : "own"}`);
  const els = shared ?? ownEls;
  const [elId, setElId] = useState("");
  const [defKey, setDefKey] = useState("");
  const [status, setStatus] = useState("");
  const [form, setForm] = useState("");
  const [num, setNum] = useState("");
  const [lo, setLo] = useState("");
  const [hi, setHi] = useState("");
  const [text, setText] = useState("");
  const [unit, setUnit] = useState<string | null>(null);
  const [source, setSource] = useState("");
  const [reason, setReason] = useState("");
  const [local, setLocal] = useState<Error | null>(null);

  const elements = useMemo(() => (els.data ?? []).filter((e) => e.id && e.path && !e.merged_into && e.kind !== "TERMINAL")
    .sort((a, b) => (a.path ?? "").localeCompare(b.path ?? "")), [els.data]);
  const el = elements.find((e) => e.id === elId);
  // a definition applies when its bindable kind and the element's type (object/port type key or net domain) match
  // ...and the definition allows the context's type (DESIGN_WIDE, OPERATING_POINT, …); the API refuses the others
  const valid = useMemo(() => (defs.data ?? []).filter((d) => el && d.bindable_kind === el.kind && d.applies_to.includes(el.type_key ?? "")
    && d.contexts.includes(contextType)), [defs.data, el, contextType]);
  const def = valid.find((d) => d.key + "@" + d.package_version === defKey);
  const statuses = def ? (ENTERABLE[def.behaviour] ?? []) : [];
  const forms = def ? def.value_forms.filter((f) => ["SCALAR", "INTERVAL", "BOOLEAN", "ENUM"].includes(f)) : [];
  const theForm = form || forms[0] || "";
  const theUnit = unit ?? def?.unit ?? "";
  const unknown = status === "UNKNOWN";
  const needsOverride = !unknown && def?.configurability === "NOT_SETTABLE";   // service rule N-13: a value needs a reason
  // a value already stored for this element, parameter and context keeps its lock stage (shown, not silently reset)
  const prior = existing.find((p) => p.path === el?.path && def && p.definition === def.key
    && p.definition_version === def.package_version && p.context === context);
  const lockStage = prior?.lock_stage ?? "NONE";

  function value(): Record<string, unknown> | null {
    if (unknown) return null;
    if (theForm === "SCALAR") return { form: "SCALAR", value: Number(num), unit: theUnit };
    if (theForm === "INTERVAL") return { form: "INTERVAL", lo: Number(lo), hi: Number(hi), unit: theUnit };
    if (theForm === "BOOLEAN") return { form: "BOOLEAN", value: text === "true" };
    return { form: "ENUM", value: text };
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setLocal(null);
    if (!def || !el?.path) return;
    if (!unknown && theForm === "SCALAR" && !isDecimal(num))
      return setLocal(new Error("Enter a number, or choose status UNKNOWN."));
    if (!unknown && theForm === "INTERVAL" && (!isDecimal(lo) || !isDecimal(hi)))
      return setLocal(new Error("Enter both ends of the interval."));
    const item = {
      path: el.path, definition: `${def.key}@${def.package_version}`, context, behaviour: def.behaviour,
      configurability: def.configurability, lock_stage: lockStage, status,
      provenance: { kind: "USER_ENTRY", ref: source.trim() || null },
      ...(value() ? { value: value() } : {}),
      ...(unknown ? { missing_data_reason: reason.trim() } : {}),
      ...(needsOverride ? { override_reason: reason.trim() } : {}),
    };
    void w.run("Parameter", (ifMatch) => send("PUT", `/revisions/${rev.revision_id}/parameters`, { ifMatch, body: { values: [item] } }))
      .then((r) => { if (r) { setNum(""); setLo(""); setHi(""); setText(""); setSource(""); setReason(""); } });
  }

  return (
    <form className="sub" aria-label="Enter a parameter value" onSubmit={submit}>
      <h4>Enter or change a value in {context}</h4>
      <ErrorBox error={defs.error ?? els.error ?? local} />
      <label className="stack"><span className="small muted">Element</span>
        <select required value={elId} onChange={(e) => { setElId(e.target.value); setDefKey(""); setStatus(""); setForm(""); setUnit(null); }}>
          <option value="">choose…</option>
          {elements.map((x) => <option key={x.id} value={x.id as string}>{x.path} ({x.type_key})</option>)}
        </select>
      </label>
      {el && valid.length === 0 && <p className="small muted">No loaded parameter definition applies to this element.</p>}
      {el && valid.length > 0 && (
        <label className="stack"><span className="small muted">Parameter</span>
          <select required value={defKey} onChange={(e) => { setDefKey(e.target.value); setStatus(""); setForm(""); setUnit(null); }}>
            <option value="">choose…</option>
            {valid.map((d) => <option key={d.key + d.package_version} value={d.key + "@" + d.package_version}>
              {d.key} ({d.behaviour}{d.unit ? `, ${d.unit}` : ""})</option>)}
          </select>
        </label>
      )}
      {def && (
        <>
          <div className="row">
            <label className="stack"><span className="small muted">Status</span>
              <select required value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">choose…</option>
                {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
            {!unknown && forms.length > 1 && (
              <label className="stack"><span className="small muted">Form</span>
                <select value={theForm} onChange={(e) => setForm(e.target.value)}>{forms.map((f) => <option key={f}>{f}</option>)}</select>
              </label>
            )}
          </div>
          {status && !unknown && theForm === "SCALAR" && (
            <div className="row">
              <label className="stack"><span className="small muted">Value</span><input inputMode="decimal" value={num} onChange={(e) => setNum(e.target.value)} /></label>
              <label className="stack narrow"><span className="small muted">Unit</span><input value={theUnit} onChange={(e) => setUnit(e.target.value)} /></label>
            </div>
          )}
          {status && !unknown && theForm === "INTERVAL" && (
            <div className="row">
              <label className="stack"><span className="small muted">From</span><input inputMode="decimal" value={lo} onChange={(e) => setLo(e.target.value)} /></label>
              <label className="stack"><span className="small muted">To</span><input inputMode="decimal" value={hi} onChange={(e) => setHi(e.target.value)} /></label>
              <label className="stack narrow"><span className="small muted">Unit</span><input value={theUnit} onChange={(e) => setUnit(e.target.value)} /></label>
            </div>
          )}
          {status && !unknown && theForm === "BOOLEAN" && (
            <label className="stack narrow-label"><span className="small muted">Value</span>
              <select required value={text} onChange={(e) => setText(e.target.value)}><option value="">choose…</option><option>true</option><option>false</option></select></label>
          )}
          {status && !unknown && theForm === "ENUM" && (
            <label className="stack narrow-label"><span className="small muted">Value</span>
              <select required value={text} onChange={(e) => setText(e.target.value)}><option value="">choose…</option>
                {(def.enum_values ?? []).map((v) => <option key={v}>{v}</option>)}</select></label>
          )}
          {status === "SPECIFIED" && (
            <label className="stack"><span className="small muted">Source (requirement, standard or person) — needed for SPECIFIED</span>
              <input required value={source} onChange={(e) => setSource(e.target.value)} /></label>
          )}
          {status === "ASSUMED" && (
            <label className="stack"><span className="small muted">Basis of the assumption (optional; saved as the value's source
              reference)</span>
              <input value={source} onChange={(e) => setSource(e.target.value)} /></label>
          )}
          {(unknown || needsOverride) && (
            <label className="stack"><span className="small muted">{unknown ? "Why the value is not known yet (needed)"
              : "This parameter is not normally set by hand: why you set it (needed)"}</span>
              <input required value={reason} onChange={(e) => setReason(e.target.value)} /></label>
          )}
          <p className="small muted">Recorded as entered by you (provenance USER_ENTRY), lock stage {lockStage}
            {prior ? " (kept from the stored value)" : ""}.</p>
          <button type="submit" disabled={w.busy || !status}>Save value</button>
        </>
      )}
    </form>
  );
}
