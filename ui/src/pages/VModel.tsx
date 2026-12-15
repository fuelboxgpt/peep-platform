// PH-05 (WT-3): the V-model page of a design: mode, release blockers, the seven-stage board, the trace link matrix
// and the work products the loaded standards name. Reads only; the one write is confirming a suspect link.
import { get, ph05, type Revision, type Variant } from "../api";
import { Crumbs, ErrorBox, StateBadge, useLoad } from "../common";
import { StageBoard } from "../components/ph05/StageBoard";
import { StandardProducts } from "../components/ph05/StandardProducts";
import { TraceMatrix } from "../components/ph05/TraceMatrix";
import { isModeB, ModeBadge, Refusal, short } from "../components/ph05/shared";
import { href } from "../route";

export function VModelPage({ id }: { id: string }) {
  const rev = useLoad(() => get<Revision>(`/revisions/${id}`), "revision:" + id);
  const vid = rev.data?.variant_id;
  const variant = useLoad(() => (vid ? get<Variant>(`/variants/${vid}`) : Promise.resolve(null)), "variant-of:" + (vid ?? ""));
  const board = useLoad(() => ph05.board(id), "vmodel:" + id);
  const links = useLoad(() => ph05.traceLinks(id), "trace-links:" + id);
  const b = board.data;
  const reloadAll = () => { board.reload(); links.reload(); };
  return (
    <section>
      <Crumbs>
        <a href={href.projects()}>Projects</a>
        {variant.data && <a href={href.variant(variant.data.variant_id)}>Variant {variant.data.variant_code}</a>}
        <a href={href.revision(id)}>Design {short(id)}</a>
      </Crumbs>
      <h1>V-model board{" "}
        {b ? <ModeBadge profile={b.compliance_profile} asil={b.asil_level} />
          : variant.data && <ModeBadge profile={variant.data.compliance_profile} asil={variant.data.asil_level} />}</h1>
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
          {b.release_blockers.length > 0 && (
            <div className="blockers" role="alert">
              <strong>A RELEASE freeze is blocked now.</strong>
              <ul>{b.release_blockers.map((r, i) => <li key={i}>{r}</li>)}</ul>
            </div>
          )}
          {b.release_blockers.length === 0 && isModeB(b.compliance_profile) && (
            <div className="result ok" role="status">PEEP reports no Mode B release blockers on this design.</div>
          )}
          {!isModeB(b.compliance_profile) && (
            <p className="muted small">Mode A: suspect links and reviews are shown for information; they do not gate a release.</p>
          )}
          <StageBoard board={b} />
        </>
      )}

      <h2>Trace link matrix{b && b.suspect_link_count > 0 && <> <span className="badge suspect">⚠ {b.suspect_link_count} suspect</span></>}</h2>
      {links.loading && !links.data && <p className="muted">Loading…</p>}
      <Refusal error={links.error} />
      {links.data && <TraceMatrix revisionId={id} links={links.data} board={b} onChanged={reloadAll} />}

      <h2>Work products named by the standards</h2>
      <p className="muted small">Taken as they are from the loaded standard packages. The packages give a process group, not a
        V-model stage, so these are not placed on the board.</p>
      <StandardProducts />
    </section>
  );
}
