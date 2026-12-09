import { useState, type FormEvent } from "react";
import { send, type Revision } from "../api";
import { ErrorBox, type Loaded } from "../common";
import { isDecimal, quantity, Refusal, RELATION, Unknown, useAttempt, VERIFICATION, type Allocation, type Requirement } from "./s2";
import type { Writer } from "./writer";

type Draft = { key: string; statement: string; source: string; verification_method: string; relation: string; value: string;
  lo: string; hi: string; unit: string; noUnit: boolean; unknown: boolean; unknown_reason: string; rationale: string; priority: string;
  acceptance_criterion: string };
const EMPTY: Draft = { key: "REQ-", statement: "", source: "", verification_method: "", relation: "", value: "", lo: "", hi: "",
  unit: "", noUnit: false, unknown: false, unknown_reason: "", rationale: "", priority: "", acceptance_criterion: "" };

function toDraft(r: Requirement): Draft {
  const s = (n: number | null) => (n === null ? "" : String(n));
  return { key: r.key, statement: r.statement, source: r.source, verification_method: r.verification_method, relation: r.relation,
    value: s(r.value), lo: s(r.lo), hi: s(r.hi), unit: r.unit ?? "",
    // PEEP stores "no unit" as an empty unit: an existing number without a unit was stated as a pure number
    noUnit: r.unit === "" && r.unknown_reason === null && r.relation !== "NONE", unknown: r.unknown_reason !== null, unknown_reason: r.unknown_reason ?? "",
    rationale: r.rationale ?? "", priority: r.priority ?? "", acceptance_criterion: r.acceptance_criterion ?? "" };
}

const isNumber = isDecimal;
const NO_UNIT = "Enter the unit, or tick \"no unit\" if the value is a pure number.";

/** The request body, or the reason the form cannot be sent. A number field left empty is never sent as 0: the engineer
 *  either enters the value or says it is not known yet (UNKNOWN with a reason). Only a plain decimal number is read as
 *  a number. An empty unit is never sent on its own: PEEP stores it as "dimensionless", which is a statement, so the
 *  engineer makes it explicitly with "no unit" (PR-UI02-005; review decision 5 option a, PROPOSED). */
export function toBody(d: Draft, withKey: boolean): { body?: Record<string, unknown>; problem?: string } {
  const body: Record<string, unknown> = { statement: d.statement.trim(), source: d.source.trim(), relation: d.relation,
    verification_method: d.verification_method, rationale: d.rationale.trim() || null, priority: d.priority.trim() || null,
    acceptance_criterion: d.acceptance_criterion.trim() || null };
  if (withKey) body.key = d.key.trim();
  if (d.relation === "NONE") return { body };
  if (d.unknown) {
    if (!d.unknown_reason.trim()) return { problem: "Say why the value is not known yet." };
    return { body: { ...body, unknown_reason: d.unknown_reason.trim(), ...(d.unit.trim() ? { unit: d.unit.trim() } : {}) } };
  }
  const unit = d.noUnit ? "" : d.unit.trim();
  if (d.relation === "RANGE") {
    if (!isNumber(d.lo) || !isNumber(d.hi)) return { problem: "Enter both ends of the range as decimal numbers (for example 12.5 or 1e3), or mark the value as not known yet." };
    if (!d.noUnit && !unit) return { problem: NO_UNIT };
    return { body: { ...body, lo: Number(d.lo.trim()), hi: Number(d.hi.trim()), unit } };
  }
  if (!isNumber(d.value)) return { problem: "Enter a decimal number (for example 415, 12.5 or 1e3), or mark the value as not known yet." };
  if (!d.noUnit && !unit) return { problem: NO_UNIT };
  return { body: { ...body, value: Number(d.value.trim()), unit } };
}

/** Requirements of the design: what it must do, with a number and unit, or explicitly UNKNOWN. Edits only in DRAFT. */
export function Requirements({ rev, w, reqs, allocs, onOpenAllocations }: { rev: Revision; w: Writer; reqs: Loaded<Requirement[]>;
  allocs: Loaded<Allocation[]>; onOpenAllocations?: () => void }) {
  const editable = rev.state === "DRAFT";
  const [editing, setEditing] = useState<string | null>(null);       // key being edited, "" for a new one
  const [confirm, setConfirm] = useState<string | null>(null);
  const del = useAttempt(w);
  const base = `/revisions/${rev.revision_id}/requirements`;
  const uses = (key: string) => (allocs.data ?? []).filter((a) => a.requirement === key);

  return (
    <div className="card" id="requirements">
      <h3>Requirements</h3>
      <p className="muted small">What the design must do. Each requirement names its source and gives a number with its unit, or
        says that the value is not known yet. {editable ? "" : "The design is not in draft, so requirements are read-only."}</p>
      <ErrorBox error={reqs.error} />
      <Refusal error={del.refused} what="The requirement was not deleted." />
      {reqs.data && reqs.data.length === 0 && <p className="muted">No requirement yet.</p>}
      {reqs.data && reqs.data.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Requirements">
          <thead><tr><th>Requirement</th><th>Value</th><th>Source</th><th>Checked by</th><th>Used in</th>{editable && <th>Actions</th>}</tr></thead>
          <tbody>
            {reqs.data.map((r) => {
              const q = quantity(r);
              const used = uses(r.key);
              return (
                <tr key={r.key}>
                  <td>{r.statement}<div className="small muted mono">{r.key}</div>
                    {r.rationale && <div className="small muted">Why: {r.rationale}</div>}
                    {r.acceptance_criterion && <div className="small muted">Accepted when: {r.acceptance_criterion}</div>}
                    {r.priority && <div className="small muted">Priority: {r.priority}</div>}</td>
                  <td>{q.unknown ? <><Unknown />{r.unknown_reason && <div className="small muted">Reason: {r.unknown_reason}</div>}</> : q.text}</td>
                  <td className="small">{r.source}</td>
                  <td className="small">{VERIFICATION[r.verification_method] ?? r.verification_method}</td>
                  <td className="small">{used.length === 0 ? <span className="muted">not allocated yet</span> : (
                    <>{used.map((a) => <div key={a.id}>{a.constraint_key ? `rule ${a.constraint_key}` : `analysis ${a.analysis_key}`} at {a.stage_path}</div>)}
                      {onOpenAllocations && <button className="link" onClick={onOpenAllocations}>Show allocations</button>}</>
                  )}</td>
                  {editable && (
                    <td>
                      {confirm === r.key ? (
                        <span role="group" aria-label={`Delete ${r.key}`}>
                          <span className="small">Delete {r.key}{used.length > 0 ? ` and its ${used.length} allocation${used.length === 1 ? "" : "s"}` : ""}? </span>
                          <button className="danger" disabled={w.busy} onClick={() => {
                            setConfirm(null);
                            void del.run("Requirement deleted", (ifMatch) => send("DELETE", `${base}/${encodeURIComponent(r.key)}`, { ifMatch }));
                          }}>Yes, delete</button>{" "}
                          <button className="secondary" onClick={() => setConfirm(null)}>Cancel</button>
                        </span>
                      ) : (
                        <span className="actions tight">
                          <button className="secondary" aria-label={`Edit ${r.key}`} onClick={() => setEditing(r.key)}>Edit</button>
                          <button className="secondary" aria-label={`Delete ${r.key}`} onClick={() => setConfirm(r.key)}>Delete</button>
                        </span>
                      )}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table></div>
      )}
      {editable && editing === null && <div className="actions"><button onClick={() => setEditing("")}>New requirement</button></div>}
      {editable && editing !== null && (
        <RequirementForm key={editing} rev={rev} w={w} existing={reqs.data?.find((r) => r.key === editing) ?? null}
          onClose={() => setEditing(null)} />
      )}
    </div>
  );
}

function RequirementForm({ rev, w, existing, onClose }: { rev: Revision; w: Writer; existing: Requirement | null; onClose: () => void }) {
  const [d, setD] = useState<Draft>(existing ? toDraft(existing) : EMPTY);
  const [local, setLocal] = useState<string | null>(null);
  const save = useAttempt(w);
  const set = (patch: Partial<Draft>) => setD((x) => ({ ...x, ...patch }));
  const quantified = d.relation !== "" && d.relation !== "NONE";
  const base = `/revisions/${rev.revision_id}/requirements`;

  function submit(e: FormEvent) {
    e.preventDefault();
    setLocal(null);
    const { body, problem } = toBody(d, !existing);
    if (!body) return setLocal(problem ?? "The form is not complete.");
    void save.run(existing ? "Requirement saved" : "Requirement created", (ifMatch) => existing
      ? send("PUT", `${base}/${encodeURIComponent(existing.key)}`, { ifMatch, body })
      : send("POST", base, { ifMatch, body })).then((r) => { if (r) onClose(); });
  }

  return (
    <form className="sub" aria-label={existing ? `Edit requirement ${existing.key}` : "New requirement"} onSubmit={submit}>
      <h4>{existing ? `Edit ${existing.key}` : "New requirement"}</h4>
      {!existing && (
        <label className="stack narrow-label"><span className="small muted">Short reference (starts with REQ-, capitals and digits)</span>
          <input required value={d.key} onChange={(e) => set({ key: e.target.value })} placeholder="REQ-AC-01" /></label>
      )}
      <label className="stack"><span className="small muted">What is required (one sentence)</span>
        <input required value={d.statement} onChange={(e) => set({ statement: e.target.value })} /></label>
      <div className="row">
        <label className="stack"><span className="small muted">Source (document, clause or customer)</span>
          <input required value={d.source} onChange={(e) => set({ source: e.target.value })} /></label>
        <label className="stack"><span className="small muted">How it will be checked</span>
          <select required value={d.verification_method} onChange={(e) => set({ verification_method: e.target.value })}>
            <option value="">choose…</option>
            {Object.entries(VERIFICATION).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select></label>
      </div>
      <div className="row">
        <label className="stack"><span className="small muted">The value must be</span>
          <select required value={d.relation} onChange={(e) => set({ relation: e.target.value })}>
            <option value="">choose…</option>
            {Object.entries(RELATION).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select></label>
        {quantified && !d.unknown && d.relation !== "RANGE" && (
          <label className="stack"><span className="small muted">Value</span>
            <input inputMode="decimal" value={d.value} onChange={(e) => set({ value: e.target.value })} /></label>
        )}
        {quantified && !d.unknown && d.relation === "RANGE" && (
          <>
            <label className="stack"><span className="small muted">From</span>
              <input inputMode="decimal" value={d.lo} onChange={(e) => set({ lo: e.target.value })} /></label>
            <label className="stack"><span className="small muted">To</span>
              <input inputMode="decimal" value={d.hi} onChange={(e) => set({ hi: e.target.value })} /></label>
          </>
        )}
        {quantified && (
          <label className="stack narrow"><span className="small muted">Unit</span>
            <input value={d.noUnit && !d.unknown ? "" : d.unit} disabled={d.noUnit && !d.unknown} onChange={(e) => set({ unit: e.target.value })} placeholder="V" /></label>
        )}
      </div>
      {quantified && !d.unknown && (
        <label className="check"><input type="checkbox" checked={d.noUnit} onChange={(e) => set({ noUnit: e.target.checked })} />
          <span>No unit: the value is a pure number (dimensionless)</span></label>
      )}
      {quantified && (
        <label className="check"><input type="checkbox" checked={d.unknown} onChange={(e) => set({ unknown: e.target.checked })} />
          <span>The value is not known yet (it stays UNKNOWN; nothing is assumed)</span></label>
      )}
      {quantified && d.unknown && (
        <label className="stack"><span className="small muted">Why the value is not known yet (needed)</span>
          <input value={d.unknown_reason} onChange={(e) => set({ unknown_reason: e.target.value })} /></label>
      )}
      <details>
        <summary className="small">More: reason, acceptance, priority (optional)</summary>
        <label className="stack"><span className="small muted">Why it is required</span>
          <input value={d.rationale} onChange={(e) => set({ rationale: e.target.value })} /></label>
        <label className="stack"><span className="small muted">Accepted when</span>
          <input value={d.acceptance_criterion} onChange={(e) => set({ acceptance_criterion: e.target.value })} /></label>
        <label className="stack narrow-label"><span className="small muted">Priority</span>
          <input value={d.priority} onChange={(e) => set({ priority: e.target.value })} /></label>
      </details>
      {local && <div className="error" role="alert">{local}</div>}
      <Refusal error={save.refused} what="The requirement was not saved." />
      <div className="actions">
        <button type="submit" disabled={w.busy}>{existing ? "Save requirement" : "Create requirement"}</button>
        <button type="button" className="secondary" onClick={onClose}>Cancel</button>
      </div>
    </form>
  );
}
