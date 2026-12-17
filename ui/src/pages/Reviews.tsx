// PH-05 (WT-3): reviews and sign-off of a design's work products (I3). Pick a work product from the V-model board,
// see its rounds and sign-offs, record a round (ReviewRoundIn) or a sign-off (ApprovalIn).
import { get, ph05, type SessionInfo, type VModelItem } from "../api";
import { Crumbs, useLoad } from "../common";
import { ReviewPanel } from "../components/ph05/ReviewPanel";
import { asilText, ModeBadge, NotIndependentNowBadge, notIndependentNow, Refusal, releaseCheckKnown, ReviewStateBadge, rulesOf, short,
  SignOffNotCountingBadge, signOffNotCountingNow }
  from "../components/ph05/shared";
import { href } from "../route";

export function ReviewsPage({ id, subject }: { id: string; subject: string | null }) {
  const board = useLoad(() => ph05.board(id), "vmodel:" + id);
  const rounds = useLoad(() => ph05.reviews(id), "reviews:" + id);
  const approvals = useLoad(() => ph05.approvals(id), "approvals:" + id);
  const session = useLoad(() => get<SessionInfo>("/session"), "session");
  // names for the people in the records; without them (no right to list members, or not built) ids are shown instead
  const members = useLoad(() => ph05.memberships(), "memberships");
  const b = board.data;
  const items: { item: VModelItem; stage: string }[] = (b?.stages ?? []).flatMap((s) => s.items.map((item) => ({ item, stage: s.v_stage })));
  const chosen = subject ? items.find((x) => x.item.entity_id.toLowerCase() === subject.toLowerCase()) ?? null : null;
  const rules = rulesOf(b?.compliance_profile);
  const notNow = notIndependentNow(rounds.data);
  const notCounting = signOffNotCountingNow(approvals.data);          // only sign-offs the release check needs (PR-007)
  const known = releaseCheckKnown(rules, approvals.data);               // N-17: wording of the round mark
  const reloadAll = () => { board.reload(); rounds.reload(); approvals.reload(); };

  return (
    <section>
      <Crumbs>
        <a href={href.projects()}>Projects</a>
        <a href={href.revision(id)}>Design {short(id)}</a>
        <a href={href.vmodel(id)}>V-model board</a>
      </Crumbs>
      <h1>Review and sign-off {b && <ModeBadge profile={b.compliance_profile} asil={b.asil_level} />}</h1>
      {b && rules === "B" && <p className="small">Mode B: every work product needs an accepted latest review by an independent
        reviewer (I3) and an independent approval before a RELEASE freeze. Self-approval is not accepted.</p>}
      {b && rules === "A" && <p className="small muted">Mode A: self-approval is allowed; it never counts as an independent review.</p>}
      {b && rules === "UNKNOWN" && <p className="small">The compliance profile of this design is UNKNOWN (set on the{" "}
        <a href={href.vmodel(id)}>V-model board</a> by an APPROVER). PEEP applies the Mode B rules when the variant is or has been
        Mode B, so this page offers only what Mode B accepts.</p>}
      {board.loading && !b && <p className="muted">Loading…</p>}
      <Refusal error={board.error} />

      {b && (
        <>
          <h2>Work products</h2>
          {items.length === 0 ? <p className="muted">No work products are tagged on the V-model board yet.</p> : (
            <div className="hscroll"><table className="list" aria-label="Work products">
              <thead><tr><th>Work product</th><th>Stage</th><th>ASIL</th><th>Review state</th><th>Round</th><th></th></tr></thead>
              <tbody>
                {items.map(({ item, stage }) => (
                  <tr key={item.entity_id} aria-current={chosen?.item === item ? "true" : undefined}>
                    <td><strong>{item.label}</strong> <span className="muted small mono">{item.entity_kind}</span></td>
                    <td className="mono">{stage}</td>
                    <td>{item.asil ? <>{asilText(item.asil)}{item.asil_basis === "ASSUMED" && <span className="muted small"> (assumed, SEooC)</span>}</>
                      : <span className="unknown">not set</span>}</td>
                    <td><ReviewStateBadge state={item.review_state} />
                      {notNow.has(item.entity_id) && <> <NotIndependentNowBadge known={known} /></>}
                      {notCounting.has(item.entity_id) && <> <SignOffNotCountingBadge /></>}
                      {item.suspect_links_in + item.suspect_links_out > 0 && <> <span className="badge suspect">⚠ suspect links</span></>}</td>
                    <td className="num">{item.latest_round ?? "–"}</td>
                    <td>{chosen?.item === item ? <span className="badge">open below</span>
                      : <a href={href.reviews(id, item.entity_id)}>Review and sign-off</a>}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          )}
          {subject && !chosen && <div className="banner warn" role="alert">The work product in the address is not on this design's board.</div>}
        </>
      )}

      {b && chosen && (
        <>
          <h2>{chosen.item.label} <span className="muted small mono">{chosen.stage}</span></h2>
          <Refusal error={rounds.error} />
          <Refusal error={approvals.error} />
          {rounds.data && approvals.data && (
            <ReviewPanel revisionId={id} subject={chosen.item} rules={rules} me={session.data?.user_id ?? null}
              members={members.data} rounds={rounds.data} approvals={approvals.data} onChanged={reloadAll} />
          )}
        </>
      )}
    </section>
  );
}
