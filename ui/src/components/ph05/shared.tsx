// PH-05 (WT-3) shared pieces: plain names of the locked value sets, the mode badge, and how a refusal is shown.
import "./ph05.css";
import { ApiError, type AsilLevel, type ComplianceProfile, type ReviewState } from "../../api";
import { ErrorBox } from "../../common";

/** Mode A / Mode B are the names of ADR-089 §4; the stored value is shown beside them, never replaced. */
export const MODE: Record<ComplianceProfile, { short: string; name: string }> = {
  GENERAL_PE: { short: "Mode A", name: "General power electronics" },
  AUTOMOTIVE_ISO26262_ASPICE: { short: "Mode B", name: "Automotive: ISO 26262 and ASPICE" },
};

export function asilText(a: string): string {
  return a === "SEooC" ? "SEooC" : a.replace("_", " ");
}

export function isModeB(p: ComplianceProfile | null | undefined): boolean {
  return p === "AUTOMOTIVE_ISO26262_ASPICE";
}

/** The compliance mode of a variant or design. A profile the API did not give is UNKNOWN, never assumed to be Mode A. */
export function ModeBadge({ profile, asil }: { profile: ComplianceProfile | null | undefined; asil?: AsilLevel | null }) {
  const m = profile ? MODE[profile] : undefined;
  if (!m) return <span className="badge mode-unknown" title="PEEP did not state the compliance profile">Mode UNKNOWN</span>;
  return (
    <span className="mode-badge">
      <span className={"badge " + (isModeB(profile) ? "mode-b" : "mode-a")} title={m.name}>{m.short} · {profile}</span>
      {isModeB(profile) && (asil
        ? <span className="badge asil" title="ASIL level of the variant">{asilText(asil)}</span>
        : <span className="badge mode-unknown">ASIL UNKNOWN</span>)}
    </span>
  );
}

const REVIEW_STATE_TEXT: Record<ReviewState, string> = {
  NOT_REVIEWED: "Not reviewed", IN_REWORK: "In rework", ACCEPTED: "Review accepted", APPROVED: "Approved",
  SELF_APPROVED: "Self-approved", REJECTED: "Rejected", STALE: "Stale: changed after review",
};

export function ReviewStateBadge({ state }: { state: ReviewState }) {
  return <span className={"badge rs-" + state.toLowerCase()}>{REVIEW_STATE_TEXT[state] ?? state}</span>;
}

/** What a refusal means, in plain words, under PEEP's own message. Codes are those of the PH-05 contract lock. */
const EXPLAIN: Record<string, string> = {
  APPROVAL_POLICY_VIOLATION: "PEEP refused this for independence or role reasons: in Mode B the reviewer and the approver must not " +
    "be the author, self-approval is not accepted, and you need the matching role (REVIEWER, SAFETY_MANAGER or APPROVER).",
  COMPLIANCE_PROFILE_CHANGE_REFUSED: "Going from Mode B back to Mode A needs a new owner decision record (ADR-nnn or DR-nnn).",
  TRACE_LINK_NOT_SUSPECT: "This link is no longer suspect. The list was read again.",
  REVIEW_ROUND_INVALID: "The round number does not follow the rounds already recorded for this work product.",
  REVIEW_VERDICT_INCONSISTENT: "An accepting verdict cannot carry a Blocker or Major finding.",
};

export function Refusal({ error }: { error: ApiError | Error | null }) {
  if (!error) return null;
  const code = error instanceof ApiError ? error.code : null;
  if (code === "NOT_IMPLEMENTED")
    return <div className="banner note" role="status"><strong>Not built yet.</strong> This part of PEEP is in the PH-05 contract
      but the server does not serve it yet (NOT_IMPLEMENTED).</div>;
  return (
    <>
      <ErrorBox error={error} />
      {code && EXPLAIN[code] && <p className="small policy">{EXPLAIN[code]}</p>}
    </>
  );
}

export function short(id: string): string {
  return id.slice(0, 8);
}
