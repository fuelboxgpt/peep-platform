import { useMemo, useState } from "react";
import { getAll, get, newKey, send, type Element, type Finding, type Revision, type StageRecord, type Topology, type TopologyPage } from "../api";
import { ErrorBox, FixtureBadge, useLoad } from "../common";
import type { Writer } from "./writer";

const STAGE_PORT = /^sys\/[A-Za-z][A-Za-z0-9_]*\[[A-Za-z0-9_-]+\]:[A-Za-z][A-Za-z0-9_]*$/;   // a stage's own boundary port

/** Builds and shows the design structure: system root, stages from the loaded topologies, port bindings, structure check. */
export function Structure({ rev, w, version }: { rev: Revision; w: Writer; version: number }) {
  const els = useLoad(() => getAll<Element>(`/revisions/${rev.revision_id}/elements`), `els:${rev.revision_id}:${version}`);
  const cat = useLoad(loadCatalogue, "topologies");
  const stages = useLoad(() => getAll<StageRecord>(`/revisions/${rev.revision_id}/stages`), `stages:${rev.revision_id}:${version}`);
  // a check result belongs to the version it produced; any later edit makes it stale, so it is no longer shown
  const [checked, setChecked] = useState<{ findings: Finding[]; version: number } | null>(null);
  const findings = checked && checked.version === version ? checked.findings : null;
  const editable = rev.state === "DRAFT";
  const list = els.data ?? [];
  const hasRoot = list.some((e) => e.kind === "DESIGN_OBJECT" && e.path === "sys");

  async function check() {
    const r = await w.run("Structure check", (ifMatch) =>
      send<{ findings: Finding[] }>("POST", `/revisions/${rev.revision_id}/structure:validate`, { ifMatch }));
    const v = r?.etag ? Number(/^"rev-(\d+)"$/.exec(r.etag)?.[1]) : NaN;
    if (r && Number.isFinite(v)) setChecked({ findings: r.body.findings, version: v });
  }

  return (
    <div className="card" id="structure">
      <h3>Structure</h3>
      <ErrorBox error={els.error ?? cat.error ?? stages.error} />
      {editable && cat.data && !hasRoot && <RootForm cat={cat.data} rev={rev} w={w} />}
      {editable && cat.data && hasRoot && <StageForm cat={cat.data} rev={rev} w={w} />}
      {editable && hasRoot && <BindForm rev={rev} w={w} elements={list} />}
      {editable && hasRoot && (
        <div className="actions">
          <button className="secondary" disabled={w.busy} onClick={check}>Check the structure</button>
          <span className="small muted">Runs the structure checks (CV-01…CV-12, unbound ports) and stores the result; the freeze
            checks that it is up to date.</span>
        </div>
      )}
      {findings && (
        findings.length === 0 ? <div className="result ok" role="status"><strong>Structure check: no findings.</strong></div> : (
          <div className="result bad" role="status">
            <strong>Structure check: {findings.length} finding{findings.length === 1 ? "" : "s"}</strong>
            <ul>{findings.map((f, i) => <li key={i}><code>{f.code}</code> ({f.severity}) {f.element_path && <code>{f.element_path}</code>} {f.message}</li>)}</ul>
          </div>
        )
      )}
      {stages.data && stages.data.length > 0 && <StageCounts stages={stages.data} />}
      <Tree elements={list} loading={els.loading && !els.data} />
    </div>
  );
}

/** Every topology page (N-120 is cursor-paged); the system-root types come with the first page. */
async function loadCatalogue(): Promise<TopologyPage> {
  const items: Topology[] = [];
  let first: TopologyPage | null = null;
  let cursor: string | null = null;
  for (let i = 0; i < 100; i++) {
    const page: TopologyPage = await get<TopologyPage>("/topologies?limit=200" + (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""));
    first = first ?? page;
    items.push(...page.items);
    if (!page.next_cursor) return { ...first, items, next_cursor: null };
    cursor = page.next_cursor;
  }
  throw new Error("too many pages");
}

const COUNT_LABELS: [string, string][] = [["design_objects", "Objects"], ["virtual_terminals", "Terminals"], ["power_nets", "Power nets"],
  ["gate_nets", "Gate nets"], ["net_memberships", "Net connections"], ["terminals_in_no_net", "Terminals in no net"], ["ports", "Ports"]];

/** Each stage as recorded when it was added (N-122): the F.11 counts, for comparison with the worksheet. */
function StageCounts({ stages }: { stages: StageRecord[] }) {
  return (
    <table className="list counts" aria-label="Stage counts">
      <caption className="small muted">Stages as recorded when they were added</caption>
      <thead><tr><th>Stage</th><th>Topology</th>{COUNT_LABELS.map(([, l]) => <th key={l}>{l}</th>)}</tr></thead>
      <tbody>
        {stages.map((st) => (
          <tr key={st.stage_path}>
            <td><code>{st.stage_path}</code></td><td className="small">{st.topology_revision}</td>
            {COUNT_LABELS.map(([k]) => <td key={k} className="num" data-count={k}>{st.counts[k] ?? "—"}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function RootForm({ cat, rev, w }: { cat: TopologyPage; rev: Revision; w: Writer }) {
  const roots = cat.system_root_types;
  const [pick, setPick] = useState(0);
  const r = roots[pick];
  if (roots.length === 0) return <p className="error">No system-root type is loaded, so no structure can be started (see the
    knowledge packages page).</p>;
  return (
    <form className="sub" aria-label="Add the system root" onSubmit={(e) => {
      e.preventDefault();
      if (r) void w.run("System root", (ifMatch) => send("POST", `/revisions/${rev.revision_id}/system-root`,
        { ifMatch, body: { root_type_key: r.key, package_ref: r.package_ref } }));
    }}>
      <h4>1. Add the system root</h4>
      <label className="stack"><span className="small muted">Root type</span>
        <select value={pick} onChange={(e) => setPick(Number(e.target.value))}>
          {roots.map((x, i) => <option key={x.key + x.package_ref} value={i}>{x.key} ({x.package_ref})</option>)}
        </select>
      </label>
      {r?.fixture && <p className="small"><FixtureBadge /> This root type comes from a FIXTURE package.</p>}
      <button type="submit" disabled={w.busy}>Add system root</button>
    </form>
  );
}

function StageForm({ cat, rev, w }: { cat: TopologyPage; rev: Revision; w: Writer }) {
  const [ti, setTi] = useState(0);
  const [slot, setSlot] = useState("");
  const [index, setIndex] = useState("1");
  const [domains, setDomains] = useState<Record<string, string>>({});
  const [options, setOptions] = useState<Record<string, string>>({});
  const t = cat.items[ti];
  if (!t) return <p className="error">No topology is loaded (see the knowledge packages page).</p>;
  const domainText = (k: string, def: string[] | null) => domains[k] ?? (def ? def.join(", ") : "");

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!t) return;
    const configuration: Record<string, unknown> = {};
    for (const d of t.index_domains) {
      const vals = domainText(d.key, d.default_values).split(",").map((s) => s.trim()).filter(Boolean);
      configuration[d.key] = vals;                            // the field is required, so what was shown is what is sent
    }
    for (const o of t.config_options) {
      const v = (options[o.name] ?? "").trim();
      if (v) configuration[o.name] = v;                       // empty: not given (UNKNOWN to applicability)
    }
    const key = newKey();
    void w.run("Stage", (ifMatch) => send("POST", `/revisions/${rev.revision_id}/stages`, { ifMatch, idempotencyKey: key,
      body: { stage_path: `sys/${slot.trim()}[${index.trim()}]`, topology: t.ref, configuration } }))
      .then((r) => { if (r) setSlot(""); });
  }

  return (
    <form className="sub" aria-label="Add a stage" onSubmit={submit}>
      <h4>Add a stage</h4>
      <label className="stack"><span className="small muted">Topology</span>
        <select value={ti} onChange={(e) => { setTi(Number(e.target.value)); setDomains({}); setOptions({}); }}>
          {cat.items.map((x, i) => <option key={x.ref} value={i}>{x.ref} — {x.conversion_function}, {x.family}
            {x.level_count ? `, ${x.level_count}-level` : ""}</option>)}
        </select>
      </label>
      {t.fixture && <p className="small"><FixtureBadge /> From a FIXTURE package ({t.package_ref}).</p>}
      <div className="row">
        <label className="stack"><span className="small muted">Stage name (slot)</span>
          <input required pattern="[A-Za-z][A-Za-z0-9_]*" value={slot} onChange={(e) => setSlot(e.target.value)} placeholder="e.g. inverter" /></label>
        <label className="stack narrow"><span className="small muted">Index</span>
          <input required pattern="[A-Za-z0-9_-]+" value={index} onChange={(e) => setIndex(e.target.value)} /></label>
      </div>
      {t.index_domains.map((d) => (
        <label className="stack" key={d.key}><span className="small muted">{d.key} values (comma separated)
          {d.default_values ? " — package default shown" : " — the package gives no default: enter them"}</span>
          <input required pattern=".*[A-Za-z0-9].*" value={domainText(d.key, d.default_values)}
            onChange={(e) => setDomains({ ...domains, [d.key]: e.target.value })} /></label>
      ))}
      {t.config_options.map((o) => (
        <label className="stack" key={o.name}><span className="small muted">Option {o.name}
          {o.values_named.length ? ` — the package's rules name: ${o.values_named.join(", ")}` : ""}. Leave empty if not decided.</span>
          <input list={`opt-${o.name}`} value={options[o.name] ?? ""} onChange={(e) => setOptions({ ...options, [o.name]: e.target.value })} />
          <datalist id={`opt-${o.name}`}>{o.values_named.map((v) => <option key={v} value={v} />)}</datalist>
        </label>
      ))}
      <button type="submit" disabled={w.busy || !slot.trim()}>Add stage</button>
    </form>
  );
}

function BindForm({ rev, w, elements }: { rev: Revision; w: Writer; elements: Element[] }) {
  const ports = useMemo(() => elements.filter((e) => e.kind === "PORT_INSTANCE" && e.path && STAGE_PORT.test(e.path)), [elements]);
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  if (ports.length < 2) return null;
  const typeOf = (id: string) => ports.find((p) => p.id === id)?.type_key;
  return (
    <form className="sub" aria-label="Bind two ports" onSubmit={(e) => {
      e.preventDefault();
      void w.run("Binding", (ifMatch) => send("POST", `/revisions/${rev.revision_id}/port-bindings`, { ifMatch, body: { port_a: a, port_b: b } }))
        .then((r) => { if (r) { setA(""); setB(""); } });
    }}>
      <h4>Connect two stage ports</h4>
      <div className="row">
        {[["First port", a, setA], ["Second port", b, setB]].map(([label, val, set]) => (
          <label className="stack" key={label as string}><span className="small muted">{label as string}</span>
            <select required value={val as string} onChange={(e) => (set as (v: string) => void)(e.target.value)}>
              <option value="">choose…</option>
              {ports.map((p) => <option key={p.id} value={p.id as string}>{p.path} ({p.type_key})</option>)}
            </select>
          </label>
        ))}
      </div>
      {a && b && typeOf(a) !== typeOf(b) && <p className="small muted">The port types differ; the API decides whether they are
        compatible.</p>}
      <button type="submit" disabled={w.busy || !a || !b || a === b}>Connect</button>
    </form>
  );
}

/** Objects as a tree by path; each object's ports under it; nets listed per owner. */
export function Tree({ elements, loading }: { elements: Element[]; loading: boolean }) {
  if (loading) return <p className="muted">Loading the structure…</p>;
  const objects = elements.filter((e) => e.kind === "DESIGN_OBJECT").sort((x, y) => (x.path ?? "").localeCompare(y.path ?? ""));
  if (objects.length === 0) return <p className="muted">No structure yet.</p>;
  const ports = elements.filter((e) => e.kind === "PORT_INSTANCE");
  const nets = elements.filter((e) => e.kind === "NET_INSTANCE");
  const live = nets.filter((n) => !n.merged_into);
  const depth = (p: string) => p.split("/").length - 1;
  return (
    <div className="tree">
      <p className="small muted">{objects.length} objects, {ports.length} ports, {live.length} nets
        {nets.length > live.length ? ` (+${nets.length - live.length} merged by bindings)` : ""}</p>
      <ul>
        {objects.map((o) => {
          const own = ports.filter((p) => p.path?.startsWith(o.path + ":"));
          const ownNets = live.filter((n) => n.path?.startsWith(o.path + "#"));
          return (
            <li key={o.id} className={"d" + Math.min(depth(o.path ?? ""), 8)}>
              <code>{o.path}</code> <span className="small muted">{o.type_key}{o.topology ? ` · ${o.topology}` : ""}</span>
              {(own.length > 0 || ownNets.length > 0) && (
                <div className="small">
                  {own.map((p) => <span key={p.id} className="chip" title={p.type_key ?? ""}>{p.path?.split(":")[1]}</span>)}
                  {ownNets.map((n) => <span key={n.id} className="chip net" title={n.type_key ?? ""}>{n.path?.split("#")[1]}</span>)}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
