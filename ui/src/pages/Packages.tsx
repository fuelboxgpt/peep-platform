import { get, type PackagePage } from "../api";
import { ErrorBox, FixtureBadge, useLoad, when } from "../common";
import { shortLabel } from "./Revision";

export function PackagesPage() {
  const page = useLoad(() => get<PackagePage>("/packages?limit=200"), "packages");
  return (
    <section>
      <h1>Knowledge packages</h1>
      <p className="muted small">The topology, parameter and vocabulary packages this install can use. Packages marked FIXTURE hold
        test data, not manufacturer or standard values.</p>
      <ErrorBox error={page.error} />
      {page.data && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Package</th><th>Version</th><th>Type</th><th>Scope</th><th>Label</th><th>Published</th></tr></thead>
          <tbody>
            {page.data.items.map((p) => (
              <tr key={p.package_version_id}>
                <td className="mono">{p.package_id}</td><td>{p.version}</td><td>{p.package_type}</td><td>{p.scope}</td>
                <td>{p.fixture && <FixtureBadge />} <span className="small label-short" title={p.label}>{shortLabel(p.label)}</span></td><td>{when(p.published_at)}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
      {page.data?.next_cursor && <p className="muted small">More than 200 packages: only the first 200 are shown.</p>}
    </section>
  );
}
