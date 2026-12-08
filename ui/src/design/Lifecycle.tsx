import { useState } from "react";
import { ApiError, newKey, send, type FreezeResult, type Revision } from "../api";
import type { Writer } from "./writer";

/** Submit, return, reject and WORKING freeze, as the state allows (OD-03 lifecycle; GC-06: you freeze your own design). */
export function Lifecycle({ rev, w }: { rev: Revision; w: Writer }) {
  const [note, setNote] = useState("");
  const [freeze, setFreeze] = useState<FreezeResult | null>(null);
  const [refusal, setRefusal] = useState<{ failed: string[]; message: string } | null>(null);
  const base = `/revisions/${rev.revision_id}`;

  async function doFreeze() {
    setFreeze(null);
    setRefusal(null);
    const key = newKey();
    await w.run("Freeze", async (ifMatch) => {
      try {
        const r = await send<FreezeResult>("POST", `${base}:freeze`, { ifMatch, idempotencyKey: key, body: { freeze_class: "WORKING" } });
        setFreeze(r.body);
        return r;
      } catch (e) {
        if (e instanceof ApiError && Array.isArray(e.problem.details?.failed)) {
          setRefusal({ failed: e.problem.details?.failed as string[], message: e.problem.detail ?? e.message });
          return undefined;                      // a refusal is a result, shown below, not an error
        }
        throw e;
      }
    });
  }

  return (
    <div className="card" id="lifecycle">
      <h3>Review and freeze</h3>
      {rev.state === "DRAFT" && (
        <>
          <p className="muted small">When the structure and parameters are complete, submit the design for review. While it is in
            review nothing can be changed; return it to draft to make changes.</p>
          <button disabled={w.busy} onClick={() => w.run("Submit", (ifMatch) => send("POST", `${base}:submit`, { ifMatch }))}>
            Submit for review
          </button>
        </>
      )}
      {rev.state === "IN_REVIEW" && (
        <>
          <p className="muted small">Freeze checks P1–P6 and, if they pass, freezes the design as WORKING. A refused freeze is
            recorded and changes nothing.</p>
          <div className="actions">
            <button disabled={w.busy} onClick={doFreeze}>Freeze (WORKING)</button>
          </div>
          <label className="stack">
            <span className="small muted">Comments (needed to return or reject)</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Why it goes back, or why it is rejected" />
          </label>
          <div className="actions">
            <button className="secondary" disabled={w.busy || !note.trim()}
              onClick={() => w.run("Return to draft", (ifMatch) => send("POST", `${base}:return`, { ifMatch, body: { comments: note } }))}>
              Return to draft
            </button>
            <button className="danger" disabled={w.busy || !note.trim()}
              onClick={() => w.run("Reject", (ifMatch) => send("POST", `${base}:reject`, { ifMatch, body: { reason: note } }))}>
              Reject
            </button>
          </div>
        </>
      )}
      {(rev.state === "FROZEN" || rev.state === "SUPERSEDED") && <p>Frozen as {rev.freeze_class}. It can no longer change; start a
        new design from it on the variant page.</p>}
      {rev.state === "REJECTED" && <p>Rejected. It can no longer change; start a new design on the variant page.</p>}
      {freeze && (
        <div className={"result " + (freeze.passed ? "ok" : "bad")} role="status">
          <strong>{freeze.passed ? "Freeze passed." : "Freeze not passed."}</strong>
          <ul>{freeze.preconditions.map((p) => (
            <li key={p.precondition}>{p.precondition}: {p.passed ? "passed" : "not passed (reported, not blocking)"}
              {p.findings.length > 0 && <span className="small muted"> — {p.findings.join("; ")}</span>}</li>
          ))}</ul>
        </div>
      )}
      {refusal && (
        <div className="result bad" role="alert">
          <strong>Freeze refused.</strong> Failed: {refusal.failed.join(", ")}.
          <div className="small">{refusal.message}</div>
          <div className="small muted">Return the design to draft, fix these points, and submit again.</div>
        </div>
      )}
    </div>
  );
}
