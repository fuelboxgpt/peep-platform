import { useRef, useState } from "react";
import { ApiError, get, newKey, PRECONDITION_LABEL, send, type FreezeResult, type ReleaseCheck, type Revision } from "../api";
import { ErrorBox, useLoad, when, type Loaded } from "../common";
import { Extras, extras, label, lines, num, readAssessment, rec, Refusal, RUN_STATUS, shortNumber, show, text, Unknown, type Loose, type Run,
  type RunResults } from "./s2";

// ------------------------------------------------------------------ which run the page shows
/** The run this browser last started or opened for a design, with the design version it was started at. PEEP has no
 *  route that lists a design's runs (UI02-N-01), so the page keeps the reference itself: a run reference and a version
 *  number, nothing secret. */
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

const RUN_KNOWN = ["id", "revision_id", "status", "idempotency_key", "plan_hash", "input_snapshot_hash", "lockfile_hash", "output_hash",
  "runtime_manifest", "findings", "revision_state", "started_at", "completed_at", "assessment", "assessment_reasons", "reasons", "counts"];
const UUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

/** Start a calculation run and read its result: status, method outputs per operating point, rule results, assessment. */
export function RunPanel({ rev, remembered, run, onRun, freeze, onOpenEvidence, onOpenReview }: { rev: Revision;
  remembered: Remembered | null; run: Loaded<Run | null>; onRun: (r: Remembered) => void; freeze?: FreezeResult | null;
  onOpenEvidence?: () => void; onOpenReview?: () => void }) {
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

  // a reference typed by hand may name a run of another design: its results are never shown under this design
  const foreign = run.data && text(run.data.revision_id) !== null && run.data.revision_id !== rev.revision_id ? run.data : null;
  const r = foreign ? null : run.data;
  return (
    <div className="card" id="run">
      <h3>Calculation run</h3>
      <p className="muted small">A run calculates every resolved method of the analysis plan at every operating point, checks the
        rules of the allocations, and stores the results with their evidence. It does not change the design.</p>
      <div className="actions">
        <button disabled={busy || !canRun} onClick={start}>{busy ? "Running…" : r ? "Run again" : "Start a calculation run"}</button>
        {!canRun && <span className="small muted">A {rev.state.toLowerCase()} design takes no new run; it can be replayed (Review and freeze).</span>}
      </div>
      <Refusal error={error} what="The run was not started." />
      <form className="row open-run" aria-label="Open a run" onSubmit={(e) => {
        e.preventDefault();
        if (UUID.test(openId.trim())) { onRun({ id: openId.trim(), version: null }); setOpenId(""); }
      }}>
        <label className="stack"><span className="small muted">Open another run by its reference (for example one named in a replay)</span>
          <input value={openId} onChange={(e) => setOpenId(e.target.value)} placeholder="run reference" /></label>
        <button type="submit" className="secondary" disabled={!UUID.test(openId.trim())}>Open</button>
      </form>
      {!remembered && !foreign && <p className="muted">No run is known to this page for this design yet. Start one, or open one by its reference.
        (PEEP cannot list the runs of a design yet.)</p>}
      {remembered && run.error && <Refusal error={run.error} what={`Run ${remembered.id} could not be read.`} />}
      {remembered && run.loading && !run.data && <p className="muted">Loading the run…</p>}
      {foreign && <div className="error" role="alert"><strong>Run {foreign.id} belongs to another design</strong> ({text(foreign.revision_id)}).
        It is not shown here. Open that design to see it.</div>}
      {r && <RunView rev={rev} run={r} remembered={remembered} freeze={freeze ?? null} onOpenEvidence={onOpenEvidence} onOpenReview={onOpenReview} />}
    </div>
  );
}

function RunView({ rev, run, remembered, freeze, onOpenEvidence, onOpenReview }: { rev: Revision; run: Run; remembered: Remembered | null;
  freeze: FreezeResult | null; onOpenEvidence?: () => void; onOpenReview?: () => void }) {
  const results = useLoad(() => get<RunResults>(`/runs/${run.id}/results`), `results:${run.id}`);
  const a = readAssessment(run);
  const status = text(run.status);
  const findings = lines(run.findings);
  const verdictClass = a.verdict === "FEASIBLE" ? "ok" : a.verdict === "INFEASIBLE" ? "bad" : "open";
  const manifest = rec(run.runtime_manifest);
  return (
    <>
      <dl className="facts" aria-label="Run">
        <dt>Run</dt><dd className="mono">{run.id}</dd>
        <dt>Status</dt><dd>{status ? <strong>{RUN_STATUS[status] ?? status}</strong> : <Unknown />}</dd>
        <dt>Started</dt><dd>{when(text(run.started_at)) ?? <Unknown />}{text(run.completed_at) && <span className="muted"> · finished {when(text(run.completed_at))}</span>}</dd>
        <dt>Design state at the run</dt><dd>{text(run.revision_state) ?? <Unknown />}</dd>
      </dl>
      <Currency rev={rev} run={run} remembered={remembered} freeze={freeze} onOpenReview={onOpenReview} />
      <div className={"result " + verdictClass} role="status" aria-label="Assessment">
        <strong>Assessment: {a.verdict ?? <Unknown>none (PEEP gave no assessment for this run)</Unknown>}</strong>
        {a.counts && <div className="small">Rule results: {Object.entries(a.counts).map(([k, v]) => `${k} ${show(v)}`).join(" · ")}</div>}
        {a.reasons.length > 0 && <><div className="small">Reasons:</div><ul>{a.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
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

/** Whether the shown run still belongs to the design as it is now. Only PEEP decides "current" or "stale": it does so in
 *  check P7 (release check, in review) and in the freeze result. In draft the page can only say whether the design's
 *  version number moved since it started the run. */
function Currency({ rev, run, remembered, freeze, onOpenReview }: { rev: Revision; run: Run; remembered: Remembered | null;
  freeze: FreezeResult | null; onOpenReview?: () => void }) {
  const inReview = rev.state === "IN_REVIEW";
  const check = useLoad(() => (inReview ? get<ReleaseCheck>(`/revisions/${rev.revision_id}/release-check`) : Promise.resolve(null)),
    `p7:${rev.revision_id}:${rev.version}:${rev.state}:${run.id}`);
  const fz = freeze as (FreezeResult & { run_id?: string | null; run_current?: boolean | null }) | null;
  let body: React.ReactNode;
  let tone = "open";
  if (inReview) {
    const p7 = check.data?.preconditions.find((p) => p.precondition === "P7");
    if (check.error) body = <>PEEP could not check it: <ErrorBox error={check.error} /></>;
    else if (!check.data) body = <span className="muted">Asking PEEP…</span>;
    else if (!p7) body = <Unknown>PEEP's release check did not report on stale results (no P7 in its answer).</Unknown>;
    else {
      const named = p7.findings.some((f) => f.includes(run.id));          // P7 speaks about the design's latest run
      tone = p7.passed ? (named ? "ok" : "open") : "bad";
      body = (
        <>
          <strong>{p7.passed ? (named ? "Current" : "Another run is the design's latest run") : "Not current (stale or missing)"}</strong>:
          {" "}PEEP check P7, {PRECONDITION_LABEL.P7}, is {p7.passed ? "met" : "NOT met"}.
          {p7.findings.length > 0 && <ul>{p7.findings.map((f, i) => <li key={i}>{f}</li>)}</ul>}
          <div className="small muted">P7 looks at the design's latest run; the text above names it.</div>
        </>
      );
    }
  } else if (rev.state === "DRAFT") {
    const v = remembered && remembered.id === run.id ? remembered.version : null;
    if (v === null) body = <><Unknown>Not known</Unknown>: PEEP reports whether a run is current only at the release check (after
      submit) and at the freeze, and this page did not start this run.</>;
    else if (v === rev.version) { tone = "ok"; body = <><strong>Design unchanged since this run</strong> (design version {v}).</>; }
    else {
      tone = "bad";
      body = <><strong>The design was edited after this run</strong> (version {v} then, {rev.version} now). The results below
        belong to the earlier version: run again. PEEP's own check for stale results (P7) runs at the release check and at the freeze.</>;
    }
  } else if (fz && fz.run_id === run.id && typeof fz.run_current === "boolean") {
    tone = fz.run_current ? "ok" : "bad";
    body = <><strong>{fz.run_current ? "Current at the freeze" : "STALE at the freeze"}</strong>: the freeze named this run as the
      design's latest run and found it {fz.run_current ? "current" : "stale"}.</>;
  } else {
    body = <>This design is {rev.state.toLowerCase()} and cannot change any more. Whether the run was current at the freeze is part
      of the freeze result{onOpenReview && <> (<button className="link" onClick={onOpenReview}>Review and freeze</button>)</>}; a
      replay runs it again and compares.</>;
  }
  return <div className={"result " + tone} role="status" aria-label="Is the run current?">{body}</div>;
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
