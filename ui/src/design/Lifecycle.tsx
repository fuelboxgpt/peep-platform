import { useState } from "react";
import { ApiError, get, newKey, PRECONDITION_LABEL, send, type FreezeResult, type Precondition, type ReleaseCheck,
  type Revision } from "../api";
import { ErrorBox } from "../common";
import { coverageLines } from "./s2";
import type { Writer } from "./writer";

/** What the verdict covers, as PEEP wrote it in a freeze result or a release check (S2-ST, D-2 option b): shown on its
 *  own so it is not missed among the conditions. Nothing is shown when PEEP wrote no such line. */
export function Coverage({ items }: { items: Precondition[] }) {
  const cov = coverageLines(items.flatMap((p) => p.findings));
  if (cov.length === 0) return null;
  return (
    <div className="coverage" role="note" aria-label="What the verdict covers">
      <strong>What the assessment covers (PEEP's words):</strong>
      <ul>{cov.map((x, i) => <li key={i}>{x}</li>)}</ul>
    </div>
  );
}

/** One freeze condition with its plain name and findings. */
export function Conditions({ items, blocking }: { items: Precondition[]; blocking: (p: string) => boolean }) {
  return (
    <ul className="conditions">{items.map((p) => (
      <li key={p.precondition}>
        <strong>{p.precondition}</strong> {PRECONDITION_LABEL[p.precondition] ?? ""}:{" "}
        {p.passed ? "met" : blocking(p.precondition) ? "NOT met" : "not met (reported, not blocking)"}
        {p.findings.length > 0 && <ul>{p.findings.map((f, i) => <li key={i} className="small muted">{f}</li>)}</ul>}
      </li>
    ))}</ul>
  );
}

const WORKING_REPORTED = new Set(["P6", "P7"]);
/** What the recorded freeze assessment says about the run (S1 §4.9: PASS / FAIL / UNKNOWN from FEASIBLE / INFEASIBLE /
 *  INCOMPLETE, stale or missing). A word without an entry is shown as it is. */
const RECORDED_WORDS: Record<string, string> = { PASS: " (the run is FEASIBLE and current)", FAIL: " (the run is INFEASIBLE)",
  UNKNOWN: " (the run is INCOMPLETE, stale or missing; see the basis below)" };

/** Submit, return, reject and WORKING freeze, as the state allows (OD-03 lifecycle; GC-06: you freeze your own design).
 * The RELEASE check shows P1–P9 without freezing: a RELEASE freeze needs a second person (GC-06; OD-TEN-4 / V.4). */
export function Lifecycle({ rev, w, onFreeze, onOpenRun }: { rev: Revision; w: Writer; onFreeze?: (r: FreezeResult) => void;
  onOpenRun?: (runId: string) => void }) {
  const [note, setNote] = useState("");
  const [release, setRelease] = useState<ReleaseCheck | null>(null);
  const [releaseError, setReleaseError] = useState<Error | null>(null);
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
        onFreeze?.(r.body);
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

  async function checkRelease() {
    setRelease(null);
    setReleaseError(null);
    try { setRelease(await get<ReleaseCheck>(`${base}/release-check`)); } catch (e) { setReleaseError(e as Error); }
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
          <p className="muted small">Freeze checks P1–P7 and, if P1–P5 pass, freezes the design as WORKING (P6 and P7 are
            reported). A refused freeze is recorded and changes nothing.</p>
          <div className="actions">
            <button disabled={w.busy} onClick={doFreeze}>Freeze (WORKING)</button>
            <button className="secondary" disabled={w.busy} onClick={checkRelease}>Check RELEASE conditions</button>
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
        <div className={"result " + (!freeze.passed ? "bad" : freeze.assessment === "PASS" ? "ok" : "open")} role="status"
          aria-label="Freeze result">
          <strong>{freeze.passed ? `Freeze passed: frozen as ${freeze.freeze_class}` : "Freeze not passed."}
            {freeze.passed && <>; recorded assessment {freeze.assessment ?? "none"}{RECORDED_WORDS[freeze.assessment ?? ""] ?? ""}.</>}</strong>
          {freeze.passed && freeze.assessment !== "PASS" && <div className="small">A WORKING freeze does not need a FEASIBLE
            assessment; it records what PEEP found. The design is not shown as good.</div>}
          <Coverage items={freeze.preconditions} />
          <Conditions items={freeze.preconditions} blocking={(p) => freeze.freeze_class !== "WORKING" || !WORKING_REPORTED.has(p)} />
          <FreezeRun freeze={freeze} onOpenRun={onOpenRun} />
        </div>
      )}
      <ErrorBox error={releaseError} />
      {release && (
        <div className={"result " + (release.passed ? "ok" : "bad")} role="status" aria-label="RELEASE conditions">
          <strong>{release.passed ? "All RELEASE conditions are met." : "RELEASE conditions not met."}</strong>
          <p className="small">Nothing was frozen or stored. A RELEASE freeze needs a second person to approve it (the approver
            cannot be the author); with one local user it waits until a second reviewer exists.</p>
          <Coverage items={release.preconditions} />
          <Conditions items={release.preconditions} blocking={() => true} />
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

/** What the freeze recorded about the design's latest calculation run (S2-RUN-b), with a way to open that run. */
function FreezeRun({ freeze, onOpenRun }: { freeze: FreezeResult; onOpenRun?: (runId: string) => void }) {
  if (!freeze.run_id) return <p className="small" aria-label="Run at the freeze">Calculation run at the freeze: none (the design had no run).</p>;
  return (
    <p className="small" aria-label="Run at the freeze">
      Calculation run at the freeze: <span className="mono">{freeze.run_id.slice(0, 8)}</span>,{" "}
      {freeze.run_current === true ? "current" : freeze.run_current === false ? "STALE" : "currency not reported"}
      {freeze.assessment && <>; recorded assessment {freeze.assessment}{freeze.assessment_basis ? ` (${freeze.assessment_basis})` : ""}</>}.{" "}
      {onOpenRun && <button className="link" onClick={() => onOpenRun(freeze.run_id as string)}>Open the run</button>}
    </p>
  );
}
