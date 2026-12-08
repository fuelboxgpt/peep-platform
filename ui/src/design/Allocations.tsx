import { useMemo, useState, type FormEvent } from "react";
import { getAll, send, type Definition, type Element, type Revision, type StageRecord } from "../api";
import { ErrorBox, useLoad, type Loaded } from "../common";
import { bindText, COMPARATOR, methodBind, quantity, Refusal, Unknown, useAttempt, type Allocation, type Analysis, type Method,
  type Requirement } from "./s2";
import type { Writer } from "./writer";

type Place = { bind: string; definition: string };
const NOWHERE: Place = { bind: "", definition: "" };

/** The places of a stage a requirement can be tied to: the stage itself and its own ports, as the structure lists them. */
function placesOf(stage: string, elements: Element[]): { bind: string; el: Element }[] {
  const out: { bind: string; el: Element }[] = [];
  for (const el of elements) {
    if (!el.path || el.merged_into) continue;
    if (el.kind === "DESIGN_OBJECT" && el.path === stage) out.push({ bind: "self", el });
    else if (el.kind === "PORT_INSTANCE" && el.path.startsWith(stage + ":") && !el.path.slice(stage.length + 1).includes("/"))
      out.push({ bind: "self:" + el.path.slice(stage.length + 1), el });
  }
  return out.sort((a, b) => a.bind.localeCompare(b.bind));
}

/** Choose where on the stage (the stage or one of its ports) and which quantity there; only quantities whose definition
 *  applies to that place are offered. */
function PlacePicker({ id, stage, elements, defs, value, onChange, whereLabel, whatLabel }: { id: string; stage: string;
  elements: Element[]; defs: Definition[]; value: Place; onChange: (p: Place) => void; whereLabel: string; whatLabel: string }) {
  const places = useMemo(() => placesOf(stage, elements), [stage, elements]);
  const el = places.find((p) => p.bind === value.bind)?.el;
  const keys = useMemo(() => Array.from(new Map(defs.filter((d) => el && d.bindable_kind === el.kind && d.applies_to.includes(el.type_key ?? ""))
    .map((d) => [d.key, d])).values()).sort((a, b) => a.key.localeCompare(b.key)), [defs, el]);
  return (
    <div className="row">
      <label className="stack"><span className="small muted">{whereLabel}</span>
        <select id={id + "-where"} required value={value.bind} onChange={(e) => onChange({ bind: e.target.value, definition: "" })}>
          <option value="">choose…</option>
          {places.map((p) => <option key={p.bind} value={p.bind}>{p.bind === "self" ? "the stage itself" : "port " + p.bind.slice(5)} ({p.el.type_key})</option>)}
        </select></label>
      <label className="stack"><span className="small muted">{whatLabel}</span>
        <select id={id + "-what"} required value={value.definition} disabled={!el} onChange={(e) => onChange({ ...value, definition: e.target.value })}>
          <option value="">{el && keys.length === 0 ? "no quantity is defined for this place" : "choose…"}</option>
          {keys.map((d) => <option key={d.key} value={d.key}>{d.key}{d.unit ? ` (${d.unit})` : ""}</option>)}
        </select></label>
    </div>
  );
}

/** Allocations tie a requirement to the design: DIRECT into an input of a rule of a stage, or DERIVED through a method
 *  whose result becomes a limit that is checked. Each allocation becomes one rule instance the run checks. */
export function Allocations({ rev, w, reqs, allocs, analyses, elements, onOpenPlan }: { rev: Revision; w: Writer;
  reqs: Loaded<Requirement[]>; allocs: Loaded<Allocation[]>; analyses: Loaded<Analysis[]>; elements: Loaded<Element[]>;
  onOpenPlan?: () => void }) {
  const editable = rev.state === "DRAFT";
  const del = useAttempt(w);
  const byKey = new Map((reqs.data ?? []).map((r) => [r.key, r]));
  return (
    <div className="card" id="allocations">
      <h3>Allocations</h3>
      <p className="muted small">An allocation says where a requirement applies in the design. Each one becomes a rule that the
        calculation run checks. {editable ? "" : "The design is not in draft, so allocations are read-only."}</p>
      <ErrorBox error={allocs.error ?? reqs.error} />
      <Refusal error={del.refused} what="The allocation was not removed." />
      {allocs.data && allocs.data.length === 0 && <p className="muted">No allocation yet.</p>}
      {allocs.data && allocs.data.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Allocations">
          <thead><tr><th>Requirement</th><th>Applies to</th><th>How it is checked</th><th>Findings</th>{editable && <th>Actions</th>}</tr></thead>
          <tbody>
            {allocs.data.map((a) => {
              const r = byKey.get(a.requirement);
              const q = r ? quantity(r) : null;
              const findings = a.findings ?? [];
              return (
                <tr key={a.id}>
                  <td>{r ? r.statement : <span className="muted">requirement not in the list</span>}
                    <div className="small muted mono">{a.requirement}</div>
                    {q && <div className="small">{q.unknown ? <Unknown /> : q.text}</div>}</td>
                  <td className="small">{bindText(a.stage_path, a.input_bind)}<div className="mono">{a.input_definition}</div></td>
                  <td className="small">
                    {a.kind === "DIRECT" && <>Directly: the value is an input of rule <strong>{a.constraint_key}</strong>.</>}
                    {a.kind === "DERIVED" && <>Through the method of analysis <strong>{a.analysis_key}</strong>: its result is a limit
                      for <span className="mono">{a.checked_definition}</span> at {bindText(a.stage_path, a.checked_bind)}, which must
                      be {COMPARATOR[a.comparator ?? ""] ?? a.comparator} that limit ({a.severity}).</>}
                    {a.kind !== "DIRECT" && a.kind !== "DERIVED" && a.kind}
                    {a.instance && <div className="muted">Rule checked by the run: <span className="mono">{a.instance.constraint_key}</span></div>}
                  </td>
                  <td className="small">{findings.length === 0 ? <span className="muted">none</span> : (
                    <ul className="plain">{findings.map((f, i) => (
                      <li key={i}><strong>{a.blocking?.[i] === true ? "Blocks the freeze" : a.blocking?.[i] === false ? "Note" : "Finding"}:</strong> {f}</li>
                    ))}</ul>
                  )}</td>
                  {editable && (
                    <td><button className="secondary" disabled={w.busy} aria-label={`Remove the allocation of ${a.requirement} at ${a.stage_path}`}
                      onClick={() => void del.run("Allocation removed", (ifMatch) =>
                        send("DELETE", `/revisions/${rev.revision_id}/allocations/${a.id}`, { ifMatch }))}>Remove</button></td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table></div>
      )}
      {editable && <AllocationForm rev={rev} w={w} reqs={reqs.data ?? []} analyses={analyses.data ?? []} elements={elements}
        onOpenPlan={onOpenPlan} />}
    </div>
  );
}

function AllocationForm({ rev, w, reqs, analyses, elements, onOpenPlan }: { rev: Revision; w: Writer; reqs: Requirement[];
  analyses: Analysis[]; elements: Loaded<Element[]>; onOpenPlan?: () => void }) {
  const stages = useLoad(() => getAll<StageRecord>(`/revisions/${rev.revision_id}/stages`), `astages:${rev.revision_id}:${rev.version}`);
  const defs = useLoad(() => getAll<Definition>("/parameter-definitions"), "definitions");
  const methods = useLoad(() => getAll<Method>("/methods"), "methods");
  const [requirement, setRequirement] = useState("");
  const [kind, setKind] = useState("");
  const [stage, setStage] = useState("");
  const [rule, setRule] = useState("");
  const [analysis, setAnalysis] = useState("");
  const [input, setInput] = useState<Place>(NOWHERE);
  const [checked, setChecked] = useState<Place>(NOWHERE);
  const [comparator, setComparator] = useState("");
  const [severity, setSeverity] = useState("");
  const save = useAttempt(w);

  const stagePaths = useMemo(() => Array.from(new Set((stages.data ?? []).filter((s) => s.outcome === "INSTANTIATED").map((s) => s.stage_path))).sort(),
    [stages.data]);
  const offered = analyses.filter((a) => a.stage_path === stage);
  const chosen = offered.find((a) => a.analysis === analysis);
  const method = chosen?.resolution ? (methods.data ?? []).find((m) => `${m.method}@${m.version}` === chosen.resolution?.method) : undefined;
  const methodInputs = (method?.inputs ?? []).filter((i) => i.definition && i.bind);
  const reset = () => { setRule(""); setAnalysis(""); setInput(NOWHERE); setChecked(NOWHERE); setComparator(""); setSeverity(""); };

  function submit(e: FormEvent) {
    e.preventDefault();
    const body: Record<string, unknown> = { requirement, kind, stage_path: stage, input_definition: input.definition, input_bind: input.bind };
    if (kind === "DIRECT") body.constraint_key = rule.trim();
    else Object.assign(body, { analysis_key: analysis, checked_definition: checked.definition, checked_bind: checked.bind, comparator, severity });
    void save.run("Allocation", (ifMatch) => send("POST", `/revisions/${rev.revision_id}/allocations`, { ifMatch, body }))
      .then((r) => { if (r) { setRequirement(""); reset(); } });
  }

  if (reqs.length === 0) return <p className="sub small muted">Create a requirement first; then allocate it here.</p>;
  return (
    <form className="sub" aria-label="Allocate a requirement" onSubmit={submit}>
      <h4>Allocate a requirement</h4>
      <ErrorBox error={stages.error ?? defs.error ?? methods.error ?? elements.error} />
      <label className="stack"><span className="small muted">Requirement</span>
        <select required value={requirement} onChange={(e) => setRequirement(e.target.value)}>
          <option value="">choose…</option>
          {reqs.map((r) => <option key={r.key} value={r.key}>{r.key}: {r.statement}</option>)}
        </select></label>
      {/* each on its own line, full width: the choices are sentences and must not be cut off in the closed list */}
      <label className="stack"><span className="small muted">How it is used</span>
        <select required value={kind} onChange={(e) => { setKind(e.target.value); reset(); }}>
          <option value="">choose…</option>
          <option value="DIRECT">Directly: its value is an input of a rule of the stage</option>
          <option value="DERIVED">Through a method: the method's result becomes a limit that is checked</option>
        </select></label>
      <label className="stack"><span className="small muted">Stage</span>
        <select required value={stage} onChange={(e) => { setStage(e.target.value); reset(); }}>
          <option value="">{stages.data && stagePaths.length === 0 ? "no stage is built yet" : "choose…"}</option>
          {stagePaths.map((s) => <option key={s} value={s}>{s}</option>)}
        </select></label>
      {kind === "DIRECT" && stage && (
        <>
          <label className="stack narrow-label"><span className="small muted">Rule of the stage's topology (its reference in the
            knowledge package, e.g. TC-05)</span>
            <input required value={rule} onChange={(e) => setRule(e.target.value)} /></label>
          <PlacePicker id="alloc-input" stage={stage} elements={elements.data ?? []} defs={defs.data ?? []} value={input} onChange={setInput}
            whereLabel="Where the requirement applies" whatLabel="Rule input the requirement gives" />
        </>
      )}
      {kind === "DERIVED" && stage && (
        <>
          <label className="stack"><span className="small muted">Analysis whose method uses the requirement</span>
            <select required value={analysis} onChange={(e) => { setAnalysis(e.target.value); setInput(NOWHERE); }}>
              <option value="">{offered.length === 0 ? "the stage's topology offers no analysis" : "choose…"}</option>
              {offered.map((a) => <option key={a.analysis} value={a.analysis}>{a.analysis}{a.resolution ? ` (method ${a.resolution.method})`
                : a.requested ? " (in the plan, method not resolved)" : " (not in the plan)"}</option>)}
            </select></label>
          {chosen && !chosen.resolution && (
            <p className="small muted">This analysis has no resolved method yet. Put it in the analysis plan and resolve its method
              first{onOpenPlan && <> (<button type="button" className="link" onClick={onOpenPlan}>open the analysis plan</button>)</>}.</p>
          )}
          {chosen && methodInputs.length > 0 ? (
            <label className="stack"><span className="small muted">Method input the requirement gives</span>
              <select required value={input.definition ? `${input.definition}@${input.bind}` : ""} onChange={(e) => {
                const i = methodInputs.find((x) => `${x.definition}@${methodBind(x.bind as string)}` === e.target.value);
                setInput(i ? { definition: i.definition as string, bind: methodBind(i.bind as string) } : NOWHERE);
              }}>
                <option value="">choose…</option>
                {methodInputs.map((i) => <option key={`${i.definition}@${i.bind}`} value={`${i.definition}@${methodBind(i.bind as string)}`}>
                  {i.definition} at {bindText(stage, methodBind(i.bind as string))}{i.unit ? ` (${i.unit})` : ""}</option>)}
              </select></label>
          ) : chosen && (
            <PlacePicker id="alloc-input" stage={stage} elements={elements.data ?? []} defs={defs.data ?? []} value={input} onChange={setInput}
              whereLabel="Where the requirement applies" whatLabel="Method input the requirement gives" />
          )}
          {chosen && (
            <>
              <PlacePicker id="alloc-checked" stage={stage} elements={elements.data ?? []} defs={defs.data ?? []} value={checked} onChange={setChecked}
                whereLabel="Where the checked quantity is" whatLabel="Quantity that is checked against the method's result" />
              <div className="row">
                <label className="stack"><span className="small muted">The checked quantity must be</span>
                  <select required value={comparator} onChange={(e) => setComparator(e.target.value)}>
                    <option value="">choose…</option>
                    <option value="GE">at least the method's result</option>
                    <option value="LE">at most the method's result</option>
                  </select></label>
                <label className="stack"><span className="small muted">If it does not hold</span>
                  <select required value={severity} onChange={(e) => setSeverity(e.target.value)}>
                    <option value="">choose…</option>
                    <option value="HARD">the design is infeasible (HARD)</option>
                    <option value="SOFT">it is reported and needs a waiver for release (SOFT)</option>
                  </select></label>
              </div>
            </>
          )}
        </>
      )}
      <Refusal error={save.refused} what="PEEP refused this allocation." />
      <div className="actions"><button type="submit" disabled={w.busy || !kind || !stage}>Allocate</button></div>
    </form>
  );
}
