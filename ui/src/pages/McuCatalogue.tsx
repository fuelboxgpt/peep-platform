// S7-CAT (MOD-10): read-only page of the MCU catalogue and the toolchains (owner answer A-68). A device is read at one
// silicon revision (its errata only); a value the catalogue does not know is shown as UNKNOWN, never guessed; FIXTURE
// rows are marked as such.
import { useState } from "react";
import { s7cat, type McuDevice, type McuFact } from "../api";
import { ErrorBox, FixtureBadge, settled, useLoad, Value } from "../common";

function fact(f: McuFact | undefined) {
  if (!f || f.unknown) return <span className="unknown">UNKNOWN</span>;
  return <>{String(f.value)}{f.prov?.label === "FIXTURE" && <> <FixtureBadge /></>}</>;
}

export function McuCataloguePage() {
  const devices = settled(useLoad(() => s7cat.devices(), "mcu"), "mcu");
  const [chosen, setChosen] = useState<{ d: McuDevice; revision: string } | null>(null);
  return (
    <section>
      <h1>MCU catalogue</h1>
      <p className="muted small">Devices by family, with silicon revisions and their errata, and the registered toolchains.
        Rows marked FIXTURE are test data, not manufacturer data. Read only.</p>
      <ErrorBox error={devices.error} />
      {devices.loading && !devices.data && <p className="muted">Loading…</p>}
      {devices.data && devices.data.length === 0 && <p className="muted">No MCU catalogue is loaded.</p>}
      {devices.data && devices.data.length > 0 && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Family</th><th>Device</th><th>Part number</th><th>Catalogue</th><th>Silicon revisions</th></tr></thead>
          <tbody>{devices.data.map((d) => (
            <tr key={d.package_id + d.version + d.device_key}>
              <td><Value v={d.vendor} /> <Value v={d.family_name} /> {d.fixture && <FixtureBadge />}</td>
              <td className="mono small">{d.device_key}</td>
              <td className="mono small"><Value v={d.part_number} /></td>
              <td className="mono small">{d.package_id}@{d.version}</td>
              <td>{d.silicon_revisions.map((r) => (
                <button key={r} className="link" aria-pressed={chosen?.d === d && chosen.revision === r}
                  onClick={() => setChosen({ d, revision: r })}>{r}</button>
              ))}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      {chosen && <DeviceView key={chosen.d.package_id + chosen.d.version + chosen.d.device_key + chosen.revision}
        d={chosen.d} revision={chosen.revision} />}
      <ToolchainList />
    </section>
  );
}

function DeviceView({ d, revision }: { d: McuDevice; revision: string }) {
  const key = `mcu:${d.package_id}:${d.version}:${d.device_key}:${revision}`;
  const g = settled(useLoad(() => s7cat.device(d, revision), key), key);
  if (g.error) return <ErrorBox error={g.error} />;
  if (!g.data) return <p className="muted">Loading…</p>;
  const x = g.data;
  return (
    <div className="card">
      <h2>{x.device_key} at silicon revision {x.revision.revision} {x.fixture && <FixtureBadge />}</h2>
      <p className="muted small">Core: {fact(x.device.core?.type)} · temperature grade: {fact(x.device.temperature_grade)}</p>
      <h3>Errata of this revision</h3>
      {x.revision.errata.length === 0 ? <p className="muted">This revision lists no errata.</p> : (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Id</th><th>Peripheral</th><th>Severity</th><th>Condition</th><th>Workaround</th></tr></thead>
          <tbody>{x.revision.errata.map((e) => (
            <tr key={e.id}><td className="mono small">{e.id} {e.prov.label === "FIXTURE" && <FixtureBadge />}</td>
              <td className="mono small">{e.peripheral}</td><td>{e.severity}</td><td>{e.condition}</td><td>{e.workaround}</td></tr>
          ))}</tbody>
        </table></div>
      )}
      <h3>Peripherals</h3>
      <div className="hscroll"><table className="list">
        <thead><tr><th>Peripheral</th><th>Type</th><th>Capabilities</th></tr></thead>
        <tbody>{(x.device.peripherals ?? []).map((p) => (
          <tr key={p.key}><td className="mono small">{p.key}</td><td>{p.type}</td>
            <td className="small">{Object.entries(p.capabilities).map(([k, v]) => <div key={k}>{k}: {fact(v)}</div>)}</td></tr>
        ))}</tbody>
      </table></div>
      <h3>Memory</h3>
      <ul>{(x.device.memory ?? []).map((m) => <li key={m.key}>{m.kind} {m.key}: {fact(m.size_bytes)}</li>)}</ul>
    </div>
  );
}

function ToolchainList() {
  const tc = settled(useLoad(() => s7cat.toolchains(), "toolchains"), "toolchains");
  return (
    <>
      <h2>Toolchains</h2>
      <ErrorBox error={tc.error} />
      {tc.loading && !tc.data && <p className="muted">Loading…</p>}
      {tc.data && tc.data.length === 0 && <p className="muted">No toolchain is registered.</p>}
      {tc.data && tc.data.length > 0 && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Name</th><th>Version</th><th>Target</th><th>Flags (in order)</th><th>Image digest</th><th>Licence</th></tr></thead>
          <tbody>{tc.data.map((t) => (
            <tr key={t.toolchain_id}>
              <td>{t.name} {t.fixture && <FixtureBadge />}</td><td>{t.version}</td><td>{t.target}</td>
              <td className="mono small">{t.flags.join(" ")}</td>
              <td className="mono small"><Value v={t.container_image_digest} /></td><td>{t.licence_status}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </>
  );
}
