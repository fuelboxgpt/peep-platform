// PH-05 (WT-3): the dual-mode switcher of a product variant. Mode A = GENERAL_PE, Mode B = AUTOMOTIVE_ISO26262_ASPICE
// with an ASIL level (QM, ASIL A–D or SEooC). Writes PUT /variants/{id}/compliance-profile (built in the contract lock).
import { useState, type FormEvent } from "react";
import { ASIL_LEVELS, COMPLIANCE_PROFILES, ph05, type AsilLevel, type ComplianceProfile, type CompliancePolicyIn,
  type Variant } from "../../api";
import { Value } from "../../common";
import { asilText, isModeB, MODE, ModeBadge, Refusal } from "./shared";

const DECISION_REF = /^(ADR|DR)-[0-9]{3,}$/;

export function ModeSwitcher({ variant, onChanged }: { variant: Variant; onChanged: () => void }) {
  const stored = variant.compliance_profile ?? null;
  const [open, setOpen] = useState(false);
  // nothing is pre-chosen beyond what PEEP stores: an unknown profile or ASIL level stays empty until the engineer picks
  const [profile, setProfile] = useState<ComplianceProfile | null>(stored);
  const [asil, setAsil] = useState<AsilLevel | "">(variant.asil_level ?? "");
  const [ref, setRef] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [saved, setSaved] = useState(false);

  const leavingB = isModeB(stored) && profile === "GENERAL_PE";
  const refOk = ref === "" ? !leavingB : DECISION_REF.test(ref);
  const complete = profile !== null && (isModeB(profile) ? asil !== "" : true) && refOk;
  const unchanged = profile === stored && (isModeB(profile) ? asil === (variant.asil_level ?? "") : true) && ref === "";

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!profile || !complete) return;
    const body: CompliancePolicyIn = { compliance_profile: profile, asil_level: isModeB(profile) ? (asil as AsilLevel) : null };
    if (ref) body.decision_ref = ref;
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await ph05.setProfile(variant.variant_id, body);
      setSaved(true);
      setOpen(false);
      setRef("");
      onChanged();
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card mode-switch" role="group" aria-label="Compliance mode">
      <h3>Compliance mode</h3>
      <div className="actions tight">
        <ModeBadge profile={stored} asil={variant.asil_level} />
        {!open && <button className="secondary" onClick={() => { setOpen(true); setSaved(false); }}>Change mode</button>}
      </div>
      <dl className="facts">
        <dt>Profile</dt><dd>{stored ? <>{MODE[stored].name} <span className="mono">({stored})</span></> : <Value v={null} />}</dd>
        {isModeB(stored) && <><dt>ASIL level</dt><dd><Value v={variant.asil_level ? asilText(variant.asil_level) : null} /></dd></>}
        {variant.profile_decision_ref && <><dt>Decision record</dt><dd className="mono">{variant.profile_decision_ref}</dd></>}
      </dl>
      <p className="small muted">A change applies to designs created afterwards; each existing design keeps its own profile
        (shown on its V-model board).</p>
      {saved && <div className="result ok" role="status">Compliance mode saved.</div>}
      {open && (
        <form onSubmit={save} aria-label="Change compliance mode" className="stack">
          <fieldset>
            <legend>Mode</legend>
            {COMPLIANCE_PROFILES.map((p) => (
              <label className="check" key={p}>
                <input type="radio" name="compliance_profile" value={p} checked={profile === p}
                  onChange={() => { setProfile(p); if (!isModeB(p)) setAsil(""); }} />
                <span><strong>{MODE[p].short}</strong>: {MODE[p].name} <small className="mono">{p}</small></span>
              </label>
            ))}
          </fieldset>
          {isModeB(profile) && (
            <label className="stack narrow-label">
              <span>ASIL level or SEooC (required in Mode B)</span>
              <select name="asil_level" required value={asil} onChange={(e) => setAsil(e.target.value as AsilLevel | "")}>
                <option value="">Choose…</option>
                {ASIL_LEVELS.map((a) => <option key={a} value={a}>{asilText(a)}</option>)}
              </select>
            </label>
          )}
          {(leavingB || ref !== "") && (
            <label className="stack narrow-label">
              <span>Owner decision record{leavingB ? " (required to leave Mode B)" : ""}</span>
              <input name="decision_ref" value={ref} placeholder="ADR-nnn or DR-nnn" required={leavingB}
                aria-invalid={!refOk} onChange={(e) => setRef(e.target.value.trim())} />
            </label>
          )}
          {isModeB(profile) && !isModeB(stored) && (
            <p className="small muted">Mode B turns on independent review, suspect-link checks and the release gate for this
              variant. Going back to Mode A later needs an owner decision record.</p>
          )}
          <div className="actions tight">
            <button type="submit" disabled={busy || !complete || unchanged}>{busy ? "Saving…" : "Save mode"}</button>
            <button type="button" className="secondary" disabled={busy}
              onClick={() => { setOpen(false); setError(null); setProfile(stored); setAsil(variant.asil_level ?? ""); setRef(""); }}>
              Cancel
            </button>
          </div>
        </form>
      )}
      <Refusal error={error} />
    </div>
  );
}
