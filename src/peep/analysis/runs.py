"""WP5 calculation runs (task S2-RUN-b; TASK_PACKET rev 0.2 PR b; DR-057, DR-058, DR-059).

One run of a design revision, synchronous in S2:

1. **Inputs.** Lock the revision FOR SHARE (DRAFT or IN_REVIEW only, Q-17). Parameter values from WP3's port: a
   DESIGN_WIDE value at the top level, an OPERATING_POINT value in that context's layer; a parameter without a value is
   absent (UNKNOWN, never defaulted). Every allocated requirement then gives its input (DR-057 item 2): the binding of
   ``definition@element`` is the requirement's value (an UNKNOWN requirement leaves it UNKNOWN; it never falls back to
   an entered value), and an entered value it replaces is reported as a finding.
2. **Methods.** Every resolved analysis of the plan, in binding-key order: the kernel file is re-checked against its
   pinned hash first (S2M-N-14; a mismatch fails the run), then run once over the operating points (or DESIGN_WIDE when
   there are none) with inputs in the manifest's units. An output with status OK is bound as a quantity in that
   context; UNKNOWN_INPUT leaves it UNKNOWN; any other catalogued status is bound as that status (D.11.3).
3. **Rules.** Every constraint instance at its stage (``__self__`` = the stage path; allocations are STAGE-scoped,
   DR-059 item 3): EACH_CONTEXT once per operating point (or DESIGN_WIDE), any other context mode once over the
   envelope (TC-05's ``min_over``). REJECTED (a rule that does not type-check) is stored as ERROR with its code.
4. **Assessment** (D.7, AIB §6.2): INFEASIBLE if any HARD result is FAIL, else INCOMPLETE if any result is UNKNOWN or
   ERROR or nothing was checked, else FEASIBLE; a SOFT or PREFERENCE FAIL is a reason, not infeasibility.
5. **Records.** ``wp5.calculation_run``, ``run_output``, ``constraint_result`` (WP5) and, through WP2's evidence port,
   the content-addressed artefact (canonical JSON: hashes, input snapshot, plan, outputs), the CALCULATION evidence (fidelity
   = the lowest of the methods run, L0 when only rules were checked; REVIEW_REQUIRED) and the assessment record.

Hashes: input snapshot = the bindings and their sources before the methods run; plan = section C methods with kernel
hashes, the constraint instances with their unit signatures and the operating points; lockfile = sections A–D as they
stand; output = method outputs, rule results and the assessment. No ids or times enter a hash and lists are in
code-point order, so the same revision and inputs give the same hashes (acceptance 2). Requests are serialised per
revision and Idempotency-Key; a stored key returns its run even after a freeze, new runs need DRAFT or IN_REVIEW.
"""

from __future__ import annotations

import json
import platform as _platform
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pint
import psycopg
from psycopg.types.json import Jsonb

from peep.analysis.allocations import _definition, _leaves, allocation_findings, method_bind
from peep.analysis.evaluator import PeepEvaluator, check_constraint
from peep.analysis.evaluator import values as V
from peep.analysis.evaluator.engine import DESIGN_WIDE, EVALUATOR_VERSION
from peep.analysis.methods import resolve_entry, verify_kernel
from peep.db.session import as_module, unit_of_work
from peep.parameters import revision_port as wp3_port
from peep.parameters.units import registry
from peep.revision import evidence as wp2_evidence
from peep.revision import lockfile as wp2_lockfile
from peep.revision import requirements as wp2_req
from peep.revision import state_port as wp2
from peep.shared.actors import ActorKind
from peep.shared.canonical import canonical_json, sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

EV = PeepEvaluator()
FIDELITY = ("L0", "L1", "L2", "L3", "L4", "L5", "L6")
TRACE_LINES = 200                     # explanation trace bound (M_data: bounded)


@dataclass
class _Inputs:
    raw: dict[str, Any]
    sources: dict[str, Any]
    findings: list[str]
    op_keys: list[str]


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


def resolve_bind(stage: str, bind: str) -> str:
    return stage if bind == "self" else f"{stage}:{bind.split(':', 1)[1]}"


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
    return _Inputs(raw, sources, findings, op_keys)


# ---------------------------------------------------------------------- methods
def _resolutions(c, revision: UUID) -> list[tuple[str, str, str, dict[str, Any]]]:
    """(binding key, stage path, key@version, manifest) of every resolved analysis of the plan."""
    return sorted(((f"{sp}::{ak}", sp, f"{mk}@{mv}", man) for sp, ak, mk, mv, man in c.execute(
        "SELECT r.stage_path, r.analysis_key, v.method_key, v.semver, v.manifest FROM wp5.analysis_request r "
        "JOIN wp5.method_resolution m ON m.analysis_request_id = r.id JOIN wp5.method_version v "
        "ON v.id = m.method_version_id WHERE r.design_revision_id = %s", (revision,)).fetchall()),
        key=lambda x: x[0])


def _kernel_value(raw: Any, inp: dict[str, Any]) -> Any:
    """A binding value in the form and unit the kernel input expects; a catalogued status passes as its name."""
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


def run_methods(inputs: _Inputs, resolutions) -> tuple[list[dict[str, Any]], list[str], str | None, list[str]]:
    """(output rows, findings, failure, fidelities). Writes method outputs into ``inputs.raw``."""
    rows: list[dict[str, Any]] = []
    findings: list[str] = []
    fidelities: list[str] = []
    ctx_list = inputs.op_keys or [DESIGN_WIDE]
    for bkey, stage, method, man in resolutions:
        bad = verify_kernel(man["implementation"])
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


# ---------------------------------------------------------------------- rules
def _instances(c, revision: UUID) -> list[tuple[UUID, str, str, dict[str, Any], dict[str, Any], str]]:
    return sorted(((r[0], r[1], r[2], r[3], r[4], r[5].strip()) for r in c.execute(
        "SELECT id, stage_path, constraint_key, definition, inputs, definition_hash FROM wp5.constraint_instance "
        "WHERE design_revision_id = %s", (revision,)).fetchall()), key=lambda x: (x[1], x[2]))


def _signature(c, revision: UUID, definition: dict[str, Any]) -> dict[str, str]:
    sig: dict[str, str] = {}
    keys = {n["param"] for n in _all_params(definition)}
    for k in sorted(keys):
        try:
            d = _definition(c, revision, k)
        except PortError:
            continue                                      # the type check reports the unknown parameter
        sig[k] = "ENUM" if "ENUM" in d.value_forms else (d.unit or "1")
    return sig


def _all_params(node: Any):
    if isinstance(node, dict):
        if "param" in node:
            yield node
        for v in node.values():
            yield from _all_params(v)
    elif isinstance(node, list):
        for v in node:
            yield from _all_params(v)


def check_rules(c, revision: UUID, inputs: _Inputs) -> list[dict[str, Any]]:
    bindings = V.prepare_bindings(inputs.raw)
    out = []
    for iid, stage, key, definition, _, dhash in _instances(c, revision):
        sig = _signature(c, revision, definition)
        b = bindings.scoped(stage)
        each = definition.get("context_mode") == "EACH_CONTEXT"
        for ck in ((inputs.op_keys or [DESIGN_WIDE]) if each else [None]):
            r = check_constraint(EV, definition, sig, b, ck or DESIGN_WIDE)
            state = "ERROR" if r.state == "REJECTED" else r.state
            used = sorted({f"{p}@{resolve_bind(stage, bd)}" for p, bd in _leaves(definition)})
            out.append({
                "instance_id": iid, "constraint_key": key, "stage_path": stage, "definition_hash": dhash,
                "severity": definition.get("severity", "HARD"), "context_key": ck, "result": state,
                "code": r.code, "margin": r.margin, "margin_unit": r.margin_unit, "relative_margin": r.relative_margin,
                "governing_context_key": r.governing_context,
                "explanation": {"trace": list(r.trace[:TRACE_LINES]), "trace_truncated": len(r.trace) > TRACE_LINES,
                                "rejected": r.state == "REJECTED",
                                "inputs": {k: inputs.sources.get(k, {"parameter": True}) for k in used}}})
    return out


def assess(results: list[dict[str, Any]]) -> tuple[str, dict[str, int], list[str]]:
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
    elif counts["UNKNOWN"] or counts["ERROR"]:
        a = "INCOMPLETE"
    else:
        a = "FEASIBLE"
    return a, counts, reasons


# ---------------------------------------------------------------------- hashes and documents
def output_document(outputs, results, assessment, counts, reasons) -> dict[str, Any]:
    """The hashed output of a run: method outputs, rule results (without instance ids) and the assessment."""
    return {"method_outputs": outputs,
            "results": [{k: v for k, v in r.items() if k != "instance_id"} for r in results],
            "assessment": {"assessment": assessment, "counts": counts, "reasons": reasons}}


def plan_document(c, revision: UUID, inputs: _Inputs, resolutions) -> dict[str, Any]:
    return {"methods": [{"binding_key": b, "method": m, "kernel_sha256": man["implementation"]["source_sha256"]}
                        for b, _, m, man in resolutions],
            # the signature (units of the definition versions in use) is part of the plan, so a changed definition
            # version makes a run stale (PR-S2RUNB-008)
            "instances": [{"stage_path": s, "constraint_key": k, "definition_hash": h, "inputs": i,
                           "signature": _signature(c, revision, d)} for _, s, k, d, i, h in _instances(c, revision)],
            "operating_points": inputs.op_keys}


def snapshot(c, revision: UUID) -> tuple[str, str]:
    """(input snapshot, plan) hashes of the revision as it is now, before methods run (for the freeze link). The
    lockfile hash is not compared: submit pins the referenced packages, which changes it without changing a result;
    the plan carries the rule signatures instead (PR-S2RUNB-008)."""
    inputs = gather_inputs(c, revision)
    res = _resolutions(c, revision)
    return (sha256_hex({"bindings": inputs.raw, "sources": inputs.sources}),
            sha256_hex(plan_document(c, revision, inputs, res)))


class RunServiceImpl:
    """WP5's run service. Role ``peep_wp5``; revision state, requirements, lockfile and evidence through WP2's ports,
    parameters and contexts through WP3's port."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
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
            inputs = gather_inputs(c, revision)
            res = _resolutions(c, revision)
            # frozen copies before the methods write their outputs into the bindings (PR-S2RUNB-001)
            input_doc = json.loads(canonical_json({"bindings": inputs.raw, "sources": inputs.sources}))
            input_hash = sha256_hex(input_doc)
            plan_doc = json.loads(canonical_json(plan_document(c, revision, inputs, res)))
            plan_hash = sha256_hex(plan_doc)
            with as_module(c, "peep_wp2"):
                lf_hash = sha256_hex(wp2_lockfile.sections(c, revision))
            manifest = {"evaluator": EVALUATOR_VERSION, "unit_library": f"pint {pint.__version__}",
                        "python": _platform.python_version(),
                        "kernels": {b: man["implementation"]["source_sha256"] for b, _, _, man in res}}
            outputs, mfind, failure, fids = run_methods(inputs, res)
            stale, _ = allocation_findings(c, revision)          # stale or no longer compiling instances (DR-059)
            unresolved = [f"{sp}::{ak}: in the plan but not resolved; not run" for sp, ak in c.execute(
                "SELECT r.stage_path, r.analysis_key FROM wp5.analysis_request r LEFT JOIN wp5.method_resolution m "
                "ON m.analysis_request_id = r.id WHERE r.design_revision_id = %s AND m.id IS NULL "
                "ORDER BY r.stage_path, r.analysis_key", (revision,)).fetchall()]
            findings = inputs.findings + stale + unresolved + mfind
            rid = uuid.uuid4()
            self._register(c, "CALCULATION_RUN", rid, revision)
            if failure:
                findings.append(f"FAILED: {failure}")
                self._insert_run(c, rid, revision, plan_hash, input_hash, lf_hash, manifest, idempotency_key, "FAILED",
                                 None, None, findings, state, ctx, started)
                return self._info(c, rid), True
            results = check_rules(c, revision, inputs)
            assessment, counts, reasons = assess(results)
            out_doc = output_document(outputs, results, assessment, counts, reasons)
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
            for o in outputs:
                c.execute("INSERT INTO wp5.run_output (tenant_id, run_id, design_revision_id, binding_key, method, output, "
                          "definition, context_key, value, unit, status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, rid, revision, o["binding_key"], o["method"], o["output"], o["definition"],
                           o["context_key"], o["value"], o["unit"], o["status"]))
            for r in results:
                cid = uuid.uuid4()
                self._register(c, "CONSTRAINT_RESULT", cid, revision)
                c.execute("INSERT INTO wp5.constraint_result (tenant_id, id, design_revision_id, run_id, "
                          "constraint_instance_id, constraint_key, stage_path, severity, context_key, result, code, margin, "
                          "margin_unit, relative_margin, governing_context_key, explanation) VALUES "
                          "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, cid, revision, rid, r["instance_id"], r["constraint_key"], r["stage_path"],
                           r["severity"], r["context_key"], r["result"], r["code"], r["margin"], r["margin_unit"],
                           r["relative_margin"], r["governing_context_key"], Jsonb(r["explanation"])))
            fidelity = min(fids, key=FIDELITY.index) if fids else "L0"
            with as_module(c, "peep_wp2"):
                wp2_evidence.record_evidence(c, self.tenant, revision, rid, fidelity, art_id)
                wp2_evidence.record_assessment(c, self.tenant, revision, rid, assessment, counts, reasons)
            return self._info(c, rid), True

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

    def evidence(self, ctx: CallContext, run: UUID) -> tuple[wp2_evidence.EvidenceInfo, bytes]:
        """The run's evidence reference and its artefact bytes, re-hashed on read (ARTIFACT_HASH_MISMATCH)."""
        ctx.with_budget(5).check("get_run_evidence")
        with self._uow() as c:
            self._info(c, run)
            with as_module(c, "peep_wp2"):
                ev = wp2_evidence.evidence_of(c, run)
                if ev is None:
                    raise PortError("RESOURCE_NOT_FOUND", f"run {run} has no evidence (it FAILED)")
                content, _, _ = wp2_evidence.read_artifact(c, ev.artifact_id)
            return ev, content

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
                       a[1] if a else {})


# ---------------------------------------------------------------------- WP5's run port (WP2's freeze)
@dataclass(frozen=True)
class LatestRun:
    id: UUID
    status: str
    assessment: str | None
    current: bool

    def line(self) -> str:
        return (f"RUN {self.id}: {self.status}, assessment {self.assessment or 'none'}, "
                f"{'current' if self.current else 'STALE (inputs or plan changed since the run)'}")


def latest_run(c, revision: UUID) -> LatestRun | None:
    """The latest run of the revision, its assessment and whether it is current (its input snapshot and plan hashes
    equal the revision's now). Call as ``peep_wp5``."""
    r = c.execute("SELECT id, status, input_snapshot_hash, plan_hash FROM wp5.calculation_run "
                  "WHERE design_revision_id = %s ORDER BY completed_at DESC, id LIMIT 1", (revision,)).fetchone()
    if r is None:
        return None
    with as_module(c, "peep_wp2"):
        a = wp2_evidence.assessment_of(c, r[0])
    return LatestRun(r[0], r[1], a[0] if a else None,
                     (r[2].strip(), r[3].strip()) == snapshot(c, revision))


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
    S2REL-N-05). Call as ``peep_wp5``."""
    r = c.execute("SELECT input_snapshot_hash, plan_hash, outputs_artifact_id FROM wp5.calculation_run WHERE id = %s",
                  (run,)).fetchone()
    inputs = gather_inputs(c, revision)
    now = json.loads(canonical_json({"bindings": inputs.raw, "sources": inputs.sources}))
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


def replay_run(c, revision: UUID, run: UUID) -> dict[str, Any]:
    """Re-run one stored calculation run of a frozen revision with the pinned methods; nothing is written (AIB §7.2
    item 4; S1 T2-13, N-10). Call as ``peep_wp5``.

    Inputs: the frozen content when it gives the run's input snapshot hash, otherwise the input snapshot stored in the
    run's evidence artefact (checked against the same hash). Methods: the revision's resolutions (lockfile section C),
    so a newer published method is never used. A run whose plan is not the frozen plan cannot be re-run from the frozen
    content and is listed as PLAN_NOT_IN_FROZEN_CONTENT (S2REL-N-08). A FAILED run reproduces only by failing again
    for the same reason, otherwise it is NO_STORED_OUTPUT. Comparison: identical output hash → REPRODUCED;
    otherwise every method output within its method's declared tolerance (numerical_policy.tolerance) with the same
    status, and identical rule results, codes, governing contexts and assessment → REPRODUCED_WITHIN_TOLERANCE; else
    NOT_REPRODUCED with the differences (S2REL-N-09)."""
    r = c.execute("SELECT idempotency_key, input_snapshot_hash, plan_hash, output_hash, status, outputs_artifact_id, "
                  "runtime_manifest, findings FROM wp5.calculation_run WHERE id = %s AND design_revision_id = %s",
                  (run, revision)).fetchone()
    if r is None:
        raise PortError("RESOURCE_NOT_FOUND", f"calculation run {run} not found in revision {revision}")
    key, in_hash, plan_hash, stored_out, status, art, manifest, findings = (
        r[0], r[1].strip(), r[2].strip(), r[3] and r[3].strip(), r[4], r[5], r[6], list(r[7]))
    report: dict[str, Any] = {"run_id": str(run), "idempotency_key": key, "stored_status": status,
                              "stored_output_hash": stored_out, "replay_output_hash": None, "differences": []}
    inputs = gather_inputs(c, revision)
    report["inputs_from"] = "frozen content"
    if sha256_hex({"bindings": inputs.raw, "sources": inputs.sources}) != in_hash:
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
                         sorted(doc["bindings"].get("__contexts__", {})))
        report["inputs_from"] = "run evidence (inputs changed after this run)"
    res = _resolutions(c, revision)
    if sha256_hex(plan_document(c, revision, inputs, res)) != plan_hash:
        report["result"] = "PLAN_NOT_IN_FROZEN_CONTENT"
        report["differences"].append("the run's plan (methods, rule instances, operating points) is not the frozen plan")
        return report
    kernels = {b: man["implementation"]["source_sha256"] for b, _, _, man in res}
    if manifest.get("kernels", {}) != kernels:
        report["differences"].append(f"kernel hashes differ from the run manifest: {manifest.get('kernels')} vs {kernels}")
    outputs, _, failure, _ = run_methods(inputs, res)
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
    results = check_rules(c, revision, inputs)
    assessment, counts, reasons = assess(results)
    out_hash = sha256_hex(output_document(outputs, results, assessment, counts, reasons))
    report["replay_output_hash"] = out_hash
    if out_hash == stored_out:
        report["result"] = "REPRODUCED"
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
    report["result"] = "REPRODUCED_WITHIN_TOLERANCE" if not diffs else "NOT_REPRODUCED"
    if not diffs:                                    # say that the hash differed (PR-S2REL-010)
        diffs.append("output hash differs; method outputs within tolerance, rule results and assessment identical")
    report["differences"] += diffs                   # keep a kernel note recorded above (PR-S2REL-005)
    return report
