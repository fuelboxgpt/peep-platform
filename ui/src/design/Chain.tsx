import { ApiError, type Context, type Revision } from "../api";
import type { Loaded } from "../common";
import type { Fit } from "./Run";
import { readAssessment, RUN_STATUS, text, type Allocation, type Analysis, type Evidence, type Requirement, type Run } from "./s2";

export type StepState = "done" | "missing" | "attention" | "reading" | "unknown";
export type Step = { key: string; name: string; tab: string; anchor: string; state: StepState; detail: string };
export const STATE_WORD: Record<StepState, string> = { done: "done", missing: "missing", attention: "needs attention", reading: "reading…",
  unknown: "not known" };

const n = (count: number, one: string, many = one + "s") => `${count} ${count === 1 ? one : many}`;
const failed = (l: Loaded<unknown>) => l.error !== null && l.data === null;
const REPRODUCED = ["REPRODUCED", "REPRODUCED_WITHIN_TOLERANCE"];
const notFound = (l: Loaded<unknown>) => l.error instanceof ApiError && l.error.code === "RESOURCE_NOT_FOUND";

/** The S2 chain in its order, each step with what PEEP holds for it now. Counts only: nothing is judged here. */
export function chainSteps(d: { rev: Revision; reqs: Loaded<Requirement[]>; allocs: Loaded<Allocation[]>; analyses: Loaded<Analysis[]>;
  contexts: Loaded<Context[]>; runKnown: boolean; run: Loaded<Run | null>; fit?: Fit | null; evidence: Loaded<Evidence | null>;
  replays: Loaded<{ outcome?: string }[] | null> }): Step[] {
  const list = <T,>(l: Loaded<T[]>, name: string, tab: string, anchor: string, f: (items: T[]) => [StepState, string]): Step => {
    const [state, detail]: [StepState, string] = l.data ? f(l.data) : failed(l) ? ["attention", "could not be read"] : ["reading", ""];
    return { key: anchor, name, tab, anchor, state, detail };
  };
  const frozen = d.rev.state === "FROZEN" || d.rev.state === "SUPERSEDED";
  const run = d.run.data;
  const status = run ? text(run.status) : null;
  const verdict = run ? readAssessment(run).verdict : null;
  // only 404 means "the run stored none"; any other failure is "could not be read" (PR-UI02-004)
  const noEvidence = notFound(d.evidence);
  // "done" only for a run that still fits the design; a stale run, or one PEEP cannot vouch for, needs attention
  // (PR-UI02-003; review decision 4 option a, PROPOSED)
  const fit: Fit = d.fit ?? { fit: "unknown", note: "not known whether it is current" };
  const runWords = `${status ? RUN_STATUS[status] ?? status : "status UNKNOWN"}${verdict ? ", " + verdict : ""}`;
  return [
    list(d.reqs, "Requirements", "requirements", "requirements", (x) => x.length === 0 ? ["missing", "none yet"]
      : ["done", n(x.length, "requirement") + (x.some((r) => r.relation !== "NONE" && r.unknown_reason !== null) ? ", some UNKNOWN" : "")]),
    list(d.allocs, "Allocations", "allocations", "allocations", (x) => {
      if (x.length === 0) return ["missing", "none yet"];
      const blocking = x.filter((a) => (a.blocking ?? []).some((b) => b === true)).length;
      return blocking ? ["attention", `${n(x.length, "allocation")}, ${blocking} with a blocking finding`] : ["done", n(x.length, "allocation")];
    }),
    list(d.analyses, "Analysis plan", "plan", "plan", (x) => {
      const inPlan = x.filter((a) => a.requested);
      const open = inPlan.filter((a) => !a.resolution).length;
      if (inPlan.length === 0) return ["missing", x.length === 0 ? "no analysis offered" : "nothing in the plan"];
      return open ? ["attention", `${n(inPlan.length, "analysis", "analyses")}, ${open} not resolved`] : ["done", `${n(inPlan.length, "analysis", "analyses")}, resolved`];
    }),
    list(d.contexts, "Operating points", "parameters", "operating-points", (x) => {
      const points = x.filter((c) => c.context_type === "OPERATING_POINT").length;
      return points === 0 ? ["missing", "none yet"] : ["done", n(points, "operating point")];
    }),
    // PEEP cannot list a design's runs (UI02-N-01): without a reference the page does not know, which is not "missing"
    { key: "run", name: "Run", tab: "run", anchor: "run", ...(!d.runKnown && failed(d.run) && !notFound(d.run) ? { state: "attention" as const, detail: "could not be read" }
      : !d.runKnown ? { state: "unknown" as const, detail: "no run known to this page" }
      : !run ? { state: "reading" as const, detail: "" }
      : status === "FAILED" ? { state: "attention" as const, detail: runWords }
      : fit.fit === "reading" ? { state: "reading" as const, detail: runWords }
      : fit.fit === "current" ? { state: "done" as const, detail: runWords }
      : { state: "attention" as const, detail: `${runWords}; ${fit.note}` }) },
    { key: "evidence", name: "Evidence", tab: "run", anchor: "evidence", ...(!d.runKnown ? { state: "missing" as const, detail: "comes with a run" }
      : d.evidence.data ? (fit.fit === "current" ? { state: "done" as const, detail: "stored" }
        : fit.fit === "reading" ? { state: "reading" as const, detail: "stored" }
        : { state: "attention" as const, detail: `stored; ${fit.note}` })
      : noEvidence ? { state: "missing" as const, detail: "the run stored none" }
      : failed(d.evidence) ? { state: "attention" as const, detail: "could not be read" } : { state: "reading" as const, detail: "" }) },
    { key: "freeze", name: "Freeze and release check", tab: "review", anchor: "lifecycle", ...(frozen
      ? { state: "done" as const, detail: `frozen${d.rev.freeze_class ? " (" + d.rev.freeze_class + ")" : ""}` }
      : { state: "missing" as const, detail: d.rev.state === "IN_REVIEW" ? "in review, not frozen" : d.rev.state === "REJECTED" ? "rejected" : "not submitted" }) },
    { key: "replay", name: "Replay", tab: "review", anchor: "replay", ...(!frozen ? { state: "missing" as const, detail: "after the freeze" }
      : d.replays.data ? (d.replays.data.length === 0 ? { state: "missing" as const, detail: "not replayed yet" }
        // "done" only when the latest replay reproduced everything; any other outcome needs a look (same rule as the run)
        : { state: REPRODUCED.includes(d.replays.data[0]?.outcome ?? "") ? "done" as const : "attention" as const,
          detail: `${n(d.replays.data.length, "replay")}, latest ${d.replays.data[0]?.outcome ?? "UNKNOWN"}` })
      : failed(d.replays) ? { state: "attention" as const, detail: "could not be read" } : { state: "reading" as const, detail: "" }) },
  ];
}

/** The chain as navigation: requirement → run → evidence → freeze, with the state of each step always visible. */
export function Chain({ steps, onOpen }: { steps: Step[]; onOpen: (s: Step) => void }) {
  return (
    <nav className="chain" aria-label="Design chain">
      <ol>
        {steps.map((s, i) => (
          <li key={s.key} className={"step " + s.state}>
            <button type="button" onClick={() => onOpen(s)} aria-label={`${i + 1}. ${s.name}: ${STATE_WORD[s.state]}${s.detail ? ", " + s.detail : ""}`}>
              <span className="step-name"><span className="n">{i + 1}</span>{s.name}</span>
              <span className="step-state">{STATE_WORD[s.state]}</span>
              {s.detail && <span className="step-detail">{s.detail}</span>}
            </button>
          </li>
        ))}
      </ol>
    </nav>
  );
}
