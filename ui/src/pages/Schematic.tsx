// S6-SCH (MOD-09): read-only page of a design revision's electrical designs (owner answer A-68). Every value is the
// server's answer, shown as text; a value the server does not know is shown as UNKNOWN, never guessed.
import { useState } from "react";
import { get, send, type CheckReport, type ElectricalDesign, type ElectricalDesignSummary } from "../api";
import { ErrorBox, settled, useLoad, Value } from "../common";
import { href } from "../route";

export function SchematicPage({ id }: { id: string }) {
  const list = settled(useLoad(() => get<{ items: ElectricalDesignSummary[] }>(`/revisions/${id}/electrical-designs`),
    "eds:" + id), "eds:" + id);
  const [chosen, setChosen] = useState<string | null>(null);
  const items = list.data?.items ?? [];
  const current = chosen ?? items[0]?.id ?? null;
  return (
    <section>
      <h1>Electrical design</h1>
      <p className="muted small"><a href={href.revision(id)}>Back to the design</a>. PEEP holds names, nets and parts;
        drawing geometry stays in the EDA tool (DR-022). Read only.</p>
      <ErrorBox error={list.error} />
      {list.loading && !list.data && <p className="muted">Loading…</p>}
      {list.data && items.length === 0 && <p className="muted">This design revision has no electrical design yet.</p>}
      {items.length > 1 && (
        <p>{items.map((d) => (
          <button key={d.id} className="link" aria-pressed={d.id === current} onClick={() => setChosen(d.id)}>{d.name}</button>
        ))}</p>
      )}
      {current && <DesignView key={current} id={current} />}
    </section>
  );
}

function DesignView({ id }: { id: string }) {
  const ed = settled(useLoad(() => get<ElectricalDesign>(`/electrical-designs/${id}`), "ed:" + id), "ed:" + id);
  const [report, setReport] = useState<CheckReport | null>(null);
  const [checkError, setCheckError] = useState<Error | null>(null);
  const runCheck = async () => {
    setCheckError(null);
    try {
      setReport((await send<CheckReport>("POST", `/electrical-designs/${id}:check`)).body);
    } catch (e) {
      setCheckError(e as Error);
    }
  };
  if (ed.error) return <ErrorBox error={ed.error} />;
  if (!ed.data) return <p className="muted">Loading…</p>;
  const d = ed.data;
  return (
    <div className="card">
      <h2>{d.name}</h2>
      <p className="muted small">Assembly <Value v={d.assembly_ref} /> · {d.counts.symbols ?? 0} parts · {d.counts.nets ?? 0} nets</p>
      <h3>Parts</h3>
      <div className="hscroll"><table className="list">
        <thead><tr><th>Refdes</th><th>Unit</th><th>Symbol</th><th>Component revision</th><th>Realises</th></tr></thead>
        <tbody>{d.symbols.map((s) => (
          <tr key={s.id}>
            <td className="mono">{s.refdes}</td><td>{s.unit}</td><td className="mono small">{s.symbol_ref}</td>
            <td className="mono small"><Value v={s.component_revision_id} /></td>
            <td className="mono small">{s.design_object_path ?? "—"}{s.design_object_path && !s.design_object_current
              && <span className="badge warn"> stale</span>}</td>
          </tr>
        ))}</tbody>
      </table></div>
      <h3>Nets</h3>
      <div className="hscroll"><table className="list">
        <thead><tr><th>Net</th><th>Class</th><th>Power domain</th><th>Realises topology net</th><th>Pins</th></tr></thead>
        <tbody>{d.nets.map((n) => (
          <tr key={n.id}>
            <td className="mono">{n.name}</td><td><Value v={n.net_class} /></td><td><Value v={n.power_domain} /></td>
            <td className="mono small">{n.topology_net_path ?? "—"}{n.topology_net_current === false
              && <span className="badge warn"> stale</span>}</td>
            <td className="mono small">{n.members.join(", ")}</td>
          </tr>
        ))}</tbody>
      </table></div>
      <h3>Semantic checks</h3>
      <p><button onClick={runCheck}>Run SC-01…SC-10</button> <span className="muted small">PASS means only that no rule
        fired (fidelity L0), not that the circuit is correct.</span></p>
      <ErrorBox error={checkError} />
      {report && (
        <>
          <p><strong>{report.status}</strong> <span className="muted small">{report.ruleset}</span></p>
          <ul>{report.rules.map((r) => <li key={r.rule}>{r.rule}: {r.status}{r.findings ? ` (${r.findings})` : ""}
            {r.note ? ` — ${r.note}` : ""}</li>)}</ul>
          {report.findings.length > 0 && (
            <div className="hscroll"><table className="list">
              <thead><tr><th>Rule</th><th>Code</th><th>Severity</th><th>Finding</th></tr></thead>
              <tbody>{report.findings.map((f, i) => (
                <tr key={i}><td>{f.rule}</td><td className="mono small">{f.code}</td><td>{f.severity}</td><td>{f.message}</td></tr>
              ))}</tbody>
            </table></div>
          )}
        </>
      )}
    </div>
  );
}
