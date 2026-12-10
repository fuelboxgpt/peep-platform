import { useMemo, useState } from "react";
import { ApiError, getAll, get, newKey, send, type Element, type Finding, type NotConnected, type Revision, type Sent, type StageRecord, type Topology,
  type TopologyPage } from "../api";
import { ErrorBox, FixtureBadge, useLoad, type Loaded } from "../common";
import { Refusal } from "./s2";
import type { Writer } from "./writer";

const STAGE_PORT = /^sys\/[A-Za-z][A-Za-z0-9_]*\[[A-Za-z0-9_-]+\]:[A-Za-z][A-Za-z0-9_]*$/;   // a stage's own boundary port

/** Builds and shows the design structure: system root, stages from the loaded topologies, port bindings, structure check. */
export function Structure({ rev, w, version, elements }: { rev: Revision; w: Writer; version: number; elements?: Loaded<Element[]> }) {
  // the page may give the element list it already read, so that it is read once for all panels (PR-UI01B-021)
  const own = useLoad(() => (elements ? Promise.resolve([] as Element[]) : getAll<Element>(`/revisions/${rev.revision_id}/elements`)),
    `els:${rev.revision_id}:${version}:${elements ? "shared" : "own"}`);
  const els = elements ?? own;
  const cat = useLoad(loadCatalogue, "topologies");
  const stages = useLoad(() => getAll<StageRecord>(`/revisions/${rev.revision_id}/stages`), `stages:${rev.revision_id}:${version}`);
  // a check result belongs to the version it produced; any later edit makes it stale, so it is no longer shown
  const [checked, setChecked] = useState<{ findings: Finding[]; version: number } | null>(null);
  const findings = checked && checked.version === version ? checked.findings : null;
  const declared = useLoad(() => get<NotConnected[]>(`/revisions/${rev.revision_id}/not-connected`), `nc:${rev.revision_id}:${version}`);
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
      {hasRoot && <NotConnectedPart rev={rev} w={w} editable={editable} declared={declared} findings={findings} />}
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

/** Each recorded stage instantiation (N-122). A stage that was not built (an option was undecided) is shown as such,
 *  with no numbers: counts of a structure that does not exist are absent, not 0 (PR-UI01B-013). */
function StageCounts({ stages }: { stages: StageRecord[] }) {
  return (
    <div className="hscroll"><table className="list counts" aria-label="Stage counts">
      <caption className="small muted">Stages as recorded when they were added</caption>
      <thead><tr><th>Stage</th><th>Topology</th><th>Result</th>{COUNT_LABELS.map(([, l]) => <th key={l} className="num">{l}</th>)}</tr></thead>
      <tbody>
        {stages.map((st, i) => {
          const built = st.outcome === "INSTANTIATED" && st.counts;
          return (
            <tr key={`${st.stage_path}:${st.outcome}:${i}`} className={built ? "" : "not-built"}>
              <td><code>{st.stage_path}</code></td><td className="small">{st.topology_revision}</td>
              <td className="small">{built ? "built" : "not built"}
                {!built && st.findings.length > 0 && <div className="small">{st.findings.map((f) => f.code).join(", ")}</div>}</td>
              {COUNT_LABELS.map(([k]) => <td key={k} className="num" data-count={built ? k : undefined}>
                {built ? (st.counts as Record<string, number>)[k] ?? "—" : "—"}</td>)}
            </tr>
          );
        })}
      </tbody>
    </table></div>
  );
}

/** Terminals declared "not connected" (S1 I-8; AIB §6.2): the list PEEP holds, and in draft the form to declare more.
 *  A required terminal that is in no net keeps the assessment INCOMPLETE (finding CV-02) until it is connected or
 *  declared here with a reason. The reason is the engineer's statement and is never filled in by the page. The
 *  terminals offered are the CV-02 findings of the structure check shown above that have no declaration yet. */
/** PEEP's limit for the reason of a declaration (UI02-N-21, PROPOSED). */
export const REASON_MAX = 2000;

export function NotConnectedPart({ rev, w, editable, declared, findings }: { rev: Revision; w: Writer; editable: boolean;
  declared: Loaded<NotConnected[]>; findings: Finding[] | null }) {
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [other, setOther] = useState("");
  const [reason, setReason] = useState("");
  const [refused, setRefused] = useState<{ error: Error; at: string; done: string[] } | null>(null);
  const have = useMemo(() => new Set((declared.data ?? []).map((d) => d.terminal_path)), [declared.data]);
  const open = useMemo(() => Array.from(new Set((findings ?? []).filter((f) => f.code === "CV-02" && f.element_path && !have.has(f.element_path))
    .map((f) => f.element_path as string))).sort(), [findings, have]);
  const chosen = [...open.filter((t) => picked.has(t)), ...(other.trim() ? [other.trim()] : [])];
  const toggle = (t: string, on: boolean) => setPicked((p) => { const n = new Set(p); if (on) n.add(t); else n.delete(t); return n; });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setRefused(null);
    const why = reason.trim().slice(0, REASON_MAX);
    if (chosen.length === 0 || !why) return;
    const done: string[] = [];
    await w.run(chosen.length === 1 ? "Not-connected declaration" : `${chosen.length} not-connected declarations`, async (ifMatch) => {
      let tag: string | null = ifMatch;                    // each declaration is an edit: the next one carries the new version
      for (const t of chosen) {
        try {
          const r: Sent<NotConnected> = await send<NotConnected>("POST", `/revisions/${rev.revision_id}/not-connected`,
            { ifMatch: tag, body: { terminal_path: t, reason: why } });
          tag = r.etag;
          done.push(t);
        } catch (err) {
          if (err instanceof ApiError && err.code === "REVISION_CONFLICT") throw err;       // the page's conflict message and reload
          setRefused({ error: err as Error, at: t, done: [...done] });
          // PEEP's refusal is shown here, next to the form, with what was declared before it; no "done" banner for a
          // batch that was not done (PR-UI02-015). The writer reloads anyway, so the declared ones are listed
          return undefined;
        }
      }
      setPicked(new Set());
      setOther("");
      setReason("");
      return done;
    });
  }

  return (
    <div className="sub" id="not-connected">
      <h4>Terminals declared "not connected"</h4>
      <p className="small muted">A required terminal that is in no net keeps the assessment INCOMPLETE (structure check finding CV-02)
        until it is connected or declared "not connected" here, with the reason. PEEP has no route yet to withdraw a declaration.</p>
      <ErrorBox error={declared.error} />
      {declared.data && declared.data.length === 0 && <p className="muted small">None declared.</p>}
      {declared.data && declared.data.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Terminals declared not connected">
          <thead><tr><th>Terminal</th><th>Reason given</th></tr></thead>
          <tbody>{declared.data.map((d) => <tr key={d.id}><td><code>{d.terminal_path}</code></td><td className="small">{d.reason}</td></tr>)}</tbody>
        </table></div>
      )}
      {editable && (
        <form aria-label="Declare terminals not connected" onSubmit={submit}>
          {findings === null && <p className="small muted">Run "Check the structure" above to list the required terminals that are in no net.</p>}
          {findings !== null && open.length === 0 && <p className="small muted">The structure check above lists no unconnected required
            terminal without a declaration.</p>}
          {open.length > 0 && (
            <fieldset className="checks">
              <legend className="small muted">Unconnected required terminals from the structure check ({open.length})</legend>
              <div className="actions">
                <button type="button" className="link" onClick={() => setPicked(new Set(open))}>Select all</button>
                <button type="button" className="link" onClick={() => setPicked(new Set())}>Select none</button>
              </div>
              {open.map((t) => (
                <label className="check" key={t}><input type="checkbox" checked={picked.has(t)} onChange={(e) => toggle(t, e.target.checked)} />
                  <span className="mono">{t}</span></label>
              ))}
            </fieldset>
          )}
          <label className="stack"><span className="small muted">Another terminal, by its path (optional)</span>
            <input value={other} onChange={(e) => setOther(e.target.value)} placeholder="e.g. sys/inverter[1]/leg[A]/S_hi.TH_CASE" /></label>
          <label className="stack"><span className="small muted">Reason: why {chosen.length > 1 ? "these terminals are" : "the terminal is"} left
            unconnected (required; stored with each declaration)</span>
            <input value={reason} maxLength={REASON_MAX} onChange={(e) => setReason(e.target.value)} /></label>
          <button type="submit" disabled={w.busy || chosen.length === 0 || !reason.trim()}>
            {chosen.length > 1 ? `Declare ${chosen.length} terminals not connected` : "Declare not connected"}</button>
          {chosen.length > 0 && !reason.trim() && <span className="small muted"> Give the reason first.</span>}
        </form>
      )}
      {refused && (
        <>
          <Refusal error={refused.error} what={`Terminal ${refused.at} was not declared.`} />
          <p className="small">{refused.done.length === 0 ? "Nothing was declared."
            : `Declared before the refusal (${refused.done.length}): ${refused.done.join(", ")}. The terminals after it were not sent.`}</p>
        </>
      )}
    </div>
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

/** Objects as a collapsible tree by path; each object's ports and nets as chips under it. */
export function Tree({ elements, loading }: { elements: Element[]; loading: boolean }) {
  if (loading) return <p className="muted">Loading the structure…</p>;
  const objects = elements.filter((e) => e.kind === "DESIGN_OBJECT" && e.path).sort((x, y) => (x.path as string).localeCompare(y.path as string));
  if (objects.length === 0) return <p className="muted">No structure yet. Start by adding the system root.</p>;
  const ports = elements.filter((e) => e.kind === "PORT_INSTANCE");
  const nets = elements.filter((e) => e.kind === "NET_INSTANCE");
  const live = nets.filter((n) => !n.merged_into);
  const paths = new Set(objects.map((o) => o.path as string));
  const parentOf = (p: string) => { const i = p.lastIndexOf("/"); return i > 0 ? p.slice(0, i) : null; };
  const kids = new Map<string, Element[]>();
  for (const o of objects) {
    const par = parentOf(o.path as string);
    const key = par && paths.has(par) ? par : "";
    kids.set(key, [...(kids.get(key) ?? []), o]);
  }
  const node = (o: Element, depth: number): React.ReactNode => {
    const path = o.path as string;
    const byPath = (a: Element, b: Element) => (a.path ?? "").localeCompare(b.path ?? "");
    const own = ports.filter((p) => p.path?.startsWith(path + ":")).sort(byPath);
    const ownNets = live.filter((n) => n.path?.startsWith(path + "#")).sort(byPath);
    const children = kids.get(path) ?? [];
    const head = (<><code>{path.split("/").pop()}</code><span className="type">{o.type_key}{o.topology ? `, ${o.topology}` : ""}</span></>);
    const chips = (own.length > 0 || ownNets.length > 0) && (
      <div className="chips">
        {own.map((p) => <span key={p.id} className="chip" title={`${p.path} (${p.type_key})`}>{p.path?.split(":")[1]}</span>)}
        {ownNets.map((n) => <span key={n.id} className="chip net" title={`${n.path} (${n.type_key})`}>{n.path?.split("#")[1]}</span>)}
      </div>
    );
    if (children.length === 0) return <div key={o.id} className="leaf" title={path}>{head}{chips}</div>;
    return (
      <details key={o.id} open={depth < 2} title={path}>
        <summary>{head}</summary>
        {chips}
        {children.map((c) => node(c, depth + 1))}
      </details>
    );
  };
  return (
    <div className="tree" aria-label="Structure tree">
      <p className="small muted">{objects.length} objects, {ports.length} ports, {live.length} nets
        {nets.length > live.length ? ` (+${nets.length - live.length} merged by bindings)` : ""}. Solid chips are ports, dashed
        chips are nets.</p>
      {(kids.get("") ?? []).map((o) => node(o, 0))}
    </div>
  );
}
