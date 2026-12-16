// PH-05 (WT-3, amendment A1): the Mode B release gate of a design as the V-model board reports it. Release blockers
// carry a ReleaseBlockerCode (ADR-092 §2.4) and block a RELEASE freeze; trace gaps are reported per gate and do not block.
import { parseBlocker, type ReleaseBlockerCode, type TraceGap, type TraceGapKind, type VModelBoard } from "../../api";
import { href } from "../../route";
import { type Rules } from "./shared";

/** Plain words for each blocker code (ADR-092 §2.4 table); PEEP's own line is shown beside it, unchanged. */
export const BLOCKER_TEXT: Record<ReleaseBlockerCode, string> = {
  PROFILE_UNKNOWN: "The compliance profile or ASIL level of this design is UNKNOWN. A member holding APPROVER must set it.",
  SUSPECT_LINK: "A trace link is suspect: confirm or rework it.",
  UNTAGGED: "A requirement has no work-product tag.",
  ASIL_MISSING: "A work product has no ASIL. QM must be stated to waive the safety sign-off.",
  NOT_REVIEWED: "A work product has no review round.",
  REVIEW_NOT_ACCEPTED: "The latest review round asks for rework or rejects the work product.",
  REVIEW_STALE: "The work product changed after its latest review round.",
  NO_INDEPENDENT_APPROVAL: "No current approval by an APPROVER who is not among the authors, on an accepting, independent " +
    "round. A round whose author the reviewer declared (before the authors were derived) is never independent.",
  NO_SAFETY_APPROVAL: "A work product of ASIL A to D has no current approval by a SAFETY_MANAGER.",
  APPROVAL_REJECTED: "The newest sign-off of an approval role rejects the work product.",
  CHANGE_TRACKING_MISSING: "PEEP cannot track changes of this kind of work product, so suspect marks and staleness cannot be computed.",
};

export const GAP_TEXT: Record<TraceGapKind, string> = {
  SOURCE: "no trace up to its source", DESIGN: "no trace down to the design", TEST_CASE: "no trace to a test case",
  EVIDENCE: "no trace to evidence",
};

export function ReleaseBlockers({ board, rules }: { board: VModelBoard; rules: Rules }) {
  const list = board.release_blockers.map(parseBlocker);
  if (list.length === 0) {
    if (rules === "B") return <div className="result ok" role="status">PEEP reports no Mode B release blockers on this design.</div>;
    return null;
  }
  return (
    <div className="blockers" role="alert" aria-label="Release blockers">
      <strong>A RELEASE freeze is blocked now.</strong>
      <ul>
        {list.map((b, i) => (
          <li key={i}>
            {b.code ? <><span className="badge mono blocker-code">{b.code}</span> {b.text}
              <div className="small muted">{BLOCKER_TEXT[b.code]}
                {/* a button, not an #anchor: the page uses hash routes */}
                {b.code === "PROFILE_UNKNOWN" && <> <button type="button" className="link"
                  onClick={() => document.getElementById("revision-profile")?.scrollIntoView()}>Go to the profile below.</button></>}</div></>
              : <>{b.text} <span className="small muted">(PEEP sent this line without a release-blocker code of the contract)</span></>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function TraceGaps({ gaps, revisionId }: { gaps: TraceGap[]; revisionId: string }) {
  if (gaps.length === 0) return <p className="muted small">PEEP reports no trace gaps on this design.</p>;
  return (
    <div className="hscroll"><table className="list" aria-label="Trace gaps">
      <thead><tr><th>Gate</th><th>Work product</th><th>Missing</th></tr></thead>
      <tbody>{gaps.map((g, i) => (
        <tr key={i}>
          <td className="mono">{g.v_stage}</td>
          <td><a href={href.reviews(revisionId, g.entity_id)}>{g.label}</a> <span className="muted small mono">{g.entity_kind}</span></td>
          <td><span className="mono small">{g.missing}</span>: {GAP_TEXT[g.missing] ?? ""}</td>
        </tr>
      ))}</tbody>
    </table></div>
  );
}
