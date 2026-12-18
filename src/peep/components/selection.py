"""MM-07.06 selection service (task S3-SEL; Rev 3.0 H.5, O.7 WF-06, D.13, B.9; DR-072, PROPOSED).

H.5: "Hard screening precedes ranking, and every rejection is recorded"; "**Candidate evaluation never mutates the design
revision.** Results are stored as RECORD-kind ``candidate_evaluation`` rows linked to a selection report and to the
knowledge versions used. Selecting a candidate is a command that creates a component assignment in DRAFT, with the
decision record attached." D.13: "Every candidate, including the rejected ones with their violated constraint IDs, is
recorded"; "An optimiser's output is a **proposal**, never a SPECIFIED value".

**Request** (``parse_request``). Target ``positions`` (the candidate is assigned at every one, and an applied selection
writes exactly these), optional ``scratch_positions`` (the candidate is placed there in the scratch scope only, never
applied: the CORE_CANDIDATE positions of the G-10 core search, S3-MAG M-02 option b), 1–20 distinct candidate component
revisions, ``criteria`` (rule keys that must be instantiated on the revision and evaluated for every candidate) and 1–4
``objectives``: ``OUTPUT_SUM`` (per context the sum of the method outputs of the named definitions at the target
positions) or ``RULE_MARGIN_MIN`` (the smallest margin of the named rules at the target positions), each with a sense
(MIN or MAX) and an optional context; without a context the worst context counts.

**Scratch scope** (``_evaluate``). One transaction, REPEATABLE READ (one snapshot of the design for every candidate),
always rolled back: WP2's ``scratch_copy`` copies the DRAFT design into a scratch revision of a scratch variant; each
candidate then runs inside a savepoint that is rolled back after its results are read: the candidate is assigned through
WP4A's assignment port at every target and scratch position (the assignment rules are the pre-screen), the envelopes
are regenerated from their stored specification (S3-ENV), and WP5's normal run service runs (``scratch=True``). Only
plain Python values leave the transaction; nothing of the scratch scope is ever committed.

**Hard screen** (``_screen``). A candidate is REJECTED, never ranked, at PRE_SCREEN when the assignment port refuses it
(``ASSIGNMENT_REFUSED`` with the port's code), and at EVALUATION when: the run FAILED; a HARD rule FAILs anywhere (with
rule, position, context, margin); a HARD rule is UNKNOWN or ERROR (with its code, e.g. MISSING_COMPONENT_DATA); a named
criterion has no result; any method output is not OK (UNKNOWN_INPUT, MISSING_COMPONENT_DATA, OUT_OF_MODEL_RANGE,
PARAM_RANGE_VIOLATION, …); any solver-group context did not converge; an objective cannot be computed; the evaluation
itself raised (``EVALUATION_ERROR``). The screen covers the whole run, not only the target positions: a candidate can
change results anywhere downstream, and UNKNOWN is never defaulted. SOFT rule failures are kept as warnings. A
structural finding the design itself has before any part is placed (CV-02, STRUCTURE_UNDETERMINED) cannot be the
candidate's: it is reported to every candidate as a design finding, not a rejection (DR-072 item 4, a general rule kept
by the owner, S4-LOUT Q3 (a)). For example, a topology revision whose output inductor ``l_out`` is in no net gives two
such findings; a later revision that connects it (DR-076) no longer has them.

**Ranking** (``rank``). Pareto front over the objectives of the feasible candidates; a candidate is dominated when
another is no worse in every objective and better in one (exact comparison of the stored floats). Equal objective vectors
are both on the front. Order: objective values in request order (each in its sense), then the component reference, then
the revision id — independent of the order of the request.

**Report.** A content-addressed artefact (WP2's evidence port) with the request, the design snapshot, every candidate's
results, rejections, objectives and run hashes, the front and the software versions; RECORD rows ``comp.selection_report``
and ``comp.candidate_evaluation`` (migration 0024). **Apply** (``apply``) is a separate command: If-Match required, the
design unchanged since the selection (``runs.snapshot``), a feasible candidate, then WP4A's assignment port at every
target position and the decision record (``comp.selection_decision``) in one transaction.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.analysis import rule_instances as wp5_rules
from peep.analysis import runs as wp5_runs
from peep.analysis.evaluator.engine import DESIGN_WIDE
from peep.components import ports as comp_port
from peep.db.session import as_module, scratch_unit_of_work, unit_of_work
from peep.design_model import assignments as wp4a_assign
from peep.design_model import revision_port as wp4a_port
from peep.parameters import revision_port as wp3_port
from peep.parameters.generation import EnvelopeGenerationImpl
from peep.revision import audit as wp2_audit
from peep.revision import evidence as wp2_evidence
from peep.revision import lockfile as wp2_lockfile
from peep.revision import service as wp2_service
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.canonical import canonical_json, sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

SELECTION_VERSION = "1.0.0"
MAX_CANDIDATES = 20                     # synchronous request (OI-143); the time per candidate is in tasks/S3-SEL/RESULT_r1.md
MAX_POSITIONS = 24
MAX_OBJECTIVES = 4
MAX_CRITERIA = 20
OBJECTIVE_KINDS = ("OUTPUT_SUM", "RULE_MARGIN_MIN")
SENSES = ("MIN", "MAX")
CANDIDATE_BUDGET_S = 180                # per candidate when the caller set no deadline
SERIALIZATION_ATTEMPTS = 3
STORED_REJECTIONS = 100                 # per candidate in comp.candidate_evaluation; the artefact keeps all
SECURITY_CODES = ("ARTIFACT_HASH_MISMATCH", "SELECTION_RECORD_MISMATCH")   # audited on apply (PR-S3SEL-003)
SCOPE_NOTE = ("candidate evaluations ran in a scratch copy of the design inside a transaction that was rolled back; "
              "no scratch result is design content, and none was stored as a run of the design")


# ---------------------------------------------------------------------- request
@dataclass(frozen=True)
class Objective:
    name: str
    kind: str
    sense: str
    definitions: tuple[str, ...] = ()
    rules: tuple[str, ...] = ()
    context: str | None = None
    positions: tuple[str, ...] = ()          # PR-S3SEL-001: where to read; empty = the target positions

    def document(self) -> dict[str, Any]:
        d: dict[str, Any] = {"name": self.name, "kind": self.kind, "sense": self.sense}
        d["definitions" if self.kind == "OUTPUT_SUM" else "rules"] = list(
            self.definitions if self.kind == "OUTPUT_SUM" else self.rules)
        if self.context is not None:
            d["context"] = self.context
        if self.positions:
            d["positions"] = list(self.positions)
        return d


@dataclass(frozen=True)
class SelectionRequest:
    positions: tuple[str, ...]
    scratch_positions: tuple[str, ...]
    candidates: tuple[UUID, ...]
    criteria: tuple[str, ...]
    objectives: tuple[Objective, ...]

    def document(self) -> dict[str, Any]:
        return {"positions": list(self.positions), "scratch_positions": list(self.scratch_positions),
                "candidates": [str(x) for x in self.candidates], "criteria": list(self.criteria),
                "objectives": [o.document() for o in self.objectives]}


def _bad(field_name: str, text: str) -> PortError:
    return PortError("REQ_SCHEMA_INVALID", f"{field_name}: {text}", details={"field": field_name})


def _strings(raw: Any, where: str, lo: int, hi: int, *, unique: bool = True) -> tuple[str, ...]:
    if not isinstance(raw, list) or not lo <= len(raw) <= hi:
        raise _bad(where, f"a list of {lo} to {hi} strings")
    for i, x in enumerate(raw):
        if not isinstance(x, str) or not 0 < len(x) <= 400:
            raise _bad(f"{where}[{i}]", "a non-empty string of at most 400 characters")
    if unique and len(set(raw)) != len(raw):
        raise _bad(where, "the entries must be distinct")
    return tuple(raw)


def parse_request(raw: Any) -> SelectionRequest:
    """The request body as a SelectionRequest; REQ_SCHEMA_INVALID naming the field otherwise (shape only: the revision
    checks positions, candidates and criteria)."""
    if not isinstance(raw, dict):
        raise _bad("body", "a JSON object")
    extra = sorted(set(raw) - {"positions", "scratch_positions", "candidates", "criteria", "objectives"})
    if extra:
        raise _bad(extra[0], "not a field of a selection request")
    positions = _strings(raw.get("positions"), "positions", 1, MAX_POSITIONS)
    scratch = _strings(raw.get("scratch_positions", []), "scratch_positions", 0, MAX_POSITIONS)
    if set(positions) & set(scratch):
        raise _bad("scratch_positions", "a position is either a target or a scratch position, not both")
    cands = raw.get("candidates")
    if not isinstance(cands, list) or not 1 <= len(cands) <= MAX_CANDIDATES:
        raise _bad("candidates", f"a list of 1 to {MAX_CANDIDATES} component revision ids")
    ids: list[UUID] = []
    for i, x in enumerate(cands):
        try:
            ids.append(UUID(str(x)) if isinstance(x, str) else UUID(int=-1))
        except ValueError:
            raise _bad(f"candidates[{i}]", "a component revision id (UUID)") from None
    if len(set(ids)) != len(ids):
        raise _bad("candidates", "the candidates must be distinct")
    criteria = _strings(raw.get("criteria", []), "criteria", 0, MAX_CRITERIA)
    objs = raw.get("objectives")
    if not isinstance(objs, list) or not 1 <= len(objs) <= MAX_OBJECTIVES:
        raise _bad("objectives", f"a list of 1 to {MAX_OBJECTIVES} objectives")
    out: list[Objective] = []
    for i, o in enumerate(objs):
        where = f"objectives[{i}]"
        if not isinstance(o, dict):
            raise _bad(where, "an object {name, kind, sense, definitions | rules, context?}")
        kind = o.get("kind")
        if kind not in OBJECTIVE_KINDS:
            raise _bad(f"{where}.kind", f"one of {', '.join(OBJECTIVE_KINDS)}")
        names = "definitions" if kind == "OUTPUT_SUM" else "rules"
        allowed = {"name", "kind", "sense", names, "context", "positions"}
        extra = sorted(set(o) - allowed)
        if extra:
            raise _bad(f"{where}.{extra[0]}", f"not a field of a {kind} objective")
        name = o.get("name")
        if not isinstance(name, str) or not 0 < len(name) <= 60:
            raise _bad(f"{where}.name", "a non-empty name of at most 60 characters")
        if o.get("sense") not in SENSES:
            raise _bad(f"{where}.sense", "MIN or MAX")
        if kind == "RULE_MARGIN_MIN" and o["sense"] != "MAX":       # PR-S3SEL-005 (c): more margin is better
            raise _bad(f"{where}.sense", "a RULE_MARGIN_MIN objective is the smallest margin, so its sense is MAX")
        ctx = o.get("context")
        if ctx is not None and (not isinstance(ctx, str) or not 0 < len(ctx) <= 200):
            raise _bad(f"{where}.context", "an operating context key")
        keys = _strings(o.get(names), f"{where}.{names}", 1, 10)
        at = _strings(o.get("positions", []), f"{where}.positions", 0, MAX_POSITIONS)
        for j, p in enumerate(at):                 # PR-S3SEL-001: e.g. the G-10 slot that designs the candidate core
            if p not in positions and p not in scratch:
                raise _bad(f"{where}.positions[{j}]", "a target or scratch position of this request")
        out.append(Objective(name, kind, o["sense"], keys if kind == "OUTPUT_SUM" else (),
                             keys if kind == "RULE_MARGIN_MIN" else (), ctx, at))
    if len({o.name for o in out}) != len(out):
        raise _bad("objectives", "the objective names must be distinct")
    return SelectionRequest(positions, scratch, tuple(ids), criteria, tuple(out))


# ---------------------------------------------------------------------- evaluation records (plain values)
@dataclass
class Candidate:
    ordinal: int
    id: UUID
    reference: str
    content_hash: str | None                 # None: an OPEN revision (refused by the pre-screen)
    approval: str
    fixture: bool
    stage: str = "EVALUATION"
    rejections: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    objectives: dict[str, dict[str, Any]] = field(default_factory=dict)
    run: dict[str, Any] | None = None
    result_digest: str | None = None
    rule_results: list[dict[str, Any]] = field(default_factory=list)
    solver_groups: list[dict[str, Any]] = field(default_factory=list)
    outputs: list[dict[str, Any]] = field(default_factory=list)
    outcome: str = "REJECTED"
    front_rank: int | None = None
    dominated_by: list[str] = field(default_factory=list)
    winding: dict[str, Any] | None = None

    @property
    def feasible(self) -> bool:
        return not self.rejections

    def document(self) -> dict[str, Any]:
        return {"ordinal": self.ordinal, "component_revision_id": str(self.id), "reference": self.reference,
                "content_hash": self.content_hash, "approval": self.approval, "fixture": self.fixture,
                "validation_state": "CANDIDATE", "stage": self.stage, "outcome": self.outcome,
                "front_rank": self.front_rank, "dominated_by": self.dominated_by, "rejections": self.rejections,
                "warnings": self.warnings, "objectives": self.objectives, "run": self.run,
                "result_digest": self.result_digest, "rule_results": self.rule_results,
                "solver_groups": self.solver_groups, "outputs": self.outputs, "winding_check": self.winding}


def _covers(rule_path: str, positions: tuple[str, ...]) -> bool:
    """A rule result at ``rule_path`` belongs to the target positions: at one of them, or at a stage containing one."""
    return any(rule_path == p or p.startswith(rule_path + "/") for p in positions)


def _worst(per: dict[str, float], sense: str) -> tuple[float, str]:
    """(value, governing context) — the worst context for the sense; ties by context key."""
    keys = sorted(per)
    pick = max if sense == "MIN" else min
    v = pick(per[k] for k in keys)
    return v, next(k for k in keys if per[k] == v)


def objective_value(o: Objective, positions: tuple[str, ...], outputs: list[dict[str, Any]],
                    results: list[dict[str, Any]], contexts: list[str]) -> tuple[dict[str, Any] | None, str | None]:
    """({value, unit, context, per_context}, None) or (None, why it cannot be computed). The objective's own
    ``positions`` replace the target positions when given (PR-S3SEL-001)."""
    positions = o.positions or positions
    if o.context is not None and o.context not in contexts:
        return None, f"context {o.context} is not an operating context of the run"
    if o.kind == "OUTPUT_SUM":
        per: dict[str, float] = {}
        units = set()
        for ck in ([o.context] if o.context else contexts):
            total = 0.0
            for p in positions:
                for d in o.definitions:
                    hit = [x for x in outputs if x["definition"] == d and x["element_path"] == p and x["context_key"] == ck]
                    if len(hit) != 1:
                        return None, (f"{len(hit)} outputs of {d} at {p} in {ck} (exactly one is needed)")
                    if hit[0]["status"] != "OK" or hit[0]["value"] is None:
                        return None, f"{d} at {p} in {ck} is {hit[0]['status']}"
                    units.add(hit[0]["unit"])
                    total += hit[0]["value"]
            per[ck] = total
        if len(units) != 1:
            return None, f"the summed outputs have different units {sorted(u or '' for u in units)}"
        value, gov = _worst(per, o.sense) if o.context is None else (per[o.context], o.context)
        return {"value": value, "unit": units.pop(), "context": gov, "per_context": per}, None
    hit = [r for r in results if r["constraint_key"] in o.rules and _covers(r["stage_path"], positions)
           and (o.context is None or r["context_key"] == o.context)]
    if not hit:
        return None, f"no result of {', '.join(o.rules)} at the target positions"
    if any(r["margin"] is None for r in hit):
        return None, "a result of " + ", ".join(o.rules) + " has no margin"
    units = {r["margin_unit"] for r in hit}
    if len(units) != 1:
        return None, f"the margins have different units {sorted(u or '' for u in units)}"
    per = {}
    for r in hit:
        ck = r["context_key"] or "ENVELOPE"
        per[ck] = min(per.get(ck, float("inf")), r["margin"])
    keys = sorted(per)
    v = min(per[k] for k in keys)
    return {"value": v, "unit": units.pop(), "context": next(k for k in keys if per[k] == v), "per_context": per}, None


def screen(req: SelectionRequest, cand: Candidate, run: wp5_runs.RunInfo, outputs: list[dict[str, Any]],
           results: list[dict[str, Any]], groups: list[dict[str, Any]], design_findings: tuple[str, ...] = ()) -> None:
    """The evaluation screen and the objectives of one candidate (see the module docstring). ``design_findings``: the
    design's own structural findings (CV-02, STRUCTURE_UNDETERMINED) read in the selection's snapshot."""
    rej = cand.rejections
    if run.status == "FAILED":
        rej.append({"reason": "RUN_FAILED", "detail": [f for f in run.findings if f.startswith("FAILED")] or
                    list(run.findings)})
        return
    for r in results:
        where = {"rule": r["constraint_key"], "position": r["stage_path"], "context": r["context_key"]}
        if r["severity"] == "HARD" and r["result"] == "FAIL":
            rej.append({"reason": "HARD_RULE_FAIL", **where, "margin": r["margin"], "unit": r["margin_unit"]})
        elif r["severity"] == "HARD" and r["result"] in ("UNKNOWN", "ERROR"):
            rej.append({"reason": f"HARD_RULE_{r['result']}", **where, "code": r["code"]})
        elif r["result"] in ("FAIL", "UNKNOWN", "ERROR"):
            cand.warnings.append(f"{r['severity']} {r['result']}{' ' + r['code'] if r['code'] else ''}: "
                                 f"{r['constraint_key']} at {r['stage_path']}"
                                 + (f" in {r['context_key']}" if r["context_key"] else ""))
    for key in req.criteria:
        if not any(r["constraint_key"] == key for r in results):
            rej.append({"reason": "CRITERION_NOT_EVALUATED", "rule": key})
    for g in groups:
        for c in g.get("contexts", []):
            if c.get("status") != "CONVERGED":
                rej.append({"reason": "SOLVER_NOT_CONVERGED", "group": g.get("group"), "context": c.get("context_key"),
                            "status": c.get("status"), "iterations": c.get("iterations"), "detail": c.get("reason")})
    for o in outputs:
        if o["status"] != "OK":
            rej.append({"reason": "METHOD_OUTPUT_NOT_OK", "analysis": o["binding_key"], "output": o["output"],
                        "position": o["element_path"], "context": o["context_key"], "status": o["status"]})
    # PR-S3SEL-004: the run's own verdict. A structural finding of the design itself (the same before any part is
    # placed, so it cannot be the candidate's) is reported to every candidate as a design finding; every other reason
    # for a verdict other than FEASIBLE rejects the candidate (DR-072 item 4, SEL-04).
    if run.assessment != "FEASIBLE":
        shared = {f"STRUCTURAL FINDING: {x}" for x in design_findings}
        rest = [r for r in run.assessment_reasons if r not in shared]
        cand.warnings += [f"DESIGN FINDING (the same for every candidate): {r}" for r in run.assessment_reasons
                          if r in shared]
        if rest or not run.assessment_reasons:
            rej.append({"reason": f"RUN_ASSESSMENT_{run.assessment or 'MISSING'}", "detail": rest})
    contexts = sorted({o["context_key"] for o in outputs})
    for obj in req.objectives:
        val, why = objective_value(obj, req.positions, outputs, results, contexts)
        if val is None:
            rej.append({"reason": "OBJECTIVE_UNAVAILABLE", "objective": obj.name, "detail": why})
        else:
            cand.objectives[obj.name] = val


def _entered(bindings: dict[str, Any], key: str, ck: str) -> float | None:
    """The value a run read for ``key`` in context ``ck`` (the context layer, else DESIGN_WIDE), from its input document."""
    v = (bindings.get("__contexts__", {}).get(ck) or {}).get(key, bindings.get(key))
    q = v.get("qty") if isinstance(v, dict) else None
    return q.get("value") if isinstance(q, dict) else None


def winding_check(target: str, slot: str, outputs: list[dict[str, Any]], bindings: dict[str, Any]) -> dict[str, Any]:
    """PR-S3SEL-001: the winding entered at the output inductor (turns, conductor area) against the winding G-10 designs
    for this core in its slot, per context (G-10 designs per operating point, the inductor has one winding). A context
    matches when the turns differ by less than 0.5 and the area by at most 0.1 %. ``fits`` is False when no context
    matches — the entered winding is not G-10's design of this core at any point; an applied selection then carries the
    finding WINDING_NOT_DESIGNED_FOR_CORE (DR-072 item 8). The designed conductor area is the output named ``a_cu`` of
    the same binding (the method run that designed the turns) in the same context — found by the method's output name,
    never by a topology-specific definition key (S4-FIX, SG-7, owner answer Q6 a)."""
    per: dict[str, dict[str, Any]] = {}
    fits = False
    for o in outputs:
        if o["element_path"] == slot and o["definition"] == "pos.core_candidate.n_turns":
            ck = o["context_key"]
            area = next((x["value"] for x in outputs if x["output"] == "a_cu" and x["binding_key"] == o["binding_key"]
                         and x["context_key"] == ck), None)
            e_n, e_a = _entered(bindings, f"pos.inductor.n_turns@{target}", ck), \
                _entered(bindings, f"pos.inductor.a_cu@{target}", ck)
            ok = (o["value"] is not None and e_n is not None and abs(o["value"] - e_n) < 0.5
                  and area is not None and e_a is not None and abs(area - e_a) <= 1e-3 * abs(area))
            fits = fits or ok
            per[ck] = {"designed_turns": o["value"], "entered_turns": e_n, "designed_a_cu": area, "entered_a_cu": e_a,
                       "fits": ok}
    return {"position": target, "slot": slot, "fits": fits, "matching_contexts": sorted(k for k, v in per.items()
                                                                                        if v["fits"]),
            "per_context": per}


def result_digest(outputs: list[dict[str, Any]], results: list[dict[str, Any]], groups: list[dict[str, Any]]) -> str:
    """SHA-256 of every output and rule result of a candidate's run, keyed by paths and context keys only (no row ids),
    so the same candidate on the same design state gives the same digest (acceptance 6)."""
    return sha256_hex({
        "outputs": sorted([o["binding_key"], o["output"], o["context_key"], o["value"], o["unit"], o["status"]]
                          for o in outputs),
        "results": sorted([r["constraint_key"], r["stage_path"], r["context_key"] or "", r["result"], r["code"] or "",
                           r["margin"]] for r in results),
        "solver_groups": groups})


# ---------------------------------------------------------------------- ranking (pure)
def _key(c: Candidate, objectives: tuple[Objective, ...]) -> tuple:
    return (tuple(c.objectives[o.name]["value"] * (1 if o.sense == "MIN" else -1) for o in objectives),
            c.reference, str(c.id))


def dominates(a: Candidate, b: Candidate, objectives: tuple[Objective, ...]) -> bool:
    """a is no worse than b in every objective and better in at least one."""
    better = False
    for o in objectives:
        x, y = a.objectives[o.name]["value"], b.objectives[o.name]["value"]
        if (x > y if o.sense == "MIN" else x < y):
            return False
        if x != y:
            better = True
    return better


def rank(cands: list[Candidate], objectives: tuple[Objective, ...]) -> list[Candidate]:
    """Set outcome, front rank and dominated_by of every candidate; return the front in rank order."""
    feasible = sorted((c for c in cands if c.feasible), key=lambda c: _key(c, objectives))
    for c in feasible:
        c.dominated_by = [str(d.id) for d in feasible if d is not c and dominates(d, c, objectives)]
    front = [c for c in feasible if not c.dominated_by]
    for i, c in enumerate(front, 1):
        c.outcome, c.front_rank = "PARETO", i
    for c in feasible:
        if c.dominated_by:
            c.outcome = "DOMINATED"
    for c in cands:
        if not c.feasible:
            c.outcome, c.front_rank, c.dominated_by = "REJECTED", None, []
    return front


def binding_constraints(cands: list[Candidate]) -> list[dict[str, Any]]:
    """O.7 failures "empty set with the binding constraints listed": per reason (and rule or code), how many candidates
    it rejected."""
    count: dict[tuple[str, str], set[UUID]] = {}
    for c in cands:
        for r in c.rejections:
            what = r.get("rule") or r.get("code") or r.get("status") or r.get("objective") or ""
            count.setdefault((r["reason"], what), set()).add(c.id)
    return [{"reason": k[0], "what": k[1], "candidates": len(v)} for k, v in sorted(count.items())]


# ---------------------------------------------------------------------- service
@dataclass(frozen=True)
class SelectionInfo:
    id: UUID
    revision: UUID
    status: str
    request: dict[str, Any]
    counts: dict[str, int]
    design_version: int
    design_snapshot: dict[str, Any]
    candidate_set_hash: str
    artifact_id: UUID
    artifact_sha256: str
    software: dict[str, Any]
    started_at: datetime
    completed_at: datetime
    candidates: tuple[dict[str, Any], ...] = ()
    decision: dict[str, Any] | None = None


class SelectionServiceImpl:
    """MOD-07's selection service (MM-07.06, I-13 ``screen`` / ``evaluate_candidates``). Role ``peep_wp6`` for its own
    tables; the design through WP2's, WP4A's, WP3's and WP5's ports."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp6", self.tenant)

    # ------------------------------------------------------------------ start
    def start(self, ctx: CallContext, revision: UUID, idempotency_key: str, raw: Any) -> tuple[SelectionInfo, bool]:
        """(report, created). Evaluates every candidate and stores the report. The same key with the same request
        returns the stored report; with another request IDEMPOTENCY_KEY_REUSED.

        Timeout: 180 s per candidate when the caller set no deadline. Errors: REVISION_NOT_FOUND, REVISION_FROZEN,
        REVISION_NOT_EDITABLE, STATUS_NOT_PERMITTED (AI actor), REQ_SCHEMA_INVALID, IDEMPOTENCY_KEY_REUSED,
        COPY_VERIFICATION_FAILED, REVISION_CONFLICT (the snapshot met concurrent changes three times)."""
        ctx.check("start_selection")
        if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= 200:
            raise PortError("REQ_SCHEMA_INVALID", "an Idempotency-Key header of 1 to 200 characters is required")
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot start a selection (it runs calculations; N-01)",
                            details={"status": "SELECT", "actor_kind": "AI"})
        req = parse_request(raw)
        rdoc = req.document()
        rhash = sha256_hex(rdoc)
        started = datetime.now(UTC)
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if wp2.revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            old = self._by_key(c, revision, idempotency_key, rhash)
            if old is not None:
                return old, False
            with as_module(c, "peep_wp2"):
                wp2.require_draft(c, revision)
            infos, slot = self._check(c, revision, req)
        cands = self._evaluate(ctx, revision, req, infos, slot)
        design = cands.pop()                                      # the design snapshot travels last
        rows: list[Candidate] = cands
        front = rank(rows, req.objectives)
        status = "COMPLETED" if front else "EMPTY_FEASIBLE_SET"
        counts = {"candidates": len(rows), "rejected": sum(1 for c in rows if c.outcome == "REJECTED"),
                  "dominated": sum(1 for c in rows if c.outcome == "DOMINATED"), "pareto": len(front)}
        manifests = [c.run["runtime_manifest"] for c in rows if c.run and c.run.get("runtime_manifest")]
        software = {"selection_service": SELECTION_VERSION,
                    "run_runtime": manifests[0] if manifests else None,
                    "runtimes_identical": all(m == manifests[0] for m in manifests)}
        cset = sha256_hex(sorted([str(c.id), c.content_hash] for c in rows))
        doc = {"kind": "SELECTION_REPORT", "scope": SCOPE_NOTE, "request": rdoc, "request_hash": rhash,
               "candidate_set_hash": cset, "design": design,
               "status": status, "counts": counts, "binding_constraints": binding_constraints(rows),
               "front": [str(c.id) for c in front],
               "dominated": [{"component_revision_id": str(c.id), "dominated_by": c.dominated_by}
                             for c in sorted(rows, key=lambda x: x.ordinal) if c.outcome == "DOMINATED"],
               "rejected": [str(c.id) for c in sorted(rows, key=lambda x: x.ordinal) if c.outcome == "REJECTED"],
               "candidates": [c.document() for c in sorted(rows, key=lambda x: x.ordinal)],
               "software": software}
        content = canonical_json(doc)
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                art, sha = wp2_evidence.store_artifact(c, self.tenant, content)
            sid = uuid.uuid4()
            got = c.execute(
                "INSERT INTO comp.selection_report (tenant_id, id, design_revision_id, idempotency_key, request_hash, "
                "request, candidate_set_hash, design_version, design_snapshot, status, counts, artifact_id, "
                "artifact_sha256, software, actor_id, started_at, completed_at) VALUES "
                "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,clock_timestamp()) "
                "ON CONFLICT (design_revision_id, idempotency_key) DO NOTHING RETURNING id",
                (self.tenant, sid, revision, idempotency_key, rhash, Jsonb(rdoc), cset, design["version"],
                 Jsonb(design), status, Jsonb(counts), art, sha, Jsonb(software), ctx.actor.id, started)).fetchone()
            if got is None:                                   # a concurrent request with the same key stored first
                old = self._by_key(c, revision, idempotency_key, rhash)
                assert old is not None
                return old, False
            for x in rows:
                stored = x.rejections if len(x.rejections) <= STORED_REJECTIONS else (
                    x.rejections[:STORED_REJECTIONS]
                    + [{"reason": "TRUNCATED", "omitted": len(x.rejections) - STORED_REJECTIONS,
                        "detail": "every rejection is in the report artefact"}])
                c.execute("INSERT INTO comp.candidate_evaluation (tenant_id, id, selection_report_id, "
                          "component_revision_id, ordinal, stage, outcome, front_rank, rejections, objectives, dominated_by, "
                          "result_digest, run_hashes, component_content_hash, approval, fixture) VALUES "
                          "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, uuid.uuid4(), sid, x.id, x.ordinal, x.stage, x.outcome, x.front_rank,
                           Jsonb(stored), Jsonb(x.objectives), Jsonb(x.dominated_by), x.result_digest,
                           Jsonb(x.run) if x.run else None, x.content_hash, x.approval, x.fixture))
            return self._info(c, sid), True

    def _by_key(self, c, revision: UUID, key: str, rhash: str) -> SelectionInfo | None:
        row = c.execute("SELECT id, request_hash FROM comp.selection_report WHERE design_revision_id = %s "
                        "AND idempotency_key = %s", (revision, key)).fetchone()
        if row is None:
            return None
        if row[1].strip() != rhash:
            raise PortError("IDEMPOTENCY_KEY_REUSED", f"key {key} was used for another selection request",
                            details={"key": key})
        return self._info(c, row[0])

    def _check(self, c, revision: UUID, req: SelectionRequest) -> tuple[dict[UUID, comp_port.Pinnable], str | None]:
        """Positions, candidates, criteria, objective contexts and margin units against the revision (422 naming the
        field). Returns the candidates' library records and the G-10 slot whose winding design the applied core is
        compared with (PR-S3SEL-001; None unless the target is an output inductor with a CORE_CANDIDATE scratch
        position)."""
        with as_module(c, "peep_wp4a"):
            roles = wp4a_port.component_positions(c, revision)
        for where, paths in (("positions", req.positions), ("scratch_positions", req.scratch_positions)):
            for i, p in enumerate(paths):
                if p not in roles:
                    raise _bad(f"{where}[{i}]", f"{p} is not a position with a component role in revision {revision}")
        target_roles = {roles[p] for p in req.positions}
        if len(target_roles) != 1:
            raise _bad("positions", f"the target positions have different component roles {sorted(target_roles)}; one "
                       "selection is for one role")
        infos: dict[UUID, comp_port.Pinnable] = {}
        for i, cid in enumerate(req.candidates):
            try:
                infos[cid] = comp_port.pinnable(c, cid)
            except PortError:
                raise _bad(f"candidates[{i}]", f"{cid} is not a component revision of the library") from None
        with as_module(c, "peep_wp5"):
            have = wp5_rules.instantiated(c, revision)
            units = wp5_rules.rule_units(c, revision)
        for i, key in enumerate(req.criteria):
            if key not in have:
                raise _bad(f"criteria[{i}]", f"rule {key} is not instantiated on revision {revision}")
        with as_module(c, "peep_wp3"):
            contexts = {k for _, k, _ in wp3_port.contexts(c, revision)} | {DESIGN_WIDE}
        for i, o in enumerate(req.objectives):
            for j, key in enumerate(o.rules):
                if key not in have:
                    raise _bad(f"objectives[{i}].rules[{j}]", f"rule {key} is not instantiated on revision {revision}")
            mixed = sorted({u or "" for key in o.rules for u in units.get(key, set())})
            if len(mixed) > 1:                                   # PR-S3SEL-005 (b)
                raise _bad(f"objectives[{i}].rules", f"the margins of {', '.join(o.rules)} have different units "
                           f"{mixed}; one RULE_MARGIN_MIN objective compares margins of one unit")
            if o.context is not None and o.context not in contexts:      # PR-S3SEL-005 (a)
                raise _bad(f"objectives[{i}].context", f"{o.context} is not an operating context of revision {revision}")
        slot = None
        if roles[req.positions[0]] == "OUTPUT_INDUCTOR":
            slot = next((p for p in req.scratch_positions if roles[p] == "CORE_CANDIDATE"), None)
        return infos, slot

    # ------------------------------------------------------------------ scratch scope
    def _evaluate(self, ctx: CallContext, revision: UUID, req: SelectionRequest,
                  infos: dict[UUID, comp_port.Pinnable], slot: str | None) -> list[Any]:
        conn = self.conn
        old = conn.isolation_level
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ      # one snapshot for every candidate
        try:
            for attempt in range(SERIALIZATION_ATTEMPTS):
                try:
                    return self._scratch(ctx, revision, req, infos, slot)
                except psycopg.errors.SerializationFailure as e:
                    if attempt == SERIALIZATION_ATTEMPTS - 1:
                        raise PortError("REVISION_CONFLICT", "the selection's snapshot met concurrent changes three "
                                        "times; try again") from e
        finally:
            conn.isolation_level = old
        raise AssertionError("unreachable")

    def _scratch(self, ctx: CallContext, revision: UUID, req: SelectionRequest,
                 infos: dict[UUID, comp_port.Pinnable], slot: str | None) -> list[Any]:
        conn = self.conn
        sctx = replace(ctx, expected_version=None)              # the scratch revision is the service's own
        out: list[Any] = []
        with conn.transaction(force_rollback=True):             # nothing of the scratch scope ever commits (H.5)
            conn.execute("SELECT set_config('peep.tenant_id', %s, true)", (str(self.tenant),))
            with scratch_unit_of_work(conn, "peep_wp2") as c:
                wp2.require_draft(c, revision)
                version = wp2.revision_version(c, revision)       # read, not locked: the snapshot is the guard
                sections = wp2_lockfile.sections(c, revision)
                lf_hash = sha256_hex(sections)
                with as_module(c, "peep_wp5"):
                    in_hash, plan_hash = wp5_runs.snapshot(c, revision)
                    design_findings = tuple(wp5_runs.structural_findings(c, revision))
                with as_module(c, "peep_wp4a"):                   # PR-S3SEL-010 (b): read inside the snapshot
                    current = {a.path: a.multiplicity for a in wp4a_port.assignments(c, revision)}
                multiplicity = {p: current.get(p, 1) for p in (*req.positions, *req.scratch_positions)}
                scratch = wp2_service.scratch_copy(c, self.tenant, sctx, revision)
            gen = EnvelopeGenerationImpl(conn, self.tenant, scratch=True)
            envelopes = [e.id for e in gen.list(sctx, scratch) if e.generation]
            runs = wp5_runs.RunServiceImpl(conn, self.tenant, scratch=True)
            for i, cid in enumerate(req.candidates, 1):
                ctx.check("evaluate_candidates")
                p = infos[cid]
                cand = Candidate(i, cid, p.reference, p.content_hash, p.approval, p.fixture)
                cctx = sctx if ctx.deadline is not None else sctx.with_budget(CANDIDATE_BUDGET_S)
                t0 = time.perf_counter()
                try:
                    with conn.transaction(force_rollback=True):   # each candidate starts from the same copy
                        self._candidate(cctx, scratch, req, cand, multiplicity, gen, envelopes, runs, i,
                                        design_findings, slot)
                except PortError as e:
                    if e.code in ("OPERATION_CANCELLED",):
                        raise
                    cand.rejections.append({"reason": "EVALUATION_ERROR", "code": e.code, "detail": str(e)})
                if cand.run is not None:
                    cand.run["seconds"] = round(time.perf_counter() - t0, 3)
                out.append(cand)
        # PR-S3SEL-009: the package and method versions the candidates were evaluated with (lockfile A and C)
        out.append({"revision": str(revision), "version": version, "input_snapshot_hash": in_hash,
                    "plan_hash": plan_hash, "lockfile_hash": lf_hash, "multiplicity": multiplicity,
                    "structural_findings": list(design_findings),
                    "lockfile_sections": {"A": sections.get("A"), "C": sections.get("C")}})
        return out

    def _candidate(self, ctx: CallContext, scratch: UUID, req: SelectionRequest, cand: Candidate,
                   multiplicity: dict[str, int], gen: EnvelopeGenerationImpl, envelopes: list[UUID],
                   runs: wp5_runs.RunServiceImpl, i: int, design_findings: tuple[str, ...] = (),
                   slot: str | None = None) -> None:
        conn = self.conn
        for path in (*req.positions, *req.scratch_positions):
            try:
                with scratch_unit_of_work(conn, "peep_wp4a") as c:
                    wp4a_assign.assign_position(c, self.tenant, ctx, scratch, path, cand.id, multiplicity[path])
            except PortError as e:                            # the assignment rules are the pre-screen
                cand.stage = "PRE_SCREEN"
                cand.rejections.append({"reason": "ASSIGNMENT_REFUSED", "position": path, "code": e.code,
                                        "detail": str(e)})
                return
        regenerated = []
        for env in envelopes:                                 # S3-ENV: regenerate from the stored specification
            g = gen.generate(ctx, env, None)
            regenerated.append({"envelope": g.envelope.key, "added": g.added, "removed": g.removed, "kept": len(g.kept)})
        with scratch_unit_of_work(conn, "peep_wp5") as c:         # each candidate starts from the clean copy
            clean = wp5_runs.latest_run(c, scratch) is None
        run, _ = runs.start(ctx, scratch, f"selection-candidate-{i}")
        outs, res = runs.results(ctx, run.id)
        groups: list[dict[str, Any]] = []
        paths: dict[tuple[str, str], str] = {}
        bindings: dict[str, Any] = {}
        if run.status != "FAILED":
            _, content, links = runs.evidence(ctx, run.id)
            doc = json.loads(content)
            groups = doc.get("outputs", {}).get("solver_groups", []) or []
            bindings = doc.get("inputs", {}).get("bindings", {}) or {}
            paths = {(k["binding_key"], k["output"]): k["element_path"] for k in links
                     if k.get("target_kind") == "METHOD_OUTPUT"}
        outputs = [o | {"element_path": paths.get((o["binding_key"], o["output"]))} for o in outs]
        results = [{k: r[k] for k in ("constraint_key", "stage_path", "severity", "context_key", "result", "code",
                                       "margin", "margin_unit", "governing_context_key")} for r in res]
        cand.run = {"status": run.status, "plan_hash": run.plan_hash, "input_snapshot_hash": run.input_snapshot_hash,
                    "lockfile_hash": run.lockfile_hash, "output_hash": run.output_hash,
                    "runtime_manifest": run.runtime_manifest, "findings": list(run.findings),
                    "assessment": run.assessment, "assessment_reasons": list(run.assessment_reasons),
                    "envelopes_regenerated": regenerated, "started_from_clean_copy": clean,
                    "note": "scratch run, rolled back: not a run of the design"}
        cand.result_digest = result_digest(outputs, results, groups)
        cand.rule_results = results
        cand.solver_groups = groups
        own = set(req.positions) | set(req.scratch_positions)
        cand.outputs = [o for o in outputs if o["element_path"] in own or o["status"] != "OK"]
        if slot is not None:
            cand.winding = winding_check(req.positions[0], slot, outputs, bindings)
        screen(req, cand, run, outputs, results, groups, design_findings)

    # ------------------------------------------------------------------ reads
    def get(self, ctx: CallContext, selection: UUID) -> SelectionInfo:
        ctx.with_budget(5).check("get_selection")
        with self._uow() as c:
            return self._info(c, selection)

    def list(self, ctx: CallContext, revision: UUID) -> list[SelectionInfo]:
        ctx.with_budget(5).check("list_selections")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                if wp2.revision_state(c, revision) is None:
                    raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            return [self._info(c, r[0], full=False) for r in c.execute(
                "SELECT id FROM comp.selection_report WHERE design_revision_id = %s ORDER BY completed_at DESC, id",
                (revision,)).fetchall()]

    def document(self, ctx: CallContext, selection: UUID) -> tuple[SelectionInfo, dict[str, Any], bool]:
        """(report, artefact document re-hashed on read, current): current = the revision is a DRAFT whose input and
        plan hashes still equal the selection's design snapshot and the selection was not applied."""
        ctx.with_budget(10).check("get_selection")
        with self._uow() as c:
            info = self._info(c, selection)
            with as_module(c, "peep_wp2"):
                content, _, _ = wp2_evidence.read_artifact(c, info.artifact_id)
                state = wp2.revision_state(c, info.revision)
            current = False
            if state == "DRAFT" and info.decision is None:
                with as_module(c, "peep_wp5"):
                    current = list(wp5_runs.snapshot(c, info.revision)) == [
                        info.design_snapshot["input_snapshot_hash"], info.design_snapshot["plan_hash"]]
            return info, json.loads(content), current

    def _info(self, c, selection: UUID, full: bool = True) -> SelectionInfo:
        r = c.execute("SELECT id, design_revision_id, status, request, counts, design_version, design_snapshot, "
                      "candidate_set_hash, artifact_id, artifact_sha256, software, started_at, completed_at "
                      "FROM comp.selection_report WHERE id = %s", (selection,)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"selection {selection} not found",
                            details={"kind": "selection", "id": str(selection)})
        cands: tuple[dict[str, Any], ...] = ()
        if full:
            cols = ("component_revision_id", "ordinal", "stage", "outcome", "front_rank", "rejections", "objectives",
                    "dominated_by", "result_digest", "run_hashes", "component_content_hash", "approval", "fixture")
            cands = tuple(dict(zip(cols, x, strict=True)) for x in c.execute(
                f"SELECT {', '.join(cols)} FROM comp.candidate_evaluation WHERE selection_report_id = %s "
                "ORDER BY ordinal", (selection,)).fetchall())
            refs = {}
            for x in cands:
                refs[x["component_revision_id"]] = comp_port.pinnable(c, x["component_revision_id"]).reference
            cands = tuple(x | {"reference": refs[x["component_revision_id"]],
                               "component_content_hash": x["component_content_hash"] and x["component_content_hash"].strip(),
                               "result_digest": x["result_digest"] and x["result_digest"].strip()} for x in cands)
        d = c.execute("SELECT component_revision_id, positions, rationale, on_front, design_version, actor_id, decided_at, "
                      "findings FROM comp.selection_decision WHERE selection_report_id = %s", (selection,)).fetchone()
        decision = None if d is None else {"component_revision_id": d[0], "positions": d[1], "rationale": d[2],
                                           "on_front": d[3], "design_version": d[4], "actor_id": d[5],
                                           "decided_at": d[6], "validation_state": "SELECTED", "findings": d[7]}
        return SelectionInfo(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7].strip(), r[8], r[9].strip(), r[10], r[11],
                             r[12], cands, decision)

    # ------------------------------------------------------------------ apply (H.5 "a command")
    def apply(self, ctx: CallContext, selection: UUID, component_revision: UUID, rationale: Any
              ) -> tuple[SelectionInfo, list[wp4a_assign.AssignmentInfo]]:
        """Assign the chosen candidate at every target position of the selection, through WP4A's assignment port, with
        the decision record, in one transaction. If-Match (``ctx.expected_version``) is required. The candidate's
        outcome is taken from the verified report artefact and must equal its record row (PR-S3SEL-003): a tampered
        artefact or a row that differs from it is refused (ARTIFACT_HASH_MISMATCH, SELECTION_RECORD_MISMATCH) and
        written to the audit log as a security event.

        Timeout: 30 s. Errors: RESOURCE_NOT_FOUND, PRECONDITION_REQUIRED, REQ_SCHEMA_INVALID, SELECTION_CANDIDATE_REJECTED,
        SELECTION_ALREADY_APPLIED, SELECTION_STALE, ARTIFACT_HASH_MISMATCH, SELECTION_RECORD_MISMATCH, REVISION_FROZEN,
        REVISION_NOT_EDITABLE, REVISION_CONFLICT, STATUS_NOT_PERMITTED."""
        ctx = ctx.with_budget(30)
        ctx.check("apply_selection")
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot apply a selection; it may only propose (N-01)",
                            details={"status": "ASSIGN", "actor_kind": "AI"})
        revision: UUID | None = None
        try:
            with self._uow() as c:
                info = self._info(c, selection)
                revision = info.revision
                return self._apply(c, ctx, info, component_revision, rationale)
        except PortError as e:
            if e.code in SECURITY_CODES and revision is not None:
                wp2_audit.record_security_event(self.conn, self.tenant, ctx, revision, e.code, str(selection))
            raise

    def _apply(self, c, ctx: CallContext, info: SelectionInfo, component_revision: UUID, rationale: Any
               ) -> tuple[SelectionInfo, list[wp4a_assign.AssignmentInfo]]:
        selection = info.id
        if ctx.expected_version is None:
            raise PortError("PRECONDITION_REQUIRED", "applying a selection changes the design: send If-Match with "
                            'the revision ETag you last read (e.g. "rev-12"); * is not accepted')
        if not isinstance(rationale, str) or not 0 < len(rationale.strip()) <= 4000:
            raise _bad("rationale", "the reason for the choice (B.9), 1 to 4000 characters")
        row = next((x for x in info.candidates if x["component_revision_id"] == component_revision), None)
        if row is None:
            raise _bad("component_revision_id", f"{component_revision} is not a candidate of selection {selection}")
        with as_module(c, "peep_wp2"):                             # PR-S3SEL-003: the verified report decides
            content, _, _ = wp2_evidence.read_artifact(c, info.artifact_id)
        doc = json.loads(content)
        art = next((x for x in doc.get("candidates", []) if x.get("component_revision_id") == str(component_revision)),
                   None)
        if art is None or art.get("outcome") != row["outcome"] or art.get("content_hash") != \
                row["component_content_hash"] or bool(art.get("rejections")) != (row["outcome"] == "REJECTED"):
            raise PortError("SELECTION_RECORD_MISMATCH", f"the record of candidate {component_revision} in selection "
                            f"{selection} does not match the verified report; nothing was applied",
                            details={"selection": str(selection), "component_revision_id": str(component_revision)})
        if art["outcome"] == "REJECTED":
            raise PortError("SELECTION_CANDIDATE_REJECTED", f"{row['reference']} was rejected by the hard screen of "
                            f"selection {selection}; only a feasible candidate can be applied",
                            details={"component_revision_id": str(component_revision)})
        if info.decision is not None:
            raise PortError("SELECTION_ALREADY_APPLIED", f"selection {selection} was applied on "
                            f"{info.decision['decided_at']:%Y-%m-%d %H:%M}; run a new selection",
                            details={"selection": str(selection)})
        revision = info.revision
        with as_module(c, "peep_wp4a"):
            wp4a_assign.editable(c, ctx, revision)                # frozen, If-Match (REVISION_CONFLICT), AI
            with as_module(c, "peep_wp2"):
                wp2.require_author(c, revision, ctx.actor.id, "applying a selection")          # A-30, A-38
        with as_module(c, "peep_wp5"):
            now = wp5_runs.snapshot(c, revision)
        if list(now) != [info.design_snapshot["input_snapshot_hash"], info.design_snapshot["plan_hash"]]:
            raise PortError("SELECTION_STALE", f"revision {revision} changed since selection {selection} evaluated "
                            "its candidates (input or plan hash); run the selection again",
                            details={"selection": str(selection)})
        positions = list(info.request["positions"])
        mult = doc["design"]["multiplicity"]                      # as evaluated (OD-08 a; OI-142), verified
        with as_module(c, "peep_wp4a"):
            for p in positions:
                wp4a_assign.assign_position(c, self.tenant, ctx, revision, p, component_revision, int(mult[p]))
            assigned = wp4a_assign.assignment_infos(c, revision, positions)
        with as_module(c, "peep_wp2"):
            version = wp2.revision_version(c, revision)
        findings = []
        w = art.get("winding_check")
        if w is not None and not w.get("fits"):                   # PR-S3SEL-001 (DR-072 item 8): flagged, not refused
            bad = w["per_context"]                                 # no context matches
            k0 = min(bad) if bad else None
            findings.append(f"WINDING_NOT_DESIGNED_FOR_CORE: the winding entered at {w['position']} (turns "
                            f"{bad[k0]['entered_turns'] if k0 else '?'}, conductor area "
                            f"{bad[k0]['entered_a_cu'] if k0 else '?'} m^2) is not the one G-10 designs for this core "
                            f"(turns {bad[k0]['designed_turns'] if k0 else '?'}, area "
                            f"{bad[k0]['designed_a_cu'] if k0 else '?'} m^2 in {k0}); enter the designed winding "
                            "and run again before relying on the output-inductor results")
        c.execute("INSERT INTO comp.selection_decision (tenant_id, id, selection_report_id, component_revision_id, "
                  "positions, rationale, on_front, design_version, actor_id, findings) VALUES "
                  "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (self.tenant, uuid.uuid4(), selection, component_revision, Jsonb(positions), rationale.strip(),
                   art["outcome"] == "PARETO", version, ctx.actor.id, Jsonb(findings)))
        return self._info(c, selection), assigned
