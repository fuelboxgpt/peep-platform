// PH-05 (WT-3, amendment A1): the compliance profile and ASIL level of one design (revision), as PEEP pins them
// (ADR-092 §2.1). A design created before migration 0029 has them UNKNOWN (OWNER-ANSWERS-R1 A-17): nothing is filled in
// from the variant, and a member holding APPROVER sets them once with PUT /revisions/{id}/compliance-profile
// (RevisionComplianceIn). Mode A on a design whose variant is or has been Mode B needs an owner decision record (A-23).
import { useState, type FormEvent } from "react";
import { ASIL_LEVELS, COMPLIANCE_PROFILES, ph05, type AsilLevel, type ComplianceProfile, type Membership,
  type RevisionCompliance, type RevisionComplianceIn, type Variant, type VModelBoard } from "../../api";
import { Value, when } from "../../common";
import { asilText, isModeB, MODE, ModeBadge, Refusal } from "./shared";

const DECISION_REF = /^(ADR|DR)-[0-9]{3,}$/;
const BASIS_TEXT: Record<string, string> = { DRAFT_CREATION: "taken from the variant when the draft was created",
  SET_EXPLICITLY: "set by an APPROVER", LOCKFILE_PIN: "pinned in the lockfile at freeze", UNKNOWN: "UNKNOWN" };

/** True when the variant is Mode B now or has been: a Mode B → Mode A change always records a decision (ADR-089 Q-4 a).
 *  Null when the variant could not be read: the caller then treats it as "may have been" (UNKNOWN never relaxes a rule). */
export function wasModeB(variant: Variant | null): boolean | null {
  if (!variant || variant.compliance_profile === undefined) return null;
  return isModeB(variant.compliance_profile) || !!variant.profile_decision_ref;
}

type Props = { board: VModelBoard; variant: Variant | null; me: string | null; members: Membership[] | null;
  membersError: Error | null; onChanged: () => void };

export function RevisionProfile({ board, variant, me, members, membersError, onChanged }: Props) {
  const [set, setSet] = useState<RevisionCompliance | null>(null);
  const unknown = board.compliance_profile === null;
  const mine = me && members ? members.find((m) => m.user_id.toLowerCase() === me.toLowerCase()) ?? null : null;
  // the roles are known only when both the member list and the session were read; until then the form is shown and PEEP
  // decides
  const approver = members === null || me === null ? null : !!mine && mine.roles.includes("APPROVER");
  return (
    <div className="card" id="revision-profile" role="group" aria-label="Compliance profile of this design">
      <h3>Compliance profile of this design</h3>
      <div className="actions tight"><ModeBadge profile={board.compliance_profile} asil={board.asil_level} /></div>
      <dl className="facts">
        <dt>Profile</dt><dd>{board.compliance_profile
          ? <>{MODE[board.compliance_profile].name} <span className="mono">({board.compliance_profile})</span></> : <Value v={null} />}</dd>
        {(unknown || isModeB(board.compliance_profile)) && <><dt>ASIL level</dt>
          <dd><Value v={board.asil_level ? asilText(board.asil_level) : null} /></dd></>}
      </dl>
      <p className="small muted">These are the design's own values: pinned in the lockfile at freeze, and for a draft the
        variant's values when the draft was created. A later change of the variant does not change them.</p>
      {variant?.compliance_profile && board.compliance_profile && (variant.compliance_profile !== board.compliance_profile
        || (variant.asil_level ?? null) !== board.asil_level) && (
        <p className="small">The variant is now <span className="mono">{variant.compliance_profile}</span>
          {variant.asil_level ? <> · {asilText(variant.asil_level)}</> : null}; this design keeps its own values.</p>
      )}
      {set && (
        <div className="result ok" role="status">
          Profile set: {set.compliance_profile ?? "UNKNOWN"}{set.asil_level ? ` · ${asilText(set.asil_level)}` : ""}
          {" "}({BASIS_TEXT[set.basis] ?? set.basis}{set.set_at ? `, ${when(set.set_at)}` : ""}).
          {set.decision_ref && <> Decision record <span className="mono">{set.decision_ref}</span>.</>}
          {set.rationale && <div className="small">Rationale: {set.rationale}</div>}
        </div>
      )}
      {unknown && !set && (
        <>
          <div className="banner warn" role="alert">
            <strong>UNKNOWN.</strong> This design was created before PEEP pinned the profile per design, and nobody has set it
            yet. PEEP does not take it from the variant. A Mode B RELEASE of this design is blocked (PROFILE_UNKNOWN) until a
            member holding APPROVER sets the profile and the ASIL level.
          </div>
          {approver === false
            ? <p className="small">Only a member holding APPROVER can set it. You do not hold APPROVER.</p>
            : <SetForm board={board} variant={variant} unsure={membersError !== null || members === null}
                onSet={(r) => { setSet(r); onChanged(); }} />}
        </>
      )}
    </div>
  );
}

function SetForm({ board, variant, unsure, onSet }: { board: VModelBoard; variant: Variant | null; unsure: boolean;
  onSet: (r: RevisionCompliance) => void }) {
  // nothing is pre-chosen: the profile, the ASIL level and the rationale are the APPROVER's statements
  const [profile, setProfile] = useState<ComplianceProfile | null>(null);
  const [asil, setAsil] = useState<AsilLevel | "">("");
  const [rationale, setRationale] = useState("");
  const [ref, setRef] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const history = wasModeB(variant);
  const needsRef = profile === "GENERAL_PE" && history !== false;       // A-23; an unread variant counts as "may have been"
  const refOk = ref === "" ? !needsRef : DECISION_REF.test(ref);
  const ready = profile !== null && (isModeB(profile) ? asil !== "" : true) && rationale.trim() !== "" && refOk;

  async function on(e: FormEvent) {
    e.preventDefault();
    if (!profile || !ready) return;
    const body: RevisionComplianceIn = { compliance_profile: profile, asil_level: isModeB(profile) ? (asil as AsilLevel) : null,
      rationale: rationale.trim() };
    if (ref) body.decision_ref = ref;
    setBusy(true);
    setError(null);
    try {
      onSet(await ph05.setRevisionProfile(board.revision_id, body));
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="stack" onSubmit={on} aria-label="Set the compliance profile of this design">
      {unsure && <p className="small muted">PEEP did not list the members, so this page cannot tell whether you hold APPROVER.
        PEEP refuses the change if you do not.</p>}
      <fieldset>
        <legend>Profile</legend>
        {COMPLIANCE_PROFILES.map((p) => (
          <label className="check" key={p}>
            <input type="radio" name="revision_profile" value={p} checked={profile === p}
              onChange={() => { setProfile(p); if (!isModeB(p)) setAsil(""); }} />
            <span><strong>{MODE[p].short}</strong>: {MODE[p].name} <small className="mono">{p}</small></span>
          </label>
        ))}
      </fieldset>
      {isModeB(profile) && (
        <label className="stack narrow-label"><span>ASIL level or SEooC (required in Mode B)</span>
          <select name="revision_asil_level" required value={asil} onChange={(e) => setAsil(e.target.value as AsilLevel | "")}>
            <option value="">Choose…</option>
            {ASIL_LEVELS.map((a) => <option key={a} value={a}>{asilText(a)}</option>)}
          </select></label>
      )}
      <label className="stack"><span>Rationale (required)</span>
        <textarea name="rationale" rows={2} required maxLength={4000} value={rationale} onChange={(e) => setRationale(e.target.value)} /></label>
      <label className="stack narrow-label">
        <span>Owner decision record{needsRef ? " (required: Mode A on a design whose variant is or may have been Mode B)" : " (optional)"}</span>
        <input name="decision_ref" value={ref} placeholder="ADR-nnn or DR-nnn" required={needsRef} aria-invalid={!refOk}
          onChange={(e) => setRef(e.target.value.trim())} /></label>
      {needsRef && history === null && <p className="small muted">The variant could not be read, so the page cannot tell whether it
        has been Mode B; the decision record is asked for.</p>}
      <p className="small muted">The profile is set once. PEEP refuses a second change (COMPLIANCE_PROFILE_CHANGE_REFUSED).</p>
      <div><button type="submit" disabled={busy || !ready}>{busy ? "Saving…" : "Set profile"}</button></div>
      <Refusal error={error} />
    </form>
  );
}
