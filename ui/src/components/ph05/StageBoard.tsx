// PH-05 (WT-3): the V-model stage board. Seven stages from VModelBoardOut, drawn as a V: the specification arm goes
// down on the left, V-IMPL is the point, the verification arm goes up on the right. Pairing comes from the board's
// own `verified_by` (ADR-089 §2a); the page does not restate it.
import { V_STAGES, type Approval, type ReviewRound, type VModelBoard, type VModelItem, type VModelStage, type VStage } from "../../api";
import { href } from "../../route";
import { asilText, NotIndependentNowBadge, notIndependentNow, releaseCheckKnown, ReviewStateBadge, rulesOf,
  SignOffNotCountingBadge, signOffNotCountingNow } from "./shared";

const STAGE_NAME: Record<VStage, string> = {
  "V-REQ": "Requirements", "V-ARCH": "Architecture", "V-DESIGN": "Detailed design", "V-IMPL": "Implementation",
  "V-UNIT": "Unit verification", "V-INT": "Integration verification", "V-SYS": "System validation",
};

/** Where a stage sits in the V. A stage that names its verifying stage is on the left arm; the verifying stage takes
 *  the same row on the right; a stage in neither set (V-IMPL) is the point. */
export function layout(stages: VModelStage[]): { stage: VModelStage; side: "left" | "right" | "point"; row: number }[] {
  const left = stages.filter((s) => s.verified_by !== null);
  const rowOf = new Map<VStage, number>();
  left.forEach((s, i) => { rowOf.set(s.v_stage, i + 1); if (s.verified_by) rowOf.set(s.verified_by, i + 1); });
  const leftNames = new Set(left.map((s) => s.v_stage));
  return stages.map((stage) => {
    const row = rowOf.get(stage.v_stage);
    if (leftNames.has(stage.v_stage)) return { stage, side: "left" as const, row: row as number };
    if (row !== undefined) return { stage, side: "right" as const, row };
    return { stage, side: "point" as const, row: left.length + 1 };
  });
}

/** The board must be the seven stages in V order; anything else is a contract breach and is said, not patched. */
export function boardProblem(board: VModelBoard): string | null {
  const got = board.stages.map((s) => s.v_stage).join(", ");
  return got === V_STAGES.join(", ") ? null
    : `PEEP sent the stages "${got}"; the contract is "${V_STAGES.join(", ")}". The board below shows what was sent.`;
}

/** `rounds`, `approvals`: the design's review rounds and sign-offs (GET …/reviews, …/approvals), for the "not
 *  independent now" (PR-002) and "sign-off does not count now" (N-15; only for a sign-off PEEP says the release check
 *  needs, PR-007) marks. */
export function StageBoard({ board, rounds, approvals }: { board: VModelBoard; rounds?: ReviewRound[] | null;
  approvals?: Approval[] | null }) {
  const problem = boardProblem(board);
  const notNow = notIndependentNow(rounds);
  const modeB = rulesOf(board.compliance_profile) !== "A";           // UNKNOWN: a missing ASIL is said as in Mode B
  const notCounting = signOffNotCountingNow(approvals);             // PEEP says where the release check needs it
  const known = releaseCheckKnown(rulesOf(board.compliance_profile), approvals);   // N-17: wording of the round mark
  return (
    <>
      {problem && <div className="banner warn" role="alert">{problem}</div>}
      <div className="vboard" role="list" aria-label="V-model stages">
        {layout(board.stages).map(({ stage, side, row }) => {
          const suspect = stage.items.reduce((n, i) => n + i.suspect_links_in + i.suspect_links_out, 0);
          return (
            <section key={stage.v_stage} role="listitem" aria-label={stage.v_stage}
              className={`vstage ${side} row-${row}` + (suspect > 0 ? " has-suspect" : "")}
              style={{ gridRow: row, gridColumn: side === "point" ? undefined : side === "left" ? 1 : 2 }}>
              <header>
                <h3>{stage.v_stage}</h3>
                <span>{STAGE_NAME[stage.v_stage] ?? ""}</span>
                {stage.verified_by && <span className="pair">verified by {stage.verified_by}</span>}
                {suspect > 0 && <span className="badge suspect" title="Suspect links on work products of this stage">⚠ suspect</span>}
              </header>
              {stage.items.length === 0
                ? <p className="muted small">No work products tagged to this stage.</p>
                : <ul>{stage.items.map((i) => <Item key={i.entity_id} item={i} revisionId={board.revision_id} modeB={modeB} known={known}
                  notNow={notNow.has(i.entity_id)} notCounting={notCounting.has(i.entity_id)} />)}</ul>}
            </section>
          );
        })}
      </div>
    </>
  );
}

function Item({ item, revisionId, modeB, known, notNow, notCounting }: { item: VModelItem; revisionId: string; modeB: boolean;
  known: boolean; notNow: boolean; notCounting: boolean }) {
  return (
    <li>
      <span><span className="wp-label">{item.label}</span> <span className="muted small mono">{item.entity_kind}</span></span>
      <span className="wp-meta">
        {item.process_group && <span className="badge" title="ASPICE process group">{item.process_group}</span>}
        {item.asil
          ? <span className="badge asil" title={item.asil_basis === "ASSUMED" ? "Assumed ASIL of the SEooC" : "ASIL of the work product"}>
            {asilText(item.asil)}{item.asil_basis === "ASSUMED" ? " (assumed)" : ""}</span>
          : modeB && <span className="badge mode-unknown" title="No ASIL is recorded for this work product">ASIL not set</span>}
        {item.suspect_links_in > 0 && (
          <span className="badge suspect" title="Suspect links that point at this item: something upstream changed">
            ⚠ {item.suspect_links_in} suspect in</span>)}
        {item.suspect_links_out > 0 && (
          <span className="badge suspect" title="Suspect links that start at this item: this item changed">
            ⚠ {item.suspect_links_out} suspect out</span>)}
        <ReviewStateBadge state={item.review_state} />
        {notNow && <NotIndependentNowBadge known={known} />}
        {notCounting && <SignOffNotCountingBadge />}
        {item.latest_round !== null && <span className="muted">round {item.latest_round}</span>}
        <a href={href.reviews(revisionId, item.entity_id)}>Review and sign-off</a>
      </span>
    </li>
  );
}
