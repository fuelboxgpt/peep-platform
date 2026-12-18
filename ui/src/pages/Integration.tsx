// S6-INTEG (owner answer A-68): read-only page of the integration gateway — tools on this PC with their licence
// status as observed (OD-006), the import operations, and every upload with its Q.5 outcome. No actions here.
import { get, getAll, type ToolList, type Upload } from "../api";
import { ErrorBox, FixtureBadge, useLoad, when } from "../common";

const SCAN_TEXT: Record<Upload["scan_status"], string> = {
  SCAN_NOT_CONFIGURED: "Not scanned (no scanner configured)",
  NOT_RUN: "Not run (refused before the scan)",
  CLEAN: "Clean",
  INFECTED: "Threat found",
};

export function IntegrationPage() {
  const tools = useLoad(() => get<ToolList>("/tools"), "tools");
  const uploads = useLoad(() => getAll<Upload>("/uploads"), "uploads");
  return (
    <section>
      <h1>Tools and uploads</h1>
      <p className="muted small">External tools found on this PC, and every file brought in through the safe file path
        (type by content, archive limits, sandboxed reading, schema check). Read only.</p>
      <h2>Tools</h2>
      <ErrorBox error={tools.error} />
      {tools.data && tools.data.items.length === 0 && <p className="muted">No tools recorded yet.</p>}
      {tools.data && tools.data.items.length > 0 && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Tool</th><th>Installed</th><th>Licence (observed)</th><th>Adapters and operations</th></tr></thead>
          <tbody>
            {tools.data.items.map((t) => (
              <tr key={t.id}>
                <td>{t.fixture && <FixtureBadge />} {t.name} <span className="mono small">{t.key}</span></td>
                <td>{t.install_status === "AVAILABLE" ? t.installed_version : "Not found"}</td>
                <td title={t.licence_observed_at ? "observed " + when(t.licence_observed_at) : "never observed"}>
                  {t.licence_status} <span className="muted small">({t.licence_model})</span></td>
                <td>{t.adapters.map((a) => (
                  <div key={a.id} className="small"><span className="mono">{a.adapter_key}@{a.version}</span> for {t.key} {a.tool_version_range}:
                    {" "}{Object.keys(a.operations).join(", ")}</div>))}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
      {tools.data && (
        <p className="muted small">Accepted file kinds: {tools.data.operations.map((o) => o.name).join(", ")}.</p>
      )}
      <h2>Uploads</h2>
      <ErrorBox error={uploads.error} />
      {uploads.data && uploads.data.length === 0 && <p className="muted">No uploads yet.</p>}
      {uploads.data && uploads.data.length > 0 && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>File</th><th>Kind</th><th>Content</th><th>Outcome</th><th>Malware scan</th><th>SHA-256</th><th>When</th></tr></thead>
          <tbody>
            {uploads.data.map((u) => (
              <tr key={u.id}>
                <td>{u.filename}</td><td className="mono small">{u.operation}</td><td>{u.detected_type}</td>
                <td>{u.status === "ACCEPTED" ? "Accepted" : <span title={u.reason ?? ""}>Refused: {u.reason_code}</span>}</td>
                <td>{SCAN_TEXT[u.scan_status]}{u.scan_engine ? ` (${u.scan_engine})` : ""}</td>
                <td className="mono small" title={u.sha256}>{u.sha256.slice(0, 12)}…</td><td>{when(u.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}
