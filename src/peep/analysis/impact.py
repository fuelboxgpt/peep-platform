"""MM-06.08 impact engine v1: per-result staleness by input fingerprints (task S3-IMP; DR-067 and DR-033, PROPOSED).

Rev 3.0 P.2: "A derived record R … is stale with respect to the current DRAFT state S when the inputs R was computed
from differ from the inputs S would supply"; "Staleness is evaluated by comparing fingerprints. Timestamps are not used."

**Fingerprints** (``fingerprint_rows``). A *result* is a method output of one analysis in one operating context
(consumer METHOD, key = binding key) or a rule result (consumer RULE, key = constraint instance id; context None = one
result over the envelope). For every result one row per thing it read:

* VALUE — an entered or requirement value read in a context: hash of the value the run reads there (the context layer,
  else the DESIGN_WIDE value; absent = UNKNOWN) together with its source (requirement or parameter); for a
  component-curve input (S3-LOSS) the source alone, which carries the curve digest and the component revision;
* PRODUCED — a value produced by another method of the same plan (``planner.Plan.producers``): hash of the producer's
  binding key; whether the produced value is stale is the producer's own staleness (P.2 ST-2 "transitively");
* PLAN — the result's plan entry: method key@version and kernel hash; for a rule its definition hash, instance inputs,
  unit signature, validity ranges and, for a result over the envelope, the operating points.

A completed run stores its rows in ``wp5.run_input`` (RECORD). The same function applied to the revision as it is now
gives the rows the current state supplies. **A result is CALC_STALE** when one of its stored rows differs from, or is
missing in, the current rows, when the current state reads something it did not, or when a result it read from (a
PRODUCED row) is stale in that context. Staleness is per context (ST-7): a context's rows read that context only.
A FROZEN or SUPERSEDED revision is never staled (ST-8): every result is reported current and nothing is computed.

**A method that reads every context** (manifest ``context_scope: ENVELOPE``; PR-S3ST-002, OI-140 option a, PROPOSED):
its result in context X depends on every operating context, as a rule that aggregates over the envelope does. Its rows
in X read every context, and its PLAN row carries the point list, so a change at one point, or of the point set, makes
its result stale at every point, and through PRODUCED rows everything downstream (``mag.core_choice`` at every point).
A published manifest that reads every context but predates the marker (``UNMARKED_ENVELOPE_METHODS``; it cannot be
edited, DR-055) is not fingerprinted that way: a report on a revision that resolves one says INCOMPLETE with a note,
never COMPLETE.

**Run-level staleness** (S2: ``runs.latest_run().current``, the freeze checks, ``runs.stale_list``): a run is current
when its whole input snapshot and plan hash equal the revision's now **and none of its results is stale** (S4-FIX,
OI-152, owner answer Q2 a). The hashes alone are not enough: when an allocation is deleted and saved again, the new
constraint instance has the same rule and inputs, so the snapshot and the plan hash are as before, but the earlier run's
result belongs to the deleted instance and is stale; such a run is not current, and a WORKING freeze no longer accepts it
(``run_current`` false, P7 names the stale result). A run can be non-current with no stale result (an input that no
result read changed, or a plan part no result depends on, such as the coverage statement). A FAILED run and a run stored
before S3-IMP (no rows) keep the hash answer: their results take the run-level answer and the report is INCOMPLETE (P.4
"an artefact with no input fingerprint").

**Cache** (``wp5.stale_index``, ST-1). The computed staleness of the state with fingerprint F is written as a cache on
a change event (a parameter save, ``rebuild_cache``); rows of other states are deleted. The API never answers from the
cache alone: every report is computed afresh (DR-067 item 4).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.analysis import planner
from peep.analysis import runs as R
from peep.analysis.evaluator.engine import DESIGN_WIDE
from peep.analysis.methods.curve_input import is_curve_input
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.parameters import revision_port as wp3_port
from peep.revision import state_port as wp2
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

IMPACT_VERSION = "1.1.0"          # 1.1.0 (S3-ST, PR-S3ST-002): methods with context_scope ENVELOPE read every context
LIVE = ("DRAFT", "IN_REVIEW")
NO_FINGERPRINTS = ("no input fingerprints (the run was stored before the impact engine, S3-IMP); its results take the "
                   "run-level answer: inputs or plan changed since the run")
ENVELOPE = "ENVELOPE"
#: Published method versions whose kernel reads every operating context but whose manifest carries no
#: ``context_scope`` (published before S3-ST; a published manifest is never edited, DR-055). The sweep of the shipped
#: kernels for values computed across contexts (S3-ST, PR-S3ST-002; S3-INT self-check 5 e) found this one only; its
#: successor ``mag.core_choice_envelope`` 1.1.0 declares ENVELOPE.
UNMARKED_ENVELOPE_METHODS = frozenset({"mag.core_choice_envelope@1.0.0"})
UNMARKED_NOTE = ("the analysis plan resolves {methods}, which reads every operating context but predates the "
                 "context_scope marker: its results and the rules reading them are fingerprinted per context, so a "
                 "change at another point is not shown as stale for them. Resolve the analysis again to take "
                 "mag.core_choice_envelope 1.1.0 (PR-S3ST-002, OI-140)")


def reads_every_context(manifest: dict[str, Any]) -> bool:
    """Whether a method's value in one context depends on every operating context (``context_scope: ENVELOPE``)."""
    return manifest.get("context_scope") == ENVELOPE


# ---------------------------------------------------------------------- fingerprints
@dataclass(frozen=True)
class InputRow:
    consumer_kind: str               # METHOD | RULE
    consumer_key: str                # binding key | constraint instance id
    consumer_context: str | None     # operating context; None: a rule result over the envelope
    input_kind: str                  # VALUE | PRODUCED | PLAN
    input_key: str                   # definition@element path | "plan"
    read_context: str                # context the value was read in ("" for PLAN)
    producer_key: str | None
    fingerprint: str

    @property
    def consumer(self) -> tuple[str, str, str | None]:
        return self.consumer_kind, self.consumer_key, self.consumer_context

    @property
    def key(self) -> tuple[str, str, str | None, str, str, str]:
        return (self.consumer_kind, self.consumer_key, self.consumer_context, self.input_kind, self.input_key,
                self.read_context)


@dataclass(frozen=True)
class RuleEntry:
    """A constraint instance as the plan document fingerprints it (``runs._plan_document_v1`` "instances")."""
    instance_id: str
    stage_path: str
    definition: dict[str, Any]
    definition_hash: str
    inputs: dict[str, Any]
    signature: dict[str, str]
    validity: dict[str, Any]


def rule_entries(c, revision: UUID) -> list[RuleEntry]:
    """The constraint instances of the revision with the unit signature and validity ranges a run reads now. Call as
    ``peep_wp5``."""
    read = R._reader(c, revision)
    return [RuleEntry(str(iid), sp, d, h, i, R._signature(c, revision, d, read), R._validity(c, revision, d, read))
            for iid, sp, _, d, i, h in R._instances(c, revision)]


def _value_fp(inputs: R._Inputs, key: str, ck: str) -> str:
    return sha256_hex({"value": R._lookup(inputs, key, ck), "source": inputs.sources.get(key)})


def _input_row(kind: str, ckey: str, cctx: str | None, key: str, rctx: str, inputs: R._Inputs,
               producers: dict[str, str], self_key: str | None = None) -> InputRow:
    maker = producers.get(key)
    if maker is not None and maker != self_key:
        return InputRow(kind, ckey, cctx, "PRODUCED", key, rctx, maker, sha256_hex({"producer": maker}))
    return InputRow(kind, ckey, cctx, "VALUE", key, rctx, None, _value_fp(inputs, key, rctx))


def fingerprint_rows(inputs: R._Inputs, plan: planner.Plan, rules: Sequence[RuleEntry]) -> list[InputRow]:
    """Every fingerprint row of every result a run of this state computes (see the module docstring). ``inputs``: the
    input snapshot before any method ran (bindings and sources, as ``runs.gather_inputs`` gives them)."""
    ctx_list = list(inputs.op_keys) or [DESIGN_WIDE]
    producers = dict(plan.producers)
    out: list[InputRow] = []
    for n in plan.order:
        plan_fp = sha256_hex({"method": n.method, "kernel": n.manifest["implementation"]["source_sha256"]})
        # a component-curve input (S3-LOSS) has no definition: its source carries the curve digest, the component
        # revision and the section D content hash, so its VALUE row changes with the curve (PR-S3IMP-010, PR-S3LOSS-005)
        keys = sorted({planner.binding(n.stage, i) for i in n.manifest.get("inputs", [])
                       if i.get("definition") or is_curve_input(i)})
        env = reads_every_context(n.manifest)
        if env:                 # the point list is part of what an envelope result depends on (PR-S3ST-002)
            plan_fp = sha256_hex({"method": n.method, "kernel": n.manifest["implementation"]["source_sha256"],
                                  "context_scope": ENVELOPE, "operating_points": list(inputs.op_keys)})
        for ck in ctx_list:
            out.append(InputRow("METHOD", n.binding_key, ck, "PLAN", "plan", "", None, plan_fp))
            for rctx in (ctx_list if env else [ck]):
                out += [_input_row("METHOD", n.binding_key, ck, k, rctx, inputs, producers, n.binding_key) for k in keys]
    for e in rules:
        used = sorted({f"{p}@{R.resolve_bind(e.stage_path, bd)}" for p, bd in R._leaves(e.definition)})
        each = e.definition.get("context_mode") == "EACH_CONTEXT"
        agg = aggregates_over_envelope(e.definition)
        for ck in (ctx_list if each else [None]):
            plan_fp = sha256_hex({"definition_hash": e.definition_hash, "inputs": e.inputs, "signature": e.signature,
                                  "validity": e.validity,
                                  "operating_points": list(inputs.op_keys) if (ck is None or agg) else None})
            out.append(InputRow("RULE", e.instance_id, ck, "PLAN", "plan", "", None, plan_fp))
            for rctx in rule_read_contexts(ck, agg, inputs.op_keys):
                out += [_input_row("RULE", e.instance_id, ck, k, rctx, inputs, producers) for k in used]
    return out


# moved to ``runs`` (PR-S3IMP-009): the run's range check and the fingerprints use one function
ENVELOPE_AGGREGATIONS = R.ENVELOPE_AGGREGATIONS
aggregates_over_envelope = R.aggregates_over_envelope
rule_read_contexts = R.rule_read_contexts


def state_rows(c, revision: UUID) -> tuple[R._Inputs, list[InputRow]]:
    """(inputs, fingerprint rows) of the revision as it is now, before any method runs. Call as ``peep_wp5``."""
    inputs = R.gather_inputs(c, revision)
    plan = planner.plan(planner.nodes_of(R._resolutions(c, revision)))
    return inputs, fingerprint_rows(inputs, plan, rule_entries(c, revision))


def record_run_inputs(c, tenant: UUID, run: UUID, revision: UUID, input_doc: dict[str, Any], op_keys: list[str],
                      plan: planner.Plan) -> int:
    """Write the fingerprint rows of a completed run (``wp5.run_input``, RECORD) from its frozen input snapshot and
    plan. Call as ``peep_wp5`` inside the run's transaction. Returns the number of rows."""
    inputs = R._Inputs(json.loads(json.dumps(input_doc["bindings"])), json.loads(json.dumps(input_doc["sources"])), [],
                       list(op_keys))
    rows = fingerprint_rows(inputs, plan, rule_entries(c, revision))
    with c.cursor() as cur:
        cur.executemany(
            "INSERT INTO wp5.run_input (tenant_id, run_id, design_revision_id, consumer_kind, consumer_key, "
            "consumer_context, input_kind, input_key, read_context, producer_key, fingerprint) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [(tenant, run, revision, r.consumer_kind, r.consumer_key, r.consumer_context, r.input_kind, r.input_key,
              r.read_context, r.producer_key, r.fingerprint) for r in rows])
    return len(rows)


def stored_rows(c, run: UUID) -> list[InputRow]:
    return [InputRow(*r[:6], r[6], r[7].strip()) for r in c.execute(
        "SELECT consumer_kind, consumer_key, consumer_context, input_kind, input_key, read_context, producer_key, "
        "fingerprint FROM wp5.run_input WHERE run_id = %s", (run,)).fetchall()]


# ---------------------------------------------------------------------- staleness
@dataclass
class RunStaleness:
    run_id: UUID
    status: str
    current: bool                                     # snapshot and plan hash equal now and no result stale (OI-152)
    fingerprinted: bool                               # the run stored wp5.run_input rows
    methods: dict[tuple[str, str], list[str]] = field(default_factory=dict)     # (binding key, context) -> reasons
    rules: dict[tuple[str, str | None], list[str]] = field(default_factory=dict)  # (instance id, context) -> reasons
    outputs: list[dict[str, Any]] = field(default_factory=list)                # stale method output rows
    results: list[dict[str, Any]] = field(default_factory=list)                # stale rule result rows

    def stale_output(self, binding_key: str, context: str) -> list[str] | None:
        return self.methods.get((binding_key, context))

    def stale_result(self, instance_id: str, context: str | None) -> list[str] | None:
        return self.rules.get((instance_id, context))


@dataclass
class ImpactReport:
    revision: UUID
    revision_state: str
    state_fingerprint: str | None
    runs: list[RunStaleness]
    completeness: str                                 # COMPLETE | INCOMPLETE
    note: str | None = None

    def totals(self) -> dict[str, int]:
        return {"stale_runs": sum(1 for r in self.runs if r.outputs or r.results),
                "stale_outputs": sum(len(r.outputs) for r in self.runs),
                "stale_constraint_results": sum(len(r.results) for r in self.runs)}

    def run(self, run_id: UUID) -> RunStaleness | None:
        return next((r for r in self.runs if r.run_id == run_id), None)

    def stale_set(self) -> set[tuple]:
        return ({("O", r.run_id, o["binding_key"], o["output"], o["context_key"]) for r in self.runs for o in r.outputs}
                | {("R", r.run_id, x["id"]) for r in self.runs for x in r.results})


def _reason(stored: InputRow, now: InputRow | None) -> str:
    where = f" in {stored.read_context}" if stored.read_context else ""
    if stored.input_kind == "PLAN":
        what = "method or kernel" if stored.consumer_kind == "METHOD" else \
            "rule definition, inputs, units, validity ranges or operating points"
        return f"{what} changed" if now else "no longer computed (removed from the plan, or its context removed)"
    if now is None:
        return (f"input {stored.input_key}{where} is no longer read as "
                + ("an entered value" if stored.input_kind == "VALUE" else f"the output of {stored.producer_key}"))
    if stored.input_kind == "PRODUCED":
        return f"input {stored.input_key}{where} is now produced by {now.producer_key}"
    return f"input {stored.input_key} changed{where}"


def _propagate(stored: list[InputRow], now: dict[tuple, InputRow], now_by_consumer: dict[tuple, set[tuple]]
               ) -> dict[tuple[str, str, str | None], list[str]]:
    """consumer -> reasons, for every stale consumer of one run (own changes, then upstream, transitively)."""
    by_consumer: dict[tuple, list[InputRow]] = {}
    for r in stored:
        by_consumer.setdefault(r.consumer, []).append(r)
    own: dict[tuple, list[str]] = {}
    for cons, rows in by_consumer.items():
        reasons = [_reason(r, now.get(r.key)) for r in sorted(rows, key=lambda x: x.key)
                   if (n := now.get(r.key)) is None or n.fingerprint != r.fingerprint]
        if not reasons or not any(x.startswith("no longer computed") for x in reasons):
            extra = sorted(now_by_consumer.get(cons, set()) - {r.key for r in rows})
            reasons += [f"now also reads {k[4]}" + (f" in {k[5]}" if k[5] else "") for k in extra]
        if reasons:
            own[cons] = list(dict.fromkeys(reasons))
    return _closure(by_consumer, own, "is stale")


def _closure(by_consumer: dict[tuple, list[InputRow]], base: dict[tuple, list[str]], verb: str
             ) -> dict[tuple, list[str]]:
    """consumer -> reasons: its own reasons (``base``) and one line per PRODUCED input whose producer is in the result,
    transitively, until nothing changes. Order-independent, so it is also right inside a solver group (S3-THERM,
    DR-069): the members read each other's outputs in a cycle, and a change reaching one member reaches all of them and
    everything downstream (a depth-first walk with a cycle guard would answer by visit order)."""
    out = {c: list(r) for c, r in base.items() if r}
    changed = True
    while changed:
        changed = False
        for cons in sorted(by_consumer, key=lambda x: tuple("" if v is None else v for v in x)):
            for r in sorted(by_consumer[cons], key=lambda x: x.key):
                if r.input_kind != "PRODUCED" or ("METHOD", r.producer_key, r.read_context) not in out:
                    continue
                line = f"upstream {r.producer_key} in {r.read_context} {verb}"
                if line not in out.get(cons, []):
                    out.setdefault(cons, []).append(line)
                    changed = True
    return out


def _runs(c, revision: UUID) -> list[tuple[UUID, str, str, str]]:
    return [(r[0], r[1], r[2].strip(), r[3].strip()) for r in c.execute(
        "SELECT id, status, input_snapshot_hash, plan_hash FROM wp5.calculation_run WHERE design_revision_id = %s "
        "ORDER BY completed_at, id", (revision,)).fetchall()]


def _expand(c, rs: RunStaleness) -> None:
    """Stale output and result rows of one run, from its stale consumers."""
    for bkey, out, d, ck in c.execute("SELECT binding_key, output, definition, context_key FROM wp5.run_output "
                                      "WHERE run_id = %s ORDER BY binding_key, output, context_key",
                                      (rs.run_id,)).fetchall():
        why = rs.methods.get((bkey, ck))
        if why:
            rs.outputs.append({"binding_key": bkey, "output": out, "definition": d, "context_key": ck, "reasons": why})
    for rid, iid, key, sp, ck in c.execute(
            "SELECT id, constraint_instance_id, constraint_key, stage_path, context_key FROM wp5.constraint_result "
            "WHERE run_id = %s ORDER BY stage_path, constraint_key, context_key NULLS FIRST", (rs.run_id,)).fetchall():
        why = rs.rules.get((str(iid), ck))
        if why:
            rs.results.append({"id": str(rid), "constraint_instance_id": str(iid), "constraint_key": key,
                               "stage_path": sp, "context_key": ck, "reasons": why})


def compute(c, revision: UUID) -> ImpactReport:
    """The staleness of every result of every run of the revision relative to its current state. Call as
    ``peep_wp5``. Reads only."""
    with as_module(c, "peep_wp2"):
        state = wp2.revision_state(c, revision)
    run_rows = _runs(c, revision)
    if state not in LIVE:
        return ImpactReport(revision, state, None,
                            [RunStaleness(r[0], r[1], True, True) for r in run_rows], "COMPLETE",
                            f"the revision is {state}: frozen and released revisions are never staled (P.2 ST-8)")
    if not run_rows:
        return ImpactReport(revision, state, None, [], "COMPLETE")
    inputs, rows_now = state_rows(c, revision)
    now = {r.key: r for r in rows_now}
    now_by_consumer: dict[tuple, set[tuple]] = {}
    for r in rows_now:
        now_by_consumer.setdefault(r.consumer, set()).add(r.key)
    fp = sha256_hex(sorted([list(r.key[:3]) + [r.input_kind, r.input_key, r.read_context, r.fingerprint]
                            for r in rows_now], key=json.dumps))
    # the run's own input document (with the component curves when a method reads one: S3-LOSS, DR-068), so a run of a
    # design with curves is reported current when nothing changed (S3-SEL CL-S3SEL-001; was bindings and sources only)
    resolutions = R._resolutions(c, revision)
    snap = (sha256_hex(R.input_document(inputs)), sha256_hex(R.plan_document(c, revision, inputs, resolutions)))
    out: list[RunStaleness] = []
    complete = True
    unmarked = sorted({m for _, _, m, _ in resolutions if m in UNMARKED_ENVELOPE_METHODS})
    for rid, status, in_hash, plan_hash in run_rows:
        current = (in_hash, plan_hash) == snap
        rs = RunStaleness(rid, status, current, True)
        if status != "FAILED":
            stored = stored_rows(c, rid)
            if not stored:
                rs.fingerprinted = False
                complete = False
                if not current:
                    rs.methods = {(b, ck): [NO_FINGERPRINTS] for b, ck in c.execute(
                        "SELECT DISTINCT binding_key, context_key FROM wp5.run_output WHERE run_id = %s", (rid,))}
                    rs.rules = {(str(i), ck): [NO_FINGERPRINTS] for i, ck in c.execute(
                        "SELECT constraint_instance_id, context_key FROM wp5.constraint_result WHERE run_id = %s",
                        (rid,))}
            else:
                for (kind, key, ck), why in _propagate(stored, now, now_by_consumer).items():
                    (rs.methods if kind == "METHOD" else rs.rules)[(key, ck)] = why
                if rs.methods or rs.rules:                # OI-152 (Q2 a): a run with a stale result is never current
                    rs.current = False
            _expand(c, rs)
        out.append(rs)
    note = UNMARKED_NOTE.format(methods=", ".join(unmarked)) if unmarked else None
    return ImpactReport(revision, state, fp, out, "COMPLETE" if complete and not unmarked else "INCOMPLETE", note)


def run_staleness(c, revision: UUID, run: UUID) -> RunStaleness | None:
    """The staleness of one run of the revision (``compute``), or None when the run is not the revision's. For WP5's
    run port (``runs.latest_run``, ``runs.stale_list``: the freeze link, S4-FIX OI-152). Call as ``peep_wp5``."""
    return next((r for r in compute(c, revision).runs if r.run_id == run), None)


def stale_result_lines(rs: RunStaleness) -> list[str]:
    """P7 lines for a run whose inputs and plan are the revision's but whose results are stale (OI-152)."""
    out = [f"STALE: rule {x['constraint_key']} at {x['stage_path']}" + (f" in {x['context_key']}" if x["context_key"]
                                                                         else "")
           + f" of run {rs.run_id} is stale: {'; '.join(x['reasons'])}" for x in rs.results]
    out += [f"STALE: output {x['output']} of {x['binding_key']} in {x['context_key']} of run {rs.run_id} is stale: "
            f"{'; '.join(x['reasons'])}" for x in rs.outputs]
    return out


# ---------------------------------------------------------------------- what-if (read-only)
@dataclass(frozen=True)
class ChangeSpec:
    path: str
    definition: str
    context: str

    @property
    def key(self) -> str:
        return f"{self.definition.split('@', 1)[0]}@{self.path}"


def parse_changes(raw: Any) -> list[ChangeSpec]:
    """``[{"path", "definition", "context"}, …]`` (1 to 200 items); REQ_SCHEMA_INVALID otherwise."""
    if not isinstance(raw, list) or not 1 <= len(raw) <= 200:
        raise PortError("REQ_SCHEMA_INVALID", "changes is a JSON array of 1 to 200 objects "
                        "{\"path\": …, \"definition\": …, \"context\": …}", details={"field": "changes"})
    out = []
    for i, x in enumerate(raw):
        if not isinstance(x, dict) or set(x) - {"path", "definition", "context"} or \
                not all(isinstance(x.get(k), str) and 0 < len(x[k]) <= 400 for k in ("path", "definition", "context")):
            raise PortError("REQ_SCHEMA_INVALID", f"changes[{i}] needs exactly the strings path, definition and context",
                            details={"field": f"changes[{i}]"})
        out.append(ChangeSpec(x["path"], x["definition"], x["context"]))
    return out


def validate_changes(c, revision: UUID, changes: Sequence[ChangeSpec]) -> None:
    """Every change names something of the revision (PR-S3IMP-003): a visible parameter definition (and, if a version is
    given, a published version of it), an element path of the revision (object, port or net), and DESIGN_WIDE or an
    operating context of the revision. Otherwise REQ_SCHEMA_INVALID naming ``changes[i].<field>`` — never a silent
    "nothing would go stale". Call as ``peep_wp5``."""
    with as_module(c, "peep_wp4a"):
        paths = set().union(*wp4a_port.path_sets(c, revision).values())
    with as_module(c, "peep_wp3"):
        contexts = {k for _, k, _ in wp3_port.contexts(c, revision)} | {DESIGN_WIDE}
    for i, ch in enumerate(changes):
        key, _, version = ch.definition.partition("@")
        versions = {r[0] for r in c.execute(
            "SELECT p.version FROM wp3.parameter_definition_version d JOIN wp2.package_version p "
            "ON p.id = d.package_version_id WHERE d.key = %s", (key,)).fetchall()}
        if not versions or (version and version not in versions):
            raise PortError("REQ_SCHEMA_INVALID", f"changes[{i}].definition: {ch.definition} is not a visible parameter "
                            "definition" + (f" version (published: {', '.join(sorted(versions))})" if versions else ""),
                            details={"field": f"changes[{i}].definition"})
        if ch.path not in paths:
            raise PortError("REQ_SCHEMA_INVALID", f"changes[{i}].path: {ch.path} is not an element of the revision",
                            details={"field": f"changes[{i}].path"})
        if ch.context not in contexts:
            raise PortError("REQ_SCHEMA_INVALID", f"changes[{i}].context: {ch.context} is not DESIGN_WIDE or an "
                            "operating context of the revision", details={"field": f"changes[{i}].context"})


def _reach(by_consumer: dict[tuple, list[InputRow]], reached) -> Any:
    """consumer -> reasons why the change reaches it: a reached row of its own, or a reached producer (transitively)."""
    base = {cons: list(dict.fromkeys(w for r in rows if (w := reached(r)))) for cons, rows in by_consumer.items()}
    result = _closure(by_consumer, base, "would be stale")
    return lambda cons: result.get(cons, [])


def preview(c, revision: UUID, changes: Sequence[ChangeSpec]) -> tuple[ImpactReport, dict[UUID, RunStaleness]]:
    """(the current report, per run the results that are current now and that the changes would make stale).

    A change of (path, definition, context) reaches every stored VALUE row of that binding read in that context, and —
    for a DESIGN_WIDE change — every row read in a context that does not override it; a value replaced by an allocated
    requirement is not reached (the run reads the requirement). Then transitively every result that read from a reached
    method output in that context (ST-2, ST-7). The new value is not compared: a save with an equal value stales
    nothing, so the preview is an upper bound. Writes nothing. Call as ``peep_wp5``."""
    rep = compute(c, revision)
    would: dict[UUID, RunStaleness] = {}
    if rep.revision_state not in LIVE or not rep.runs:
        return rep, would
    inputs = R.gather_inputs(c, revision)
    hits: dict[str, set[str]] = {}
    for ch in changes:
        if ch.key in inputs.sources and "requirement" in inputs.sources[ch.key]:
            continue
        hits.setdefault(ch.key, set()).add(ch.context)

    def reached(r: InputRow) -> str | None:
        ctxs = hits.get(r.input_key)
        if not ctxs or r.input_kind != "VALUE":
            return None
        if r.read_context in ctxs:
            return f"input {r.input_key} would change in {r.read_context}"
        layer = inputs.raw["__contexts__"].get(r.read_context, {}) if r.read_context != DESIGN_WIDE else {}
        if DESIGN_WIDE in ctxs and r.input_key not in layer:
            return f"input {r.input_key} would change (DESIGN_WIDE, read in {r.read_context})"
        return None

    for cur in rep.runs:
        if cur.status == "FAILED" or not cur.fingerprinted:
            continue
        by_consumer: dict[tuple, list[InputRow]] = {}
        for r in stored_rows(c, cur.run_id):
            by_consumer.setdefault(r.consumer, []).append(r)
        reach = _reach(by_consumer, reached)
        rs = RunStaleness(cur.run_id, cur.status, cur.current, True)
        for cons in by_consumer:
            why = reach(cons)
            kind, key, ck = cons
            if not why or (kind == "METHOD" and (key, ck) in cur.methods) or (kind == "RULE" and (key, ck) in cur.rules):
                continue                                  # only results that are current now
            (rs.methods if kind == "METHOD" else rs.rules)[(key, ck)] = why
        _expand(c, rs)
        if rs.outputs or rs.results:
            would[cur.run_id] = rs
    return rep, would


# ---------------------------------------------------------------------- cache (wp5.stale_index)
def rebuild_cache(c, tenant: UUID, rep: ImpactReport) -> None:
    """Write ``rep`` as the cache of its state fingerprint and delete the rows of other states (ST-1 "rebuilt on change
    events"). Only for a DRAFT or IN_REVIEW revision with runs. Call as ``peep_wp5``."""
    if rep.revision_state not in LIVE or rep.state_fingerprint is None:
        return
    c.execute("DELETE FROM wp5.stale_index WHERE design_revision_id = %s AND state_fingerprint <> %s",
              (rep.revision, rep.state_fingerprint))
    rows = []
    for r in rep.runs:
        rows.append((r.run_id, "RUN", "", "", []))
        rows += [(r.run_id, "METHOD", b, ck, why) for (b, ck), why in sorted(r.methods.items())]
        rows += [(r.run_id, "RULE", x["id"], x["context_key"] or "", x["reasons"]) for x in r.results]
    with c.cursor() as cur:
        cur.executemany(
            "INSERT INTO wp5.stale_index (tenant_id, design_revision_id, state_fingerprint, run_id, target_kind, "
            "target_key, context_key, reasons) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            [(tenant, rep.revision, rep.state_fingerprint, rid, k, key, ck, Jsonb(why)) for rid, k, key, ck, why in rows])


# ---------------------------------------------------------------------- service (I-12 impact)
def summary(before: ImpactReport | None, after: ImpactReport, preview_path: str) -> dict[str, Any]:
    """The impact summary of a save (N.2 example: ``impact {stale_runs, stale_constraint_results, preview}``)."""
    t = after.totals()
    new = after.stale_set() - (before.stale_set() if before else set())
    return t | {"newly_stale_outputs": sum(1 for x in new if x[0] == "O"),
                "newly_stale_constraint_results": sum(1 for x in new if x[0] == "R"),
                "completeness": after.completeness, "preview": preview_path}


class ImpactServiceImpl:
    """WP5's impact service (MM-06.08, I-12 ``preview_impact``). Role ``peep_wp5``; revision state through WP2's port,
    values and contexts through WP3's port (as a run reads them)."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp5", self.tenant)

    @staticmethod
    def _known(c, revision: UUID) -> None:
        with as_module(c, "peep_wp2"):
            if wp2.revision_state(c, revision) is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")

    def report(self, ctx: CallContext, revision: UUID) -> ImpactReport:
        ctx.with_budget(30).check("impact_report")
        with self._uow() as c:
            self._known(c, revision)
            return compute(c, revision)

    def preview(self, ctx: CallContext, revision: UUID, changes: Callable[[], Iterable[ChangeSpec]]
                ) -> tuple[ImpactReport, dict[UUID, RunStaleness], list[ChangeSpec]]:
        """``changes`` is called after the revision is found, so an unknown revision is REVISION_NOT_FOUND before a
        malformed change is REQ_SCHEMA_INVALID."""
        ctx.with_budget(30).check("preview_impact")
        with self._uow() as c:
            self._known(c, revision)
            specs = list(changes())
            validate_changes(c, revision, specs)
            return (*preview(c, revision, specs), specs)

    def before_save(self, ctx: CallContext, revision: UUID) -> ImpactReport | None:
        """The staleness before a save, or None when there is nothing to compare (no run, or not a DRAFT)."""
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                state = wp2.revision_state(c, revision)
            if state != "DRAFT" or not c.execute("SELECT 1 FROM wp5.calculation_run WHERE design_revision_id = %s "
                                                 "LIMIT 1", (revision,)).fetchone():
                return None
            return compute(c, revision)

    def after_save(self, ctx: CallContext, revision: UUID, before: ImpactReport | None,
                   preview_path: str) -> dict[str, Any]:
        """The impact summary of a parameter save, and the cache rebuilt for the new state (a change event)."""
        if before is None:
            return {"stale_runs": 0, "stale_outputs": 0, "stale_constraint_results": 0, "newly_stale_outputs": 0,
                    "newly_stale_constraint_results": 0, "completeness": "COMPLETE", "preview": preview_path}
        with self._uow() as c:
            after = compute(c, revision)
            rebuild_cache(c, self.tenant, after)
        return summary(before, after, preview_path)
