import { useState } from "react";
import { get, send, type Milestone, type Revision } from "../api";
import { ErrorBox, useLoad, when } from "../common";
import { Refusal, useAttempt } from "./s2";
import type { Writer } from "./writer";

/** The lock stages in their order, with the plain words of AIB §8.2 ("configuration locked, requirements baselined,
 *  architecture selected, design frozen"). The API validates the word; a stage it adds later is still listed as given. */
export const LOCK_STAGES: [string, string][] = [["PRODUCT_CONFIGURATION", "Configuration locked"],
  ["REQUIREMENTS_BASELINE", "Requirements baselined"], ["ARCHITECTURE_SELECTION", "Architecture selected"],
  ["DESIGN_FREEZE", "Design frozen"]];
const WORD: Record<string, string> = Object.fromEntries(LOCK_STAGES);

/** Milestones (lock stages) recorded on the design (S2-ST; S1 I-1 record_milestone). Recording one cannot be undone on
 *  this design: a value locked at or before it then refuses a change. So the page asks once more before it sends. */
export function Milestones({ rev, w }: { rev: Revision; w: Writer }) {
  const base = `/revisions/${rev.revision_id}/milestones`;
  const list = useLoad(() => get<Milestone[]>(base), `milestones:${rev.revision_id}:${rev.version}`);
  const [stage, setStage] = useState("");
  const [confirm, setConfirm] = useState(false);
  const attempt = useAttempt(w);
  const editable = rev.state === "DRAFT";
  const recorded = new Set((list.data ?? []).map((m) => m.lock_stage));

  async function record() {
    setConfirm(false);
    const r = await attempt.run(`Milestone "${WORD[stage] ?? stage}"`, (ifMatch) =>
      send<Milestone[]>("POST", base, { ifMatch, body: { lock_stage: stage } }));
    if (r) setStage("");
  }

  return (
    <div className="card" id="milestones">
      <h3>Milestones (lock stages)</h3>
      <p className="muted small">A milestone records that the design has passed a stage. After it, a value whose lock stage is at or
        before that milestone can no longer be changed on this design. Milestones are recorded in order and cannot be withdrawn.
        {editable ? "" : " The design is not in draft, so no milestone can be recorded."}</p>
      <ErrorBox error={list.error} />
      {list.data && list.data.length === 0 && <p className="muted">No milestone recorded.</p>}
      {list.data && list.data.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Milestones">
          <thead><tr><th>Milestone</th><th>Recorded</th></tr></thead>
          <tbody>{list.data.map((m) => (
            <tr key={m.lock_stage}><td>{WORD[m.lock_stage] ?? m.lock_stage}<div className="small muted mono">{m.lock_stage}</div></td>
              <td className="small">{when(m.recorded_at) ?? <span className="unknown">UNKNOWN</span>}</td></tr>
          ))}</tbody>
        </table></div>
      )}
      {editable && list.data && (
        <form className="row" aria-label="Record a milestone" onSubmit={(e) => { e.preventDefault(); if (stage) setConfirm(true); }}>
          <label className="stack"><span className="small muted">Milestone to record</span>
            <select value={stage} onChange={(e) => { setStage(e.target.value); setConfirm(false); attempt.clear(); }}>
              <option value="">choose…</option>
              {LOCK_STAGES.map(([k, word]) => <option key={k} value={k}>{word}{recorded.has(k) ? " (recorded)" : ""}</option>)}
            </select></label>
          <button type="submit" className="secondary" disabled={w.busy || !stage}>Record milestone</button>
        </form>
      )}
      {editable && confirm && stage && (
        <div className="result open" role="alertdialog" aria-label="Confirm the milestone">
          <strong>Record "{WORD[stage] ?? stage}"?</strong> It cannot be withdrawn on this design. Values locked at or before this
          stage will then refuse changes; PEEP has no change request yet, so a new design started from a frozen one is the way to
          change them.
          <div className="actions">
            <button disabled={w.busy} onClick={record}>Yes, record it</button>
            <button className="secondary" onClick={() => setConfirm(false)}>Cancel</button>
          </div>
        </div>
      )}
      <Refusal error={attempt.refused} what="The milestone was not recorded." />
    </div>
  );
}
