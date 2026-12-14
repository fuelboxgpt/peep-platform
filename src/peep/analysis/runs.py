"""WP5 calculation runs (task S2-RUN-b; TASK_PACKET rev 0.2 PR b; DR-057, DR-058, DR-059).

One run of a design revision, synchronous in S2:

0. **Definitions.** A DRAFT or IN_REVIEW run reads the parameter definition a draft is to use: the pinned version,
   or the newest visible one where only that declares a validity range (PR-S2ST-013 a). A run never writes lockfile
   section A (DR-064 item 13, S4-QC, DR-075 APPROVED): allocations and submit record the packages and raise the
   revision's version. A DRAFT run states each such range it checks that the design has not recorded yet (S4-QC owner
   answer Q1 a); an IN_REVIEW revision cannot be frozen until it has been back in draft. A replay of a frozen revision
   reads the pinned definitions only.
1. **Inputs.** Lock the revision FOR SHARE (DRAFT or IN_REVIEW only, Q-17). Parameter values from WP3's port: a
   DESIGN_WIDE value at the top level, an OPERATING_POINT value in that context's layer; a parameter without a value is
   absent (UNKNOWN, never defaulted). Every allocated requirement then gives its input (DR-057 item 2): the binding of
   ``definition@element`` is the requirement's value (an UNKNOWN requirement leaves it UNKNOWN; it never falls back to
   an entered value), and an entered value it replaces is reported as a finding.
2. **Methods.** Every resolved analysis of the plan, in dependency order (``peep.analysis.planner``, D.11.2; S3-PLAN,
   DR-065): a method that reads another method's output runs after it, ties go to the smaller binding key. An
   undeclared cycle refuses the run with DEPENDENCY_CYCLE before anything is written; two methods that produce the
   same binding fail it. The kernel file is re-checked against its pinned hash first (S2M-N-14; a mismatch fails the
   run), then run once over the operating points (or DESIGN_WIDE when there are none) with inputs in the manifest's
   units. Status per context (D.11.3, ``_combine``): an input that carries an error status (ERROR class, including
   SOLVER_NOT_CONVERGED) gives every output that status; else a required UNKNOWN input gives UNKNOWN_INPUT (never
   defaulted); else the kernel's status. A value computed from an input outside the method's validity domain, or
   from an input flagged OUT_OF_MODEL_RANGE, is OUT_OF_MODEL_RANGE: the value is kept, bound with the flag, and
   passed on; rules evaluate the value and carry the warning (OI-066).
3. **Rules.** Every constraint instance at its stage (``__self__`` = the stage path; allocations are STAGE-scoped,
   DR-059 item 3): EACH_CONTEXT once per operating point (or DESIGN_WIDE), any other context mode once over the
   envelope (TC-05's ``min_over``). REJECTED (a rule that does not type-check) is stored as ERROR with its code.
   A rule that reads a value outside the validity range its parameter definition declares is ERROR with
   PARAM_RANGE_VIOLATION and is not evaluated (PR-S2ST-003; CLAUDE.md "never extrapolated silently").
4. **Assessment** (D.7, AIB §6.2): INFEASIBLE if any HARD result is FAIL, else INCOMPLETE if any result is UNKNOWN or
   ERROR, nothing was checked, an analysis of the plan has no method resolution, or a structural finding CV-02 or
   STRUCTURE_UNDETERMINED is open (PR-S2ST-002, D-2 PROPOSED), or a method reports an input outside its validity domain
   (PARAM_RANGE_VIOLATION; PR-S2ST-013 b, PROPOSED), else FEASIBLE; a SOFT or PREFERENCE FAIL is a reason, not
   infeasibility. The verdict covers the allocated rules only: HARD rules of the pinned topologies that no
   allocation instantiated are listed as ``coverage`` and do not change the verdict (difference from AIB §6.2: RC-087).
5. **Records.** ``wp5.calculation_run``, ``run_output``, ``constraint_result`` (WP5) and, through WP2's evidence port,
   the content-addressed artefact (canonical JSON: hashes, input snapshot, plan, outputs), the CALCULATION evidence (fidelity
   = the lowest of the methods run, L0 when only rules were checked; REVIEW_REQUIRED) and the assessment record.

Hashes: input snapshot = the bindings and their sources before the methods run; plan = section C methods with kernel
hashes in execution order with their dependencies, the constraint instances with their unit signatures and the
operating points; lockfile = sections A–D as they stand; output = method outputs, rule results and the assessment.
The plan document is versioned (``planner.PLAN_VERSION``, stored in the run's runtime manifest): a run stored in the
S2 format (version 1: binding-key order, S2 status rules, evaluator 1.0.0 governing context) is replayed in that
format, so revisions frozen before S3-PLAN still reproduce their output hashes (DR-062 item 2). No ids or times enter a hash and lists are in
code-point order, so the same revision and inputs give the same hashes (acceptance 2). Requests are serialised per
revision and Idempotency-Key; a stored key returns its run even after a freeze, new runs need DRAFT or IN_REVIEW.
"""

from __future__ import annotations

import json
import platform as _platform
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pint
import psycopg
from psycopg.types.json import Jsonb

from peep.analysis import planner, read_through, solver_groups
from peep.analysis.allocations import (
    _definition,
    _leaves,
    _target,
    allocation_findings,
    method_bind,
    range_finding,
    stage_ports,
    unrecorded_range_notes,
)
from peep.analysis.evaluator import PeepEvaluator, check_constraint
from peep.analysis.evaluator import values as V
from peep.analysis.evaluator.engine import DESIGN_WIDE, EVALUATOR_VERSION
from peep.analysis.methods import resolve_entry, verify_kernel
from peep.analysis.methods.curve_input import INTERPOLATOR, is_curve_input
from peep.analysis.methods.curve_input import kernel_value as curve_kernel_value
from peep.analysis.methods.curve_input import mismatch as curve_mismatch
from peep.analysis.plan import PLANNER_VERSION
from peep.analysis.planner import PLAN_VERSION, resolve_bind
from peep.db.session import as_module, scratch_unit_of_work, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.parameters import revision_port as wp3_port
from peep.parameters.definitions import range_violation, show_range
from peep.parameters.units import registry
from peep.revision import evidence as wp2_evidence
from peep.revision import lockfile as wp2_lockfile
from peep.revision import requirements as wp2_req
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.canonical import canonical_json, sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.paths import ElementClass
from peep.shared.paths import parse as parse_path

EV = PeepEvaluator()
EV_V1 = PeepEvaluator(deciding_branches=False)     # evaluator 1.0.0 behaviour, for the replay of plan-version-1 runs
OOMR = "OUT_OF_MODEL_RANGE"
FIDELITY = ("L0", "L1", "L2", "L3", "L4", "L5", "L6")
TRACE_LINES = 200                     # explanation trace bound (M_data: bounded)


@dataclass
class _Inputs:
    raw: dict[str, Any]
    sources: dict[str, Any]
    findings: list[str]
    op_keys: list[str]
    curves: dict[str, Any] = field(default_factory=dict)     # S3-LOSS: component curves read by kernels (DR-068)
    groups: list[dict[str, Any]] = field(default_factory=list)   # S3-THERM: convergence records of solver groups


def input_document(inputs: _Inputs) -> dict[str, Any]:
    """The run's input snapshot (hashed, stored in the evidence): the bindings and their sources, and — only when a
    resolved method reads a component curve (S3-LOSS, DR-068) — the curve documents, so a replay from the evidence has
    the very curves the run used. Runs without curve inputs hash exactly as before."""
    doc = {"bindings": inputs.raw, "sources": inputs.sources}
    return doc | {"curves": inputs.curves} if inputs.curves else doc


@dataclass(frozen=True)
class RunInfo:
    id: UUID
    revision: UUID
    status: str
    idempotency_key: str
    plan_hash: str
    input_snapshot_hash: str
    lockfile_hash: str
    output_hash: str | None
    runtime_manifest: dict[str, Any]
    findings: tuple[str, ...]
    revision_state: str
    started_at: datetime
    completed_at: datetime
    assessment: str | None = None
    assessment_reasons: tuple[str, ...] = ()
    counts: dict[str, Any] = field(default_factory=dict)
    coverage: dict[str, Any] | None = None


# ---------------------------------------------------------------------- inputs
def _requirement_binding(req: wp2_req.Requirement) -> Any:
    return None if req.unknown else {"qty": {"value": req.value, "unit": req.unit or ""}}


def gather_inputs(c, revision: UUID) -> _Inputs:
    with as_module(c, "peep_wp3"):
        ctx_rows = wp3_port.contexts(c, revision)
        values = wp3_port.binding_values(c, revision)
    op_keys = sorted(k for _, k, t in ctx_rows if t == "OPERATING_POINT")      # code-point order (PR-S2RUNB-007)
    raw: dict[str, Any] = {"__contexts__": {k: {} for k in op_keys}}
    sources: dict[str, Any] = {}
    findings: list[str] = []
    for path, key, ckey, v in values:
        bkey = f"{key}@{path}"
        if ckey == DESIGN_WIDE:
            raw[bkey] = v
        elif ckey in raw["__contexts__"]:
            raw["__contexts__"][ckey][bkey] = v
        else:
            findings.append(f"NOTE: {bkey} in context {ckey} is not read by an S2 run (only DESIGN_WIDE and "
                            "operating points)")
    # S3-ENV (DR-071): the bound coordinates of generated operating points, in their point's layer; an UNKNOWN
    # coordinate is an explicit None there, so the point reads UNKNOWN and never the DESIGN_WIDE value (B.5)
    with as_module(c, "peep_wp3"):
        generated, gen_findings, unresolved = wp3_port.generated_bindings(c, revision)
    findings += gen_findings
    for path, key, ckey, v in generated:
        layer = raw["__contexts__"][ckey]
        if f"{key}@{path}" in layer:          # an entered value competes (PR-S3ENV-011): never a silent overwrite
            findings.append(f"GENERATED_VALUE_CONFLICT: {key}@{path} at {ckey} has an entered and a generated value; "
                            "read as UNKNOWN there")
            v = None
        layer[f"{key}@{path}"] = v
    # S3-COMP (DR-066): spec facts of assigned components, read through as DATASHEET values (none without assignments)
    read_through.bind_component_data(c, revision, raw, sources, findings)
    for key, ckey in unresolved:              # PR-S3ENV-012: an unresolved generated binding reads UNKNOWN at its
        layer = raw["__contexts__"][ckey]                             # point wherever the definition has a value
        for bkey in [k for k in (*raw, *layer) if k.startswith(f"{key}@")]:
            layer[bkey] = None
    # S3-LOSS (DR-068): the component curves the resolved methods read (none without curve inputs)
    curves: dict[str, Any] = {}
    read_through.bind_component_curves(c, revision, _resolutions(c, revision), curves, sources, findings)
    with as_module(c, "peep_wp2"):
        reqs = {r.id: r for r in wp2_req.list_requirements(c, revision)}
    for rid, stage, idef, ibind in sorted(c.execute(
            "SELECT requirement_id, stage_path, input_definition, input_bind FROM req.requirement_allocation "
            "WHERE design_revision_id = %s", (revision,)).fetchall(), key=lambda r: (r[1], r[2], r[3])):
        req = reqs[rid]
        bkey = f"{idef}@{resolve_bind(stage, ibind)}"
        if bkey in sources:
            continue                                   # one requirement per input (REQUIREMENT_CONFLICT at allocation)
        entered = [("DESIGN_WIDE", raw[bkey])] if bkey in raw else []
        entered += [(k, layer[bkey]) for k, layer in raw["__contexts__"].items() if bkey in layer]
        value = _requirement_binding(req)
        for where, old in entered:
            if old != value:
                findings.append(f"{bkey}: requirement {req.key} replaces the entered value in {where} "
                                f"({V.show(V.from_binding(old))})")
            raw["__contexts__"].get(where, {}).pop(bkey, None)
        raw.pop(bkey, None)
        if value is not None:
            raw[bkey] = value
        sources[bkey] = {"requirement": req.key}
    return _Inputs(raw, sources, findings, op_keys, curves)


# ---------------------------------------------------------------------- methods
def _resolutions(c, revision: UUID) -> list[tuple[str, str, str, dict[str, Any]]]:
    """(binding key, stage path, key@version, manifest) of every resolved analysis of the plan."""
    return sorted(((f"{sp}::{ak}", sp, f"{mk}@{mv}", man) for sp, ak, mk, mv, man in c.execute(
        "SELECT r.stage_path, r.analysis_key, v.method_key, v.semver, v.manifest FROM wp5.analysis_request r "
        "JOIN wp5.method_resolution m ON m.analysis_request_id = r.id JOIN wp5.method_version v "
        "ON v.id = m.method_version_id WHERE r.design_revision_id = %s", (revision,)).fetchall()),
        key=lambda x: x[0])


def _kernel_value(raw: Any, inp: dict[str, Any]) -> Any:
    """A binding value in the form and unit the kernel input expects; a catalogued status passes as its name.

    ENUM (PR-S3LOSS-001, DR-068 item 11): the entered value is a plain string (``binding_values``) and passes as it is
    (the last line); entry already restricts it to the definition's enum values. The kernel decides what a value means
    (for example MODEL_NOT_APPLICABLE for a modulation scheme its model does not cover; an unknown string is
    INVALID_INPUT there), as ``dc.min_voltage_2l`` (G-04) does since S2."""
    if raw is None:
        return None
    if isinstance(raw, dict):
        if "status" in raw:
            return raw["status"]
        if "qty" in raw and inp.get("form") == "SCALAR":
            q = raw["qty"]
            try:
                return float(registry().Quantity(q["value"], q.get("unit") or "").to(inp.get("unit") or "").magnitude)
            except (pint.errors.PintError, ValueError, TypeError):
                return "INVALID_INPUT"
        return "INVALID_INPUT"
    if isinstance(raw, bool):
        return "INVALID_INPUT"
    return raw


def stage_port_names(c, revision: UUID) -> dict[str, list[str]]:
    """stage path -> sorted port names of the stage object, from each stage's pinned topology (lockfile section B)."""
    with as_module(c, "peep_wp2"):
        stages = wp2_lockfile.topology_pins(c, revision)
    return {sp: sorted(stage_ports(c, tr)[1]) for sp, tr in stages}


def _bad_port(man: dict[str, Any], stage: str, ports: dict[str, list[str]] | None) -> str | None:
    """OI-065 (DR-056 item 3, S2M-N-15): every ``port:NAME`` bind of the method's inputs and outputs must name a port
    of the stage object. A wrong name is a failure of the run (PATH_NOT_FOUND), never a silently UNKNOWN input.
    The binds ``parent`` and ``net:NAME`` (allowed by the package format, not built) fail the run the same way
    (PR-S3COMP-010)."""
    for kind in ("inputs", "outputs"):
        for io in man[kind]:
            bind = method_bind(io["bind"])
            if not (bind == "self" or bind.startswith(("self:", "self/"))):
                return (f"PATH_NOT_FOUND: {kind[:-1]} {io['name']} binds {io['bind']}, which runs do not resolve yet "
                        "(built: self, port:NAME, child:SLOT)")
    if ports is None:
        return None
    for kind in ("inputs", "outputs"):
        for io in man[kind]:
            bind = method_bind(io["bind"])
            if bind.startswith("self:") and bind.split(":", 1)[1] not in ports.get(stage, []):
                return (f"PATH_NOT_FOUND: {kind[:-1]} {io['name']} binds {io['bind']}, but the stage object at {stage} "
                        f"has no port {bind.split(':', 1)[1]} (ports: {', '.join(ports.get(stage, [])) or 'none'})")
    return None


def run_methods_v1(inputs: _Inputs, resolutions, ports: dict[str, list[str]] | None = None
                   ) -> tuple[list[dict[str, Any]], list[str], str | None, list[str]]:
    """Plan version 1 (S2), kept unchanged for the replay of runs stored in that format: methods in the order given
    (binding-key order), an OUT_OF_MODEL_RANGE output bound as a status. (output rows, findings, failure, fidelities);
    writes method outputs into ``inputs.raw``."""
    rows: list[dict[str, Any]] = []
    findings: list[str] = []
    fidelities: list[str] = []
    ctx_list = inputs.op_keys or [DESIGN_WIDE]
    for bkey, stage, method, man in resolutions:
        bad = verify_kernel(man["implementation"])
        if bad:
            return rows, findings, f"{bkey}: {method}: {bad}", fidelities
        bad = _bad_port(man, stage, ports)
        if bad:
            return rows, findings, f"{bkey}: {method}: {bad}", fidelities
        fidelities.append(man["fidelity"])                     # required by the manifest schema (DR-015)
        kin: dict[str, list[Any]] = {}
        for inp in man["inputs"]:
            key = f"{inp['definition']}@{resolve_bind(stage, method_bind(inp['bind']))}"
            vals = []
            for ck in ctx_list:
                layer = inputs.raw["__contexts__"].get(ck, {}) if ck != DESIGN_WIDE else {}
                vals.append(_kernel_value(layer.get(key, inputs.raw.get(key)), inp))
            kin[inp["name"]] = vals
        res = resolve_entry(man["implementation"]["entry"])(kin)
        for out in man["outputs"]:
            okey = f"{out['definition']}@{resolve_bind(stage, method_bind(out['bind']))}"
            inputs.sources[okey] = {"method": method, "binding_key": bkey}
            for i, ck in enumerate(ctx_list):
                value, status = res.outputs[out["name"]][i], res.status[i]
                ok = status == "OK" and value is not None
                # D.11.3: an OUT_OF_MODEL_RANGE output keeps its value in the record (flagged); rules still see the
                # status until OI-066 decides how a flagged value propagates (PR-S2RUNB-005)
                kept = ok or (status == "OUT_OF_MODEL_RANGE" and value is not None)
                rows.append({"binding_key": bkey, "method": method, "output": out["name"], "definition": out["definition"],
                             "context_key": ck, "value": value if kept else None,
                             "unit": out.get("unit") if kept else None, "status": "OK" if ok else status})
                b = ({"qty": {"value": value, "unit": out.get("unit") or ""}} if ok
                     else None if status == "UNKNOWN_INPUT" else {"status": status})
                target = inputs.raw if ck == DESIGN_WIDE else inputs.raw["__contexts__"][ck]
                if b is None:
                    target.pop(okey, None)
                else:
                    target[okey] = b
                if not ok:
                    findings.append(f"{bkey} {out['name']} in {ck}: {status}")
    return rows, findings, None, fidelities


def _curve_entry(inputs: _Inputs, io: dict[str, Any], key: str, bkey: str, findings: list[str]) -> Any:
    """The bound component curve of one curve input: None (no assignment: UNKNOWN), a status, or the document; a curve
    whose axes, value or recorded conditions do not fit the input is MISSING_COMPONENT_DATA with a finding."""
    entry = inputs.curves.get(key)
    if entry is not None and "document" in entry:
        bad = curve_mismatch(io, entry["document"])
        if bad:
            findings.append(f"{read_through.MISSING}: {bkey} input {io['name']} ({key}): {bad}")
            return {"status": read_through.MISSING}
    return entry


def _lookup(inputs: _Inputs, key: str, ck: str) -> Any:
    layer = inputs.raw["__contexts__"].get(ck, {}) if ck != DESIGN_WIDE else {}
    return layer.get(key, inputs.raw.get(key))


def _state(raw: Any) -> tuple[str, str | None]:
    """D.11.3 state of one input binding: (UNKNOWN | ERROR | FLAGGED | OK, the status code it carries)."""
    if raw is None:
        return "UNKNOWN", None
    if isinstance(raw, dict):
        if "status" in raw:
            return "ERROR", str(raw["status"])
        if raw.get("flag") == OOMR:
            return "FLAGGED", OOMR
    return "OK", None


def _combine(man: dict[str, Any], raws: dict[str, Any], kernel_in: dict[str, Any], kernel_status: str,
             origin: dict[str, str]) -> tuple[str, str | None]:
    """D.11.3 ``combine(status, inputs.status)`` for one context: (status of every output, the reason for a finding).

    "An output is UNKNOWN_INPUT if any required input is UNKNOWN in that context. It is ERROR if any input is ERROR or
    NOT_CONVERGED. It is OUT_OF_MODEL_RANGE if computed outside the validity domain: the value is kept, and the flag
    propagates to dependents as a warning." The error class has no code of its own in the catalogue: the output takes
    the code its input carries (the first in manifest order). An error absorbs UNKNOWN, as in the evaluator (S1 §4.8)."""
    states = {i["name"]: _state(raws[i["name"]]) for i in man["inputs"]}
    for i in man["inputs"]:
        kind, code = states[i["name"]]
        if kind == "ERROR":
            return code or "INVALID_INPUT", f"upstream {code} on input {i['name']} ({origin[i['name']]})"
    for i in man["inputs"]:
        if states[i["name"]][0] == "UNKNOWN" and i.get("required", True):
            return "UNKNOWN_INPUT", f"input {i['name']} is UNKNOWN ({origin[i['name']]})"
    if kernel_status != "OK":
        return kernel_status, None
    why = [f"input {i['name']} is flagged {OOMR} ({origin[i['name']]})" for i in man["inputs"]
           if states[i["name"]][0] == "FLAGGED"]
    for name, limit in sorted((man.get("validity_domain") or {}).items()):      # check_validity_domain (D.11.3)
        x = kernel_in.get(name)
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            bad = range_violation(float(x), limit)
            if bad:
                unit = next((i.get("unit") or "" for i in man["inputs"] if i["name"] == name), "")
                why.append(f"input {name} = {x:g} is outside the validity domain {show_range(limit, unit)}")
    return (OOMR, "value kept; " + "; ".join(why)) if why else ("OK", None)


#: PR-S3PLAN-004: D.11.2 "app = evaluate_applicability(m, snapshot)" is not built yet (RC-090). Until it is, a method
#: whose manifest declares ``applicability`` is never run as if it applied: the run fails naming it, and the freeze
#: check lists it (P1). No shipped manifest declares one.
APPLICABILITY_TEXT = ("the method declares an applicability expression, which this planner does not evaluate yet "
                      "(D.11.2 evaluate_applicability; APPLICABILITY_NOT_EVALUATED); it is not run as if it applied")


def applicability_not_evaluated(manifest: dict[str, Any]) -> bool:
    """Whether the method manifest declares an applicability expression (which no planner evaluates yet)."""
    return manifest.get("applicability") is not None


def _check_node(node: planner.Node, ports: dict[str, list[str]] | None) -> str | None:
    bad = verify_kernel(node.manifest["implementation"]) or _bad_port(node.manifest, node.stage, ports)
    return f"{node.binding_key}: {node.method}: {bad}" if bad else None


def _evaluate(node: planner.Node, inputs: _Inputs, ctx_list: list[str], plan: planner.Plan, findings: list[str]):
    """Run one method's kernel over the contexts: (kernel result, per context (status, reason)). Writes nothing."""
    bkey, stage, man = node.binding_key, node.stage, node.manifest
    keys = {i["name"]: planner.binding(stage, i) for i in man["inputs"]}
    origin = {n: f"from {plan.producers[k]}" if k in plan.producers else f"binding {k}" for n, k in keys.items()}
    raws = {n: [_lookup(inputs, k, ck) for ck in ctx_list] for n, k in keys.items()}
    for i in man["inputs"]:                     # component curves (S3-LOSS, DR-068): one entry for every context
        if is_curve_input(i):
            raws[i["name"]] = [_curve_entry(inputs, i, keys[i["name"]], bkey, findings)] * len(ctx_list)
    kin = {i["name"]: [curve_kernel_value(r) if is_curve_input(i) else _kernel_value(r, i)
                       for r in raws[i["name"]]] for i in man["inputs"]}
    res = resolve_entry(man["implementation"]["entry"])(kin)
    status = [_combine(man, {n: raws[n][i] for n in raws}, {n: kin[n][i] for n in kin}, res.status[i], origin)
              for i in range(len(ctx_list))]
    if res.notes:                               # why the kernel withheld or flagged a context (S3-LOSS)
        status = [(st, why or (res.notes[i] or None) if st == res.status[i] else why)
                  for i, (st, why) in enumerate(status)]
    return res, status


def _replace_entered(node: planner.Node, inputs: _Inputs, ctx_list: list[str], findings: list[str]) -> None:
    """Never silently: the method's output wins over an entered value of the same binding, with a finding."""
    for out in node.manifest["outputs"]:
        okey = planner.binding(node.stage, out)
        entered = [ck for ck in ctx_list if _lookup(inputs, okey, ck) is not None]
        if entered:
            findings.append(f"{okey}: the output of {node.method} ({node.binding_key}) replaces the entered value in "
                            f"{', '.join(entered)}")
            inputs.raw.pop(okey, None)
            for layer in inputs.raw["__contexts__"].values():
                layer.pop(okey, None)
        inputs.sources[okey] = {"method": node.method, "binding_key": node.binding_key}


def _bind(inputs: _Inputs, ck: str, okey: str, value: Any, st: str, unit: str | None) -> tuple[bool, bool]:
    """Bind one output value in context ``ck`` (D.11.3): (ok, kept)."""
    ok = st == "OK" and value is not None
    kept = ok or (st == OOMR and value is not None)                # D.11.3: the value is kept (OI-066)
    q = {"qty": {"value": value, "unit": unit or ""}}
    b = q if ok else q | {"flag": OOMR} if kept else None if st == "UNKNOWN_INPUT" else {"status": st}
    target = inputs.raw if ck == DESIGN_WIDE else inputs.raw["__contexts__"][ck]
    if b is None:
        target.pop(okey, None)
    else:
        target[okey] = b
    return ok, kept


def _write(node: planner.Node, res, status, inputs: _Inputs, ctx_list: list[str], rows: list[dict[str, Any]],
           findings: list[str], rows_too: bool = True) -> None:
    """Bind a method's outputs into ``inputs.raw`` and (``rows_too``) record its output rows and findings."""
    for out in node.manifest["outputs"]:
        okey = planner.binding(node.stage, out)
        for i, ck in enumerate(ctx_list):
            value, (st, why) = res.outputs[out["name"]][i], status[i]
            ok, kept = _bind(inputs, ck, okey, value, st, out.get("unit"))
            if not rows_too:
                continue
            rows.append({"binding_key": node.binding_key, "method": node.method, "output": out["name"],
                         "definition": out["definition"], "context_key": ck, "value": value if kept else None,
                         "unit": out.get("unit") if kept else None, "status": "OK" if ok else st})
            if not ok:
                findings.append(f"{node.binding_key} {out['name']} in {ck}: {st}" + (f" ({why})" if why else ""))


def _usable(st: str, res, node: planner.Node, i: int) -> bool:
    """Whether a member's result in context ``i`` lets the group go on: OK, or OUT_OF_MODEL_RANGE with its values kept."""
    return st == "OK" or (st == OOMR and all(res.outputs[o["name"]][i] is not None for o in node.manifest["outputs"]))


def run_group(step: planner.Step, inputs: _Inputs, ctx_list: list[str], plan: planner.Plan, rows: list[dict[str, Any]],
              findings: list[str]) -> dict[str, Any]:
    """Run one solver group (D.11.3 "if node is SolverGroup"; ``peep.analysis.solver_groups``; S3-THERM, DR-069) and
    return its convergence record. The owner (the member that defines the policy) runs last in every iteration; the
    other members run in their dependency order with the unknowns bound to the current x. In a converged context
    every member's outputs are those of the last evaluation, at the solution x; in any other context every output of
    the group is withheld with the context's status (SOLVER_NOT_CONVERGED, SOLVER_DIVERGED or the member status that
    ended it), so nothing downstream rests on an unconverged value (D.11.3: ERROR if any input is NOT_CONVERGED)."""
    group = step.group_id
    owner = planner.group_owner(step.members, group)
    pol = solver_groups.Policy.of(owner.manifest["solver_group"])
    others = planner.plan(planner.nodes_of([(n.binding_key, n.stage, n.method, n.manifest)
                                            for n in step.members if n is not owner])).order
    order = [*others, owner]
    outs_by_name = {o["name"]: o for o in owner.manifest["outputs"]}
    unknowns = [(planner.binding(owner.stage, outs_by_name[u]), outs_by_name[u].get("unit")) for u in pol.unknowns]
    for n in order:
        _replace_entered(n, inputs, ctx_list, findings)
    guess_io = next(i for i in owner.manifest["inputs"] if i["name"] == pol.guess_input)
    guess_key = planner.binding(owner.stage, guess_io)
    x0: list[list[float] | None] = []
    start: list[solver_groups.ContextResult | None] = []
    for ck in ctx_list:
        raw = _lookup(inputs, guess_key, ck)
        kind, code = _state(raw)
        g = _kernel_value(raw, guess_io)
        if kind in ("OK", "FLAGGED") and isinstance(g, float):
            x0.append([g + pol.guess_offset] * len(unknowns))
            start.append(None)
        else:
            x0.append(None)
            st = "UNKNOWN_INPUT" if kind == "UNKNOWN" else code or "INVALID_INPUT"
            start.append(solver_groups.ContextResult(st, None, reason=f"initial guess input {pol.guess_input} ({guess_key}) "
                                                                      f"is {st}"))
    last: dict[str, tuple[Any, Any]] = {}
    member_findings: list[str] = []

    def phi(xs):
        for ck, x in zip(ctx_list, xs, strict=True):
            for j, (key, unit) in enumerate(unknowns):
                _bind(inputs, ck, key, None if x is None else x[j], "OK" if x is not None else "UNKNOWN_INPUT", unit)
        verdict: list[tuple[str, str | None] | None] = [None] * len(ctx_list)
        for n in order:
            res, status = _evaluate(n, inputs, ctx_list, plan, member_findings)
            last[n.binding_key] = (res, status)
            _write(n, res, status, inputs, ctx_list, rows, findings, rows_too=False)
            for i, (st, why) in enumerate(status):
                if verdict[i] is None and not _usable(st, res, n, i):
                    verdict[i] = (st, f"{n.binding_key} ({n.method}): {st}" + (f" — {why}" if why else ""))
        res, _ = last[owner.binding_key]
        out = []
        for i in range(len(ctx_list)):
            if verdict[i] is not None:
                out.append((None, verdict[i][0], verdict[i][1]))
            else:
                out.append(([res.outputs[u][i] for u in pol.unknowns], "OK", None))
        return out

    results = solver_groups.solve(phi, x0, pol, start)
    if any(r.iterations == 0 for r in results) and not last:       # no context iterated: evaluate once for the rows
        phi([None] * len(ctx_list))
    findings.extend(dict.fromkeys(member_findings))            # once, not once per iteration
    for n in order:
        res, status = last[n.binding_key]
        status = [status[i] if r.status == solver_groups.CONVERGED else (r.status, r.reason)
                  for i, r in enumerate(results)]
        res_out = {o["name"]: tuple(v if results[i].status == solver_groups.CONVERGED else None
                                    for i, v in enumerate(res.outputs[o["name"]])) for o in n.manifest["outputs"]}
        _write(n, type(res)(outputs=res_out, status=res.status, notes=res.notes), status, inputs, ctx_list, rows,
               findings)
    for ck, r in zip(ctx_list, results, strict=True):
        findings.append(f"SOLVER GROUP {group} in {ck}: {r.status} after {r.iterations} iteration(s), {r.method}"
                        + (f" (switched to Broyden at iteration {r.switched_at})" if r.switched_at else "")
                        + (f": {r.reason}" if r.reason and r.status != solver_groups.CONVERGED else ""))
    return {"group": group, "owner": owner.binding_key, "members": [n.binding_key for n in order],
            "unknowns": [k for k, _ in unknowns], "policy": owner.manifest["solver_group"],
            "runner": solver_groups.RUNNER_VERSION,
            "contexts": [r.record(ck) for ck, r in zip(ctx_list, results, strict=True)]}


def run_plan(inputs: _Inputs, plan: planner.Plan, ports: dict[str, list[str]] | None = None
             ) -> tuple[list[dict[str, Any]], list[str], str | None, list[str]]:
    """Execute ``plan`` in its order (D.11.3, solver groups included: ``run_group``). (output rows, findings, failure,
    fidelities). Writes method outputs into ``inputs.raw`` and the groups' convergence records into ``inputs.groups``.
    ``ports``: the port names per stage the binds are checked against (``stage_port_names``)."""
    rows: list[dict[str, Any]] = []
    findings: list[str] = []
    fidelities: list[str] = []
    ctx_list = inputs.op_keys or [DESIGN_WIDE]
    for binding, makers in plan.conflicts:
        return rows, findings, (f"DUPLICATE_QUANTITY_BINDING: {binding} is an output of {' and '.join(makers)}; one "
                                "binding has one producing method"), fidelities
    for n in plan.order:                    # before anything runs (PR-S3PLAN-004)
        if applicability_not_evaluated(n.manifest):
            return rows, findings, f"{n.binding_key}: {n.method}: {APPLICABILITY_TEXT}", fidelities
    for step in plan.steps:
        if step.kind not in ("METHOD", "SOLVER_GROUP"):           # an undeclared cycle is refused before this
            return rows, findings, f"step kind {step.kind} of {step.members[0].binding_key} has no runner", fidelities
        for node in step.members:
            bad = _check_node(node, ports)
            if bad:
                return rows, findings, bad, fidelities
            fidelities.append(node.manifest["fidelity"])          # required by the manifest schema (DR-015)
        if step.kind == "SOLVER_GROUP":
            inputs.groups.append(run_group(step, inputs, ctx_list, plan, rows, findings))
            continue
        node = step.members[0]
        res, status = _evaluate(node, inputs, ctx_list, plan, findings)
        _replace_entered(node, inputs, ctx_list, findings)
        _write(node, res, status, inputs, ctx_list, rows, findings)
    # the stored and hashed order of the output rows is by analysis (then manifest output, then context), whatever
    # the execution order was: it is the order the integrity check rebuilds them in (``stored_output_document``)
    rows.sort(key=lambda r: r["binding_key"])
    return rows, findings, None, fidelities


def run_methods(inputs: _Inputs, resolutions, ports: dict[str, list[str]] | None = None
                ) -> tuple[list[dict[str, Any]], list[str], str | None, list[str]]:
    """Plan the resolved analyses (D.11.2) and execute them in dependency order (D.11.3): ``run_plan`` of
    ``planner.plan``. The caller refuses an undeclared cycle before this (``cycle_refusal``); here it fails the run."""
    p = planner.plan(planner.nodes_of(resolutions))
    if p.cycles:
        return [], [], cycle_refusal(p).message, []
    return run_plan(inputs, p, ports)


def execute_methods(inputs: _Inputs, resolutions, ports: dict[str, list[str]] | None, fmt: int
                    ) -> tuple[list[dict[str, Any]], list[str], str | None, list[str]]:
    """The methods of a run in plan format ``fmt``: 1 = the S2 runner, otherwise the dependency-ordered one."""
    if fmt == 1:
        return run_methods_v1(inputs, resolutions, ports)
    return run_methods(inputs, resolutions, ports)


def evaluate_rules(c, revision: UUID, inputs: _Inputs, plan_doc: dict[str, Any], fmt: int,
                   outputs: list[dict[str, Any]] | tuple[dict[str, Any], ...] = ()
                   ) -> tuple[list[dict[str, Any]], str, dict[str, int], list[str]]:
    """(rule results, assessment, counts, reasons) of a run in plan format ``fmt``; one function for the run and its
    replay, so both decide alike. ``outputs``: the method output rows (a PARAM_RANGE_VIOLATION output makes the
    assessment INCOMPLETE, PR-S2ST-013 b, in both formats: format 1 is the S2-ST software as it stands). A plan document
    of the planner 1.0.0 shape carries no unresolved analyses or structural findings (PR-S2ST-014)."""
    results = check_rules(c, revision, inputs, EV_V1 if fmt == 1 else EV)
    assessment, counts, reasons = assess(results, plan_doc.get("unresolved_analyses", []),
                                         plan_doc.get("structural_findings", []), outputs, inputs.groups)
    if fmt != 1:
        reasons += warning_reasons(results)                  # OI-066: stated with the verdict
    return results, assessment, counts, reasons


def cycle_refusal(p: planner.Plan) -> PortError:
    """DEPENDENCY_CYCLE for the undeclared cycles of ``p``, naming every member with its method (D.11.2)."""
    methods = {n.binding_key: n.method for n in p.order}
    text = "; ".join(" -> ".join(f"{k} ({methods[k]})" for k in (*c, c[0])) for c in p.cycles)
    return PortError("DEPENDENCY_CYCLE", f"the resolved methods depend on each other in a cycle that no solver group "
                     f"declares: {text}. Nothing was run. Remove one of the analyses from the plan or resolve it to "
                     "another method", details={"cycles": [{"members": [{"binding_key": k, "method": methods[k]}
                                                                         for k in c]} for c in p.cycles]})


# ---------------------------------------------------------------------- rules
def _instances(c, revision: UUID) -> list[tuple[UUID, str, str, dict[str, Any], dict[str, Any], str]]:
    return sorted(((r[0], r[1], r[2], r[3], r[4], r[5].strip()) for r in c.execute(
        "SELECT id, stage_path, constraint_key, definition, inputs, definition_hash FROM wp5.constraint_instance "
        "WHERE design_revision_id = %s", (revision,)).fetchall()), key=lambda x: (x[1], x[2]))


def _reader(c, revision: UUID):
    """``read(key)``: the parameter definition a run of this revision reads (PR-S2ST-013).

    FROZEN or SUPERSEDED (a replay): the version pinned in lockfile section A, so a frozen revision keeps the
    definitions and ranges it was frozen with whatever is published later (S1 T2-01). DRAFT or IN_REVIEW: the version a
    draft is to use (``allocations._target``) — the pinned one, or the newest visible one when the pinned one declares
    no validity range and the newest does. A run does not record that package (DR-064 item 13, S4-QC): until submit or
    an allocation records it, a DRAFT reads the range of the newest published package (owner answer Q2 a) and the run
    says so (``allocations.unrecorded_range_notes``); an IN_REVIEW revision reads the range all the same and cannot be
    frozen until it has been back in draft (``allocations.unadopted_ranges``, P1)."""
    with as_module(c, "peep_wp2"):
        live = wp2.revision_state(c, revision) in ("DRAFT", "IN_REVIEW")
    cache: dict[str, Any] = {}

    def read(key: str):
        if key not in cache:
            try:
                cache[key] = _target(c, revision, key)[0] if live else _definition(c, revision, key)
            except PortError as e:
                cache[key] = e
        if isinstance(cache[key], PortError):
            raise cache[key]
        return cache[key]
    return read


def _signature(c, revision: UUID, definition: dict[str, Any], read=None) -> dict[str, str]:
    sig: dict[str, str] = {}
    read = read or _reader(c, revision)
    keys = {n["param"] for n in _all_params(definition)}
    for k in sorted(keys):
        try:
            d = read(k)
        except PortError:
            continue                                      # the type check reports the unknown parameter
        sig[k] = "ENUM" if "ENUM" in d.value_forms else (d.unit or "1")
    return sig


def _validity(c, revision: UUID, definition: dict[str, Any], read=None) -> dict[str, Any]:
    """Declared validity range (with its unit) of every parameter the rule reads, from the definition versions the
    revision uses; part of the plan, so a changed range makes a run stale (PR-S2ST-003)."""
    out: dict[str, Any] = {}
    read = read or _reader(c, revision)
    for k in sorted({n["param"] for n in _all_params(definition)}):
        try:
            d = read(k)
        except PortError:
            continue
        if d.validity:
            out[k] = {"range": d.validity, "unit": d.unit}
    return out


def _numbers(raw: Any) -> list[tuple[float, str]]:
    """(value, unit) of every number in a binding value (SCALAR ``qty``, INTERVAL ``lo``/``hi``)."""
    if not isinstance(raw, dict):
        return []
    if "qty" in raw and isinstance(raw["qty"], dict):
        v = raw["qty"].get("value")
        return [] if isinstance(v, bool) or not isinstance(v, (int, float)) else [(float(v), raw["qty"].get("unit") or "")]
    if "interval" in raw and isinstance(raw["interval"], dict):
        return [n for side in ("lo", "hi") for n in _numbers(raw["interval"].get(side))]
    return []


def _range_errors(c, revision: UUID, definition: dict[str, Any], stage: str, inputs: _Inputs,
                  ctx_keys: list[str], read=None) -> list[str]:
    """Every value the rule reads in ``ctx_keys`` that is outside its definition's declared validity range."""
    out: list[str] = []
    read = read or _reader(c, revision)
    for p, bd in sorted(set(_leaves(definition))):
        try:
            d = read(p)
        except PortError:
            continue                                      # the type check reports the unknown parameter
        if not d.validity:
            continue
        bkey = f"{p}@{resolve_bind(stage, bd)}"
        for ck in ctx_keys:
            layer = inputs.raw["__contexts__"].get(ck, {}) if ck != DESIGN_WIDE else {}
            for x, unit in _numbers(layer.get(bkey, inputs.raw.get(bkey))):
                bad = range_finding(d, x, unit)
                if bad:
                    line = f"PARAM_RANGE_VIOLATION: {bad} (at {resolve_bind(stage, bd)}, context {ck})"
                    if line not in out:
                        out.append(line)
    return out


def _all_params(node: Any):
    if isinstance(node, dict):
        if "param" in node:
            yield node
        for v in node.values():
            yield from _all_params(v)
    elif isinstance(node, list):
        for v in node:
            yield from _all_params(v)


ENVELOPE_AGGREGATIONS = ("max_over", "min_over")


def aggregates_over_envelope(node: Any) -> bool:
    """Whether a rule expression contains an aggregation over the operating envelope (``max_over`` / ``min_over``)."""
    if isinstance(node, dict):
        return node.get("call") in ENVELOPE_AGGREGATIONS or any(aggregates_over_envelope(v) for v in node.values())
    if isinstance(node, list):
        return any(aggregates_over_envelope(v) for v in node)
    return False


def rule_read_contexts(ck: str | None, agg: bool, op_keys: Sequence[str]) -> list[str]:
    """The contexts a rule result reads its leaves in, as the evaluator reads them (PR-S3IMP-001):

    * a result over the envelope (``ck`` None) is evaluated at DESIGN_WIDE (``check_constraint(…, DESIGN_WIDE)``): a
      leaf outside an aggregation reads the DESIGN_WIDE value only (``Bindings.lookup(key, None)``), a leaf inside one
      reads every operating point (layer, else DESIGN_WIDE) — so DESIGN_WIDE and every point;
    * a result per context reads its own context, and — when the rule aggregates over the envelope — every point too.
    The superset is safe: a context read that does not change the result can only give a false stale."""
    points = list(op_keys) or [DESIGN_WIDE]
    if ck is None:
        return list(dict.fromkeys([DESIGN_WIDE, *points]))
    return list(dict.fromkeys([ck, *points])) if agg else [ck]


def _flagged(inputs: _Inputs, used: list[str], ctx_keys: list[str]) -> list[str]:
    """OUT_OF_MODEL_RANGE warnings of the values a rule reads in ``ctx_keys`` (OI-066; D.11.3)."""
    return [f"{OOMR}: {k} in {ck} lies outside its model's validity range; the value was used"
            for k in used for ck in ctx_keys if _state(_lookup(inputs, k, ck))[0] == "FLAGGED"]


def check_rules(c, revision: UUID, inputs: _Inputs, ev: PeepEvaluator = EV) -> list[dict[str, Any]]:
    """Every constraint instance of the revision. ``ev``: ``EV_V1`` replays plan-version-1 runs. The explanation gains
    ``deciding_branches`` (OI-064) and ``warnings`` (OI-066) only where there is something to record."""
    bindings = V.prepare_bindings(inputs.raw)
    out = []
    read = _reader(c, revision)
    for iid, stage, key, definition, _, dhash in _instances(c, revision):
        sig = _signature(c, revision, definition, read)
        b = bindings.scoped(stage)
        each = definition.get("context_mode") == "EACH_CONTEXT"
        used = sorted({f"{p}@{resolve_bind(stage, bd)}" for p, bd in _leaves(definition)})
        agg = aggregates_over_envelope(definition)
        for ck in ((inputs.op_keys or [DESIGN_WIDE]) if each else [None]):
            # the contexts the evaluator reads the rule's leaves in (PR-S3IMP-009): DESIGN_WIDE and every point for a
            # result over the envelope, the own point (and every point when the rule aggregates) for EACH_CONTEXT
            read_ctx = rule_read_contexts(ck, agg, inputs.op_keys)
            # defence in depth (PR-S2ST-003): an input outside its declared validity range is never evaluated into
            # PASS or FAIL; the rule is ERROR and the assessment INCOMPLETE
            bad = _range_errors(c, revision, definition, stage, inputs, read_ctx, read)
            row = {"instance_id": iid, "constraint_key": key, "stage_path": stage, "definition_hash": dhash,
                   "severity": definition.get("severity", "HARD"), "context_key": ck}
            # a rule may declare inputs that must be computed by a method of the run (``derived_inputs``; S3-THERM,
            # PR-S3THERM-006, N-09 "UNKNOWN wherever it depends on … Tj"): an entered (ASSUMED) value gives UNKNOWN
            underived = sorted({f"{p}@{resolve_bind(stage, bd)}" for p, bd in _leaves(definition)
                                if p in definition.get("derived_inputs", ())} - {
                k for k in used if "method" in (inputs.sources.get(k) or {})})
            if underived and not bad:
                out.append(row | {
                    "result": "UNKNOWN", "code": None, "margin": None, "margin_unit": None, "relative_margin": None,
                    "governing_context_key": None,
                    "explanation": {"trace": [f"{k} is not computed by a method of this run (an entered value); the rule "
                                              "declares it a derived input, so the result is UNKNOWN (N-09)"
                                              for k in underived], "trace_truncated": False, "rejected": False,
                                    "inputs": {k: inputs.sources.get(k, {"parameter": True}) for k in used}}})
                continue
            if bad:
                out.append(row | {
                    "result": "ERROR", "code": "PARAM_RANGE_VIOLATION", "margin": None, "margin_unit": None,
                    "relative_margin": None, "governing_context_key": None,
                    "explanation": {"trace": bad[:TRACE_LINES], "trace_truncated": len(bad) > TRACE_LINES,
                                    "rejected": False,
                                    "inputs": {k: inputs.sources.get(k, {"parameter": True}) for k in used}}})
                continue
            r = check_constraint(ev, definition, sig, b, ck or DESIGN_WIDE)
            state = "ERROR" if r.state == "REJECTED" else r.state
            explanation: dict[str, Any] = {
                "trace": list(r.trace[:TRACE_LINES]), "trace_truncated": len(r.trace) > TRACE_LINES,
                "rejected": r.state == "REJECTED",
                "inputs": {k: inputs.sources.get(k, {"parameter": True}) for k in used}}
            if r.deciding_branches:
                explanation["deciding_branches"] = list(r.deciding_branches)
            warnings = _flagged(inputs, used, read_ctx)
            if warnings:
                explanation["warnings"] = warnings
            out.append(row | {
                "result": state,
                "code": r.code, "margin": r.margin, "margin_unit": r.margin_unit, "relative_margin": r.relative_margin,
                "governing_context_key": r.governing_context, "explanation": explanation})
    return out


def warning_reasons(results: list[dict[str, Any]]) -> list[str]:
    """Assessment reasons for rule results that rest on a value outside its model's validity range (OI-066): the
    verdict follows the results; the warning is stated with it (D.11.3 "as a warning")."""
    return [f"WARNING {OOMR}: {r['constraint_key']} at {r['stage_path']}"
            + (f" in {r['context_key']}" if r["context_key"] else "") + f" is {r['result']} on a value outside its "
            "model's validity range" for r in results if r["explanation"].get("warnings")]


def unresolved_analyses(c, revision: UUID) -> list[str]:
    """Binding keys of the analyses in the plan that have no method resolution, in code-point order."""
    return sorted(f"{sp}::{ak}" for sp, ak in c.execute(
        "SELECT r.stage_path, r.analysis_key FROM wp5.analysis_request r LEFT JOIN wp5.method_resolution m "
        "ON m.analysis_request_id = r.id WHERE r.design_revision_id = %s AND m.id IS NULL", (revision,)).fetchall())


def structural_findings(c, revision: UUID) -> list[str]:
    """Open CV-02 and STRUCTURE_UNDETERMINED findings, from WP4A's port (AIB §6.2)."""
    with as_module(c, "peep_wp4a"):
        return wp4a_port.assessment_findings(c, revision)


def coverage(c, revision: UUID) -> dict[str, Any]:
    """What an S2 verdict covers (PR-S2ST-002, D-2 option b, PROPOSED): the rules that an allocation instantiated.
    Every HARD rule of a stage's pinned topology without a constraint instance at that stage is listed; it was not
    evaluated and the verdict says nothing about it (AIB §6.2 "All applicable HARD constraints PASS": RC-087)."""
    with as_module(c, "peep_wp2"):
        stages = wp2_lockfile.topology_pins(c, revision)
    have = {(sp, k) for _, sp, k, *_ in _instances(c, revision)}
    # a topology rule instantiated on the objects of a stage (OBJECT scope, S3-COMP P-16) covers the rule at that stage
    have |= {(sp, k) for sp, k in c.execute("SELECT rule_stage_path, constraint_key FROM wp5.constraint_instance "
                                            "WHERE design_revision_id = %s AND origin = 'TOPOLOGY_RULE'", (revision,))}
    missing = []
    for sp, tr in stages:
        (rules,), = c.execute("SELECT constraints FROM wp4a.topology_revision WHERE id = %s", (tr,)).fetchall()
        missing += [f"{r['key']} at {sp}" for r in rules or []
                    if r.get("severity", "HARD") == "HARD" and (sp, r.get("key")) not in have]
    return {"scope": "ALLOCATED_RULES_ONLY", "unevaluated_hard_rules": sorted(missing)}


def coverage_line(cov: dict[str, Any] | None) -> str | None:
    """One plain line for the run findings and the freeze result; None when there is nothing to say."""
    if not cov:
        return None
    rules = cov.get("unevaluated_hard_rules") or []
    if not rules:
        return "COVERAGE: the verdict covers every HARD rule of the pinned topologies"
    return ("COVERAGE: the verdict covers allocated rules only; HARD rules of the pinned topologies that were not "
            "evaluated: " + ", ".join(rules))


def out_of_range_outputs(outputs: list[dict[str, Any]] | tuple[dict[str, Any], ...]) -> list[str]:
    """One line per method output whose method reported an input outside its declared validity domain
    (PARAM_RANGE_VIOLATION, D.11.3). The domain is part of the method manifest pinned in lockfile section C, so these
    lines are the same in a run and in every replay, whatever parameter package the design pins (PR-S2ST-013 b)."""
    return [f"{o['binding_key']} {o['output']} in {o['context_key']}" for o in outputs
            if o.get("status") == "PARAM_RANGE_VIOLATION"]


def unsolved_groups(groups: list[dict[str, Any]] | tuple[dict[str, Any], ...]) -> list[str]:
    """One line per solver-group context whose convergence record is not CONVERGED — budget, divergence, an unstable
    equilibrium, and every member status that ended it (OUT_OF_MODEL_RANGE runaway, MISSING_COMPONENT_DATA,
    UNKNOWN_INPUT …): such a run is never FEASIBLE, whether or not a rule reads the group's outputs (DR-069 item 4;
    PR-S3THERM-001). The status comes from the record itself, never from a hand-kept list of codes. Runs without a
    solver group have no record and are assessed as before."""
    return [f"{g['group']} in {c['context_key']}: {c['status']}" + (f" ({c['reason']})" if c.get("reason") else "")
            for g in groups for c in g.get("contexts", []) if c.get("status") != solver_groups.CONVERGED]


#: What each status of a method output that is not OK means, in plain words (DR-064 item 12 / OI-075 option b,
#: APPROVED 2026-12-09; PR-S3ST-001). A status not listed here is an error code the method reported. No status is
#: excluded: every MODEL_NOT_APPLICABLE a shipped kernel gives means "the model cannot answer for this design"
#: (G_methods "10 Errors" rows; N_contracts: 422 "Applicability F or validity violated").
NOT_OK_TEXT = {
    "UNKNOWN_INPUT": "an input is UNKNOWN, so the analysis gave no value",
    "MISSING_COMPONENT_DATA": "component data the method needs is missing or does not fit, so the analysis gave no value",
    "INVALID_INPUT": "an input has a form the method cannot use, so the analysis gave no value",
    "MODEL_NOT_APPLICABLE": "the method's model does not apply to this design, so the analysis gave no value",
    OOMR: "the value lies outside its model's validity range; it is kept and shown, but it is not a valid answer",
    "SOLVER_NOT_CONVERGED": "the solver did not converge, so the analysis gave no value",
    "SOLVER_DIVERGED": "the solver diverged, so the analysis gave no value",
}
#: listed contexts per reason line; the rest are counted (a generated envelope can hold hundreds of points)
NOT_OK_CONTEXTS = 6


def not_ok_outputs(outputs: list[dict[str, Any]] | tuple[dict[str, Any], ...],
                   groups: list[dict[str, Any]] | tuple[dict[str, Any], ...] = ()) -> list[str]:
    """One reason line per analysis and status for every planned method output that is not OK (DR-064 item 12,
    OI-075 b, APPROVED: "a method result that is not OK makes the assessment INCOMPLETE, whether or not a rule reads
    it"; PR-S3ST-001). PARAM_RANGE_VIOLATION keeps its own line (``out_of_range_outputs``, PR-S2ST-013 b). The outputs
    of a solver group's members in a context where the group did not converge are left out: the group's own line
    (``unsolved_groups``) names that context and the status that ended it."""
    unsolved = {(m, c["context_key"]) for g in groups for c in g.get("contexts", [])
                if c.get("status") != solver_groups.CONVERGED for m in g.get("members", [])}
    by: dict[tuple[str, str], tuple[list[str], list[str]]] = {}
    for o in outputs:
        st = o.get("status")
        if st in ("OK", "PARAM_RANGE_VIOLATION") or (o["binding_key"], o["context_key"]) in unsolved:
            continue
        names, ctxs = by.setdefault((o["binding_key"], st), ([], []))
        if o["output"] not in names:
            names.append(o["output"])
        if o["context_key"] not in ctxs:
            ctxs.append(o["context_key"])
    lines = []
    for (bkey, st), (names, ctxs) in sorted(by.items()):
        shown = ", ".join(ctxs[:NOT_OK_CONTEXTS]) + (f" and {len(ctxs) - NOT_OK_CONTEXTS} more context(s)"
                                                      if len(ctxs) > NOT_OK_CONTEXTS else "")
        lines.append(f"{bkey} ({', '.join(names)}) in {shown}: {st} — "
                     + NOT_OK_TEXT.get(st, "the method reported this error, so the analysis gave no valid answer"))
    return lines


def assess(results: list[dict[str, Any]], unresolved: list[str] | tuple[str, ...] = (),
           structural: list[str] | tuple[str, ...] = (),
           outputs: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
           groups: list[dict[str, Any]] | tuple[dict[str, Any], ...] = ()) -> tuple[str, dict[str, int], list[str]]:
    """AIB Rev 1.1 §6.2: "INCOMPLETE: Assessment ran, but at least one required element is missing: a structural
    finding (CV-02, STRUCTURE_UNDETERMINED), an unresolved method binding, a HARD constraint with result UNKNOWN or
    ERROR, or a required context not evaluated"; "Precedence: INFEASIBLE > INCOMPLETE > FEASIBLE".

    ``outputs``: the method output rows of the run. A method that reports an input outside its validity domain
    (PARAM_RANGE_VIOLATION) makes the assessment INCOMPLETE even when no rule reads that output: the analysis the plan
    asked for gave no valid answer (PR-S2ST-013 option b; CLAUDE.md "out-of-validity results are reported, never
    extrapolated silently"). So does every other output status that is not OK — UNKNOWN_INPUT, MISSING_COMPONENT_DATA,
    INVALID_INPUT, MODEL_NOT_APPLICABLE, OUT_OF_MODEL_RANGE (value kept), an error code (DR-064 item 12 / OI-075 (b),
    APPROVED 2026-12-09; it supersedes the PROPOSED OI-081 (a) "OUT_OF_MODEL_RANGE keeps the verdict"; PR-S3ST-001) —
    and a solver group that did not converge (DR-069 item 4). INFEASIBLE keeps precedence."""
    out_of_range = out_of_range_outputs(outputs)
    not_ok = not_ok_outputs(outputs, groups)
    unsolved = unsolved_groups(groups)
    counts = {s: 0 for s in ("PASS", "FAIL", "UNKNOWN", "ERROR", "NOT_APPLICABLE")}
    reasons: list[str] = []
    for r in results:
        counts[r["result"]] += 1
        where = f"{r['constraint_key']} at {r['stage_path']}" + (f" in {r['context_key']}" if r["context_key"] else "")
        if r["result"] == "FAIL":
            reasons.append(f"{r['severity']} FAIL: {where}")
        elif r["result"] in ("UNKNOWN", "ERROR"):
            reasons.append(f"{r['result']}{' ' + r['code'] if r['code'] else ''}: {where}")
    if any(r["result"] == "FAIL" and r["severity"] == "HARD" for r in results):   # SOFT, PREFERENCE: reasons only
        a = "INFEASIBLE"
    elif not results:
        a = "INCOMPLETE"
        reasons.append("no constraint instance was checked (allocate a requirement first)")
    elif counts["UNKNOWN"] or counts["ERROR"] or unresolved or structural or out_of_range or unsolved or not_ok:
        a = "INCOMPLETE"
    else:
        a = "FEASIBLE"
    reasons += [f"UNRESOLVED METHOD BINDING: {x} is in the analysis plan without a method resolution" for x in unresolved]
    reasons += [f"STRUCTURAL FINDING: {x}" for x in structural]
    reasons += [f"METHOD INPUT OUT OF RANGE: {x}: the method reports PARAM_RANGE_VIOLATION (an input is outside the "
                "method's validity domain)" for x in out_of_range]
    reasons += [f"SOLVER GROUP DID NOT CONVERGE: {x}" for x in unsolved]
    reasons += [f"METHOD RESULT NOT OK: {x}" for x in not_ok]
    return a, counts, reasons


# ---------------------------------------------------------------------- hashes and documents
def output_document(outputs, results, assessment, counts, reasons, cov: dict[str, Any] | None = None,
                    groups: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The hashed output of a run: method outputs, rule results (without instance ids) and the assessment with what
    it covers. ``cov`` None (a record stored before migration 0014) leaves the key out, as those runs hashed it."""
    a = {"assessment": assessment, "counts": counts, "reasons": reasons}
    if cov is not None:
        a["coverage"] = cov
    doc = {"method_outputs": outputs,
           "results": [{k: v for k, v in r.items() if k != "instance_id"} for r in results],
           "assessment": a}
    if groups:                  # S3-THERM (DR-069): convergence records; only runs with a solver group carry the key
        doc["solver_groups"] = groups
    return doc


def plan_document(c, revision: UUID, inputs: _Inputs, resolutions, version: int = PLAN_VERSION,
                  plan: planner.Plan | None = None) -> dict[str, Any]:
    """The plan a run stores and hashes. Version 2 (S3-PLAN): ``plan_version`` and the methods in execution order,
    each with the methods it depends on; an undeclared cycle or an output conflict is part of the document, so the
    plan of such a revision is never the plan of a stored run. Version 1 (S2): the document exactly as S2-ST wrote
    it, for the replay of runs stored in that format."""
    doc = _plan_document_v1(c, revision, inputs, resolutions)
    if version == 1:
        return doc
    p = plan or planner.plan(planner.nodes_of(resolutions))
    doc = {"plan_version": version} | doc | {"methods": planner.order_document(p)}
    curves = component_curves(inputs, resolutions)
    if curves:                                      # S3-LOSS (DR-068): only plans that read a curve carry the key
        doc["component_curves"] = curves
    if p.cycles:
        doc["dependency_cycles"] = [list(x) for x in p.cycles]
    if p.conflicts:
        doc["output_conflicts"] = [{"binding": b, "methods": list(ks)} for b, ks in p.conflicts]
    return doc


def component_curves(inputs: _Inputs, resolutions) -> list[dict[str, Any]]:
    """Every component curve input of the resolved methods with the curve it was given: component revision, curve key,
    designator, curve digest and the section D content hash of the position (or the status / UNKNOWN). In the plan
    document, so the plan of a run names exactly which curves it used (S3-LOSS acceptance 6)."""
    out = []
    for b, stage, method, man in resolutions:
        for io in man.get("inputs", []):
            if is_curve_input(io):
                key = planner.binding(stage, io)
                src = inputs.sources.get(key) or {}
                entry = inputs.curves.get(key)
                out.append({"binding_key": b, "method": method, "input": io["name"], "binding": key,
                            "component_revision": src.get("component_revision"), "curve": io["curve"],
                            "designator": io.get("designator", "TYP"), "curve_sha256": src.get("curve_sha256"),
                            "content_hash": src.get("content_hash"),
                            "status": "UNKNOWN" if entry is None else entry.get("status", "BOUND")})
    return out


def _plan_document_v1(c, revision: UUID, inputs: _Inputs, resolutions) -> dict[str, Any]:
    read = _reader(c, revision)
    return {"methods": [{"binding_key": b, "method": m, "kernel_sha256": man["implementation"]["source_sha256"]}
                        for b, _, m, man in resolutions],
            # the signature (units of the definition versions in use) is part of the plan, so a changed definition
            # version makes a run stale (PR-S2RUNB-008)
            "instances": [{"stage_path": s, "constraint_key": k, "definition_hash": h, "inputs": i,
                           "signature": _signature(c, revision, d, read), "validity": _validity(c, revision, d, read)}
                          for _, s, k, d, i, h in _instances(c, revision)],
            "operating_points": inputs.op_keys,
            # what else decides the assessment (PR-S2ST-002): a change makes a run stale
            "unresolved_analyses": unresolved_analyses(c, revision),
            "structural_findings": structural_findings(c, revision),
            "coverage": coverage(c, revision)}


#: The planner whose plan fingerprint ``plan_document_1_0`` rebuilds (runs stored before S2-ST, migration 0014).
LEGACY_PLANNER = "peep-planner 1.0.0"


def plan_document_1_0(plan_doc: dict[str, Any]) -> dict[str, Any]:
    """The plan document as peep-planner 1.0.0 fingerprinted it: methods, rule instances with their unit signatures,
    operating points — without the validity ranges, structural findings, unresolved analyses and coverage that planner
    1.1.0 added. A stored run whose ``plan_hash`` is the hash of this document was planned by 1.0.0; replay re-runs it
    and reports the software difference (DR-062 item 2; PR-S2ST-014)."""
    return {"methods": plan_doc["methods"],
            "instances": [{k: v for k, v in i.items() if k != "validity"} for i in plan_doc["instances"]],
            "operating_points": plan_doc["operating_points"]}


def snapshot(c, revision: UUID) -> tuple[str, str]:
    """(input snapshot, plan) hashes of the revision as it is now, before methods run (for the freeze link). The
    lockfile hash is not compared: submit pins the referenced packages, which changes it without changing a result;
    the plan carries the rule signatures instead (PR-S2RUNB-008)."""
    inputs = gather_inputs(c, revision)
    res = _resolutions(c, revision)
    return (sha256_hex(input_document(inputs)),
            sha256_hex(plan_document(c, revision, inputs, res)))


class RunServiceImpl:
    """WP5's run service. Role ``peep_wp5``; revision state, requirements, lockfile and evidence through WP2's ports,
    parameters and contexts through WP3's port."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID, *, scratch: bool = False):
        self.conn = conn
        self.tenant = tenant_id
        self.scratch = scratch          # inside a rolled-back selection scratch scope (S3-SEL, DR-072 item 1)

    def _uow(self):
        if self.scratch:
            return scratch_unit_of_work(self.conn, "peep_wp5")
        return unit_of_work(self.conn, "peep_wp5", self.tenant)

    # ------------------------------------------------------------------ start
    def start(self, ctx: CallContext, revision: UUID, idempotency_key: str) -> tuple[RunInfo, bool]:
        """(run, created). The same idempotency key on the same revision returns the stored run."""
        ctx.with_budget(60).check("start_run")
        if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= 200:
            raise PortError("REQ_SCHEMA_INVALID", "an Idempotency-Key header of 1 to 200 characters is required")
        if ctx.actor.kind == ActorKind.AI:
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot start a calculation run in S2")
        with self._uow() as c:
            with as_module(c, "peep_wp2"):
                state, _ = wp2.lock_for_run(c, revision, check=False)
            # one request per revision and key at a time; then look the key up (PR-S2RUNB-002, as the freeze does)
            c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"run:{revision}:{idempotency_key}",))
            old = c.execute("SELECT id FROM wp5.calculation_run WHERE design_revision_id = %s AND idempotency_key = %s",
                            (revision, idempotency_key)).fetchone()
            if old:
                return self._info(c, old[0]), False              # also after a freeze (PR-S2RUNB-003)
            wp2.runnable(revision, state)
            started = datetime.now(UTC)
            # A run records nothing in lockfile section A (DR-064 item 13, S4-QC): it reads the definitions a draft is
            # to use (``_reader``), and a DRAFT run notes each newer range it checks that the design has not recorded
            # yet (owner answer Q1 a); IN_REVIEW: ``allocation_findings`` reports it as blocking.
            unrecorded = unrecorded_range_notes(c, revision) if state == "DRAFT" else []
            inputs = gather_inputs(c, revision)
            res = _resolutions(c, revision)
            order = planner.plan(planner.nodes_of(res))
            if order.cycles:                                     # D.11.2: refused, nothing is written
                raise cycle_refusal(order)
            # frozen copies before the methods write their outputs into the bindings (PR-S2RUNB-001)
            input_doc = json.loads(canonical_json(input_document(inputs)))
            input_hash = sha256_hex(input_doc)
            fmt = PLAN_VERSION                                   # the format this software stores (2)
            plan_doc = json.loads(canonical_json(plan_document(c, revision, inputs, res, fmt, order)))
            plan_hash = sha256_hex(plan_doc)
            with as_module(c, "peep_wp2"):
                lf_hash = sha256_hex(wp2_lockfile.sections(c, revision))
            manifest = {"evaluator": EVALUATOR_VERSION, "unit_library": f"pint {pint.__version__}",
                        "python": _platform.python_version(),
                        "kernels": {b: man["implementation"]["source_sha256"] for b, _, _, man in res}}
            if fmt != 1:                                         # S2 runs carry neither key; replay reads the format
                manifest |= {"planner": PLANNER_VERSION, "plan_version": fmt}
            else:
                manifest["evaluator"] = EV_V1.version
            if inputs.curves:                                    # S3-LOSS: the interpolator the kernels were given
                manifest["curve_interpolator"] = INTERPOLATOR
            outputs, mfind, failure, fids = execute_methods(inputs, res, stage_port_names(c, revision), fmt)
            stale, _ = allocation_findings(c, revision)          # stale or no longer compiling instances (DR-059)
            # a plan document of the 1.0.0 shape carries neither (only the test FIXTURE that rebuilds a run
            # as planner 1.0.0 stored it produces one here; PR-S2ST-014)
            unresolved, cov = plan_doc.get("unresolved_analyses", []), plan_doc.get("coverage")
            findings = (inputs.findings + stale + [f"{x}: in the plan but not resolved; not run" for x in unresolved]
                        + mfind + unrecorded)
            if cov and cov["unevaluated_hard_rules"]:            # stated on the run (PR-S2ST-002); the verdict stands
                findings.append("NOTE: " + coverage_line(cov))
            rid = uuid.uuid4()
            self._register(c, "CALCULATION_RUN", rid, revision)
            if failure:
                findings.append(f"FAILED: {failure}")
                self._insert_run(c, rid, revision, plan_hash, input_hash, lf_hash, manifest, idempotency_key, "FAILED",
                                 None, None, findings, state, ctx, started)
                return self._info(c, rid), True
            results, assessment, counts, reasons = evaluate_rules(c, revision, inputs, plan_doc, fmt, outputs)
            out_doc = output_document(outputs, results, assessment, counts, reasons, cov, inputs.groups)
            out_hash = sha256_hex(out_doc)
            artifact = canonical_json({"input_snapshot_hash": input_hash, "plan_hash": plan_hash,
                                       "lockfile_hash": lf_hash, "output_hash": out_hash, "inputs": input_doc,
                                       "plan": plan_doc, "outputs": out_doc})
            with as_module(c, "peep_wp2"):
                art_id, _ = wp2_evidence.store_artifact(c, self.tenant, artifact)
            status = "COMPLETED" if assessment == "FEASIBLE" and not [f for f in findings if not f.startswith("NOTE")] \
                else "COMPLETED_WITH_FINDINGS"
            self._insert_run(c, rid, revision, plan_hash, input_hash, lf_hash, manifest, idempotency_key, status,
                             art_id, out_hash, findings, state, ctx, started)
            out_paths = {(b, out["name"]): resolve_bind(sp, method_bind(out["bind"]))
                         for b, sp, _, man in res for out in man["outputs"]}
            for o in outputs:
                c.execute("INSERT INTO wp5.run_output (tenant_id, run_id, design_revision_id, binding_key, method, output, "
                          "definition, context_key, value, unit, status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, rid, revision, o["binding_key"], o["method"], o["output"], o["definition"],
                           o["context_key"], o["value"], o["unit"], o["status"]))
            # the exact definition each result was evaluated with (wp5.constraint_definition_version, PR-S2ST-001 g)
            versions = {iid: self._definition_version(c, key, d, h) for iid, _, key, d, _, h in _instances(c, revision)}
            links: list[dict[str, Any]] = []
            for o in outputs:                                    # P-24: element path and context of every output
                links.append({"target_kind": "METHOD_OUTPUT", "binding_key": o["binding_key"], "output": o["output"],
                              "definition": o["definition"], "context_key": o["context_key"],
                              **_element(out_paths[(o["binding_key"], o["output"])])})
            for r in results:
                cid = uuid.uuid4()
                self._register(c, "CONSTRAINT_RESULT", cid, revision)
                c.execute("INSERT INTO wp5.constraint_result (tenant_id, id, design_revision_id, run_id, "
                          "constraint_instance_id, constraint_key, stage_path, severity, context_key, result, code, margin, "
                          "margin_unit, relative_margin, governing_context_key, explanation, "
                          "constraint_definition_version_id) VALUES "
                          "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, cid, revision, rid, r["instance_id"], r["constraint_key"], r["stage_path"],
                           r["severity"], r["context_key"], r["result"], r["code"], r["margin"], r["margin_unit"],
                           r["relative_margin"], r["governing_context_key"], Jsonb(r["explanation"]),
                           versions[r["instance_id"]]))
                links.append({"target_kind": "CONSTRAINT_RESULT", "result_id": cid, "context_key": r["context_key"],
                              "governing_context_key": r["governing_context_key"], **_element(r["stage_path"])})
            if fmt != 1:                       # input fingerprints of every result (S3-IMP, DR-067; P.1 wp5.run_input)
                from peep.analysis import impact
                impact.record_run_inputs(c, self.tenant, rid, revision, input_doc, inputs.op_keys, order)
            fidelity = min(fids, key=FIDELITY.index) if fids else "L0"
            with as_module(c, "peep_wp2"):
                ev_id = wp2_evidence.record_evidence(c, self.tenant, revision, rid, fidelity, art_id)
                wp2_evidence.record_links(c, self.tenant, revision, ev_id, links)
                wp2_evidence.record_assessment(c, self.tenant, revision, rid, assessment, counts, reasons, cov)
            return self._info(c, rid), True

    def _definition_version(self, c, key: str, definition: dict[str, Any], dhash: str) -> UUID:
        """The id of the stored constraint definition version (insert once per tenant, key and hash)."""
        c.execute("INSERT INTO wp5.constraint_definition_version (tenant_id, id, constraint_key, version, definition_hash, "
                  "severity, source_kind, definition) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                  "ON CONFLICT (tenant_id, constraint_key, definition_hash) DO NOTHING",
                  (self.tenant, uuid.uuid4(), key, definition.get("version"), dhash, definition.get("severity", "HARD"),
                   definition.get("source_kind"), Jsonb(definition)))
        return c.execute("SELECT id FROM wp5.constraint_definition_version WHERE tenant_id = %s AND constraint_key = %s "
                         "AND definition_hash = %s", (self.tenant, key, dhash)).fetchone()[0]

    # ------------------------------------------------------------------ reads
    def get(self, ctx: CallContext, run: UUID) -> RunInfo:
        ctx.with_budget(5).check("get_run")
        with self._uow() as c:
            return self._info(c, run)

    def results(self, ctx: CallContext, run: UUID) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """(method outputs, rule results) of the run."""
        ctx.with_budget(5).check("get_run_results")
        with self._uow() as c:
            self._info(c, run)
            outs = [dict(zip(("binding_key", "method", "output", "definition", "context_key", "value", "unit", "status"),
                             r, strict=True)) for r in c.execute(
                "SELECT binding_key, method, output, definition, context_key, value, unit, status FROM wp5.run_output "
                "WHERE run_id = %s ORDER BY binding_key, output, context_key", (run,)).fetchall()]
            cols = ("id", "constraint_instance_id", "constraint_key", "stage_path", "severity", "context_key", "result",
                    "code", "margin", "margin_unit", "relative_margin", "governing_context_key", "explanation")
            res = [dict(zip(cols, r, strict=True)) for r in c.execute(
                f"SELECT {', '.join(cols)} FROM wp5.constraint_result WHERE run_id = %s "
                "ORDER BY stage_path, constraint_key, context_key NULLS FIRST", (run,)).fetchall()]
            return outs, res

    def evidence(self, ctx: CallContext, run: UUID) -> tuple[wp2_evidence.EvidenceInfo, bytes, list[dict[str, Any]]]:
        """The run's evidence reference, its artefact bytes, re-hashed on read (ARTIFACT_HASH_MISMATCH), and its links
        to the rule results and method outputs with their element paths and contexts (P-24)."""
        ctx.with_budget(5).check("get_run_evidence")
        with self._uow() as c:
            self._info(c, run)
            with as_module(c, "peep_wp2"):
                ev = wp2_evidence.evidence_of(c, run)
                if ev is None:
                    raise PortError("RESOURCE_NOT_FOUND", f"run {run} has no evidence (it FAILED)")
                content, _, _ = wp2_evidence.read_artifact(c, ev.artifact_id)
                links = wp2_evidence.links_of(c, ev.id)
            return ev, content, links

    # ------------------------------------------------------------------ helpers
    def _register(self, c, kind: str, rid: UUID, revision: UUID) -> None:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,%s,true,'RECORD',%s)", (self.tenant, rid, kind, revision))

    def _insert_run(self, c, rid, revision, plan_hash, input_hash, lf_hash, manifest, key, status, art_id, out_hash,
                    findings, state, ctx: CallContext, started) -> None:
        c.execute("INSERT INTO wp5.calculation_run (tenant_id, id, design_revision_id, plan_hash, input_snapshot_hash, "
                  "lockfile_hash, runtime_manifest, idempotency_key, status, outputs_artifact_id, output_hash, findings, "
                  "revision_state, actor_id, started_at, completed_at) VALUES "
                  "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,clock_timestamp())",
                  (self.tenant, rid, revision, plan_hash, input_hash, lf_hash, Jsonb(manifest), key, status, art_id,
                   out_hash, Jsonb(findings), state, ctx.actor.id, started))

    @staticmethod
    def _info(c, run: UUID) -> RunInfo:
        r = c.execute("SELECT id, design_revision_id, status, idempotency_key, plan_hash, input_snapshot_hash, "
                      "lockfile_hash, output_hash, runtime_manifest, findings, revision_state, started_at, completed_at "
                      "FROM wp5.calculation_run WHERE id = %s", (run,)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"calculation run {run} not found")
        with as_module(c, "peep_wp2"):
            a = wp2_evidence.assessment_of(c, run)
        return RunInfo(r[0], r[1], r[2], r[3], r[4].strip(), r[5].strip(), r[6].strip(), r[7] and r[7].strip(), r[8],
                       tuple(r[9]), r[10], r[11], r[12], a[0] if a else None, tuple(a[2]) if a else (),
                       a[1] if a else {}, a[3] if a else None)


def _element(path: str) -> dict[str, str]:
    """element_path and element_kind of an evidence link, from the path grammar (ID-3)."""
    cls = parse_path(path).element_class
    kind = {ElementClass.PORT: "PORT_INSTANCE", ElementClass.NET: "NET_INSTANCE"}.get(cls, "DESIGN_OBJECT")
    return {"element_path": path, "element_kind": kind}


# ---------------------------------------------------------------------- WP5's run port (WP2's freeze)
@dataclass(frozen=True)
class LatestRun:
    id: UUID
    status: str
    assessment: str | None
    current: bool
    coverage: dict[str, Any] | None = None

    def line(self) -> str:
        return (f"RUN {self.id}: {self.status}, assessment {self.assessment or 'none'}, "
                f"{'current' if self.current else 'STALE (inputs or plan changed since the run, or a result of it is stale)'}")


def latest_run(c, revision: UUID) -> LatestRun | None:
    """The latest run of the revision, its assessment and whether it is current: its input snapshot and plan hashes
    equal the revision's now and none of its results is stale (the impact engine; S4-FIX, OI-152, owner answer Q2 a).
    A FAILED run keeps the hash answer. Call as ``peep_wp5``."""
    r = c.execute("SELECT id, status, input_snapshot_hash, plan_hash FROM wp5.calculation_run "
                  "WHERE design_revision_id = %s ORDER BY completed_at DESC, id LIMIT 1", (revision,)).fetchone()
    if r is None:
        return None
    with as_module(c, "peep_wp2"):
        a = wp2_evidence.assessment_of(c, r[0])
    current = (r[2].strip(), r[3].strip()) == snapshot(c, revision)
    if current and r[1] != "FAILED":
        from peep.analysis import impact  # impact imports this module
        st = impact.run_staleness(c, revision, r[0])
        current = st is None or st.current
    return LatestRun(r[0], r[1], a[0] if a else None, current, a[3] if a else None)


# ---------------------------------------------------------------------- WP5's port for the RELEASE freeze and replay (S2-REL)
def _run_inputs_document(c, run_artifact: UUID | None) -> dict[str, Any] | None:
    """The input snapshot stored in a run's evidence artefact ({"bindings", "sources"}), re-hashed on read."""
    if run_artifact is None:
        return None
    with as_module(c, "peep_wp2"):
        content, _, _ = wp2_evidence.read_artifact(c, run_artifact)
    return json.loads(content)["inputs"]


def stale_list(c, revision: UUID, run: UUID) -> list[str]:
    """What changed since ``run``: every input binding added, removed or changed, and a plan change (P7 findings,
    S2REL-N-05); when neither changed, every stale result of the run (S4-FIX, OI-152). Call as ``peep_wp5``."""
    r = c.execute("SELECT input_snapshot_hash, plan_hash, outputs_artifact_id FROM wp5.calculation_run WHERE id = %s",
                  (run,)).fetchone()
    inputs = gather_inputs(c, revision)
    now = json.loads(canonical_json(input_document(inputs)))
    out: list[str] = []
    if sha256_hex(now) != r[0].strip():
        then = _run_inputs_document(c, r[2])
        if then is None:
            out.append(f"STALE: run {run} inputs changed (the run FAILED and stored no input snapshot)")
        else:
            def flat(doc):
                b = doc["bindings"]
                f = {(k, "DESIGN_WIDE"): v for k, v in b.items() if k != "__contexts__"}
                for ck, layer in b.get("__contexts__", {}).items():
                    f.update({(k, ck): v for k, v in layer.items()})
                f.update({(k, "source"): v for k, v in doc["sources"].items()})
                f.update({(k, "curve"): v for k, v in doc.get("curves", {}).items()})
                return f
            a, b = flat(then), flat(now)
            for key in sorted(set(a) | set(b)):
                if a.get(key) != b.get(key):
                    what = "added" if key not in a else "removed" if key not in b else "changed"
                    out.append(f"STALE: input {key[0]} ({key[1]}) {what} since run {run}")
            if not out:
                out.append(f"STALE: run {run} input snapshot differs")
    res = _resolutions(c, revision)
    if sha256_hex(plan_document(c, revision, inputs, res)) != r[1].strip():
        out.append(f"STALE: plan changed since run {run} (methods, rule instances, their units or operating points)")
    if not out:                                          # OI-152: inputs and plan as before, but a result is stale
        from peep.analysis import impact
        st = impact.run_staleness(c, revision, run)
        out += impact.stale_result_lines(st) if st else []
    return out


def soft_failures(c, run: UUID) -> list[str]:
    """SOFT rule results that FAILED in ``run`` (P8: they need approved waivers, which S2 does not have)."""
    return [f"SOFT FAIL: {k} at {sp}" + (f" in {ck}" if ck else "") for k, sp, ck in c.execute(
        "SELECT constraint_key, stage_path, context_key FROM wp5.constraint_result WHERE run_id = %s AND result = 'FAIL' "
        "AND severity = 'SOFT' ORDER BY stage_path, constraint_key, context_key NULLS FIRST", (run,)).fetchall()]


def run_manifests(c, revision: UUID) -> list[tuple[UUID, dict[str, Any]]]:
    """(run id, runtime manifest) of every run of the revision, oldest first."""
    return [(r[0], r[1]) for r in c.execute(
        "SELECT id, runtime_manifest FROM wp5.calculation_run WHERE design_revision_id = %s ORDER BY completed_at, id",
        (revision,)).fetchall()]


def _within(a: Any, b: Any, tol: dict[str, float]) -> bool:
    if a is None or b is None or isinstance(a, bool) or isinstance(b, bool):
        return a == b
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return a == b
    return abs(fa - fb) <= max(tol.get("abs", 0.0), tol.get("rel", 0.0) * max(abs(fa), abs(fb)))


def stored_output_document(c, run: UUID, artefact_doc: dict[str, Any] | None) -> dict[str, Any]:
    """The run's output document rebuilt from the STORED rows (``wp5.run_output``, ``wp5.constraint_result``,
    ``wp2.assessment_record``), in the order a run writes it: method outputs by analysis, manifest output and context;
    rule results by stage, rule and context. Its hash must be the run's ``output_hash`` (PR-S2ST-004).

    ``definition_hash`` is not a column of the result row: it comes from the definition version the result names
    (migration 0014) or, for a result stored before 0014, from the verified evidence document. Call as ``peep_wp5``."""
    cols = ("binding_key", "method", "output", "definition", "context_key", "value", "unit", "status")
    outs = [dict(zip(cols, r, strict=True)) for r in c.execute(
        f"SELECT {', '.join(cols)} FROM wp5.run_output WHERE run_id = %s", (run,)).fetchall()]
    order = {m: [x["name"] for x in man.get("outputs", [])] for m, man in _manifests(c, outs).items()}
    outs.sort(key=lambda o: (o["binding_key"], order[o["method"]].index(o["output"])
                             if o["output"] in order[o["method"]] else len(order[o["method"]]), o["output"],
                             o["context_key"]))
    legacy = {(r["stage_path"], r["constraint_key"], r["context_key"]): r.get("definition_hash")
              for r in (artefact_doc or {}).get("outputs", {}).get("results", [])}
    rcols = ("constraint_key", "stage_path", "severity", "context_key", "result", "code", "margin", "margin_unit",
             "relative_margin", "governing_context_key", "explanation")
    results = []
    for r in c.execute(f"SELECT {', '.join('r.' + x for x in rcols)}, d.definition_hash FROM wp5.constraint_result r "
                       "LEFT JOIN wp5.constraint_definition_version d ON d.id = r.constraint_definition_version_id "
                       "WHERE r.run_id = %s", (run,)).fetchall():
        row = dict(zip(rcols, r[:-1], strict=True))
        row["definition_hash"] = r[-1].strip() if r[-1] else legacy.get(
            (row["stage_path"], row["constraint_key"], row["context_key"]))
        results.append(row)
    results.sort(key=lambda x: (x["stage_path"], x["constraint_key"], x["context_key"] or ""))
    with as_module(c, "peep_wp2"):
        a = wp2_evidence.assessment_of(c, run)
    if a is None:
        return {"method_outputs": outs, "results": results, "assessment": None}
    # S3-THERM (DR-069): convergence records live only in the verified, content-addressed evidence document
    groups = ((artefact_doc or {}).get("outputs") or {}).get("solver_groups")
    return output_document(outs, results, a[0], a[1], a[2], a[3], groups)


def _manifests(c, outs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """method key@version -> manifest of every method named by stored output rows ({} when it is not published)."""
    out: dict[str, dict[str, Any]] = {}
    for m in sorted({o["method"] for o in outs}):
        key, _, ver = m.partition("@")
        row = c.execute("SELECT manifest FROM wp5.method_version WHERE method_key = %s AND semver = %s "
                        "ORDER BY (tenant_id IS NULL) LIMIT 1", (key, ver)).fetchone()
        out[m] = row[0] if row else {}
    return out


def stored_link_findings(c, run: UUID, rebuilt: dict[str, Any]) -> list[str]:
    """The rest of what a run of migration 0014 or later stored, which no hash covers: every constraint definition
    version a result names still hashes to its ``definition_hash``, and the evidence links are exactly the links of
    the stored outputs and results (element path, element kind, context). Results stored before 0014 have neither."""
    out: list[str] = []
    rows = c.execute("SELECT r.id, r.stage_path, r.constraint_key, r.context_key, r.governing_context_key, "
                     "r.constraint_definition_version_id, d.definition_hash, d.definition FROM wp5.constraint_result r "
                     "LEFT JOIN wp5.constraint_definition_version d ON d.id = r.constraint_definition_version_id "
                     "WHERE r.run_id = %s", (run,)).fetchall()
    for _, sp, key, _, _, dv, dhash, definition in rows:
        if dv is not None and (definition is None or sha256_hex(definition) != dhash.strip()):
            out.append(f"run {run}: the stored definition of {key} at {sp} does not give its definition_hash")
    with as_module(c, "peep_wp2"):
        ev = wp2_evidence.evidence_of(c, run)
        links = wp2_evidence.links_of(c, ev.id) if ev else []
    if not links and not any(r[5] for r in rows):
        return out                                        # stored before 0014: no links were written
    mans = _manifests(c, rebuilt["method_outputs"])
    expected: list[dict[str, Any]] = []
    for o in rebuilt["method_outputs"]:
        bind = next((x["bind"] for x in mans[o["method"]].get("outputs", []) if x["name"] == o["output"]), "self")
        expected.append({"target_kind": "METHOD_OUTPUT", "result_id": None, "binding_key": o["binding_key"],
                         "output": o["output"], "definition": o["definition"], "context_key": o["context_key"],
                         "governing_context_key": None,
                         **_element(resolve_bind(o["binding_key"].split("::", 1)[0], method_bind(bind)))})
    for rid, sp, _, ck, gck, *_ in sorted(rows, key=lambda r: (r[1], r[2], r[3] or "")):
        expected.append({"target_kind": "CONSTRAINT_RESULT", "result_id": rid, "binding_key": None, "output": None,
                         "definition": None, "context_key": ck, "governing_context_key": gck, **_element(sp)})
    if [{k: x[k] for k in wp2_evidence.LINK_FIELDS} for x in expected] != links:
        out.append(f"run {run}: the stored evidence links are not the links of its stored outputs and results "
                   "(rows of wp2.evidence_link were changed after the run)")
    return out


def stored_result_findings(c, run: UUID, stored_out: str, in_hash: str, plan_hash: str, art: UUID | None,
                           manifest: dict[str, Any] | None = None) -> list[str]:
    """Integrity of what a completed run stored (PR-S2ST-004, D-3 option a, PROPOSED): the evidence artefact (its bytes,
    its own hashes, its recomputed output hash) and the stored result rows must both give ``calculation_run.output_hash``.
    Any line returned means a stored result is not what the run calculated; the replay then quarantines the revision.
    With ``manifest`` (the run's ``runtime_manifest``), its plan format must be the one of the hashed plan document
    (PR-S3PLAN-001). Call as ``peep_wp5``."""
    return _stored_run_check(c, run, stored_out, in_hash, plan_hash, art, manifest)[1]


def evidence_plan_version(doc: dict[str, Any]) -> Any:
    """The plan format of a run as its hashed evidence document states it: ``plan.plan_version``; absent = 1 (S2)."""
    plan = doc.get("plan")
    return plan.get("plan_version", 1) if isinstance(plan, dict) else 1


def _plan_format_finding(run: UUID, manifest: dict[str, Any], fmt: Any) -> list[str]:
    """The run manifest is not covered by a hash; the format it names must agree with the hashed plan (PR-S3PLAN-001)."""
    named = manifest.get("plan_version", 1) if isinstance(manifest, dict) else None
    if named != fmt:
        return [(f"run {run}: the runtime manifest names plan format {named!r}, its hashed plan document format "
                 f"{fmt!r} (wp5.calculation_run.runtime_manifest was changed after the run)")]
    return []


def _stored_run_check(c, run: UUID, stored_out: str, in_hash: str, plan_hash: str, art: UUID | None,
                      manifest: dict[str, Any] | None) -> tuple[dict[str, Any] | None, list[str]]:
    """(verified evidence document or None, integrity findings) of a completed run; see ``stored_result_findings``."""
    with as_module(c, "peep_wp2"):
        doc, out = wp2_evidence.verified_run_document(c, run, art, stored_out, in_hash, plan_hash)
    rebuilt = stored_output_document(c, run, doc if not out else None)
    if sha256_hex(rebuilt) != stored_out:
        parts = [k for k in ("method_outputs", "results", "assessment", "solver_groups")
                 if doc is None or sha256_hex(rebuilt.get(k)) != sha256_hex(doc.get("outputs", {}).get(k))]
        out.append(f"run {run}: the stored {', '.join(parts) or 'result rows'} do not give the run's output_hash "
                   "(rows of wp5.run_output, wp5.constraint_result or wp2.assessment_record, or the output_hash itself, "
                   "were changed after the run)")
    if manifest is not None and doc is not None and not out:
        out += _plan_format_finding(run, manifest, evidence_plan_version(doc))
    return (doc if not out else None), out + stored_link_findings(c, run, rebuilt)


def failed_run_findings(c, run: UUID, stored_out: str | None, art: UUID | None, findings: list[str]) -> list[str]:
    """Integrity of a run stored as FAILED (PR-S2ST-016): such a run stores its row with a "FAILED: …" finding and
    nothing else — no outputs, no rule results, no assessment, no evidence, no output hash. Anything else means the
    status or the rows were changed after the run (for example a completed run relabelled FAILED so that its changed
    outputs escape the hash check); the replay then quarantines the revision. Call as ``peep_wp5``."""
    have = [name for name, table in (("method outputs", "wp5.run_output"), ("rule results", "wp5.constraint_result"))
            if c.execute(f"SELECT 1 FROM {table} WHERE run_id = %s LIMIT 1", (run,)).fetchone()]
    with as_module(c, "peep_wp2"):
        if wp2_evidence.assessment_of(c, run) is not None:
            have.append("an assessment")
        if wp2_evidence.has_evidence(c, run):
            have.append("evidence")
    if stored_out is not None:
        have.append("an output hash")
    if art is not None:
        have.append("an evidence artefact")
    out = []
    if have:
        out.append(f"run {run}: its status is FAILED but it has {', '.join(have)}; a FAILED run stores none of these "
                   "(the status or the rows were changed after the run)")
    if not any(isinstance(f, str) and f.startswith("FAILED: ") for f in findings):
        out.append(f"run {run}: its status is FAILED but its findings name no failure (a FAILED run records "
                   "\"FAILED: …\"; the status or the findings were changed after the run)")
    return out


#: relative tolerance of the stability numbers of a Broyden solution in the replay comparison (PR-S3THERM-009; a
#: numerical choice, author-chosen, PROPOSED: eigenvalues of a finite-difference Jacobian, not engineering data)
STABILITY_REL_TOL = 1e-6
GROUP_FIELDS = ("members", "unknowns", "policy", "runner")


def _close(a: Any, b: Any, rel: float) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_close(a[k], b[k], rel) for k in a)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(float(a) - float(b)) <= rel * max(abs(float(a)), abs(float(b)), 1e-300)
    return a == b


def group_record_differences(stored: list[dict[str, Any]], replay: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """(differences, notes) between a run's stored convergence records and the replay's (S3-THERM, PR-S3THERM-003,
    PR-S3THERM-009). Per group (by group and owner): members, unknowns, policy and runner exactly; per context: status,
    iterations, method, switch iteration and reason exactly, stability within ``STABILITY_REL_TOL`` relative, residual
    histories of the same length and each residual within the absolute tolerance of the REPLAY's policy (the pinned
    manifest, never the stored record, which a change could widen). A residual difference within that tolerance is not
    a difference; it is returned as a note."""
    out: list[str] = []
    notes: list[str] = []
    by = {(g["group"], g["owner"]): g for g in replay}
    keys = sorted(set(by) | {(g["group"], g["owner"]) for g in stored})
    st = {(g["group"], g["owner"]): g for g in stored}
    for key in keys:
        a, b = st.get(key), by.get(key)
        if a is None or b is None:
            out.append(f"convergence record differs: group {key[0]} ({key[1]}) stored {a is not None}, replay {b is not None}")
            continue
        for f in GROUP_FIELDS:
            if a.get(f) != b.get(f):
                out.append(f"convergence record differs: {key[0]} {f}: stored {a.get(f)!r}, replay {b.get(f)!r}")
        tol = float((b.get("policy") or {}).get("tol_abs", 0.0))
        ca = {c["context_key"]: c for c in a.get("contexts", [])}
        cb = {c["context_key"]: c for c in b.get("contexts", [])}
        for ck in sorted(set(ca) | set(cb)):
            x, y = ca.get(ck), cb.get(ck)
            if x is None or y is None:
                out.append(f"convergence record differs: {key[0]} {ck}: context stored {x is not None}, replay {y is not None}")
                continue
            for f in ("status", "iterations", "method", "switched_at", "reason"):
                if x.get(f) != y.get(f):
                    out.append(f"convergence record differs: {key[0]} {ck} {f}: stored {x.get(f)!r}, replay {y.get(f)!r}")
            if not _close(x.get("stability"), y.get("stability"), STABILITY_REL_TOL):
                out.append(f"convergence record differs: {key[0]} {ck} stability: stored {x.get('stability')!r}, "
                           f"replay {y.get('stability')!r}")
            rx, ry = x.get("residuals", []), y.get("residuals", [])
            if len(rx) != len(ry):
                out.append(f"convergence record differs: {key[0]} {ck} residuals: stored {len(rx)} values, replay "
                           f"{len(ry)} values")
            elif any(abs(float(u) - float(v)) > tol for u, v in zip(rx, ry, strict=True)):
                out.append(f"convergence record differs: {key[0]} {ck} residuals: stored {rx[:4]}…, replay {ry[:4]}…")
            elif rx != ry:
                notes.append(f"convergence record: {key[0]} {ck} residuals differ within tol_abs {tol:g}")
    return out, notes


def replay_run(c, revision: UUID, run: UUID) -> dict[str, Any]:
    """Re-run one stored calculation run of a frozen revision with the pinned methods; nothing is written (AIB §7.2
    item 4; S1 T2-13, N-10). Call as ``peep_wp5``.

    A run is re-run in the plan format it was stored in, so a revision frozen before S3-PLAN reproduces its hashes
    although the planner changed (DR-065). The format is ``plan.plan_version`` of the run's hashed evidence document
    (absent = 1, the S2 format); for a FAILED run, which stored no evidence, the format whose plan document gives the
    stored plan hash. ``runtime_manifest.plan_version`` is not covered by a hash: when it names another format the run
    is an INTEGRITY_FAILURE and the revision is quarantined (PR-S3PLAN-001).

    Inputs: the frozen content when it gives the run's input snapshot hash, otherwise the input snapshot stored in the
    run's evidence artefact (checked against the same hash). Methods: the revision's resolutions (lockfile section C),
    so a newer published method is never used. A run whose plan is not the frozen plan cannot be re-run from the frozen
    content and is listed as PLAN_NOT_IN_FROZEN_CONTENT (S2REL-N-08). A run stored by peep-planner 1.0.0 carries the
    older, smaller plan fingerprint; when the frozen plan gives that fingerprint the run is re-run all the same and
    its report says ``planned_by`` (DR-062 item 2; PR-S2ST-014). A FAILED run reproduces only by failing again
    for the same reason, otherwise it is NO_STORED_OUTPUT. Comparison: identical output hash → REPRODUCED;
    otherwise every method output within its method's declared tolerance (numerical_policy.tolerance) with the same
    status, and identical rule results, codes, governing contexts and assessment → REPRODUCED_WITHIN_TOLERANCE; else
    NOT_REPRODUCED with the differences (S2REL-N-09).

    Before any of that, the stored result rows and the evidence artefact of a completed run must give the run's stored
    output hash (``stored_result_findings``); if not, the result is INTEGRITY_FAILURE and WP2's replay quarantines the
    revision (PR-S2ST-004). So REPRODUCED_WITHIN_TOLERANCE is reached only when the stored rows are consistent with the
    stored hash and the recomputation itself differs within tolerance; a changed ``output_hash`` is never "within
    tolerance"."""
    r = c.execute("SELECT idempotency_key, input_snapshot_hash, plan_hash, output_hash, status, outputs_artifact_id, "
                  "runtime_manifest, findings FROM wp5.calculation_run WHERE id = %s AND design_revision_id = %s",
                  (run, revision)).fetchone()
    if r is None:
        raise PortError("RESOURCE_NOT_FOUND", f"calculation run {run} not found in revision {revision}")
    key, in_hash, plan_hash, stored_out, status, art, manifest, findings = (
        r[0], r[1].strip(), r[2].strip(), r[3] and r[3].strip(), r[4], r[5], r[6], list(r[7]))
    report: dict[str, Any] = {"run_id": str(run), "idempotency_key": key, "stored_status": status,
                              "stored_output_hash": stored_out, "replay_output_hash": None, "differences": []}
    # before anything is re-run: are the stored results and the evidence the ones the run calculated? (PR-S2ST-004)
    # Every status is checked: a completed run against its output hash, a FAILED run for having stored nothing
    # (PR-S2ST-016). The status column has no other value (CHECK of migration 0012). The plan format of a completed
    # run is read from its hashed evidence document, never from the manifest alone (PR-S3PLAN-001)
    doc: dict[str, Any] | None = None
    if status == "FAILED":
        bad = failed_run_findings(c, run, stored_out, art, findings)
    else:
        doc, bad = _stored_run_check(c, run, stored_out, in_hash, plan_hash, art, manifest)
    report["stored_results_ok"] = not bad
    if bad:
        report.update(result="INTEGRITY_FAILURE", inputs_from="none")
        report["differences"] += bad
        return report
    fmt: Any = evidence_plan_version(doc) if doc is not None else None
    # the verified convergence records of the run (S3-THERM): compared with the replay's below (PR-S3THERM-003)
    stored_groups = ((doc or {}).get("outputs") or {}).get("solver_groups") or []
    inputs = gather_inputs(c, revision)
    report["inputs_from"] = "frozen content"
    if sha256_hex(input_document(inputs)) != in_hash:
        doc = _run_inputs_document(c, art)
        if doc is None and status == "FAILED":       # a FAILED run stored no evidence: nothing to compare (PR-S2REL-013)
            report.update(result="NO_STORED_OUTPUT", inputs_from="none")
            report["differences"].append("the stored run FAILED and stored no inputs; the frozen inputs differ from its "
                                         "snapshot, so it cannot be re-run")
            return report
        if doc is None or sha256_hex(doc) != in_hash:
            report.update(result="NOT_REPRODUCED", inputs_from="none")
            report["differences"].append("the run's input snapshot is neither the frozen content nor stored in its evidence")
            return report
        inputs = _Inputs(json.loads(json.dumps(doc["bindings"])), json.loads(json.dumps(doc["sources"])), [],
                         sorted(doc["bindings"].get("__contexts__", {})), json.loads(json.dumps(doc.get("curves", {}))))
        report["inputs_from"] = "run evidence (inputs changed after this run)"
    res = _resolutions(c, revision)
    # a run is replayed in the plan format it was stored in (DR-065): runs of S2 carry no plan version and are
    # version 1 (binding-key order, S2 status rules, evaluator 1.0.0 governing context). A completed run's format comes
    # from its hashed evidence document (checked above against the manifest); a FAILED run stored no evidence, so its
    # format is the one whose plan document gives the stored plan hash (a planner 1.0.0 fingerprint is format 1), and
    # a manifest naming another format is an integrity failure (PR-S3PLAN-001)
    if fmt is None:
        fmt = manifest.get("plan_version", 1) if isinstance(manifest, dict) else None
        for f in (1, PLAN_VERSION):
            d = plan_document(c, revision, inputs, res, version=f)
            if plan_hash in (sha256_hex(d), *((sha256_hex(plan_document_1_0(d)),) if f == 1 else ())):
                fmt = f
                break
        bad = _plan_format_finding(run, manifest, fmt)
        if bad:
            report.update(result="INTEGRITY_FAILURE")
            report["differences"] += bad
            return report
    report["plan_version"] = fmt
    if fmt not in (1, PLAN_VERSION):
        report["result"] = "NOT_REPRODUCED"
        report["differences"].append(f"the run was stored in plan format {fmt}, which this software cannot replay")
        return report
    plan_doc = plan_document(c, revision, inputs, res, version=fmt)
    legacy = False
    if sha256_hex(plan_doc) != plan_hash:
        # DR-062 item 2 (APPROVED): "A replay on software that differs from section E still runs, lists every version
        # difference". A run planned by peep-planner 1.0.0 fingerprinted a smaller plan document; when the frozen plan
        # gives that fingerprint, the run IS of the frozen plan and is re-run (PR-S2ST-014)
        # (a plan of format 2 has no 1.0.0 shape: planner 1.0.0 runs are format 1)
        legacy = fmt == 1 and sha256_hex(plan_document_1_0(plan_doc)) == plan_hash
        if not legacy:
            report["result"] = "PLAN_NOT_IN_FROZEN_CONTENT"
            report["differences"].append("the run's plan (methods, rule instances, operating points) is not the frozen plan")
            return report
        report["planned_by"] = LEGACY_PLANNER
    kernels = {b: man["implementation"]["source_sha256"] for b, _, _, man in res}
    if inputs.curves and manifest.get("curve_interpolator") != INTERPOLATOR:      # DR-062 item 2: listed, still run
        report["differences"].append(f"curve interpolator differs from the run manifest: "
                                     f"{manifest.get('curve_interpolator')} vs {INTERPOLATOR}")
    if manifest.get("kernels", {}) != kernels:
        report["differences"].append(f"kernel hashes differ from the run manifest: {manifest.get('kernels')} vs {kernels}")
    outputs, _, failure, _ = execute_methods(inputs, res, stage_port_names(c, revision), fmt)
    if status == "FAILED":
        # a FAILED run stored no outputs: it reproduces only by failing again for the same reason; otherwise it is
        # listed without a stored result to compare (S2REL-N-09, PR-S2REL-004)
        stored_fail = next((f.removeprefix("FAILED: ") for f in findings if f.startswith("FAILED: ")), None)
        report["stored_failure"] = stored_fail
        report["replay_failure"] = failure
        if failure is not None and failure == stored_fail:
            report["result"] = "REPRODUCED"
        else:
            report["result"] = "NO_STORED_OUTPUT"
            report["differences"].append(f"the stored run FAILED ({stored_fail}); the replay "
                                         + (f"failed differently ({failure})" if failure else "produced outputs"))
        return report
    if failure:
        report["replay_failure"] = failure
        report["result"] = "NOT_REPRODUCED"
        report["differences"].append(f"replay FAILED: {failure}")
        return report
    results, assessment, counts, reasons = evaluate_rules(c, revision, inputs, plan_doc, fmt, outputs)
    # a run planned by 1.0.0 hashed its output without the coverage statement
    out_hash = sha256_hex(output_document(outputs, results, assessment, counts, reasons,
                                          None if legacy else plan_doc["coverage"], inputs.groups))
    report["replay_output_hash"] = out_hash
    if out_hash == stored_out:
        report["result"] = "REPRODUCED"
        return report
    record, record_notes = group_record_differences(stored_groups, inputs.groups)
    if record:
        # the record is part of the verified output document; a recomputation that takes another path (iterations,
        # method, switch, residuals) is not the run that was stored: integrity failure, quarantine (PR-S3THERM-003)
        report.update(result="INTEGRITY_FAILURE", stored_results_ok=False)
        report["differences"] += record
        return report
    tol = {b: man.get("numerical_policy", {}).get("tolerance", {"rel": 0.0, "abs": 0.0}) for b, _, _, man in res}
    diffs: list[str] = []
    stored_outs = {(o[0], o[1], o[2]): (o[3], o[4]) for o in c.execute(
        "SELECT binding_key, output, context_key, value, status FROM wp5.run_output WHERE run_id = %s", (run,)).fetchall()}
    new_outs = {(o["binding_key"], o["output"], o["context_key"]): (o["value"], o["status"]) for o in outputs}
    for k in sorted(set(stored_outs) | set(new_outs)):
        a, b = stored_outs.get(k), new_outs.get(k)
        if a is None or b is None or a[1] != b[1] or not _within(a[0], b[0], tol.get(k[0], {})):
            diffs.append(f"method output {k[0]} {k[1]} in {k[2]}: stored {a}, replay {b}")
    cols = ("constraint_key", "stage_path", "context_key", "result", "code", "governing_context_key", "severity")
    stored_res = sorted(tuple(x) for x in c.execute(f"SELECT {', '.join(cols)} FROM wp5.constraint_result WHERE run_id = %s",
                                                     (run,)).fetchall())
    new_res = sorted(tuple(x[k] for k in cols) for x in results)
    if [tuple(map(str, x)) for x in stored_res] != [tuple(map(str, x)) for x in new_res]:
        diffs.append("rule results, codes or governing contexts differ")
    with as_module(c, "peep_wp2"):
        a = wp2_evidence.assessment_of(c, run)
    if a is None or a[0] != assessment:
        diffs.append(f"assessment: stored {a[0] if a else None}, replay {assessment}")
    # DR-064 item 12 / OI-075 (b), APPROVED (PR-S3ST-001): a design stored before peep-planner 2.1.0 counted a method
    # result that is not OK only through a rule reading it. Say so in plain words; it is a change of the verdict rules,
    # never tampering (no quarantine, no security event), as DR-062 item 2 and S2ST-N-07 decided for such changes
    new_lines = [x for x in reasons if x.startswith("METHOD RESULT NOT OK: ") and x not in (a[2] if a else ())]
    if new_lines and not legacy:
        why = ("this software (peep-planner 2.1.0) makes every planned method result that is not OK a reason for "
               "INCOMPLETE, whether or not a rule reads it (DR-064 item 12, OI-075 b); the replay applies today's rules: "
               + "; ".join(new_lines[:6]) + (" …" if len(new_lines) > 6 else ""))
        if diffs:
            diffs.append(why)
    if legacy and diffs:
        # say why in plain words: the verdict rules changed with the software, not the design
        diffs.append(f"this run was stored by {LEGACY_PLANNER}; this software also counts open structural findings, "
                     "analyses without a method and method inputs outside their range (AIB §6.2), and the replay "
                     "applies today's rules"
                     + (": " + "; ".join(reasons[:6]) + (" …" if len(reasons) > 6 else "") if reasons else ""))
    report["result"] = "REPRODUCED_WITHIN_TOLERANCE" if not diffs else "NOT_REPRODUCED"
    if not diffs:                                    # say that the hash differed (PR-S2REL-010)
        diffs += record_notes                        # residuals within the pinned tol_abs (PR-S3THERM-009)
        diffs.append("output hash differs; method outputs within tolerance, rule results and assessment identical"
                     + (f" (the run was stored by {LEGACY_PLANNER}; the reasons listed with the assessment may differ)"
                        if legacy else ""))
        if new_lines and not legacy:
            diffs.append("the reasons listed with the assessment differ: " + why)
    report["differences"] += diffs                   # keep a kernel note recorded above (PR-S2REL-005)
    return report
