// PH-05 (WT-3): the V-model page of a design: the design's own compliance profile (A1: with the APPROVER's set action
// while it is UNKNOWN), release blockers and trace gaps, the seven-stage board, the trace link matrix, the SEooC
// assumptions of use (and the flagged ones of a former SEooC), and the work products the loaded standards name.
import { get, ph05, type Revision, type SessionInfo, type Variant } from "../api";
import { Crumbs, ErrorBox, StateBadge, useLoad } from "../common";
import { Assumptions } from "../components/ph05/Assumptions";
import { ReleaseBlockers, TraceGaps } from "../components/ph05/Gate";
import { RevisionProfile } from "../components/ph05/RevisionProfile";
import { StageBoard } from "../components/ph05/StageBoard";
import { StandardProducts } from "../components/ph05/StandardProducts";
import { TraceMatrix } from "../components/ph05/TraceMatrix";
import { ModeBadge, Refusal, rulesOf, short } from "../components/ph05/shared";
import { href } from "../route";

export function VModelPage({ id }: { id: string }) {
  const rev = useLoad(() => get<Revision>(`/revisions/${id}`), "revision:" + id);
  const vid = rev.data?.variant_id;
  const variant = useLoad(() => (vid ? get<Variant>(`/variants/${vid}`) : Promise.resolve(null)), "variant-of:" + (vid ?? ""));
  const board = useLoad(() => ph05.board(id), "vmodel:" + id);
  const links = useLoad(() => ph05.traceLinks(id), "trace-links:" + id);
  // the review rounds, for the "not independent now" mark on the board (task review PH-05-STAGE-R1-FIX1 r1 PR-002)
  const rounds = useLoad(() => ph05.reviews(id), "reviews:" + id);
  // the sign-offs, for the "sign-off does not count now" mark (owner answer (a) to N-15)
  const approvals = useLoad(() => ph05.approvals(id), "approvals:" + id);
  // the design's requirements by entity id (RequirementOut.id, A-06): names of link ends that are not on the board
  const reqs = useLoad(() => ph05.requirements(id), "vmodel-reqs:" + id);
  const session = useLoad(() => get<SessionInfo>("/session"), "session");
  const members = useLoad(() => ph05.memberships(), "memberships");
  const b = board.data;
  const rules = rulesOf(b?.compliance_profile);
  const people = new Map((members.data ?? []).map((m) => [m.user_id, m.display_name]));
  const reloadAll = () => { board.reload(); links.reload(); rounds.reload(); approvals.reload(); };
  return (
    <section>
      <Crumbs>
        <a href={href.projects()}>Projects</a>
        {variant.data && <a href={href.variant(variant.data.variant_id)}>Variant {variant.data.variant_code}</a>}
        <a href={href.revision(id)}>Design {short(id)}</a>
      </Crumbs>
      {/* the heading shows the design's own profile only: the variant's may differ (A1, ADR-092 §2.1) */}
      <h1>V-model board {b && <ModeBadge profile={b.compliance_profile} asil={b.asil_level} />}</h1>
      <ErrorBox error={rev.error} />
      <div className="actions tight">
        {rev.data && <StateBadge state={rev.data.state} />}
        <a href={href.reviews(id)}>Reviews and sign-off</a>
        <button className="secondary tab-reload" onClick={reloadAll}>Read again</button>
      </div>

      {board.loading && !b && <p className="muted">Loading…</p>}
      <Refusal error={board.error} />
      {b && (
        <>
          <ReleaseBlockers board={b} rules={rules} />
          {rules === "A" && (
            <p className="muted small">Mode A: suspect links and reviews are shown for information; they do not gate a release.</p>
          )}
          <RevisionProfile board={b} variant={variant.data} me={session.data?.user_id ?? null} members={members.data}
            membersError={members.error} onChanged={reloadAll} />
          <Refusal error={rounds.error} />
          <Refusal error={approvals.error} />
          <StageBoard board={b} rounds={rounds.data} approvals={approvals.data} />
          {rules !== "A" && (
            <>
              <h2>Trace gaps</h2>
              <p className="muted small">Reported per gate; they do not block a release.</p>
              <TraceGaps gaps={b.trace_gaps} revisionId={id} />
            </>
          )}
        </>
      )}

      <h2>Trace link matrix{b && b.suspect_link_count > 0 && <> <span className="badge suspect">⚠ {b.suspect_link_count} suspect</span></>}</h2>
      {links.loading && !links.data && <p className="muted">Loading…</p>}
      <Refusal error={links.error} />
      {links.data && <TraceMatrix revisionId={id} links={links.data} board={b}
        requirements={reqs.data ?? []} onChanged={reloadAll} />}

      {/* shown on a SEooC design, and on any design that holds assumptions of use: a child draft of a former SEooC keeps
          them flagged for review until they are deleted (A-32; stage review R1 FND-005) */}
      {b && rev.data && <Assumptions rev={rev.data} seooc={b.asil_level === "SEooC"} reloadRev={rev.reload} people={people} />}

      <h2>Work products named by the standards</h2>
      <p className="muted small">Taken as they are from the loaded standard packages. The packages give a process group, not a
        V-model stage, so these are not placed on the board.</p>
      <StandardProducts />
    </section>
  );
}
