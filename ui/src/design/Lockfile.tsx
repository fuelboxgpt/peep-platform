import { useState } from "react";
import { get, send, type Revision, type Verification } from "../api";
import { ErrorBox } from "../common";

/** The lockfile (what the design was built from) exists from submit on; verify recomputes it and rebuilds the structure. */
export function Lockfile({ rev }: { rev: Revision }) {
  const [doc, setDoc] = useState<unknown>(null);
  const [ver, setVer] = useState<Verification | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  if (rev.state === "DRAFT" || rev.state === "REJECTED") {
    return <div className="card" id="lockfile"><h3>Lockfile</h3><p className="muted small">The lockfile is written when the design is
      submitted.</p></div>;
  }
  async function act(fn: () => Promise<void>) {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(e as Error); } finally { setBusy(false); }
  }
  const ok = (b: boolean) => (b ? "matches" : "DIFFERS");
  return (
    <div className="card" id="lockfile">
      <h3>Lockfile</h3>
      <div className="actions">
        <button className="secondary" disabled={busy} onClick={() => act(async () => setDoc(await get(`/revisions/${rev.revision_id}/lockfile`)))}>
          Show lockfile
        </button>
        <button className="secondary" disabled={busy}
          onClick={() => act(async () => setVer((await send<Verification>("POST", `/revisions/${rev.revision_id}/lockfile:verify`)).body))}>
          Verify lockfile
        </button>
      </div>
      <ErrorBox error={error} />
      {ver && (
        <div className={"result " + (ver.mismatches.length === 0 ? "ok" : "bad")} role="status">
          <strong>{ver.mismatches.length === 0 ? "Lockfile verified." : "Lockfile does not match."}</strong>
          <ul>
            <li>Lockfile hash: {ok(ver.lockfile_hash_ok)}</li>
            <li>Package hashes: {ok(ver.package_hashes_ok)}</li>
            <li>Structure hashes (rebuilt from the pinned packages): {ok(ver.structure_hashes_ok)}</li>
            <li>Content hash: {ok(ver.content_hash_ok)}</li>
            <li>Method hashes: {ok(ver.method_hashes_ok)}</li>
          </ul>
          {ver.mismatches.length > 0 && <ul>{ver.mismatches.map((m, i) => <li key={i} className="small">{m}</li>)}</ul>}
        </div>
      )}
      {doc !== null && <pre className="json">{JSON.stringify(doc, null, 2)}</pre>}
    </div>
  );
}
