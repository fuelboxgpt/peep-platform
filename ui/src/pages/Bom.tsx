// S6-BOM (MOD-08; A-68): the BOM of a design, read-only. It shows what PEEP answers and nothing it does not: lines, the
// approval state of every alternate, effectivity, the validation result and the cost with its completeness. A BOM is
// generated and edited through the API in this version; FIXTURE parts and prices carry a FIXTURE label.
import { useState } from "react";
import { bomApi, type Bom, type BomCost, type BomEffectivity, type BomFinding, type BomLine } from "../api";
import { Crumbs, ErrorBox, FixtureBadge, settled, useLoad, Value, when } from "../common";
import { href } from "../route";

const KINDS = ["ENGINEERING", "PROTOTYPE", "RELEASED", "AS_BUILT"];

/** What an effectivity result means in words; U (UNKNOWN) and E (error) are never read as "in" or "not in". */
export function effectivityText(e: BomEffectivity | null): string {
  if (e === null) return "all variants";
  return { T: "in this variant", F: "not in this variant", U: "UNKNOWN (an option it reads is not recorded)",
    E: "error (the predicate cannot be evaluated)" }[e.truth];
}

export function BomPage({ id }: { id: string }) {
  const [picked, setPicked] = useState<string | null>(null);
  const list = useLoad(() => bomApi.list(id), "boms:" + id);
  const have = list.data?.items.map((b) => b.kind) ?? [];
  const kind = picked && have.includes(picked) ? picked : have.includes("ENGINEERING") ? "ENGINEERING" : have[0] ?? null;
  return (
    <section>
      <Crumbs><a href={href.projects()}>Projects</a><a href={href.revision(id)}>Design</a></Crumbs>
      <h1>Bill of materials</h1>
      <p className="small muted">Read-only. A BOM is built from the component assignments of the design; this page shows it as PEEP
        has stored it.</p>
      {list.loading && !list.data && <p className="muted">Loading…</p>}
      <ErrorBox error={list.error} />
      {list.data && list.data.items.length === 0 && (
        <p className="card" role="note">This design has no BOM yet. Generate one through the API (POST /revisions/{id}/boms) once
          component revisions are assigned to its positions.</p>
      )}
      {list.data && list.data.items.length > 0 && (
        <div role="group" aria-label="BOM kind">
          {KINDS.filter((k) => have.includes(k)).map((k) => (
            <button key={k} className={k === kind ? "link current" : "link"} aria-pressed={k === kind} onClick={() => setPicked(k)}>
              {k}
            </button>
          ))}
        </div>
      )}
      {kind && <KindView key={id + ":" + kind} id={id} kind={kind} />}
    </section>
  );
}

function KindView({ id, kind }: { id: string; kind: string }) {
  const key = id + ":" + kind;
  const bom = settled(useLoad(() => bomApi.bom(id, kind), "bom:" + key), "bom:" + key);
  const val = settled(useLoad(() => bomApi.validation(id, kind), "val:" + key), "val:" + key);
  return (
    <>
      <ErrorBox error={bom.error} />
      {bom.loading && <p className="muted">Loading…</p>}
      {bom.data && <Lines bom={bom.data} />}
      <h2>Validation</h2>
      <ErrorBox error={val.error} />
      {val.loading && <p className="muted">Loading…</p>}
      {val.data && (
        <>
          <p role="status">{val.data.blocks_release
            ? <strong className="unknown">Blocks release: {val.data.findings.filter((f) => f.blocks_release).length} finding(s) must be cleared.</strong>
            : "No finding blocks a release."}{val.data.stale && " The BOM is out of date."}</p>
          <Findings findings={val.data.findings} />
        </>
      )}
      <Cost id={id} kind={kind} />
    </>
  );
}

function Lines({ bom }: { bom: Bom }) {
  return (
    <>
      <p className="small">
        {bom.kind} BOM of <span className="mono">{bom.root_path}</span>, built {when(bom.generated_at) ?? "at an unknown time"},
        {" "}{bom.lines.length} line{bom.lines.length === 1 ? "" : "s"}.
      </p>
      {bom.stale && (
        <div className="banner warn" role="alert">
          <strong>This BOM is out of date.</strong> The design changed after it was generated; regenerate it before relying on it.
          <ul>{bom.stale_reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        </div>
      )}
      {bom.lines.length === 0 ? <p className="muted">The BOM has no lines.</p> : (
        <div className="hscroll"><table className="list" aria-label="BOM lines">
          <thead><tr><th>Item</th><th>Part</th><th>Quantity</th><th>Effectivity</th><th>Part state</th><th>Alternates</th></tr></thead>
          <tbody>{bom.lines.map((l) => <Line key={l.id} l={l} />)}</tbody>
        </table></div>
      )}
    </>
  );
}

function Line({ l }: { l: BomLine }) {
  return (
    <tr>
      <td className="mono small">{l.item_path}</td>
      <td>
        <span className="mono">{l.component}</span>{l.fixture && <> <FixtureBadge /></>}
        {l.note && <div className="small muted">{l.note}</div>}
      </td>
      <td>{l.quantity} {l.unit}<div className="small muted">{l.quantity_rule.toLowerCase().replace(/_/g, " ")} · {l.source.toLowerCase()}</div></td>
      <td className={l.effectivity && (l.effectivity.truth === "U" || l.effectivity.truth === "E") ? "unknown" : undefined}>
        {effectivityText(l.effectivity)}
      </td>
      <td className="small">{l.part_approval.replace(/_/g, " ")}<div className="muted">lifecycle <Value v={l.lifecycle} />
        {l.lifecycle_since ? ` since ${l.lifecycle_since}` : ""}</div></td>
      <td>
        {l.alternates.length === 0 ? <span className="muted small">none</span> : (
          <ul className="plain">{l.alternates.map((a) => (
            <li key={a.id}>
              <span className="mono small">{a.component}</span>{" "}
              <span className={a.status === "APPROVED" ? "badge" : "badge unknown"}>{a.status === "APPROVED" ? "APPROVED" : "NOT APPROVED"}</span>
              {a.scope !== "ALL" && <span className="small muted"> ({a.scope.toLowerCase()} only)</span>}
            </li>
          ))}</ul>
        )}
      </td>
    </tr>
  );
}

function Findings({ findings }: { findings: BomFinding[] }) {
  if (findings.length === 0) return <p className="muted">PEEP found nothing to report.</p>;
  return (
    <div className="hscroll"><table className="list" aria-label="Validation findings">
      <thead><tr><th>Finding</th><th>Where</th><th>Release</th><th>Message</th></tr></thead>
      <tbody>{findings.map((f, i) => (
        <tr key={i}>
          <td className="mono small">{f.code}<div className="muted">{f.severity}</div></td>
          <td className="mono small">{f.item_path ?? ""}</td>
          <td>{f.blocks_release ? <strong>blocks</strong> : "does not block"}</td>
          <td>{f.message}</td>
        </tr>
      ))}</tbody>
    </table></div>
  );
}

function Cost({ id, kind }: { id: string; kind: string }) {
  const [snap, setSnap] = useState("");
  const snaps = useLoad(() => bomApi.snapshots(), "snapshots");
  const key = `cost:${id}:${kind}:${snap}`;
  const cost = settled(useLoad(() => (snap ? bomApi.cost(id, kind, snap) : Promise.resolve(null)), key), key);
  const chosen = snaps.data?.items.find((s) => s.id === snap);
  return (
    <>
      <h2>Cost</h2>
      <ErrorBox error={snaps.error} />
      {snaps.data && snaps.data.items.length === 0 && <p className="muted">No sourcing snapshot is imported, so there is no cost to show.</p>}
      {snaps.data && snaps.data.items.length > 0 && (
        <label className="small">Prices from{" "}
          <select value={snap} onChange={(e) => setSnap(e.target.value)} aria-label="Sourcing snapshot">
            <option value="">choose a snapshot</option>
            {snaps.data.items.map((s) => (
              <option key={s.id} value={s.id}>{s.label} ({s.currency}, {s.retrieved_at.slice(0, 10)}){s.fixture ? " FIXTURE" : ""}</option>
            ))}
          </select>
        </label>
      )}
      <ErrorBox error={cost.error} />
      {snap && cost.loading && <p className="muted">Loading…</p>}
      {cost.data && <CostView cost={cost.data} label={chosen?.label ?? ""} />}
    </>
  );
}

export function CostView({ cost, label }: { cost: BomCost; label: string }) {
  const left = [...cost.unpriced_a, ...cost.not_evaluated_a];
  const why = left.length === 0 && !cost.stale_a;
  return (
    <div className="card" aria-label="Cost">
      {cost.fixture && <FixtureBadge title="The prices are FIXTURE test data" />}
      {cost.complete
        ? <p><strong>{cost.total_a} {cost.currency}</strong> for {cost.build_quantity} build{cost.build_quantity === 1 ? "" : "s"}, from {label}.
            Every line is priced.</p>
        : <p role="alert"><strong className="unknown">Incomplete: no total.</strong> The lines named below could not be priced or
            their effectivity is undecided{cost.stale_a ? ", or the BOM is out of date" : ""}; {cost.total_a} {cost.currency} is
            only the sum of the other lines.</p>}
      {cost.stale_a && <p role="alert" className="small"><strong>This BOM is out of date</strong>: the design changed after it was
        generated, so this cost is not the cost of the design. Regenerate the BOM first.</p>}
      {cost.unpriced_a.length > 0 && <><div className="small">No price in the snapshot:</div><ul>{cost.unpriced_a.map((x) => <li key={x} className="mono small">{x}</li>)}</ul></>}
      {cost.not_evaluated_a.length > 0 && <><div className="small">Effectivity UNKNOWN or in error, left out:</div><ul>{cost.not_evaluated_a.map((x) => <li key={x} className="mono small">{x}</li>)}</ul></>}
      {!cost.complete && why && <p className="small muted">PEEP gave no reason.</p>}
    </div>
  );
}
