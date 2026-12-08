import { useMemo, useState, type FormEvent } from "react";
import { getAll, send, type Context, type Parameter, type Revision } from "../api";
import { ErrorBox, useLoad, type Loaded } from "../common";
import { showValue } from "./Parameters";
import { Refusal, Unknown, useAttempt } from "./s2";
import type { Writer } from "./writer";

const KIND: Record<string, string> = { DESIGN_WIDE: "whole design", OPERATING_POINT: "operating point" };
const NAME = /^[A-Z][A-Z0-9_-]*$/;

/** Operating points: the named conditions the design is calculated at (owner request of 8 Dec 2026). An operating
 *  envelope groups points; values are entered per point with the form below ("Enter or change a value"). */
export function OperatingPoints({ rev, w, contexts }: { rev: Revision; w: Writer; contexts: Loaded<Context[]> }) {
  const editable = rev.state === "DRAFT";
  const all = useLoad(() => getAll<Parameter>(`/revisions/${rev.revision_id}/parameters`), `oppar:${rev.revision_id}:${rev.version}`);
  const points = useMemo(() => (contexts.data ?? []).filter((c) => c.context_type === "OPERATING_POINT"), [contexts.data]);
  // rows: every quantity that has an entry at one operating point at least; columns: the points
  const rows = useMemo(() => {
    const keys = new Set(points.map((p) => p.key));
    const m = new Map<string, { path: string | null; definition: string; cells: Map<string, Parameter> }>();
    for (const p of all.data ?? []) {
      if (!keys.has(p.context)) continue;
      const k = `${p.path}|${p.definition}`;
      if (!m.has(k)) m.set(k, { path: p.path, definition: p.definition, cells: new Map() });
      m.get(k)?.cells.set(p.context, p);
    }
    return Array.from(m.values()).sort((a, b) => `${a.path}|${a.definition}`.localeCompare(`${b.path}|${b.definition}`));
  }, [all.data, points]);

  return (
    <div className="card" id="operating-points">
      <h3>Operating points</h3>
      <p className="muted small">The conditions the design is calculated at. The run calculates every method once per operating
        point. A value that is not entered for a point is not assumed.</p>
      <ErrorBox error={contexts.error ?? all.error} />
      {contexts.data && points.length === 0 && <p className="muted">No operating point yet.</p>}
      {points.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Operating points">
          <thead><tr><th>Operating point</th><th>Envelope</th><th>Operating variables</th></tr></thead>
          <tbody>
            {points.map((c) => {
              const vars = Object.entries(c.variables ?? {});
              return (
                <tr key={c.id}>
                  <td><strong>{c.legacy_key ?? c.key}</strong><div className="small muted mono">{c.key}</div></td>
                  <td>{c.envelope_key ?? <span className="muted">none</span>}</td>
                  <td className="small">{vars.length === 0 ? <span className="muted">none defined</span>
                    : vars.map(([k, v]) => <div key={k}>{k}: {v === "UNKNOWN" || v === null ? <Unknown /> : String(v)}</div>)}</td>
                </tr>
              );
            })}
          </tbody>
        </table></div>
      )}
      {points.length > 0 && (
        rows.length === 0 ? <p className="small muted">No value is entered for an operating point yet. Choose the point as the
          context below and enter its values.</p> : (
          <div className="hscroll"><table className="list" aria-label="Values per operating point">
            <caption className="small muted">Values entered per operating point</caption>
            <thead><tr><th>Element</th><th>Parameter</th>{points.map((p) => <th key={p.id}>{p.legacy_key ?? p.key}</th>)}</tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={`${r.path}|${r.definition}`}>
                  <td><code>{r.path ?? "?"}</code></td><td>{r.definition}</td>
                  {points.map((p) => {
                    const cell = r.cells.get(p.key);
                    const v = cell ? showValue(cell.value) : null;
                    return <td key={p.id}>{!cell ? <span className="muted">not entered</span> : v === null ? <Unknown /> : v}
                      {cell && <div className="small muted">{cell.status}</div>}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table></div>
        )
      )}
      {contexts.data && contexts.data.some((c) => c.context_type !== "OPERATING_POINT" && c.context_type !== "DESIGN_WIDE") && (
        <p className="small muted">Other contexts of this design: {contexts.data.filter((c) => c.context_type !== "OPERATING_POINT"
          && c.context_type !== "DESIGN_WIDE").map((c) => `${c.key} (${KIND[c.context_type] ?? c.context_type})`).join(", ")}.</p>
      )}
      {editable && <EnvelopeForm rev={rev} w={w} taken={(contexts.data ?? []).map((c) => c.envelope_key ?? "")} />}
    </div>
  );
}

// PEEP answers a badly formed or repeated envelope name with a bare "internal error" (UI02-N-07), so the form checks the
// name form (the one PEEP uses for context keys) and repetition itself and says what is wrong in plain words.
function EnvelopeForm({ rev, w, taken }: { rev: Revision; w: Writer; taken: string[] }) {
  const [key, setKey] = useState("");
  const [names, setNames] = useState("");
  const [local, setLocal] = useState<string | null>(null);
  const save = useAttempt(w);

  function submit(e: FormEvent) {
    e.preventDefault();
    setLocal(null);
    const points = names.split(",").map((s) => s.trim()).filter((s) => s !== "");
    if (!NAME.test(key.trim())) return setLocal("The envelope name starts with a capital letter and uses capitals, digits, _ or - (e.g. ENV-RATED).");
    if (taken.includes(key.trim())) return setLocal(`An envelope named ${key.trim()} already exists in this design.`);
    if (points.length === 0) return setLocal("Name at least one operating point.");
    const bad = points.find((p) => !NAME.test(p));
    if (bad) return setLocal(`"${bad}" is not a valid point name: start with a capital letter; use capitals, digits, _ or -.`);
    if (new Set(points).size !== points.length) return setLocal("Each operating point needs its own name.");
    // operating variables are not set from this page: none are sent, so PEEP records none (nothing is assumed)
    void save.run("Operating points", (ifMatch) => send("POST", `/revisions/${rev.revision_id}/envelopes`,
      { ifMatch, body: { key: key.trim(), variables: {}, named_points: Object.fromEntries(points.map((p) => [p, {}])) } }))
      .then((r) => { if (r) { setKey(""); setNames(""); } });
  }

  return (
    <form className="sub" aria-label="New operating points" onSubmit={submit}>
      <h4>New operating points</h4>
      <p className="small muted">Points are created together as one envelope (a named group). Each point is then available as a
        context for parameter values.</p>
      <div className="row">
        <label className="stack"><span className="small muted">Envelope name</span>
          <input required value={key} onChange={(e) => setKey(e.target.value)} placeholder="ENV-RATED" /></label>
        <label className="stack"><span className="small muted">Operating point names, separated by commas</span>
          <input required value={names} onChange={(e) => setNames(e.target.value)} placeholder="OP1, OP2" /></label>
      </div>
      {local && <div className="error" role="alert">{local}</div>}
      <Refusal error={save.refused} what="The operating points were not created." />
      <div className="actions"><button type="submit" disabled={w.busy}>Create operating points</button></div>
    </form>
  );
}
