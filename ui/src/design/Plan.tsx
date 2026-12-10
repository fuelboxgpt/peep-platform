import { useState } from "react";
import { ApiError, getAll, send, type Revision } from "../api";
import { ErrorBox, FixtureBadge, useLoad, type Loaded } from "../common";
import { lines, MODE, rec, Refusal, show, useAttempt, type Allocation, type Analysis, type Method } from "./s2";
import type { Writer } from "./writer";

/** The analysis plan: which of the analyses the stages' topologies offer are to be calculated, and by which method.
 *  The method is resolved by PEEP (D.11.1); when several methods fit, PEEP names them and the engineer selects one. */
export function Plan({ rev, w, analyses, allocs }: { rev: Revision; w: Writer; analyses: Loaded<Analysis[]>; allocs: Loaded<Allocation[]> }) {
  const methods = useLoad(() => getAll<Method>("/methods"), "methods");
  const editable = rev.state === "DRAFT";
  const plan = useAttempt(w);
  const resolve = useAttempt(w);
  // the candidates PEEP named when it refused to pick one itself, per analysis (binding key)
  const [choices, setChoices] = useState<Record<string, { candidates: string[]; pick: string }>>({});
  const base = `/revisions/${rev.revision_id}/analyses`;
  const list = analyses.data ?? [];
  const byRef = new Map((methods.data ?? []).map((m) => [`${m.method}@${m.version}`, m]));

  function setPlan(a: Analysis, on: boolean) {
    const next = list.filter((x) => (x.binding_key === a.binding_key ? on : x.requested))
      .map((x) => ({ stage_path: x.stage_path, analysis: x.analysis }));
    void plan.run(on ? "Analysis added to the plan" : "Analysis removed from the plan", (ifMatch) =>
      send("PUT", base, { ifMatch, body: { analyses: next } }));
  }

  function doResolve(a: Analysis, method?: string) {
    void resolve.run("Method resolved", async (ifMatch) => {
      try {
        const r = await send("POST", `${base}:resolve`, { ifMatch, body: { stage_path: a.stage_path, analysis: a.analysis, ...(method ? { method } : {}) } });
        setChoices((c) => Object.fromEntries(Object.entries(c).filter(([k]) => k !== a.binding_key)));
        return r;
      } catch (e) {
        const named = e instanceof ApiError && e.code === "METHOD_BINDING_UNRESOLVED" ? lines(rec(e.problem.details)?.candidates) : [];
        if (named.length > 1 && !method) {                       // several fit: the engineer selects (not an error)
          setChoices((c) => ({ ...c, [a.binding_key]: { candidates: named, pick: "" } }));
          return undefined as never;
        }
        throw e;
      }
    });
  }

  return (
    <div className="card" id="plan">
      <h3>Analysis plan</h3>
      <p className="muted small">The analyses the topology of each stage offers. Put the ones you need in the plan and resolve
        their method; the calculation run then runs every resolved method. {editable ? "" : "The design is not in draft, so the plan is read-only."}</p>
      <ErrorBox error={analyses.error ?? methods.error} />
      <Refusal error={plan.refused} what="The plan was not changed." />
      <Refusal error={resolve.refused} what="PEEP could not resolve the method." />
      {analyses.data && list.length === 0 && <p className="muted">No analysis is offered yet: the design has no stage whose topology
        offers one.</p>}
      {list.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Analysis plan">
          <thead><tr><th>Stage</th><th>Analysis</th><th>In the plan</th><th>Method</th><th>Used by</th></tr></thead>
          <tbody>
            {list.map((a) => {
              const m = a.resolution ? byRef.get(a.resolution.method) : undefined;
              const choice = choices[a.binding_key];
              const users = (allocs.data ?? []).filter((x) => x.stage_path === a.stage_path && x.analysis_key === a.analysis);
              return (
                <tr key={a.binding_key}>
                  <td><code>{a.stage_path}</code><div className="small muted">{a.topology}</div></td>
                  <td>{a.analysis}<div className="small muted">{a.required ? "required by the topology" : "optional"}</div></td>
                  <td>
                    {a.requested ? "in the plan" : <span className="muted">not in the plan</span>}
                    {editable && (
                      <div className="actions tight"><button className="secondary" disabled={w.busy}
                        aria-label={`${a.requested ? "Remove from the plan" : "Add to the plan"}: ${a.analysis} at ${a.stage_path}`}
                        onClick={() => setPlan(a, !a.requested)}>{a.requested ? "Remove from the plan" : "Add to the plan"}</button></div>
                    )}
                  </td>
                  <td>
                    {a.resolution ? (
                      <>
                        <strong className="mono">{a.resolution.method}</strong>
                        <div className="small">Chosen: {MODE[a.resolution.resolution_mode] ?? a.resolution.resolution_mode}</div>
                        {m ? (
                          <div className="small">Fidelity {m.fidelity}; status {m.status === "DRAFT" ? <span className="badge draft-method">DRAFT</span> : m.status}
                            {" "}{m.fixture && <FixtureBadge title="This method comes from a FIXTURE package: not for real design decisions" />}
                            <div className="muted">from {m.package_id}@{m.package_version}</div></div>
                        ) : methods.data && <div className="small muted">Not in the method list PEEP gives now (fidelity and status not shown).</div>}
                      </>
                    ) : a.requested ? <span className="unknown">not resolved</span> : <span className="muted">—</span>}
                    {!a.resolution && a.candidates.length > 0 && (
                      <div className="small muted">The topology names: {a.candidates.map((c) => show(c.method ?? c.capability ?? c)
                        + (c.version ? ` ${show(c.version)}` : "")).join(", ")}</div>
                    )}
                    {editable && a.requested && !choice && (
                      <div className="actions tight"><button className="secondary" disabled={w.busy}
                        aria-label={`${a.resolution ? "Resolve again" : "Resolve the method"}: ${a.analysis} at ${a.stage_path}`}
                        onClick={() => doResolve(a)}>{a.resolution ? "Resolve again" : "Resolve the method"}</button></div>
                    )}
                    {editable && a.requested && choice && (
                      <div className="stack">
                        <label className="stack"><span className="small muted">Several methods fit. Select one</span>
                          <select value={choice.pick} aria-label={`Method for ${a.analysis} at ${a.stage_path}`}
                            onChange={(e) => setChoices((c) => ({ ...c, [a.binding_key]: { ...choice, pick: e.target.value } }))}>
                            <option value="">choose…</option>
                            {choice.candidates.map((c) => {
                              const cm = byRef.get(c);
                              return <option key={c} value={c}>{c}{cm ? ` (fidelity ${cm.fidelity}, ${cm.status}${cm.fixture ? ", FIXTURE" : ""})` : ""}</option>;
                            })}
                          </select></label>
                        <div className="actions tight"><button disabled={w.busy || !choice.pick} onClick={() => doResolve(a, choice.pick)}>Use this method</button></div>
                      </div>
                    )}
                  </td>
                  <td className="small">{users.length === 0 ? <span className="muted">no allocation</span>
                    : users.map((u) => <div key={u.id}>requirement <span className="mono">{u.requirement}</span></div>)}</td>
                </tr>
              );
            })}
          </tbody>
        </table></div>
      )}
    </div>
  );
}
