import { useCallback, useEffect, useState } from "react";
import { ApiError, get, getAll, type Context, type Element, type FreezeResult, type Product, type ReleaseCheck, type Replay as ReplayReport,
  type Revision, type Variant } from "../api";
import { Crumbs, ErrorBox, FixtureBadge, settled, StateBadge, useLoad, Value, when } from "../common";
import { Allocations } from "../design/Allocations";
import { Chain, chainSteps, type Step } from "../design/Chain";
import { EvidencePanel } from "../design/Evidence";
import { Lifecycle } from "../design/Lifecycle";
import { Lockfile } from "../design/Lockfile";
import { OperatingPoints } from "../design/OperatingPoints";
import { Parameters } from "../design/Parameters";
import { Plan } from "../design/Plan";
import { Replay } from "../design/Replay";
import { Requirements } from "../design/Requirements";
import { Milestones } from "../design/Milestones";
import { forget, ownRun, recall, remember, runFit, RunPanel, type Remembered } from "../design/Run";
import type { Allocation, Analysis, Evidence, Requirement, Run } from "../design/s2";
import { Structure } from "../design/Structure";
import { useWriter, type Writer } from "../design/writer";
import { href } from "../route";

type Tab = "structure" | "requirements" | "allocations" | "plan" | "parameters" | "run" | "review" | "lockfile";
// the order of the work: structure first, then the S2 chain (requirement → run → evidence → freeze), then the lockfile
const TABS: [Tab, string][] = [["structure", "Structure"], ["requirements", "Requirements"], ["allocations", "Allocations"],
  ["plan", "Analysis plan"], ["parameters", "Parameters and operating points"], ["run", "Run and evidence"],
  ["review", "Review and freeze"], ["lockfile", "Lockfile"]];

/** First sentence of a package label, for one-line display (the full label is the tooltip). */
export function shortLabel(label: string): string {
  // a full sentence if the first one is short; otherwise the label cut at a word with "…". Never a fragment ending
  // in ":" or ";", which can read as a statement of its own (PR-UI01B-017)
  const m = /^(.{12,90}?\.)(\s|$)/.exec(label);
  if (m && m[1]) return m[1];
  if (label.length <= 90) return label;
  const cut = label.slice(0, 88);
  return cut.slice(0, Math.max(cut.lastIndexOf(" "), 40)).replace(/[\s,;:–-]+$/, "") + " …";
}

export function RevisionPage({ id }: { id: string }) {
  const rev = useLoad(() => get<Revision>(`/revisions/${id}`), "revision:" + id);
  const vid = rev.data?.variant_id;
  const variant = useLoad(() => (vid ? get<Variant>(`/variants/${vid}`) : Promise.resolve(null)), "variant-of:" + (vid ?? ""));
  const pid = variant.data?.product_id;
  const product = useLoad(() => (pid ? get<Product>(`/products/${pid}`) : Promise.resolve(null)), "product-of:" + (pid ?? ""));
  const r = rev.data;
  const w = useWriter(r?.etag ?? null, rev.reload);
  return (
    <section>
      <Crumbs>
        <a href={href.projects()}>Projects</a>
        {product.data && <a href={href.project(product.data.project_id)}>Project</a>}
        {product.data && <a href={href.product(product.data.product_id)}>{product.data.product_code}</a>}
        {variant.data && <a href={href.variant(variant.data.variant_id)}>Variant {variant.data.variant_code}</a>}
      </Crumbs>
      <ErrorBox error={rev.error} />
      {r && (
        <>
          <div className="titleblock" role="group" aria-label="Design">
            <div><span className="tb-label">Design</span>
              <h1 className="tb-value tb-name">{product.data?.product_code ?? ""} {variant.data ? variant.data.variant_code : ""}
                <span className="mono muted small"> {r.revision_id.slice(0, 8)}</span></h1></div>
            <div><span className="tb-label">State</span><span className="tb-value"><StateBadge state={r.state} />
              {r.freeze_class && <span className="small"> {r.freeze_class}</span>}</span></div>
            <div><span className="tb-label">Version</span><span className="tb-value" title="Changes with every edit; protects against two tabs overwriting each other">{r.version}</span></div>
            <div><span className="tb-label">Started from</span>{r.parent_revision_id
              ? <span className="tb-value mono"><a href={href.revision(r.parent_revision_id)}>{r.parent_revision_id.slice(0, 8)}</a></span>
              : <span className="tb-value plain">new design</span>}</div>
            <div><span className="tb-label">Data</span><span className="tb-value">{r.fixture ? <FixtureBadge />
              : r.packages.length ? `${r.packages.length} packages` : <span className="muted">none pinned</span>}</span></div>
          </div>
          {r.fixture && (
            <div className="banner fixture" role="note">
              Built on knowledge packages that contain FIXTURE test data. Results are for trying PEEP out, not for real design
              decisions.
            </div>
          )}
          {r.state === "IN_REVIEW" && <div className="banner note" role="note">In review: the design cannot change. Freeze it, or
            return it to draft to make changes.</div>}
          {w.notice && <div className="banner note" role="status">{w.notice}</div>}
          <ErrorBox error={w.error} />
          {/* keyed by the design: the selected step and the shown run belong to one design, never carried to another */}
          <Workspace key={r.revision_id} r={r} w={w} reload={rev.reload} />
        </>
      )}
    </section>
  );
}

/** The design's steps as tabs, with the S2 chain above them. The lists the chain counts (requirements, allocations,
 *  analyses, contexts) and the element list are read here once per design version and handed to the panels
 *  (PR-UI01B-021); a panel is built on its first visit and then stays, so typed input and shown results survive a
 *  tab switch. */
function Workspace({ r, w, reload }: { r: Revision; w: Writer; reload: () => void }) {
  const [tab, setTab] = useState<Tab>("structure");
  const [visited, setVisited] = useState<Set<Tab>>(() => new Set<Tab>(["structure"]));
  const base = `/revisions/${r.revision_id}`;
  const at = `${r.revision_id}:${r.version}`;
  const elements = useLoad(() => getAll<Element>(`${base}/elements`), `els:${at}`);
  const reqs = useLoad(() => getAll<Requirement>(`${base}/requirements`), `reqs:${at}`);
  const allocs = useLoad(() => getAll<Allocation>(`${base}/allocations`), `allocs:${at}`);
  const analyses = useLoad(() => getAll<Analysis>(`${base}/analyses`), `analyses:${at}`);
  const contexts = useLoad(() => getAll<Context>(`${base}/contexts`), `ctx:${at}`);
  const frozen = r.state === "FROZEN" || r.state === "SUPERSEDED";
  const replays = useLoad(() => (frozen ? get<ReplayReport[]>(`${base}/replays`) : Promise.resolve(null)), `replays:${r.revision_id}:${r.state}`);
  const [shown, setShown] = useState<Remembered | null>(() => recall(r.revision_id));
  const [freeze, setFreeze] = useState<FreezeResult | null>(null);
  // a run this page did not start can still be found through what PEEP names: the freeze result or the latest replay
  const lastReplay = replays.data?.[0]?.runs ?? [];
  const named = freeze?.run_id ?? (lastReplay.find((x) => x.named_by_freeze) ?? lastReplay[0])?.run_id ?? null;
  const remembered: Remembered | null = shown ?? (named ? { id: named, version: null } : null);
  const runId = remembered?.id ?? null;
  const runKey = `run:${runId ?? ""}`;
  const run = settled(useLoad(() => (runId ? get<Run>(`/runs/${runId}`) : Promise.resolve(null)), runKey), runKey);
  // Only a run that PEEP has answered for this reference AND says belongs to this design counts for this design: its
  // chain steps, its evidence and the browser memory. A reference typed by hand may name another design's run; the
  // page then reads and shows nothing further of it (PR-UI02-001).
  const ownedRun = ownRun(run.data, runId, r.revision_id);
  const own = ownedRun !== null;
  const ownId = own ? runId : null;
  const evKey = `evidence:${ownId ?? ""}`;
  const evidence = settled(useLoad(() => (ownId ? get<Evidence>(`/runs/${ownId}/evidence`) : Promise.resolve(null)), evKey), evKey);
  // in review PEEP itself says whether the design's latest run is current (check P7); nothing is stored by this read
  const inReview = r.state === "IN_REVIEW";
  const checkKey = `p7:${at}:${r.state}:${ownId ?? ""}`;
  const check = settled(useLoad(() => (inReview && ownId ? get<ReleaseCheck>(`${base}/release-check`) : Promise.resolve(null)), checkKey), checkKey);
  const fit = ownId ? runFit({ rev: r, runId: ownId, remembered, check, freeze, replays: replays.data }) : null;

  const open = useCallback((t: Tab, anchor?: string) => {
    setTab(t);
    setVisited((v) => (v.has(t) ? v : new Set(v).add(t)));
    if (anchor) window.setTimeout(() => document.getElementById(anchor)?.scrollIntoView?.({ block: "start" }), 0);
  }, []);
  // a reference typed or named again keeps the version this page started it at (PR-UI02-019)
  const keepVersion = useCallback((x: Remembered) => {
    setShown((s) => (x.version === null && s && s.id === x.id ? s : x));
  }, []);
  const openRun = useCallback((id: string) => {
    keepVersion({ id, version: null });
    open("run", "run");
  }, [open, keepVersion]);
  // The browser memory: a reference is stored only after PEEP answered that the run is this design's, and an entry PEEP
  // answers 404 for is removed. A foreign or unknown reference never replaces the design's own (PR-UI02-006).
  const gone = run.error instanceof ApiError && run.error.code === "RESOURCE_NOT_FOUND";
  const shownId = shown?.id ?? null;
  const shownVersion = shown?.version ?? null;
  useEffect(() => {
    if (shownId === null) return;
    if (ownId === shownId) remember(r.revision_id, { id: shownId, version: shownVersion });
    else if (gone && runId === shownId) forget(r.revision_id, shownId);
  }, [r.revision_id, shownId, shownVersion, ownId, gone, runId]);
  const kept = recall(r.revision_id);
  const back = kept && kept.id !== shownId ? () => setShown(kept) : null;

  const steps = chainSteps({ rev: r, reqs, allocs, analyses, contexts, runKnown: own, run, fit, evidence, replays });
  return (
    <>
      <Chain steps={steps} onOpen={(s: Step) => open(s.tab as Tab, s.anchor)} />
      <div className="tabbar">
        <div className="tabs" role="tablist" aria-label="Design steps" onKeyDown={(e) => {
          const i = TABS.findIndex(([k]) => k === tab);
          const next = e.key === "ArrowRight" ? (i + 1) % TABS.length : e.key === "ArrowLeft" ? (i + TABS.length - 1) % TABS.length
            : e.key === "Home" ? 0 : e.key === "End" ? TABS.length - 1 : -1;
          if (next < 0) return;
          e.preventDefault();
          const k = (TABS[next] as [Tab, string])[0];
          open(k);
          document.getElementById(`tab-${k}`)?.focus();
        }}>
          {TABS.map(([k, label], i) => (
            <button key={k} id={`tab-${k}`} role="tab" aria-selected={tab === k} aria-controls={`panel-${k}`}
              tabIndex={tab === k ? 0 : -1} onClick={() => open(k)}>
              <span className="n">{i + 1}</span>{label}
            </button>
          ))}
        </div>
        <button className="secondary tab-reload" onClick={reload} title="Read the latest version of this design">Reload</button>
      </div>
      <div role="tabpanel" id="panel-structure" aria-labelledby="tab-structure" hidden={tab !== "structure"}>
        <Structure rev={r} w={w} version={r.version} elements={elements} />
      </div>
      <div role="tabpanel" id="panel-requirements" aria-labelledby="tab-requirements" hidden={tab !== "requirements"}>
        {visited.has("requirements") && <Requirements rev={r} w={w} reqs={reqs} allocs={allocs} onOpenAllocations={() => open("allocations", "allocations")} />}
      </div>
      <div role="tabpanel" id="panel-allocations" aria-labelledby="tab-allocations" hidden={tab !== "allocations"}>
        {visited.has("allocations") && <Allocations rev={r} w={w} reqs={reqs} allocs={allocs} analyses={analyses} elements={elements}
          onOpenPlan={() => open("plan", "plan")} />}
      </div>
      <div role="tabpanel" id="panel-plan" aria-labelledby="tab-plan" hidden={tab !== "plan"}>
        {visited.has("plan") && <Plan rev={r} w={w} analyses={analyses} allocs={allocs} />}
      </div>
      <div role="tabpanel" id="panel-parameters" aria-labelledby="tab-parameters" hidden={tab !== "parameters"}>
        {visited.has("parameters") && (
          <>
            <OperatingPoints rev={r} w={w} contexts={contexts} />
            <Parameters rev={r} w={w} version={r.version} contexts={contexts} elements={elements} />
          </>
        )}
      </div>
      <div role="tabpanel" id="panel-run" aria-labelledby="tab-run" hidden={tab !== "run"}>
        {visited.has("run") && (
          <>
            <RunPanel rev={r} remembered={remembered} run={run} onRun={keepVersion} onBack={back} fit={fit} check={check}
              onOpenEvidence={() => open("run", "evidence")} onOpenReview={() => open("review", "lifecycle")}
              onOpenStructure={() => open("structure", "structure")} />
            <EvidencePanel runId={ownId} evidence={evidence} />
          </>
        )}
      </div>
      <div role="tabpanel" id="panel-review" aria-labelledby="tab-review" hidden={tab !== "review"}>
        {visited.has("review") && (
          <>
            <Lifecycle rev={r} w={w} onFreeze={setFreeze} onOpenRun={openRun} />
            <Milestones rev={r} w={w} />
            <Replay rev={r} onOpenRun={openRun} onReplayed={replays.reload} />
            <div className="card">
              <h3>Revision record</h3>
              <dl>
                <dt>Created</dt><dd>{when(r.created_at)}</dd>
                {r.frozen_at && <><dt>Frozen</dt><dd>{when(r.frozen_at)}</dd></>}
                {r.rejected_at && <><dt>Rejected</dt><dd>{when(r.rejected_at)}</dd></>}
                <dt>Content hash</dt><dd className="mono">{frozen ? <Value v={r.content_hash} /> : <span className="muted">set at freeze</span>}</dd>
                <dt>Lockfile hash</dt><dd className="mono">{frozen ? <Value v={r.lockfile_hash} /> : <span className="muted">set at freeze</span>}</dd>
              </dl>
            </div>
          </>
        )}
      </div>
      <div role="tabpanel" id="panel-lockfile" aria-labelledby="tab-lockfile" hidden={tab !== "lockfile"}>
        {visited.has("lockfile") && (
          <>
            <Lockfile rev={r} />
            <div className="card">
              <h3>Knowledge packages used</h3>
              {r.packages.length === 0 ? <p className="muted">None yet. Packages are pinned when the structure is built.</p> : (
                <div className="hscroll"><table className="list">
                  <thead><tr><th>Package</th><th>Version</th><th>Label</th></tr></thead>
                  <tbody>
                    {r.packages.map((p) => (
                      <tr key={p.package_id + "@" + p.version}>
                        <td className="mono">{p.package_id}</td><td>{p.version}</td>
                        <td>{p.fixture && <FixtureBadge />} <span className="small label-short" title={p.label}>{shortLabel(p.label)}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table></div>
              )}
            </div>
          </>
        )}
      </div>
    </>
  );
}
