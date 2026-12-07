import { get, type Product, type Revision, type Variant } from "../api";
import { Crumbs, ErrorBox, FixtureBadge, StateBadge, useLoad, Value, when } from "../common";
import { Lifecycle } from "../design/Lifecycle";
import { Lockfile } from "../design/Lockfile";
import { Parameters } from "../design/Parameters";
import { Structure } from "../design/Structure";
import { useWriter } from "../design/writer";
import { href } from "../route";

export function RevisionPage({ id }: { id: string }) {
  const rev = useLoad(() => get<Revision>(`/revisions/${id}`), "revision:" + id);
  const vid = rev.data?.variant_id;
  const variant = useLoad(() => (vid ? get<Variant>(`/variants/${vid}`) : Promise.resolve(null)), "variant-of:" + (vid ?? ""));
  const pid = variant.data?.product_id;
  const product = useLoad(() => (pid ? get<Product>(`/products/${pid}`) : Promise.resolve(null)), "product-of:" + (pid ?? ""));
  const r = rev.data;
  const w = useWriter(r?.etag ?? null, rev.reload);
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
          <h1>Design {r.revision_id.slice(0, 8)} <StateBadge state={r.state} /> {r.fixture && <FixtureBadge />}</h1>
          {r.fixture && (
            <div className="banner fixture" role="note">
              This design is built on knowledge packages that contain <strong>FIXTURE</strong> test data. Its results are
              for trying PEEP out, not for real design decisions.
            </div>
          )}
          <div className="grid">
            <div className="card">
              <h3>Revision</h3>
              <dl>
                <dt>State</dt><dd>{r.state}{r.freeze_class ? ` (${r.freeze_class})` : ""}</dd>
                <dt>Version</dt><dd>{r.version} <span className="muted small">changes with every edit; protects against two tabs overwriting each other</span></dd>
                <dt>Created</dt><dd>{when(r.created_at)}</dd>
                <dt>Started from</dt><dd>{r.parent_revision_id ? <a href={href.revision(r.parent_revision_id)}>{r.parent_revision_id.slice(0, 8)}</a> : "nothing (new design)"}</dd>
                {r.frozen_at && <><dt>Frozen</dt><dd>{when(r.frozen_at)}</dd></>}
                {r.rejected_at && <><dt>Rejected</dt><dd>{when(r.rejected_at)}</dd></>}
                <dt>Content hash</dt><dd className="mono">{r.state === "FROZEN" || r.state === "SUPERSEDED" ? <Value v={r.content_hash} /> : <span className="muted">set at freeze</span>}</dd>
                <dt>Lockfile hash</dt><dd className="mono">{r.state === "FROZEN" || r.state === "SUPERSEDED" ? <Value v={r.lockfile_hash} /> : <span className="muted">set at freeze</span>}</dd>
              </dl>
            </div>
            <div className="card">
              <h3>Knowledge packages used</h3>
              {r.packages.length === 0 ? (
                <p className="muted">None yet. Packages are pinned when the structure is built.</p>
              ) : (
                <table className="list">
                  <thead><tr><th>Package</th><th>Version</th><th>Label</th></tr></thead>
                  <tbody>
                    {r.packages.map((p) => (
                      <tr key={p.package_id + "@" + p.version}>
                        <td>{p.package_id}</td><td>{p.version}</td>
                        <td>{p.fixture && <FixtureBadge />} <span className="small">{p.label}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
          {w.notice && <div className="banner note" role="status">{w.notice}</div>}
          <ErrorBox error={w.error} />
          {r.state === "IN_REVIEW" && <div className="banner note" role="note">In review: the design cannot change. Freeze it, or
            return it to draft to make changes.</div>}
          <Structure rev={r} w={w} version={r.version} />
          <Parameters rev={r} w={w} version={r.version} />
          <Lifecycle rev={r} w={w} />
          <Lockfile rev={r} />
          <button className="secondary" onClick={rev.reload}>Reload</button>
        </>
      )}
    </section>
  );
}
