import { useRef, useState } from "react";
import { ApiError, get, newKey, PRECONDITION_LABEL, send, type FreezeResult, type ReleaseCheck, type Replay, type Revision } from "../api";
import { ErrorBox, settled, useLoad, when, type Loaded } from "../common";
import { CoverageNote, Extras, extras, label, lines, num, readAssessment, rec, Refusal, RUN_STATUS, shortNumber, show, text, Unknown,
  type Loose, type Run, type RunResults } from "./s2";

// ------------------------------------------------------------------ which run the page shows
/** The run this browser last started or opened for a design, with the design version it was started at. PEEP has no
 *  route that lists a design's runs (UI02-N-01), so the page keeps the reference itself: a run reference and a version
 *  number, nothing secret. The page stores a reference only after PEEP has answered that the run is this design's
 *  (PR-UI02-006). */
export type Remembered = { id: string; version: number | null };
const storeKey = (revisionId: string) => `peep.run.${revisionId}`;
export function recall(revisionId: string): Remembered | null {
  try {
    const o = JSON.parse(window.localStorage.getItem(storeKey(revisionId)) ?? "null") as Remembered | null;
    return o && typeof o.id === "string" ? { id: o.id, version: typeof o.version === "number" ? o.version : null } : null;
  } catch {
    return null;
  }
}
export function remember(revisionId: string, r: Remembered): void {
  try { window.localStorage.setItem(storeKey(revisionId), JSON.stringify(r)); } catch { /* storage off: the page still works until reload */ }
}
/** Drop the remembered reference of a design, if it is `runId` (a run PEEP no longer knows). */
export function forget(revisionId: string, runId: string): void {
  try {
    if (recall(revisionId)?.id === runId) window.localStorage.removeItem(storeKey(revisionId));
  } catch { /* storage off */ }
}

/** The run of an answer, only if PEEP says it is `runId` and belongs to this design. Anything else is not this
 *  design's run and is never shown under it (PR-UI02-001). */
export function ownRun(run: Run | null, runId: string | null, revisionId: string): Run | null {
  return run !== null && runId !== null && run.id === runId && run.revision_id === revisionId ? run : null;
}

// ------------------------------------------------------------------ does the run still fit the design?
/** Whether the shown run still belongs to the design as it is now. Only PEEP decides "current" or "stale": in check P7
 *  (release check, in review), in the freeze result, and in a replay of the frozen design. In draft the page can only
 *  say whether the design's version number moved since it started the run. "unknown" is said, never guessed. */
export type Fit = { fit: "current" | "stale" | "unknown" | "reading"; note: string };
const UUID_ANY = /[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/;
const REPRODUCED = ["REPRODUCED", "REPRODUCED_WITHIN_TOLERANCE"];
export function runFit(a: { rev: Revision; runId: string; remembered: Remembered | null; check: Loaded<ReleaseCheck | null>;
  freeze: FreezeResult | null; replays: Replay[] | null }): Fit {
  const { rev, runId } = a;
  if (rev.state === "IN_REVIEW") {
    if (a.check.error) return { fit: "unknown", note: "PEEP could not check whether the run is current" };
    if (!a.check.data) return { fit: "reading", note: "" };
    const p7 = a.check.data.preconditions.find((p) => p.precondition === "P7");
    if (!p7) return { fit: "unknown", note: "PEEP's release check did not report on stale results (no P7 in its answer)" };
    if (!p7.passed) return { fit: "stale", note: "PEEP check P7 is NOT met (stale or missing run)" };
    if (p7.findings.some((f) => f.includes(runId))) return { fit: "current", note: "current (PEEP check P7)" };
    // P7 is met and does not name this run: it names another one, or none at all (PR-UI02-010)
    return p7.findings.some((f) => UUID_ANY.test(f))
      ? { fit: "stale", note: "another run is the design's latest run (PEEP check P7)" }
      : { fit: "unknown", note: "P7 is met; PEEP did not name the run" };
  }
  if (rev.state === "DRAFT") {
    const v = a.remembered && a.remembered.id === runId ? a.remembered.version : null;
    if (v === null) return { fit: "unknown", note: "not known whether it is current (this page did not start it)" };
    return v === rev.version ? { fit: "current", note: `design unchanged since this run (version ${v})` }
      : { fit: "stale", note: `design edited after this run (version ${v} then, ${rev.version} now)` };
  }
  if (rev.state === "FROZEN" || rev.state === "SUPERSEDED") {
    if (a.freeze && a.freeze.run_id === runId && typeof a.freeze.run_current === "boolean") {
      return a.freeze.run_current ? { fit: "current", note: "current at the freeze" } : { fit: "stale", note: "STALE at the freeze" };
    }
    const replayed = a.replays?.[0]?.runs.find((x) => x.run_id === runId);
    if (replayed) {
      return REPRODUCED.includes(replayed.result) ? { fit: "current", note: "reproduced from the frozen design by the latest replay" }
        : { fit: "stale", note: `not confirmed by the latest replay (its result for this run: ${replayed.result})` };
    }
    return { fit: "unknown", note: "not known whether it was current at the freeze (replay the design to check)" };
  }
  return { fit: "unknown", note: `the design is ${rev.state.toLowerCase()}` };
}

const RUN_KNOWN = ["id", "revision_id", "status", "idempotency_key", "plan_hash", "input_snapshot_hash", "lockfile_hash", "output_hash",
  "runtime_manifest", "findings", "revision_state", "started_at", "completed_at", "assessment", "assessment_reasons", "reasons", "counts",
  "assessment_coverage"];
const UUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

/** Start a calculation run and read its result: status, method outputs per operating point, rule results, assessment.
 *  `remembered` is the reference the page shows; `run` is PEEP's answer for it. A run is shown only when PEEP says it
 *  belongs to this design. */
export function RunPanel({ rev, remembered, run, onRun, onBack, fit, check, onOpenEvidence, onOpenReview, onOpenStructure }: { rev: Revision;
  remembered: Remembered | null; run: Loaded<Run | null>; onRun: (r: Remembered) => void; onBack?: (() => void) | null;
  fit?: Fit | null; check?: Loaded<ReleaseCheck | null>; onOpenEvidence?: () => void; onOpenReview?: () => void;
  onOpenStructure?: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [openId, setOpenId] = useState("");
  // one Idempotency-Key per intended run: kept for a retry while the answer is not known (network failure), renewed
  // once PEEP has answered, so a repeated click after a lost answer cannot create a second run
  const pending = useRef<string | null>(null);
  const canRun = rev.state === "DRAFT" || rev.state === "IN_REVIEW";

  async function start() {
    setBusy(true);
    setError(null);
    const key = pending.current ?? (pending.current = newKey());
    try {
      const r = await send<Run>("POST", `/revisions/${rev.revision_id}/runs`, { idempotencyKey: key });
      pending.current = null;
      onRun({ id: r.body.id, version: rev.version });
    } catch (e) {
      if (e instanceof ApiError) pending.current = null;        // PEEP answered (a refusal): the next click is a new request
      setError(e as Error);
    } finally {
      setBusy(false);
    }
  }

  // PEEP's answer for the reference the page shows (an answer for an earlier reference is not it)
  const answer = run.data && remembered && run.data.id === remembered.id ? run.data : null;
  const r = ownRun(answer, remembered?.id ?? null, rev.revision_id);
  // a reference typed by hand may name a run of another design: nothing of it is shown under this design
  const foreign = answer && !r ? answer : null;
  return (
    <div className="card" id="run">
      <h3>Calculation run</h3>
      <p className="muted small">A run calculates every resolved method of the analysis plan at every operating point, checks the
        rules of the allocations, and stores the results with their evidence. It does not change the design.</p>
      {canRun ? (
        <div className="actions">
          <button disabled={busy} onClick={start}>{busy ? "Running…" : r ? "Run again" : "Start a calculation run"}</button>
        </div>
      ) : <p className="small muted">A {rev.state.toLowerCase()} design takes no new run; it can be replayed (Review and freeze).</p>}
      <Refusal error={error} what="The run was not started." />
      <form className="row open-run" aria-label="Open a run" onSubmit={(e) => {
        e.preventDefault();
        if (UUID.test(openId.trim())) { onRun({ id: openId.trim(), version: null }); setOpenId(""); }
      }}>
        <label className="stack"><span className="small muted">Open another run by its reference (for example one named in a replay)</span>
          <input value={openId} onChange={(e) => setOpenId(e.target.value)} placeholder="run reference" /></label>
        <button type="submit" className="secondary" disabled={!UUID.test(openId.trim())}>Open</button>
      </form>
      {!remembered && <p className="muted">No run is known to this page for this design yet. Start one, or open one by its reference.
        (PEEP cannot list the runs of a design yet.)</p>}
      {remembered && run.error && <Refusal error={run.error} what={`Run ${remembered.id} could not be read.`} />}
      {remembered && run.error instanceof ApiError && run.error.code === "RESOURCE_NOT_FOUND" && (
        <p className="small muted">PEEP does not know this run, so the page does not keep its reference.</p>)}
      {remembered && !run.error && !answer && <p className="muted">Loading the run…</p>}
      {foreign && (
        <div className="error" role="alert">
          {text(foreign.revision_id) !== null
            ? <><strong>Run {foreign.id} belongs to another design</strong> ({text(foreign.revision_id)}). It is not shown here, and
              neither is its evidence. Open that design to see it.</>
            : <><strong>PEEP did not say which design run {foreign.id} belongs to.</strong> It is not shown here.</>}
        </div>
      )}
      {remembered && !r && onBack && (run.error || foreign) && (
        <div className="actions"><button className="secondary" onClick={onBack}>Show this design's last run again</button></div>)}
      {r && <RunView rev={rev} run={r} fit={fit ?? null} check={check} onOpenEvidence={onOpenEvidence} onOpenReview={onOpenReview}
        onOpenStructure={onOpenStructure} />}
    </div>
  );
}

function RunView({ rev, run, fit, check, onOpenEvidence, onOpenReview, onOpenStructure }: { rev: Revision; run: Run; fit: Fit | null;
  check?: Loaded<ReleaseCheck | null>; onOpenEvidence?: () => void; onOpenReview?: () => void; onOpenStructure?: () => void }) {
  // the results of this run only: an earlier run's answer is never shown under this one
  const results = settled(useLoad(() => get<RunResults>(`/runs/${run.id}/results`), `results:${run.id}`), `results:${run.id}`);
  const a = readAssessment(run);
  const status = text(run.status);
  const findings = lines(run.findings);
  const verdictClass = a.verdict === "FEASIBLE" ? "ok" : a.verdict === "INFEASIBLE" ? "bad" : "open";
  const manifest = rec(run.runtime_manifest);
  const structural = a.reasons.some((x) => x.startsWith("STRUCTURAL FINDING"));
  return (
    <>
      <dl className="facts" aria-label="Run">
        <dt>Run</dt><dd className="mono">{run.id}</dd>
        <dt>Status</dt><dd>{status ? <strong>{RUN_STATUS[status] ?? status}</strong> : <Unknown />}</dd>
        <dt>Started</dt><dd>{when(text(run.started_at)) ?? <Unknown />}{text(run.completed_at) && <span className="muted"> · finished {when(text(run.completed_at))}</span>}</dd>
        <dt>Design state at the run</dt><dd>{text(run.revision_state) ?? <Unknown />}</dd>
      </dl>
      {fit && <Currency rev={rev} fit={fit} check={check} onOpenReview={onOpenReview} />}
      <div className={"result " + verdictClass} role="status" aria-label="Assessment">
        <strong>Assessment: {a.verdict ?? <Unknown>none (PEEP gave no assessment for this run)</Unknown>}</strong>
        {a.counts && <div className="small">Rule results: {Object.entries(a.counts).map(([k, v]) => `${k} ${show(v)}`).join(" · ")}</div>}
        {a.reasons.length > 0 && <><div className="small">Reasons ({a.reasons.length}):</div><ul>{a.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
        {structural && (
          <div className="small">A structural finding is closed in the structure: connect the terminal, or, if it is in no net,
            declare it "not connected" with a reason (a terminal that is in a net cannot be declared){onOpenStructure && <> (<button className="link" onClick={onOpenStructure}>open the structure</button>)</>}.
            Then run again.</div>
        )}
        <CoverageNote coverage={run.assessment_coverage} />
        <Extras items={a.more} title="More on the assessment" />
        <Extras items={extras(run, RUN_KNOWN)} title="More on the run" />
      </div>
      {findings.length > 0 && (
        <div className="result open" role="status" aria-label="Run findings">
          <strong>Findings of the run ({findings.length})</strong>
          <ul>{findings.map((f, i) => <li key={i}>{f}</li>)}</ul>
        </div>
      )}
      <ErrorBox error={results.error} />
      {results.data && <Outputs rows={Array.isArray(results.data.method_outputs) ? results.data.method_outputs : []} />}
      {results.data && <RuleResults rows={Array.isArray(results.data.results) ? results.data.results : []} />}
      {results.data && <Extras items={extras(results.data, ["run_id", "method_outputs", "results"])} title="More on the results" />}
      {onOpenEvidence && <div className="actions"><button className="secondary" onClick={onOpenEvidence}>Show the evidence of this run</button></div>}
      <details className="record">
        <summary className="small">Record of the run (hashes and software)</summary>
        <dl>
          {(["plan_hash", "input_snapshot_hash", "lockfile_hash", "output_hash"] as const).map((k) => (
            <FragmentRow key={k} k={label(k)} v={text(run[k])} mono />
          ))}
          <FragmentRow k="Repeat-protection key" v={text(run.idempotency_key)} mono />
          {manifest && Object.entries(manifest).map(([k, v]) => <FragmentRow key={k} k={`Software: ${label(k)}`} v={show(v)} mono={rec(v) !== null} />)}
        </dl>
      </details>
    </>
  );
}

function FragmentRow({ k, v, mono }: { k: string; v: string | null; mono?: boolean }) {
  return <><dt>{k}</dt><dd className={mono ? "mono small" : ""}>{v === null || v === "" ? <Unknown>none</Unknown> : v}</dd></>;
}

const P7_NOTE = "PEEP's own check for stale results (P7) runs at the release check and at the freeze.";

/** The answer of `runFit` as a sentence, with PEEP's own words where it gave some (P7 in review). */
function Currency({ rev, fit, check, onOpenReview }: { rev: Revision; fit: Fit; check?: Loaded<ReleaseCheck | null>; onOpenReview?: () => void }) {
  const tone = fit.fit === "current" ? "ok" : fit.fit === "stale" ? "bad" : "open";
  const p7 = rev.state === "IN_REVIEW" ? check?.data?.preconditions.find((p) => p.precondition === "P7") : undefined;
  const frozen = rev.state === "FROZEN" || rev.state === "SUPERSEDED";
  return (
    <div className={"result " + tone} role="status" aria-label="Is the run current?">
      {fit.fit === "reading" ? <span className="muted">Asking PEEP whether the run is current…</span>
        : fit.fit === "unknown" ? <><Unknown>Not known</Unknown>: {fit.note}.</>
        : <><strong>{fit.note.charAt(0).toUpperCase() + fit.note.slice(1)}</strong>.</>}
      {rev.state === "IN_REVIEW" && check?.error && <ErrorBox error={check.error} />}
      {p7 && <> PEEP check P7, {PRECONDITION_LABEL.P7}, is {p7.passed ? "met" : "NOT met"}; it looks at the design's latest run.</>}
      {p7 && p7.findings.length > 0 && <ul>{p7.findings.map((f, i) => <li key={i}>{f}</li>)}</ul>}
      {rev.state === "DRAFT" && fit.fit === "current" && <> This compares the design's version number only. {P7_NOTE}</>}
      {rev.state === "DRAFT" && fit.fit === "stale" && <> The results below belong to the earlier version: run again. {P7_NOTE}</>}
      {rev.state === "DRAFT" && fit.fit === "unknown" && <> PEEP reports whether a run is current only at the release check (after
        submit) and at the freeze.</>}
      {frozen && <> This design is {rev.state.toLowerCase()} and cannot change any more.</>}
      {frozen && fit.fit === "unknown" && <> Whether the run was current at the freeze is part of the freeze result{onOpenReview
        && <> (<button className="link" onClick={onOpenReview}>Review and freeze</button>)</>}.</>}
    </div>
  );
}

const OUT_KNOWN = ["binding_key", "method", "output", "definition", "context_key", "value", "unit", "status"];

/** Unknown fields of table rows become further columns, so nothing the API sends is dropped. */
function moreColumns(rows: Loose[], known: string[]): string[] {
  const out: string[] = [];
  for (const r of rows) for (const [k] of extras(r, known)) if (!out.includes(k)) out.push(k);
  return out;
}

function Number_({ v, unit }: { v: number; unit: string | null }) {
  return <span title={String(v)}>{shortNumber(v)}{unit ? " " + unit : ""}</span>;
}

function Outputs({ rows }: { rows: Loose[] }) {
  const more = moreColumns(rows, OUT_KNOWN);
  if (rows.length === 0) return <p className="muted small">The run stored no method output (no method was resolved, or the run failed).</p>;
  return (
    <div className="hscroll"><table className="list" aria-label="Method outputs">
      <caption className="small muted">Method outputs per operating point</caption>
      <thead><tr><th>Operating point</th><th>Result</th><th>Value</th><th>Status</th><th>Method</th>{more.map((k) => <th key={k}>{label(k)}</th>)}</tr></thead>
      <tbody>
        {rows.map((o, i) => {
          const value = num(o.value);
          const status = text(o.status);
          return (
            <tr key={i}>
              <td>{text(o.context_key) ?? <span className="muted">whole design</span>}</td>
              <td>{text(o.output) ?? <Unknown />}<div className="small muted mono">{text(o.definition)}</div></td>
              <td className="num">{value !== null ? <Number_ v={value} unit={text(o.unit)} />
                : !status || status.startsWith("UNKNOWN") ? <Unknown /> : <span className="unknown">no value</span>}</td>
              <td>{status ? <span className={"badge st " + (status === "OK" ? "ok" : "bad")}>{status}</span> : <Unknown />}</td>
              <td className="small">{text(o.method) ?? <Unknown />}<div className="muted mono">{text(o.binding_key)}</div></td>
              {more.map((k) => <td key={k} className="small">{show(o[k])}</td>)}
            </tr>
          );
        })}
      </tbody>
    </table></div>
  );
}

const RES_KNOWN = ["id", "constraint_instance_id", "constraint_key", "stage_path", "severity", "context_key", "result", "code", "margin",
  "margin_unit", "relative_margin", "governing_context_key", "explanation"];
const EXPL_KNOWN = ["trace", "trace_truncated", "rejected", "inputs"];

/** Where a rule input came from, in words: a requirement, a method result, or a parameter value. */
function sourceText(v: unknown): string {
  const o = rec(v);
  if (!o) return show(v);
  if (text(o.requirement)) return `requirement ${text(o.requirement)}`;
  if (text(o.method)) return `result of method ${text(o.method)}`;
  if (o.parameter === true) return "parameter value";
  return show(v);
}

function RuleResults({ rows }: { rows: Loose[] }) {
  const more = moreColumns(rows, RES_KNOWN);
  if (rows.length === 0) return <p className="muted small">No rule was checked in this run (a rule is checked for every allocation).</p>;
  return (
    <div className="hscroll"><table className="list" aria-label="Rule results">
      <caption className="small muted">Rule results</caption>
      <thead><tr><th>Rule</th><th>Operating point</th><th>Result</th><th>Margin</th><th>How it was checked</th>{more.map((k) => <th key={k}>{label(k)}</th>)}</tr></thead>
      <tbody>
        {rows.map((r, i) => {
          const result = text(r.result);
          const margin = num(r.margin);
          const rel = num(r.relative_margin);
          const ex = rec(r.explanation);
          const inputs = rec(ex?.inputs);
          const trace = lines(ex?.trace);
          const ctx = text(r.context_key);
          const gov = text(r.governing_context_key);
          return (
            <tr key={text(r.id) ?? i}>
              <td><strong>{text(r.constraint_key) ?? <Unknown />}</strong><div className="small muted">at {text(r.stage_path) ?? "?"}</div>
                <div className="small">{text(r.severity) ?? ""}</div></td>
              <td>{ctx ?? <span className="muted">all operating points</span>}
                {gov && <div className="small">governing: <strong>{gov}</strong></div>}</td>
              <td>{result ? <span className={"badge st " + (result === "PASS" ? "ok" : result === "FAIL" || result === "ERROR" ? "bad" : "open")}>{result}</span> : <Unknown />}
                {text(r.code) && <div className="small">{text(r.code)}</div>}
                {ex?.rejected === true && <div className="small">rejected by the evaluator</div>}</td>
              <td className="num">{margin !== null ? <Number_ v={margin} unit={text(r.margin_unit)} /> : <span className="unknown">no margin</span>}
                {rel !== null && <div className="small muted" title={String(rel)}>relative {shortNumber(rel)}</div>}</td>
              <td className="small">
                {inputs && Object.keys(inputs).length > 0 && (
                  <ul className="plain">{Object.entries(inputs).map(([k, v]) => <li key={k}><span className="mono">{k}</span>: {sourceText(v)}</li>)}</ul>
                )}
                {trace.length > 0 && (
                  <details><summary>Calculation steps ({trace.length}{ex?.trace_truncated === true ? ", shortened by PEEP" : ""})</summary>
                    <ol className="trace">{trace.map((t, j) => <li key={j} className="mono">{t}</li>)}</ol></details>
                )}
                <Extras items={extras(ex, EXPL_KNOWN)} />
                {!inputs && trace.length === 0 && extras(ex, EXPL_KNOWN).length === 0 && <span className="muted">no explanation given</span>}
              </td>
              {more.map((k) => <td key={k} className="small">{show(r[k])}</td>)}
            </tr>
          );
        })}
      </tbody>
    </table></div>
  );
}
