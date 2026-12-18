// PH-05 (WT-3, amendment A1): assumptions of use of a safety element out of context (SEooC; ADR-089 §4, ADR-090 Q-2,
// ADR-092 §2.5). Recorded on a design whose own ASIL level is SEooC; each assumption supports one requirement of the
// design, named by its entity id (RequirementOut.id, A-06). Writes only in DRAFT, with If-Match like every design edit.
// A child draft of a former SEooC carries the parent's assumptions flagged for review (A-32, `flagged_for_review`): the
// card is shown for them too, marks them, and offers only their deletion (stage review R1 FND-005).
import { useState, type FormEvent } from "react";
import { ph05, type AssumptionOfUse, type AssumptionOfUseIn, type RequirementRef, type Revision } from "../../api";
import { ErrorBox, useLoad, when } from "../../common";
import { useWriter } from "../../design/writer";
import { Refusal, short } from "./shared";
import type { People } from "./ReviewPanel";

const AOU_KEY = /^AOU-[A-Z0-9][A-Z0-9_.-]{0,62}$/;

export function Assumptions({ rev, seooc, reloadRev, people }: { rev: Revision; seooc: boolean; reloadRev: () => void;
  people: People }) {
  const list = useLoad(() => ph05.assumptions(rev.revision_id), "aou:" + rev.revision_id);
  const reqs = useLoad(() => ph05.requirements(rev.revision_id), "aou-reqs:" + rev.revision_id);
  const reload = () => { reloadRev(); list.reload(); };
  const w = useWriter(rev.etag, reload);
  const editable = rev.state === "DRAFT";
  const [editing, setEditing] = useState<string | null>(null);        // id being edited, "" for a new one
  const byId = new Map((reqs.data ?? []).map((r) => [r.id.toLowerCase(), r]));
  // not SEooC: shown only when the design holds assumptions (flagged copies), or when PEEP refused to list them
  if (!seooc && !list.error && (list.data ?? []).length === 0) return null;

  return (
    <div className="card" id="assumptions-of-use" role="group" aria-label="Assumptions of use">
      <h3>Assumptions of use (SEooC)</h3>
      {seooc
        ? <p className="small muted">This design is a safety element out of context. Each assumption of use is recorded for the
          requirement it supports. {editable ? "" : "The design is not in draft, so the assumptions are read-only."}</p>
        : <p className="small policy">This design is no longer SEooC: its assumptions of use were copied from a SEooC design
          and are flagged for review. They are kept as records, never changed here, only deleted.
          {editable ? "" : " The design is not in draft, so they are read-only."}</p>}
      <Refusal error={list.error} />
      <ErrorBox error={reqs.error} />
      {w.notice && <div className="result ok" role="status">{w.notice}</div>}
      <Refusal error={w.error} />
      {list.data && list.data.length === 0 && <p className="muted">No assumption of use recorded.</p>}
      {list.data && list.data.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Assumptions of use">
          <thead><tr><th>Key</th><th>Supports requirement</th><th>Statement</th><th>Recorded</th>{editable && <th>Actions</th>}</tr></thead>
          <tbody>{list.data.map((a) => editing === a.id
            ? <tr key={a.id}><td colSpan={editable ? 5 : 4}>
                <AouForm initial={a} reqs={reqs.data ?? []} busy={w.busy} onCancel={() => setEditing(null)}
                  onSave={(body) => w.run(`Assumption ${body.key} saved`, (ifMatch) => ph05.saveAssumption(rev.revision_id, a.id, body, ifMatch))
                    .then((r) => { if (r) setEditing(null); })} /></td></tr>
            : (
              <tr key={a.id}>
                <td className="mono">{a.key}{a.flagged_for_review && <> <span className="badge suspect"
                  title="Copied from a design that was SEooC; review it, or delete it (A-32)">Flagged for review</span></>}</td>
                <td><RequirementName id={a.requirement_id} byId={byId} /></td>
                <td>{a.statement}</td>
                <td className="small">{people.get(a.created_by) ?? short(a.created_by)}, {when(a.created_at)}</td>
                {editable && <td><span className="actions tight">
                  {seooc && !a.flagged_for_review
                    && <button className="secondary" disabled={w.busy} onClick={() => setEditing(a.id)}>Edit</button>}
                  <button className="danger" disabled={w.busy} aria-label={`Delete ${a.key}`}
                    onClick={() => void w.run(`Assumption ${a.key} deleted`, (ifMatch) => ph05.deleteAssumption(rev.revision_id, a.id, ifMatch))}>
                    Delete</button></span></td>}
              </tr>
            ))}</tbody>
        </table></div>
      )}
      {editable && seooc && (editing === ""
        ? <AouForm initial={null} reqs={reqs.data ?? []} busy={w.busy} onCancel={() => setEditing(null)}
            onSave={(body) => w.run(`Assumption ${body.key} recorded`, (ifMatch) => ph05.addAssumption(rev.revision_id, body, ifMatch))
              .then((r) => { if (r) setEditing(null); })} />
        : editing === null && <div><button className="secondary" onClick={() => setEditing("")}>Add an assumption of use</button></div>)}
    </div>
  );
}

function RequirementName({ id, byId }: { id: string; byId: Map<string, RequirementRef> }) {
  const r = byId.get(id.toLowerCase());
  if (!r) return <span className="mono" title={id}>{short(id)} <span className="muted small">(not among this design's requirements)</span></span>;
  return <><span className="mono">{r.key}</span><div className="small muted">{r.statement}</div></>;
}

function AouForm({ initial, reqs, busy, onSave, onCancel }: { initial: AssumptionOfUse | null; reqs: RequirementRef[]; busy: boolean;
  onSave: (body: AssumptionOfUseIn) => Promise<unknown>; onCancel: () => void }) {
  const [key, setKey] = useState(initial?.key ?? "");
  const [requirement, setRequirement] = useState(initial?.requirement_id ?? "");
  const [statement, setStatement] = useState(initial?.statement ?? "");
  const keyOk = AOU_KEY.test(key);
  const ready = keyOk && requirement !== "" && statement.trim() !== "";

  function on(e: FormEvent) {
    e.preventDefault();
    if (!ready) return;
    void onSave({ key, requirement_id: requirement, statement: statement.trim() });
  }

  return (
    <form className="sub stack" onSubmit={on} aria-label={initial ? `Edit ${initial.key}` : "Record an assumption of use"}>
      <div className="row">
        <label className="stack narrow"><span>Key</span>
          <input name="key" value={key} placeholder="AOU-…" required aria-invalid={key !== "" && !keyOk}
            onChange={(e) => setKey(e.target.value.trim())} /></label>
        <label className="stack"><span>Requirement it supports</span>
          <select name="requirement_id" required value={requirement} onChange={(e) => setRequirement(e.target.value)}>
            <option value="">Choose…</option>
            {reqs.map((r) => <option key={r.id} value={r.id}>{r.key}</option>)}
          </select></label>
      </div>
      {reqs.length === 0 && <p className="small muted">This design has no requirement yet; record the requirement first.</p>}
      <label className="stack"><span>Statement</span>
        <textarea name="statement" rows={2} required maxLength={4000} value={statement} onChange={(e) => setStatement(e.target.value)} /></label>
      <div className="actions tight">
        <button type="submit" disabled={busy || !ready}>{busy ? "Saving…" : initial ? "Save" : "Record"}</button>
        <button type="button" className="secondary" disabled={busy} onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}
