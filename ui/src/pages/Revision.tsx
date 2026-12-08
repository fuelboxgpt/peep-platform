import { useState } from "react";
import { get, type Product, type Revision, type Variant } from "../api";
import { Crumbs, ErrorBox, FixtureBadge, StateBadge, useLoad, Value, when } from "../common";
import { Lifecycle } from "../design/Lifecycle";
import { Lockfile } from "../design/Lockfile";
import { Replay } from "../design/Replay";
import { Parameters } from "../design/Parameters";
import { Structure } from "../design/Structure";
import { useWriter } from "../design/writer";
import { href } from "../route";

type Tab = "structure" | "parameters" | "review" | "lockfile";
const TABS: [Tab, string][] = [["structure", "Structure"], ["parameters", "Parameters"], ["review", "Review and freeze"], ["lockfile", "Lockfile"]];

/** First sentence of a package label, for one-line display (the full label is the tooltip). */
export function shortLabel(label: string): string {
  // a full sentence if the first one is short; otherwise the label cut at a word with "…". Never a fragment ending
  // in ":" or ";", which can read as a statement of its own (PR-UI01B-017)
  const m = /^(.{12,90}?\.)(\s|$)/.exec(label);
  if (m && m[1]) return m[1];
  if (label.length <= 90) return label;
  const cut = label.slice(0, 88);
  return cut.slice(0, Math.max(cut.lastIndexOf(" "), 40)).replace(/[\s,;:–-]+$/, "") + " …";
}

export function RevisionPage({ id }: { id: string }) {
  const rev = useLoad(() => get<Revision>(`/revisions/${id}`), "revision:" + id);
  const vid = rev.data?.variant_id;
  const variant = useLoad(() => (vid ? get<Variant>(`/variants/${vid}`) : Promise.resolve(null)), "variant-of:" + (vid ?? ""));
  const pid = variant.data?.product_id;
  const product = useLoad(() => (pid ? get<Product>(`/products/${pid}`) : Promise.resolve(null)), "product-of:" + (pid ?? ""));
  const r = rev.data;
  const w = useWriter(r?.etag ?? null, rev.reload);
  const [tab, setTab] = useState<Tab>("structure");
  return (
    <section>
      <Crumbs>
        <a href={href.projects()}>Projects</a>
        {product.data && <a href={href.project(product.data.project_id)}>Project</a>}
        {product.data && <a href={href.product(product.data.product_id)}>{product.data.product_code}</a>}
        {variant.data && <a href={href.variant(variant.data.variant_id)}>Variant {variant.data.variant_code}</a>}
      </Crumbs>
      <ErrorBox error={rev.error} />
      {r && (
        <>
          <div className="titleblock" role="group" aria-label="Design">
            <div><span className="tb-label">Design</span>
              <h1 className="tb-value tb-name">{product.data?.product_code ?? ""} {variant.data ? variant.data.variant_code : ""}
                <span className="mono muted small"> {r.revision_id.slice(0, 8)}</span></h1></div>
            <div><span className="tb-label">State</span><span className="tb-value"><StateBadge state={r.state} />
              {r.freeze_class && <span className="small"> {r.freeze_class}</span>}</span></div>
            <div><span className="tb-label">Version</span><span className="tb-value" title="Changes with every edit; protects against two tabs overwriting each other">{r.version}</span></div>
            <div><span className="tb-label">Started from</span>{r.parent_revision_id
              ? <span className="tb-value mono"><a href={href.revision(r.parent_revision_id)}>{r.parent_revision_id.slice(0, 8)}</a></span>
              : <span className="tb-value plain">new design</span>}</div>
            <div><span className="tb-label">Data</span><span className="tb-value">{r.fixture ? <FixtureBadge />
              : r.packages.length ? `${r.packages.length} packages` : <span className="muted">none pinned</span>}</span></div>
          </div>
          {r.fixture && (
            <div className="banner fixture" role="note">
              Built on knowledge packages that contain FIXTURE test data. Results are for trying PEEP out, not for real design
              decisions.
            </div>
          )}
          {r.state === "IN_REVIEW" && <div className="banner note" role="note">In review: the design cannot change. Freeze it, or
            return it to draft to make changes.</div>}
          {w.notice && <div className="banner note" role="status">{w.notice}</div>}
          <ErrorBox error={w.error} />
          <div className="tabbar">
            <div className="tabs" role="tablist" aria-label="Design steps" onKeyDown={(e) => {
              const i = TABS.findIndex(([k]) => k === tab);
              const next = e.key === "ArrowRight" ? (i + 1) % TABS.length : e.key === "ArrowLeft" ? (i + TABS.length - 1) % TABS.length
                : e.key === "Home" ? 0 : e.key === "End" ? TABS.length - 1 : -1;
              if (next < 0) return;
              e.preventDefault();
              const k = (TABS[next] as [Tab, string])[0];
              setTab(k);
              document.getElementById(`tab-${k}`)?.focus();
            }}>
              {TABS.map(([k, label], i) => (
                <button key={k} id={`tab-${k}`} role="tab" aria-selected={tab === k} aria-controls={`panel-${k}`}
                  tabIndex={tab === k ? 0 : -1} onClick={() => setTab(k)}>
                  <span className="n">{i + 1}</span>{label}
                </button>
              ))}
            </div>
            <button className="secondary tab-reload" onClick={rev.reload} title="Read the latest version of this design">Reload</button>
          </div>
          {/* panels stay mounted (hidden when not selected) so typed input and shown results survive a tab switch */}
          <div role="tabpanel" id="panel-structure" aria-labelledby="tab-structure" hidden={tab !== "structure"}>
            <Structure rev={r} w={w} version={r.version} />
          </div>
          <div role="tabpanel" id="panel-parameters" aria-labelledby="tab-parameters" hidden={tab !== "parameters"}>
            <Parameters rev={r} w={w} version={r.version} />
          </div>
          <div role="tabpanel" id="panel-review" aria-labelledby="tab-review" hidden={tab !== "review"}>
            {(
              <>
                <Lifecycle rev={r} w={w} />
                <Replay rev={r} />
                <div className="card">
                  <h3>Revision record</h3>
                  <dl>
                    <dt>Created</dt><dd>{when(r.created_at)}</dd>
                    {r.frozen_at && <><dt>Frozen</dt><dd>{when(r.frozen_at)}</dd></>}
                    {r.rejected_at && <><dt>Rejected</dt><dd>{when(r.rejected_at)}</dd></>}
                    <dt>Content hash</dt><dd className="mono">{r.state === "FROZEN" || r.state === "SUPERSEDED" ? <Value v={r.content_hash} /> : <span className="muted">set at freeze</span>}</dd>
                    <dt>Lockfile hash</dt><dd className="mono">{r.state === "FROZEN" || r.state === "SUPERSEDED" ? <Value v={r.lockfile_hash} /> : <span className="muted">set at freeze</span>}</dd>
                  </dl>
                </div>
              </>
            )}
          </div>
          <div role="tabpanel" id="panel-lockfile" aria-labelledby="tab-lockfile" hidden={tab !== "lockfile"}>
            {(
              <>
                <Lockfile rev={r} />
                <div className="card">
                  <h3>Knowledge packages used</h3>
                  {r.packages.length === 0 ? <p className="muted">None yet. Packages are pinned when the structure is built.</p> : (
                    <div className="hscroll"><table className="list">
                      <thead><tr><th>Package</th><th>Version</th><th>Label</th></tr></thead>
                      <tbody>
                        {r.packages.map((p) => (
                          <tr key={p.package_id + "@" + p.version}>
                            <td className="mono">{p.package_id}</td><td>{p.version}</td>
                            <td>{p.fixture && <FixtureBadge />} <span className="small label-short" title={p.label}>{shortLabel(p.label)}</span></td>
                          </tr>
                        ))}
                      </tbody>
                    </table></div>
                  )}
                </div>
              </>
            )}
          </div>
        </>
      )}
    </section>
  );
}
