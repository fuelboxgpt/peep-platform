import { useState } from "react";
import { ApiError } from "../api";
import type { Loaded } from "../common";
import { Extras, extras, num, Refusal, text, Unknown, type Evidence } from "./s2";

const KNOWN = ["id", "run_id", "evidence_type", "fidelity", "status", "artifact_id", "sha256", "size_bytes", "media_type", "document"];

/** The evidence a run stored: the record (type, fidelity, review status) and its artefact (hash, size, the document).
 *  PEEP re-hashes the artefact every time it is read; a mismatch is refused by PEEP and shown here as its refusal. */
export function EvidencePanel({ runId, evidence }: { runId: string | null; evidence: Loaded<Evidence | null> }) {
  const [open, setOpen] = useState(false);
  const ev = evidence.data;
  const none = evidence.error instanceof ApiError && evidence.error.code === "RESOURCE_NOT_FOUND";

  function download() {
    if (!ev) return;
    // a readable copy made in the browser: no further request, nothing leaves this computer
    const url = URL.createObjectURL(new Blob([JSON.stringify(ev.document ?? null, null, 2)], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `peep-evidence-${runId ?? "run"}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  const size = ev ? num(ev.size_bytes) : null;
  return (
    <div className="card" id="evidence">
      <h3>Evidence</h3>
      {!runId && <p className="muted">No run is shown yet. The evidence of a run appears here once a run is started or opened.</p>}
      {runId && evidence.loading && !ev && <p className="muted">Loading the evidence…</p>}
      {runId && none && <div className="result open" role="status"><strong>This run has no evidence.</strong> {evidence.error?.message}</div>}
      {runId && evidence.error && !none && <Refusal error={evidence.error} what="The evidence could not be read." />}
      {ev && (
        <>
          <p className="muted small">Stored by run <span className="mono">{runId}</span>: its inputs, plan and outputs as one document.</p>
          <dl className="facts" aria-label="Evidence">
            <dt>Kind of evidence</dt><dd>{text(ev.evidence_type) ?? <Unknown />}</dd>
            <dt>Fidelity</dt><dd>{text(ev.fidelity) ?? <Unknown />}</dd>
            <dt>Review status</dt><dd>{text(ev.status) ?? <Unknown />}</dd>
            <dt>Document hash (SHA-256)</dt><dd className="mono">{text(ev.sha256) ?? <Unknown />}</dd>
            <dt>Document size</dt><dd>{size !== null ? `${size} bytes` : <Unknown />}</dd>
            <dt>Format</dt><dd>{text(ev.media_type) ?? <Unknown />}</dd>
            <dt>Artefact reference</dt><dd className="mono small">{text(ev.artifact_id) ?? <Unknown />}</dd>
          </dl>
          <Extras items={extras(ev, KNOWN)} title="More on the evidence" />
          <div className="actions">
            <button className="secondary" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Hide the document" : "View the document"}</button>
            <button className="secondary" onClick={download}>Download the document</button>
          </div>
          <p className="small muted">The hash and size are those of the document as PEEP stores it. The view and the download show
            the same content laid out for reading, so a hash taken of the downloaded file will differ.</p>
          {open && <pre className="json" aria-label="Evidence document">{JSON.stringify(ev.document ?? null, null, 2)}</pre>}
        </>
      )}
    </div>
  );
}
