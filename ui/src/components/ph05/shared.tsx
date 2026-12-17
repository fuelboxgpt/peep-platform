// PH-05 (WT-3) shared pieces: plain names of the locked value sets, the mode badge, and how a refusal is shown.
import "./ph05.css";
import { ApiError, type AsilLevel, type ComplianceProfile, type Approval, type ReviewRound, type ReviewState } from "../../api";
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

/** The rules a design's page applies to its own forms. A design whose profile is UNKNOWN (A1, A-17) gets the Mode B
 *  forms: UNKNOWN never relaxes a Mode B rule (ADR-092 §2.1), and the server decides from the variant's history. */
export type Rules = "A" | "B" | "UNKNOWN";
export function rulesOf(p: ComplianceProfile | null | undefined): Rules {
  return p === "AUTOMOTIVE_ISO26262_ASPICE" ? "B" : p === "GENERAL_PE" ? "A" : "UNKNOWN";
}

/** The compliance mode of a variant or design. A profile the API did not give is UNKNOWN, never assumed to be Mode A. */
export function ModeBadge({ profile, asil }: { profile: ComplianceProfile | null | undefined; asil?: AsilLevel | null }) {
  const m = profile ? MODE[profile] : undefined;
  if (!m) return <span className="badge mode-unknown" title="PEEP did not state the compliance profile">Mode UNKNOWN</span>;
  return (
    <span className="mode-badge">
      <span className={"badge " + (isModeB(profile) ? "mode-b" : "mode-a")} title={m.name}>{m.short} · {profile}</span>
      {isModeB(profile) && (asil
        ? <span className="badge asil" title="ASIL level">{asilText(asil)}</span>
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

/** The work products whose latest review round was independent when recorded but is not now: its reviewer has since
 *  created or changed the work product or its ASIL (A-53). The release gate no longer counts that round; the board and
 *  the review list say so beside the stored review state (owner answer 2026-12-18 to task review PH-05-STAGE-R1-FIX1 r1
 *  PR-002). `rounds` not read: no mark (the review state is shown as PEEP sent it). */
export function notIndependentNow(rounds: ReviewRound[] | null | undefined): Set<string> {
  const latest = new Map<string, ReviewRound>();
  for (const r of rounds ?? []) {
    const seen = latest.get(r.subject_id);
    if (!seen || r.round > seen.round) latest.set(r.subject_id, r);
  }
  return new Set([...latest.values()].filter((r) => r.independent && !r.independent_now).map((r) => r.subject_id));
}

/** A sign-off the Mode B release check needs (`needed_for_release`: the check applies to the design, the role is needed
 *  on the work product, and it is the newest record of its role on the latest round — PEEP says so, the page does not
 *  re-derive it) that is APPROVED, not stale, and does not count now (`counts_now`; e.g. the approver has since written
 *  the work product or its ASIL, A-53). Then the release-blocker list has NO_INDEPENDENT_APPROVAL or NO_SAFETY_APPROVAL
 *  for it, so screen and check agree (owner answers (a) to PH-05-STAGE-R1-FIX1 N-15 and to task review r2 PR-007,
 *  2026-12-18). A stale sign-off is left out: it shows "Stale" and the review state says STALE. */
export function signOffNotCounting(a: Approval): boolean {
  return a.needed_for_release && a.decision === "APPROVED" && !a.stale && !a.counts_now;
}

/** The work products with such a sign-off (`signOffNotCounting`). List not read: no mark. */
export function signOffNotCountingNow(approvals: Approval[] | null | undefined): Set<string> {
  return new Set((approvals ?? []).filter(signOffNotCounting).map((a) => a.subject_id));
}

export function SignOffNotCountingBadge() {
  return <span className="badge st bad" title={"PEEP's Mode B release check needs this sign-off but does not count it now: " +
    "the signer has since created or changed the work product or its ASIL, or the review round is not independent now. " +
    "The release-blocker list says which."}>Sign-off does not count now</span>;
}

/** Whether the page knows that PEEP's Mode B release check applies to the design: its profile is Mode B, or PEEP said of
 *  one of its sign-offs that the check needs it (`needed_for_release`). Otherwise (Mode A, or UNKNOWN without such a
 *  sign-off) the page cannot tell, and says what would hold under a Mode B release check (owner answer (a) to
 *  PH-05-STAGE-R1-FIX1 N-17, 2026-12-18). */
export function releaseCheckKnown(rules: Rules, approvals: Approval[] | null | undefined): boolean {
  return rules === "B" || (approvals ?? []).some((a) => a.needed_for_release);
}

/** "does not count for the Mode B release gate" where the check is known to apply; else "would not count for a Mode B
 *  release check" (N-17). */
export function gateWords(known: boolean): string {
  return known ? "does not count for the Mode B release gate" : "would not count for a Mode B release check";
}

export function NotIndependentNowBadge({ known }: { known: boolean }) {
  return <span className="badge st bad" title={"The reviewer of the latest round has since created or changed this work product " +
    "or its ASIL. " + (known ? "That round no longer counts as an independent review for the Mode B release gate (A-53)."
      : "That round would not count as an independent review for a Mode B release check (A-53).")}>
    Not independent now</span>;
}

/** What a refusal means, in plain words, under PEEP's own message (the catalogue's `user_message`, filled by the
 *  server). Every key is a code of contracts/errors/error_codes.json (PH-05 contract lock and amendment A1, ADR-092);
 *  a test keeps it so. */
export const EXPLAIN: Record<string, string> = {
  APPROVAL_POLICY_VIOLATION: "PEEP refused this for a role or policy reason: you need the matching role (AUTHOR to write Mode B " +
    "content, REVIEWER or SAFETY_MANAGER to review, APPROVER or SAFETY_MANAGER to sign off, APPROVER to set a design's " +
    "compliance profile), and Mode B does not accept self-approval.",
  COMPLIANCE_PROFILE_CHANGE_REFUSED: "Going from Mode B back to Mode A needs a new owner decision record (ADR-nnn or DR-nnn). " +
    "A design's profile can be set only once, only while it is UNKNOWN, and Mode A on a design whose variant is or has been " +
    "Mode B needs the owner decision record too.",
  TRACE_LINK_NOT_SUSPECT: "This link is no longer suspect. The list was read again.",
  REVIEW_ROUND_INVALID: "The round number does not follow the rounds already recorded for this work product.",
  REVIEW_VERDICT_INCONSISTENT: "An accepting verdict cannot carry a Blocker or Major finding.",
  // amendment A1 (ADR-092)
  REVIEW_INDEPENDENCE_VIOLATION: "In Mode B nobody who created or changed a work product may review or approve it. PEEP takes " +
    "the authors from its own records of who created or changed it.",
  REVIEW_AUTHOR_UNKNOWN: "PEEP has no record of who created or changed this work product, so it cannot check independence. " +
    "In Mode B it cannot be reviewed until an author is recorded.",
  ROLE_CHANGE_REFUSED: "Only a member holding APPROVER or ADMINISTRATOR may change roles, never their own, and at least one " +
    "member must keep APPROVER or ADMINISTRATOR.",
  SEOOC_ASSUMPTION_REFUSED: "Assumptions of use belong to a design whose ASIL level is SEooC, and each one supports a " +
    "requirement of the same design.",
  MODE_B_NEEDS_TWO_MEMBERS: "Mode B needs at least two members who are people, so that review and approval can be independent. " +
    "Service and AI accounts do not count.",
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
