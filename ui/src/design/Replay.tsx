import { useState } from "react";
import { ApiError, get, send, type Replay as ReplayReport, type Revision } from "../api";
import { ErrorBox } from "../common";

const OUTCOME: Record<string, string> = {
  REPRODUCED: "Reproduced: every calculation gave exactly its stored result.",
  REPRODUCED_WITHIN_TOLERANCE: "Reproduced within the methods' declared tolerances.",
  NOT_REPRODUCED: "NOT reproduced: at least one calculation gave a different result.",
  PARTLY_REPLAYED: "Partly replayed: at least one calculation could not be compared (see the table); every calculation that was compared reproduced.",
  NOTHING_TO_REPLAY: "Nothing to replay: this design has no calculation run from its frozen content.",
  INTEGRITY_FAILURE: "Integrity check FAILED: the design is quarantined for replay.",
};

const RUN_RESULT: Record<string, string> = {
  REPRODUCED: "same result", REPRODUCED_WITHIN_TOLERANCE: "within tolerance", NOT_REPRODUCED: "DIFFERENT",
  PLAN_NOT_IN_FROZEN_CONTENT: "not replayable (its plan is not the frozen plan)",
  NO_STORED_OUTPUT: "not compared (the stored run failed and stored no result)",
};

/** Replay of a frozen design (S2-REL, DR-062): integrity first, then every calculation run again with the pinned methods.
 * A different software version than the one pinned in the lockfile is listed, never hidden (DR-062 item 2). */
export function Replay({ rev, onOpenRun, onReplayed }: { rev: Revision; onOpenRun?: (runId: string) => void; onReplayed?: () => void }) {
  const [report, setReport] = useState<ReplayReport | null>(null);
  const [refused, setRefused] = useState<{ code: string; detail: string } | null>(null);
  const [history, setHistory] = useState<ReplayReport[] | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  if (rev.state !== "FROZEN" && rev.state !== "SUPERSEDED") {
    return <div className="card" id="replay"><h3>Replay</h3><p className="muted small">A design can be replayed once it is
      frozen.</p></div>;
  }
  const base = `/revisions/${rev.revision_id}`;

  async function act(fn: () => Promise<void>) {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(e as Error); } finally { setBusy(false); }
  }
  async function replay() {
    setReport(null); setRefused(null);
    try {
      setReport((await send<ReplayReport>("POST", `${base}:replay`)).body);
      onReplayed?.();
    } catch (e) {
      if (e instanceof ApiError && (e.problem.code === "LOCKFILE_INTEGRITY_FAILURE" || e.problem.code === "STRUCTURE_HASH_MISMATCH")) {
        setRefused({ code: e.problem.code, detail: e.problem.detail ?? e.message });
        return;                                     // a refused replay is a result, shown below
      }
      throw e;
    }
  }
  const ok = (b: boolean | null) => (b === null ? "not checked (verification stopped)" : b ? "matches" : "DIFFERS");
  return (
    <div className="card" id="replay">
      <h3>Replay</h3>
      <p className="muted small">Checks that nothing in the frozen design was changed, then runs every calculation again with the
        pinned methods and compares the results. It writes a replay report and changes nothing in the design.</p>
      <div className="actions">
        <button disabled={busy} onClick={() => act(replay)}>Replay and verify</button>
        <button className="secondary" disabled={busy} onClick={() => act(async () => setHistory(await get<ReplayReport[]>(`${base}/replays`)))}>
          Earlier replays
        </button>
      </div>
      <ErrorBox error={error} />
      {refused && (
        <div className="result bad" role="alert">
          <strong>Replay refused ({refused.code}).</strong>
          <div className="small">{refused.detail}</div>
          <div className="small muted">{refused.detail.includes("quarantined for replay since")
            ? "The design was already quarantined for replay; nothing new was recorded."
            : "The design is now quarantined for replay and a security event was recorded."}</div>
        </div>
      )}
      {report && (
        <div className={"result " + (report.outcome.startsWith("REPRODUCED") ? "ok" : "bad")} role="status" aria-label="Replay report">
          <strong>{OUTCOME[report.outcome] ?? report.outcome}</strong>
          <ul>
            <li>Lockfile hash: {ok(report.integrity.lockfile_hash_ok)}</li>
            <li>Package hashes: {ok(report.integrity.package_hashes_ok)}</li>
            <li>Structure hashes: {ok(report.integrity.structure_hashes_ok)}</li>
            <li>Content hash: {ok(report.integrity.content_hash_ok)}</li>
            <li>Method hashes: {ok(report.integrity.method_hashes_ok)}</li>
            <li>Stored results and evidence: {report.integrity.stored_results_ok == null
              ? "not checked (verification stopped before the runs, or an older report)"
              : ok(report.integrity.stored_results_ok)}</li>
            <li>Software: {report.runtime.note ? report.runtime.note
              : report.runtime.differences.length === 0 ? "same versions as pinned in the lockfile"
              : `differs from the pinned versions (${report.runtime.differences.length})`}</li>
          </ul>
          {report.runtime.differences.length > 0 && <ul>{report.runtime.differences.map((d, i) => <li key={i} className="small">{d}</li>)}</ul>}
          {report.runtime.information.map((d, i) => <div key={i} className="small muted">{d}</div>)}
          {report.runs.length > 0 && (
            <div className="hscroll"><table className="list" aria-label="Replayed runs">
              <thead><tr><th>Run</th><th>Result</th><th>Inputs from</th><th>Differences</th></tr></thead>
              <tbody>{report.runs.map((r) => (
                <tr key={r.run_id}>
                  <td className="mono small">{onOpenRun
                    ? <button className="link" aria-label={`Open run ${r.run_id.slice(0, 8)}`} onClick={() => onOpenRun(r.run_id)}>{r.run_id.slice(0, 8)}</button>
                    : r.run_id.slice(0, 8)}{r.named_by_freeze && <span className="small muted"> (named by the freeze)</span>}</td>
                  <td>{RUN_RESULT[r.result] ?? r.result}</td>
                  <td className="small">{r.inputs_from}</td>
                  <td className="small">{[...r.differences, ...(r.runtime_differences ?? [])].join("; ") || "—"}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </div>
      )}
      {history && (history.length === 0 ? <p className="muted small">No replay yet.</p> : (
        <ul aria-label="Earlier replays">{history.map((h) => (
          <li key={h.id} className="small">{new Date(h.created_at).toLocaleString()}: {OUTCOME[h.outcome] ?? h.outcome}</li>
        ))}</ul>
      ))}
    </div>
  );
}
