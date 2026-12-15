// PH-05 (WT-3): the trace link matrix of a design. One row per link (source → target); a suspect link carries a
// warning badge and a confirm form that posts TraceConfirmationIn and so clears the mark. The server decides who may
// confirm (Mode B: REVIEWER or SAFETY_MANAGER, not the user who made the change); a refusal is shown as given.
import { useState, type FormEvent } from "react";
import { ph05, type TraceLink, type VModelBoard } from "../../api";
import { when } from "../../common";
import { Refusal, short } from "./shared";

type Named = { label: string; stage: string };

export function names(board: VModelBoard | null): Map<string, Named> {
  const m = new Map<string, Named>();
  for (const s of board?.stages ?? []) for (const i of s.items) m.set(i.entity_id, { label: i.label, stage: s.v_stage });
  return m;
}

export function TraceMatrix({ revisionId, links, board, onChanged }: {
  revisionId: string; links: TraceLink[]; board: VModelBoard | null; onChanged: () => void }) {
  const [suspectOnly, setSuspectOnly] = useState(false);
  const known = names(board);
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
                <td>{l.is_suspect && <Confirm revisionId={revisionId} link={l} onChanged={onChanged} />}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </>
  );
}

function End({ id, kind, known }: { id: string; kind: string; known: Map<string, Named> }) {
  const n = known.get(id);
  return (
    <>
      {n ? <strong>{n.label}</strong> : <span className="mono" title={id}>{short(id)}</span>}
      <div className="muted small"><span className="mono">{kind}</span>{n && <> · {n.stage}</>}</div>
    </>
  );
}

function Confirm({ revisionId, link, onChanged }: { revisionId: string; link: TraceLink; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [rationale, setRationale] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  // the confirmation names the change that made the link suspect; without it there is nothing to confirm against
  if (!link.suspect_change_id)
    return <span className="small muted">PEEP did not name the change that made this link suspect, so it cannot be confirmed here.</span>;
  const changeId = link.suspect_change_id;

  async function on(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await ph05.confirmLink(revisionId, link.id, { change_id: changeId, rationale: rationale.trim() });
      onChanged();
    } catch (err) {
      setError(err as Error);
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
        <button type="button" className="secondary" disabled={busy} onClick={() => { setOpen(false); setError(null); }}>Cancel</button>
      </div>
      <Refusal error={error} />
    </form>
  );
}
