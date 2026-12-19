import { useState } from "react";
import { get, getAll, send, type Product, type Revision, type Variant } from "../api";
import { Crumbs, ErrorBox, FixtureBadge, StateBadge, useLoad, when } from "../common";
import { ModeSwitcher } from "../components/ph05/ModeSwitcher";
import { ModeBadge } from "../components/ph05/shared";
import { href } from "../route";

export function VariantPage({ id }: { id: string }) {
  const variant = useLoad(() => get<Variant>(`/variants/${id}`), "variant:" + id);
  const pid = variant.data?.product_id;
  const product = useLoad(() => (pid ? get<Product>(`/products/${pid}`) : Promise.resolve(null)), "product-of:" + (pid ?? ""));
  const revisions = useLoad(() => getAll<Revision>(`/variants/${id}/revisions`), "revisions:" + id);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  const hasDraft = revisions.data?.some((r) => r.state === "DRAFT") ?? false;
  const frozen = revisions.data?.filter((r) => r.state === "FROZEN") ?? [];

  async function startDraft(parent: string | null) {
    setBusy(true);
    setError(null);
    try {
      const r = await send<{ revision_id: string }>("POST", `/variants/${id}/revisions`,
        { body: parent ? { parent_revision_id: parent } : {} });
      window.location.hash = href.revision(r.body.revision_id);
    } catch (e) {
      setError(e as Error);
      revisions.reload();
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <Crumbs>
        <a href={href.projects()}>Projects</a>
        {product.data && <a href={href.project(product.data.project_id)}>Project</a>}
        {product.data && <a href={href.product(product.data.product_id)}>{product.data.product_code}</a>}
      </Crumbs>
      <ErrorBox error={variant.error} />
      {variant.data && <h1>Variant {variant.data.variant_code}{" "}
        <ModeBadge profile={variant.data.compliance_profile} asil={variant.data.asil_level} /></h1>}
      {/* PH-05 (WT-3): Mode A / Mode B switcher with the ASIL level (ADR-089 §4, ADR-090) */}
      {variant.data && <ModeSwitcher key={variant.data.variant_id} variant={variant.data} onChanged={variant.reload} />}
      <h2>Designs</h2>
      <p className="muted small">Each design is a revision of this variant. Only one draft can be open at a time; a frozen design
        can be the starting point of the next one.</p>
      <ErrorBox error={revisions.error} />
      {revisions.data && revisions.data.length === 0 && <p className="muted">No designs yet.</p>}
      {revisions.data && revisions.data.length > 0 && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Design</th><th>State</th><th>Version</th><th>Created</th><th>Data</th><th>V-model</th></tr></thead>
          <tbody>
            {revisions.data.map((r) => (
              <tr key={r.revision_id}>
                <td><a href={href.revision(r.revision_id)}>{r.revision_id.slice(0, 8)}</a></td>
                <td><StateBadge state={r.state} />{r.freeze_class && <span className="muted small"> {r.freeze_class}</span>}</td>
                <td className="num">{r.version}</td>
                <td>{when(r.created_at)}</td>
                <td>
                  {r.packages.length === 0 ? <span className="muted small">no packages pinned yet</span>
                    : <span className="small">{r.packages.length} package{r.packages.length === 1 ? "" : "s"}</span>}
                  {r.fixture && <> <FixtureBadge /></>}
                </td>
                <td className="small">
                  <a href={href.vmodel(r.revision_id)}>Stage board</a> · <a href={href.reviews(r.revision_id)}>Reviews</a> · <a href={href.schematic(r.revision_id)}>Electrical design</a> · <a href={href.bom(r.revision_id)}>BOM</a>
                </td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
      {variant.data && revisions.data && (
        <div className="card actions">
          {hasDraft ? (
            <p className="muted">A draft is open; finish or reject it before starting another.</p>
          ) : (
            <>
              <button disabled={busy} onClick={() => startDraft(null)}>Start a new design</button>
              {frozen.map((f) => (
                <button key={f.revision_id} className="secondary" disabled={busy} onClick={() => startDraft(f.revision_id)}>
                  New design from {f.revision_id.slice(0, 8)}
                </button>
              ))}
            </>
          )}
          <ErrorBox error={error} />
        </div>
      )}
    </section>
  );
}
