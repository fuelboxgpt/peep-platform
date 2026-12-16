// PH-05 (WT-3): the trace link matrix of a design. One row per link (source → target); a suspect link carries a
// warning badge and a confirm form that posts TraceConfirmationIn and so clears the mark. The server decides who may
// confirm (Mode B: REVIEWER or SAFETY_MANAGER, not the user who made the change); a refusal is shown as given.
import { useState, type FormEvent } from "react";
import { ph05, type RequirementRef, type TraceLink, type VModelBoard } from "../../api";
import { when } from "../../common";
import { Refusal, short } from "./shared";

type Named = { label: string; stage: string };

/** Names of link ends by entity id: the board's work products, then the design's requirements by their entity id
 *  (RequirementOut.id, A1 A-06), so an untagged requirement is named by its key too. Ids are compared lower-case. */
export function names(board: VModelBoard | null, requirements: RequirementRef[] = []): Map<string, Named> {
  const m = new Map<string, Named>();
  for (const s of board?.stages ?? []) for (const i of s.items) m.set(i.entity_id.toLowerCase(), { label: i.label, stage: s.v_stage });
  for (const r of requirements) if (!m.has(r.id.toLowerCase())) m.set(r.id.toLowerCase(), { label: r.key, stage: "not on the board" });
  return m;
}

export function TraceMatrix({ revisionId, links, board, requirements, onChanged }: {
  revisionId: string; links: TraceLink[]; board: VModelBoard | null; requirements?: RequirementRef[]; onChanged: () => void }) {
  const [suspectOnly, setSuspectOnly] = useState(false);
  // FND-007: the last refusal lives here, not in the row, so it stays visible after the links are read again (a
  // TRACE_LINK_NOT_SUSPECT refusal removes the row's confirm form with the reload)
  const [refusal, setRefusal] = useState<{ linkId: string; error: Error } | null>(null);
  const known = names(board, requirements);
  const suspect = links.filter((l) => l.is_suspect).length;
  const shown = suspectOnly ? links.filter((l) => l.is_suspect) : links;
  return (
    <>
      <div className="actions tight">
        <span>{links.length} link{links.length === 1 ? "" : "s"}</span>
        {suspect > 0
          ? <span className="badge suspect" role="status">⚠ {suspect} suspect</span>
          : <span className="badge st ok">no suspect links</span>}
        <label className="check"><input type="checkbox" checked={suspectOnly} onChange={(e) => setSuspectOnly(e.target.checked)} />
          <span>Show suspect links only</span></label>
      </div>
      {refusal && (
        <div className="card" role="group" aria-label="Last refused confirmation">
          <p className="small">Confirmation of link <span className="mono">{short(refusal.linkId)}</span> was refused:</p>
          <Refusal error={refusal.error} />
          <button type="button" className="secondary" onClick={() => setRefusal(null)}>Dismiss</button>
        </div>
      )}
      {shown.length === 0 ? <p className="muted">{links.length === 0 ? "No trace links yet." : "No suspect links."}</p> : (
        <div className="hscroll"><table className="list" aria-label="Trace links">
          <thead><tr><th>Source</th><th>Link</th><th>Target</th><th>State</th><th>Created</th><th>Action</th></tr></thead>
          <tbody>
            {shown.map((l) => (
              <tr key={l.id} className={l.is_suspect ? "suspect-row" : undefined}>
                <td><End id={l.source_id} kind={l.source_kind} known={known} /></td>
                <td className="mono">{l.link_type}</td>
                <td><End id={l.target_id} kind={l.target_kind} known={known} /></td>
                <td>{l.is_suspect
                  ? <span className="badge suspect" title="The source changed after this link was made or last confirmed">⚠ Suspect</span>
                  : <span className="badge st ok">Current</span>}</td>
                <td className="small">{when(l.created_at)}</td>
                <td>{l.is_suspect && <Confirm revisionId={revisionId} link={l} onChanged={onChanged}
                  onRefused={(error) => setRefusal(error ? { linkId: l.id, error } : null)} />}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </>
  );
}

function End({ id, kind, known }: { id: string; kind: string; known: Map<string, Named> }) {
  const n = known.get(id.toLowerCase());
  return (
    <>
      {n ? <strong>{n.label}</strong> : <span className="mono" title={id}>{short(id)}</span>}
      <div className="muted small"><span className="mono">{kind}</span>{n && <> · {n.stage}</>}</div>
    </>
  );
}

function Confirm({ revisionId, link, onChanged, onRefused }: { revisionId: string; link: TraceLink; onChanged: () => void;
  onRefused: (error: Error | null) => void }) {
  const [open, setOpen] = useState(false);
  const [rationale, setRationale] = useState("");
  const [busy, setBusy] = useState(false);
  // the confirmation names the change that made the link suspect; without it there is nothing to confirm against
  if (!link.suspect_change_id)
    return <span className="small muted">PEEP did not name the change that made this link suspect, so it cannot be confirmed here.</span>;
  const changeId = link.suspect_change_id;

  async function on(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    onRefused(null);
    try {
      await ph05.confirmLink(revisionId, link.id, { change_id: changeId, rationale: rationale.trim() });
      onChanged();
    } catch (err) {
      onRefused(err as Error);                   // shown above the table by TraceMatrix, so the reload cannot hide it
      onChanged();                               // the link may have been confirmed or changed elsewhere: read again
    } finally {
      setBusy(false);
    }
  }

  if (!open) return <button className="secondary" onClick={() => setOpen(true)}>Confirm and clear</button>;
  return (
    <form className="confirm-form" onSubmit={on} aria-label={"Confirm suspect link " + short(link.id)}>
      <label className="stack">
        <span>Why the link still holds after change <span className="mono">{short(changeId)}</span></span>
        <textarea required maxLength={4000} rows={2} value={rationale} onChange={(e) => setRationale(e.target.value)} />
      </label>
      <div className="actions tight">
        <button type="submit" disabled={busy || rationale.trim() === ""}>{busy ? "Saving…" : "Confirm and clear"}</button>
        <button type="button" className="secondary" disabled={busy} onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </form>
  );
}
