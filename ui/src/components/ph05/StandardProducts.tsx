// PH-05 (WT-3): the work products the loaded standard packages name (GET /standards, WT-2). Everything shown is the
// package's own content; the page adds no clause, name or value. The locked contract gives each standard work product
// an ASPICE process group but no V-model stage, so the list is grouped by standard, not placed on the stages.
import { ph05, type Standard } from "../../api";
import { useLoad, Value } from "../../common";
import { Refusal } from "./shared";

export function StandardProducts() {
  const standards = useLoad(() => ph05.standards(), "ph05-standards");
  if (standards.loading && !standards.data) return <p className="muted">Loading…</p>;
  if (standards.error) return <Refusal error={standards.error} />;
  const list = standards.data ?? [];
  if (list.length === 0) return <p className="muted">No standard package is loaded, so no required work products can be listed.</p>;
  return <>{list.map((s) => <One key={s.package_id + "@" + s.version} s={s} />)}</>;
}

function One({ s }: { s: Standard }) {
  return (
    <details className="record" open>
      <summary><strong>{s.title}</strong> <span className="muted small">{s.edition} · package <span className="mono">
        {s.package_id}@{s.version}</span></span></summary>
      {s.work_products.length === 0 ? <p className="muted small">This package names no work products.</p> : (
        <div className="hscroll"><table className="list compact" aria-label={"Work products of " + s.title}>
          <thead><tr><th>Work product</th><th>Name</th><th>Clauses</th><th>Process group</th></tr></thead>
          <tbody>
            {s.work_products.map((w) => (
              <tr key={w.work_product_id}>
                <td className="mono">{w.work_product_id}</td>
                <td>{w.name}</td>
                <td className="small">{w.clause_refs.length > 0 ? w.clause_refs.join(", ") : <Value v={null} />}</td>
                <td>{w.process_group ?? <span className="muted small">not stated</span>}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </details>
  );
}
