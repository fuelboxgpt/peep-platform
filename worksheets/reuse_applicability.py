"""Reference applicability evaluator and reuse recommendation for engineering blocks (Rev 3.1 Part U).

Status: PROPOSED worksheet, executable example for task CL-01 (packet CL-01-02 §5.1, U-AC-08).
All data are FIXTURE (worksheets/fixtures/reuse_blocks.json). This is a reference oracle for the
architecture, not the production evaluator: production evaluation goes through the single evaluator
(Rev 3.0 D.5, MM-06.05) with criteria expressed in the neutral AST.

Run: python3 reuse_applicability.py  (prints the result matrix; exit code 0)
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import pathlib
import sys

import peep_methods as pm

try:
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
FIXTURE = HERE / "fixtures" / "reuse_blocks.json"
SCHEMA = ROOT / "contracts" / "schemas" / "domain" / "block_manifest.schema.json"
EVALUATOR_VERSION = "ref-0.1.0"

T, F, U = "TRUE", "FALSE", "UNKNOWN"
MATURITY_ORDER = ["EXPERIMENTAL", "PROJECT_VERIFIED", "INDEPENDENTLY_REVIEWED", "ORGANISATION_APPROVED", "PUBLISHED"]
CRITERIA = ["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9"]
ADAPTABLE_CRITERIA = {"C3", "C4"}  # only quantity-limit criteria can be covered by adaptation points


class ManifestInvalid(Exception):
    """Rule 1: the manifest fails schema validation; no criterion is evaluated."""


# ---------------------------------------------------------------- K3 helpers (Rev 3.0 D.5)
def k3_and(values):
    vals = list(values)
    if F in vals:
        return F
    if U in vals:
        return U
    return T


def crit(result, reason, evidence_ref, failed=None, values=None):
    """One criterion result. evidence_ref is mandatory (U.5): it names the record the result rests on,
    using the schemes manifest:, context:, lockfile:, calc: (see Part U.5 'Evidence references')."""
    return {"result": result, "reason": reason, "evidence_ref": evidence_ref,
            "failed_quantities": failed or [], "values": values or {}}


def mref(block, field):
    return f"manifest:{block['block_id']}@{block['version']}#{field}"


def cref(ctx, field):
    return f"context:{ctx['context_id']}#{field}"


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def within(value, lim):
    """Inclusive limit check unless lim['exclusive'] is true."""
    excl = lim.get("exclusive", False)
    if "min" in lim and (value <= lim["min"] if excl else value < lim["min"]):
        return False
    return not ("max" in lim and (value >= lim["max"] if excl else value > lim["max"]))


# ---------------------------------------------------------------- data loading
def load_fixture(path=FIXTURE):
    return json.loads(pathlib.Path(path).read_text())


def resolve_context(fx, ctx_id):
    """Expand 'base', 'operating_override' and 'operating_remove'. Missing data stays missing."""
    raw = fx["contexts"][ctx_id]
    if "base" in raw:
        ctx = copy.deepcopy(resolve_context(fx, raw["base"]))
        for k, v in raw.items():
            if k not in ("base", "operating_override", "operating_remove"):
                ctx[k] = copy.deepcopy(v)
    else:
        ctx = copy.deepcopy(raw)
    ctx.setdefault("operating", {})
    ctx["operating"].update(raw.get("operating_override", {}))
    for key in raw.get("operating_remove", []):
        ctx["operating"].pop(key, None)
    ctx["context_id"] = ctx_id
    return ctx


def validate_manifest(block):
    if jsonschema is None:  # pragma: no cover
        raise RuntimeError("jsonschema is required for manifest validation")
    schema = json.loads(SCHEMA.read_text())
    errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(block), key=lambda e: list(e.path))
    if errors:
        raise ManifestInvalid("MANIFEST_INVALID: " + "; ".join(e.message for e in errors[:5]))


# ---------------------------------------------------------------- derived quantities (Rev 3.0 methods)
def derived_quantities(fx, block, ctx):
    """Compute target-side quantities the criteria need, using the Rev 3.0 reference methods.
    A quantity whose inputs are missing is absent (never defaulted)."""
    op = ctx.get("operating", {})
    q = {}
    methods_used = []
    if all(k in op for k in ("P_W", "V_LL_V", "PF")):
        methods_used.append("G-01")
        q["I_rms_A"] = pm.three_phase_line_current(op["P_W"], op["V_LL_V"], op["PF"])
        q["I_pk_A"] = math.sqrt(2) * q["I_rms_A"]
    tm = block.get("thermal_model")
    if tm and "I_rms_A" in q and all(k in op for k in ("V_dc_V", "f_sw_Hz", "T_amb_C")):
        comps = fx["component_fixtures"]
        sw = pm.SwitchModel(**comps[tm["switch"]])
        di = pm.SwitchModel(**comps[tm["diode"]])
        th = pm.ThermalPath(**comps[tm["path"]])
        m = pm.modulation_index(op["V_LL_V"], op["V_dc_V"])
        r = pm.electrothermal_solve(q["I_pk_A"], m, math.acos(op["PF"]), op["V_dc_V"], op["f_sw_Hz"],
                                    sw, di, th, op["T_amb_C"], tj_limit=250, n=720)
        methods_used += ["G-07", "G-08"]
        q["Tj_solver_status"] = r["status"]
        if r["status"] == "CONVERGED":
            q["Tj_C"] = max(r["Tj_T"], r["Tj_D"])
            q["Tj_T_C"], q["Tj_D_C"] = r["Tj_T"], r["Tj_D"]
    if "C_F" in block.get("ratings", {}) and "I_rms_A" in q and "V_dc_V" in op:
        m = pm.modulation_index(op["V_LL_V"], op["V_dc_V"])
        q["I_cap_rms_A"] = pm.dclink_cap_rms_2l_spwm(q["I_rms_A"], m, math.acos(op["PF"]))
        methods_used.append("G-03")
        if all(k in op for k in ("t_hold_s", "V_dc_min_V")):
            q["C_F"] = pm.holdup_capacitance(op["P_W"], op["t_hold_s"], op["V_dc_V"], op["V_dc_min_V"])
    if methods_used:
        inputs = {"block": f"{block['block_id']}@{block['version']}", "operating": op, "methods": methods_used,
                  "thermal_model": tm}
        # Reference stand-in for a wp5.calculation_run id: methods + fingerprint of every input.
        q["calc_ref"] = "calc:" + "+".join(dict.fromkeys(methods_used)) + ":" + fingerprint(inputs)[:16]
    return q


# ---------------------------------------------------------------- criteria C1..C9
def c1_function(block, ctx):
    req = ctx.get("function_required")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "function_required:absent"))
    if req in block["function"]["provides"]:
        return crit(T, "OK", mref(block, "function.provides"))
    return crit(F, "FUNCTION_NOT_PROVIDED", mref(block, "function.provides"), ["function"],
                {"required": req, "provided": block["function"]["provides"]})


DIRECTION_OK = {  # target requirement -> block directions that satisfy it
    "INPUT": {"INPUT", "BIDIRECTIONAL"},
    "OUTPUT": {"OUTPUT", "BIDIRECTIONAL"},
    "BIDIRECTIONAL": {"BIDIRECTIONAL"},
}


def port_compatibility(req, port):
    """Compare one required port with one block port. Returns (K3, reason).
    Checked dimensions: port type, direction, units, polarity. A dimension the target does not state
    is not required; a dimension the target states but the block does not is UNKNOWN (BLOCK_UNSPECIFIED)."""
    if port["port_type"] != req["port_type"]:
        return F, "PORT_TYPE_MISMATCH"
    if "direction" in req:
        if "direction" not in port:
            return U, "BLOCK_UNSPECIFIED"
        if port["direction"] not in DIRECTION_OK[req["direction"]]:
            return F, "DIRECTION_INCOMPATIBLE"
    units_unknown = False
    for dim, unit in req.get("units", {}).items():
        have = port.get("units", {}).get(dim)
        if have is None:
            units_unknown = True
        elif have != unit:
            return F, "UNITS_INCOMPATIBLE"
    if "polarity" in req:
        if "polarity" not in port:
            return U, "BLOCK_UNSPECIFIED"
        if port["polarity"] != req["polarity"]:
            return F, "POLARITY_INCOMPATIBLE"
    if units_unknown:
        return U, "BLOCK_UNSPECIFIED"
    return T, "OK"


def c2_interfaces(block, ctx):
    req = ctx.get("required_ports")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "required_ports:absent"))
    free = list(range(len(block["interfaces"])))
    results, failed, details = [], [], []
    for r in req:
        best = None  # prefer TRUE, then UNKNOWN, then the most specific FALSE reason
        for i in free:
            k, why = port_compatibility(r, block["interfaces"][i])
            rank = {T: 0, U: 1, F: 2}[k]
            if best is None or rank < best[0] or (rank == best[0] == 2 and why != "PORT_TYPE_MISMATCH"):
                best = (rank, k, why, i)
        if best is None:
            results.append(F)
            failed.append(r["port_type"])
            details.append({"required": r, "reason": "PORT_MISSING"})
            continue
        _, k, why, i = best
        if k == T:
            free.remove(i)
        if k == F:
            failed.append(r["port_type"])
            why = "PORT_MISSING" if why == "PORT_TYPE_MISMATCH" else why
        results.append(k)
        details.append({"required": r, "port": block["interfaces"][i]["port"], "result": k, "reason": why})
    res = k3_and(results)
    ref = mref(block, "interfaces")
    if res == T:
        return crit(T, "OK", ref, values={"ports": details})
    if res == U:
        return crit(U, "BLOCK_UNSPECIFIED", ref, values={"ports": details})
    reasons = [d["reason"] for d in details if d.get("result", F) == F or d["reason"] == "PORT_MISSING"]
    return crit(F, reasons[0], ref, failed, {"ports": details})


def _limit_criterion(block, ctx, q, block_key, quantities_of_interest, reason_fail):
    """Shared logic for C3 (ratings) and C4 (envelope)."""
    limits = block.get(block_key)
    if not limits:
        return crit(U, "BLOCK_UNSPECIFIED", mref(block, f"{block_key}:absent"))
    op = ctx.get("operating", {})
    if not op:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "operating:absent"))
    results, failed, values, unknown = [], [], {}, []
    for name, lim in limits.items():
        if name not in quantities_of_interest:
            continue
        value = q.get(name, op.get(name))
        if value is None:
            results.append(U)
            unknown.append(name)
            continue
        if "value" in lim:  # provided capacity, e.g. capacitance: block value must cover the requirement
            ok = lim["value"] >= value
        else:
            ok = within(value, lim)
        values[name] = round(value, 6)
        if not ok:
            failed.append(name)
        results.append(T if ok else F)
    res = k3_and(results)
    derived_used = any(n in q for n in values)
    ref = q["calc_ref"] if derived_used and "calc_ref" in q else cref(ctx, "operating")
    if res == F:
        return crit(F, reason_fail, ref, failed, values)
    if res == U:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "operating:" + ",".join(unknown) + ":absent"), [],
                    {**values, "unknown": unknown})
    return crit(T, "OK", ref, [], values)


def c3_ratings(block, ctx, q):
    return _limit_criterion(block, ctx, q, "ratings", {"I_rms_A", "Tj_C", "I_cap_rms_A", "C_F"}, "EXCEEDS_RATING")


def c4_envelope(block, ctx, q):
    return _limit_criterion(block, ctx, q, "envelope", {"V_dc_V", "f_sw_Hz", "T_amb_C"}, "OUTSIDE_ENVELOPE")


def c5_dependencies(block, ctx):
    lock = ctx.get("lockfile")
    if lock is None:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "lockfile:absent"))
    missing = [f"{d['package']}@{d['version']}" for d in block["dependencies"]
               if f"{d['package']}@{d['version']}" not in lock]
    if missing:
        return crit(F, "DEPENDENCY_UNRESOLVED", f"lockfile:{ctx['context_id']}", missing)
    return crit(T, "OK", f"lockfile:{ctx['context_id']}")


def c6_method_validity(block, ctx, q):
    if not block["methods"]:
        return crit(U, "BLOCK_UNSPECIFIED", mref(block, "methods:absent"))
    op = ctx.get("operating", {})
    if not op:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "operating:absent"))
    results, failed, unknown, values = [], [], [], {}
    for meth in block["methods"]:
        for name, lim in meth.get("validity", {}).items():
            value = q.get(name, op.get(name))
            if value is None:
                results.append(U)
                unknown.append(f"{meth['id']}:{name}")
                continue
            ok = within(value, lim)
            values[f"{meth['id']}:{name}"] = round(value, 6)
            if not ok:
                failed.append(f"{meth['id']}:{name}")
            results.append(T if ok else F)
    res = k3_and(results)
    ref = q.get("calc_ref", mref(block, "methods.validity"))
    if res == F:
        return crit(F, "OUTSIDE_VALIDITY", ref, failed, values)
    if res == U:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "operating:absent"), [], {**values, "unknown": unknown})
    return crit(T, "OK", ref, [], values)


def c7_standards(block, ctx):
    req = ctx.get("standards_required")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "standards_required:absent"))
    if req == []:
        return crit(T, "NO_REQUIREMENT", cref(ctx, "standards_required"))
    covered = {e["standard"] for e in block["standards"]["evidence"] if e["status"] != "NOT_ASSESSED"}
    missing = [s for s in req if s not in covered]
    if missing:
        return crit(F, "STANDARD_NOT_COVERED", mref(block, "standards.evidence"), missing)
    return crit(T, "OK", mref(block, "standards.evidence"))


def c8_maturity(block, ctx):
    req = ctx.get("maturity_required")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "maturity_required:absent"))
    ref = mref(block, "maturity")  # production: lib.block_maturity current state
    if MATURITY_ORDER.index(block["maturity"]) >= MATURITY_ORDER.index(req):
        return crit(T, "OK", ref, values={"block": block["maturity"], "required": req})
    return crit(F, "MATURITY_INSUFFICIENT", ref, ["maturity"], {"block": block["maturity"], "required": req})


def c9_licence(block, ctx):
    scope = ctx.get("scope")
    if scope is None:
        return crit(U, "TARGET_UNSPECIFIED", cref(ctx, "scope:absent"))
    if scope in block["licence"]["reuse_scopes"]:
        return crit(T, "OK", mref(block, "licence.reuse_scopes"))
    return crit(F, "LICENCE_NOT_PERMITTED", mref(block, "licence.reuse_scopes"), ["licence"], {"scope": scope})


def evaluate(fx, block, ctx):
    """Evaluate one block against one target context. Raises ManifestInvalid (rule 1)."""
    validate_manifest(block)
    q = derived_quantities(fx, block, ctx)
    criteria = {
        "C1": c1_function(block, ctx),
        "C2": c2_interfaces(block, ctx),
        "C3": c3_ratings(block, ctx, q),
        "C4": c4_envelope(block, ctx, q),
        "C5": c5_dependencies(block, ctx),
        "C6": c6_method_validity(block, ctx, q),
        "C7": c7_standards(block, ctx),
        "C8": c8_maturity(block, ctx),
        "C9": c9_licence(block, ctx),
    }
    return {"block_id": block["block_id"], "block_version": block["version"], "context_id": ctx["context_id"],
            "evaluator_version": EVALUATOR_VERSION, "criteria": criteria, "derived": q}


# ---------------------------------------------------------------- composition (rule 3)
class CompositionInvalid(Exception):
    """A recipe that cannot be validated: bad count, missing role, unknown port in a binding."""


def _parse_endpoint(text):
    role_part, port = text.split(".")
    role, sel = role_part.split("[")
    return role, sel.rstrip("]"), port


def evaluate_composition(fx, ctx, recipe_id, candidate_ids):
    """Validate a composition recipe against the target and evaluate every member instance.
    Returns (composition_criteria, member_results, selection) or raises CompositionInvalid."""
    recipe = fx["composition_recipes"][recipe_id]
    blocks = {b["block_id"]: b for b in fx["blocks"]}
    ref = f"recipe:{recipe_id}"
    comp = {}
    if ctx.get("function_required") is None:
        comp["C1"] = crit(U, "TARGET_UNSPECIFIED", cref(ctx, "function_required:absent"))
    elif recipe["provides"] == ctx["function_required"]:
        comp["C1"] = crit(T, "OK", ref)
    else:
        comp["C1"] = crit(F, "FUNCTION_NOT_PROVIDED", ref, ["function"],
                          {"required": ctx["function_required"], "recipe_provides": recipe["provides"]})
    roles, results, selection = {}, [], []
    for slot in recipe["slots"]:
        count = slot.get("count")
        if not isinstance(count, int) or count < 1:
            raise CompositionInvalid(f"COMPOSITION_INVALID: slot {slot.get('role')} count {count!r}")
        match = [b for b in candidate_ids if slot["function"] in blocks[b]["function"]["provides"]]
        if not match:
            raise CompositionInvalid(f"COMPOSITION_INVALID: no candidate for role {slot['role']}")
        block = blocks[match[0]]
        sub = resolve_context(fx, slot["context"])
        sub["function_required"] = slot["function"]
        instances = []
        for n in range(1, count + 1):
            res = evaluate(fx, block, sub)
            res["instance"] = f"{slot['role']}[{n}]"
            instances.append(res)
            results.append(res)
        roles[slot["role"]] = (block, instances)
        selection.append(f"{count}x{block['block_id']}")
    if len(results) != sum(s["count"] for s in recipe["slots"]):
        raise CompositionInvalid("COMPOSITION_INVALID: instance count differs from recipe")
    bad, unknown = [], []
    for bnd in recipe.get("bindings", []):
        (ra_, sa, pa), (rb, sb, pb) = _parse_endpoint(bnd["from"]), _parse_endpoint(bnd["to"])
        if ra_ not in roles or rb not in roles:
            raise CompositionInvalid(f"COMPOSITION_INVALID: binding {bnd} names an unknown role")
        port_a = {i["port"]: i for i in roles[ra_][0]["interfaces"]}.get(pa)
        port_b = {i["port"]: i for i in roles[rb][0]["interfaces"]}.get(pb)
        if port_a is None or port_b is None:
            raise CompositionInvalid(f"COMPOSITION_INVALID: binding {bnd} names an unknown port")
        if sa != "*" and int(sa) > len(roles[ra_][1]) or sb != "*" and int(sb) > len(roles[rb][1]):
            raise CompositionInvalid(f"COMPOSITION_INVALID: binding {bnd} exceeds slot count")
        req = {k: v for k, v in port_b.items() if k in ("port_type", "polarity", "units")}
        k, why = port_compatibility(req, port_a)
        if k == F:
            bad.append(f"{bnd['from']}<->{bnd['to']}:{why}")
        elif k == U:
            unknown.append(f"{bnd['from']}<->{bnd['to']}")

    if bad:
        comp["C2"] = crit(F, "PORT_INCOMPATIBLE", ref, bad)
    elif unknown:
        comp["C2"] = crit(U, "BLOCK_UNSPECIFIED", ref, [], {"unknown": unknown})
    else:
        comp["C2"] = crit(T, "OK", ref)
    for key in CRITERIA[2:]:
        comp[key] = crit(k3_and(r["criteria"][key]["result"] for r in results), "MEMBERS", ref)
    # Stage-level requirements that only the whole composition can meet (e.g. DC-link hold-up energy).
    op = ctx.get("operating", {})
    if "hold_up_capacitance" in ctx.get("stage_requirements", []):
        if not all(k in op for k in ("P_W", "t_hold_s", "V_dc_V", "V_dc_min_V")):
            stage = crit(U, "TARGET_UNSPECIFIED", cref(ctx, "operating:t_hold_s:absent"))
        else:
            need = pm.holdup_capacitance(op["P_W"], op["t_hold_s"], op["V_dc_V"], op["V_dc_min_V"])
            have = sum(blk.get("ratings", {}).get("C_F", {}).get("value", 0.0) * len(inst)
                       for blk, inst in roles.values())
            values = {"C_required_F": round(need, 9), "C_provided_F": round(have, 9)}
            stage = (crit(T, "OK", ref, values=values) if have >= need else
                     crit(F, "REQUIREMENT_NOT_COVERED", ref, ["C_F"], values))
        merged = k3_and([comp["C3"]["result"], stage["result"]])
        if merged != comp["C3"]["result"] or stage["result"] == F:
            comp["C3"] = {**stage, "result": merged}
        else:
            comp["C3"]["values"] = stage["values"]
    return comp, results, selection


# ---------------------------------------------------------------- recommendation (rules 2..7)
def classify(block, result):
    """Classify one single-block result: REUSE, ADAPT, BLOCKED (C1/C2 false) or CREATE (uncovered failure)."""
    c = result["criteria"]
    falses = [k for k in CRITERIA if c[k]["result"] == F]
    if not falses:
        return "REUSE", []
    if "C1" in falses or "C2" in falses:
        return "BLOCKED", falses
    adaptable = {a["quantity"] for a in block.get("adaptation_points", [])}
    uncovered = [k for k in falses if k not in ADAPTABLE_CRITERIA
                 or any(qn not in adaptable for qn in c[k]["failed_quantities"])]
    return ("ADAPT", falses) if not uncovered else ("CREATE", falses)


def reverification_for(block):
    return sorted({m["id"] for m in block.get("methods", [])})


def unknowns_of(result):
    who = result.get("instance", result["block_id"])
    return [f"{who}:{k}" for k in CRITERIA if result["criteria"][k]["result"] == U]


def recommend(fx, ctx_id, candidate_ids, recipes=None):
    """Recommend REUSE / ADAPT / COMPOSE / CREATE for a target context (Part U.6 rules 1-7).
    Single blocks are evaluated first; a composition is considered only when no single candidate gives
    REUSE or ADAPT (rule 3: 'only by several blocks'), using recipes that declare the target function."""
    ctx = resolve_context(fx, ctx_id)
    blocks = {b["block_id"]: b for b in fx["blocks"]}
    record = {"context_id": ctx_id, "candidates": [], "unknown_checks": [], "failed_checks": [], "mismatches": [],
              "reverification_required": [], "alternatives_considered": list(candidate_ids),
              "assumptions": ["All data FIXTURE; code-verified reference methods only; no physical validation"],
              "human_override": None, "selected": None}

    outcomes = []
    for bid in candidate_ids:
        res = evaluate(fx, blocks[bid], ctx)
        cls, falses = classify(blocks[bid], res)
        outcomes.append((bid, res, cls, falses))
        record["candidates"].append(res)
        record["failed_checks"] += [f"{bid}:{k}" for k in falses]

    for wanted, rule in (("REUSE", 6), ("ADAPT", 4)):
        for bid, res, cls, falses in outcomes:
            if cls == wanted:
                record.update(outcome=wanted, rule=rule, selected=[bid])
                record["unknown_checks"] = unknowns_of(res)
                if wanted == "ADAPT":
                    record["reverification_required"] = reverification_for(blocks[bid])
                    record["mismatches"] = [q for k in falses for q in res["criteria"][k]["failed_quantities"]]
                record["status"] = "UNRESOLVED" if record["unknown_checks"] else "RESOLVED"
                return record

    target_fn = ctx.get("function_required")
    recipe_ids = recipes if recipes is not None else [
        rid for rid, r in fx.get("composition_recipes", {}).items() if r["provides"] == target_fn]
    record["composition_attempts"] = []
    for rid in recipe_ids:
        try:
            comp, members, selection = evaluate_composition(fx, ctx, rid, candidate_ids)
        except CompositionInvalid as e:
            record["composition_attempts"].append({"recipe": rid, "error": str(e)})
            continue
        vals = [c["result"] for c in comp.values()] + [r["criteria"][k]["result"] for r in members for k in CRITERIA]
        record["composition_attempts"].append({"recipe": rid, "criteria": comp})
        if F in vals:
            record["mismatches"] += [f"{rid}:{k}" for k, c in comp.items() if c["result"] == F]
            continue
        record.update(outcome="COMPOSE", rule=3, selected=selection, composition_criteria=comp)
        record["candidates"] += members
        record["unknown_checks"] = [f"{rid}:{k}" for k, c in comp.items() if c["result"] == U] + \
            [u for r in members for u in unknowns_of(r)]
        record["status"] = "UNRESOLVED" if record["unknown_checks"] else "RESOLVED"
        return record

    rule = 2 if all(cls == "BLOCKED" for _, _, cls, _ in outcomes) else 5
    record.update(outcome="CREATE", rule=rule, status="RESOLVED")
    record["mismatches"] += [f"{bid}:{q}" for bid, res, cls, falses in outcomes
                             for k in falses for q in res["criteria"][k]["failed_quantities"]]
    return record


# ---------------------------------------------------------------- packet §5.1 cases
CASES = [
    ("FX-B1 x CTX-1", "CTX-1", ["FX-B1"]),
    ("FX-B1 x CTX-2", "CTX-2", ["FX-B1"]),
    ("FX-B1 x CTX-3", "CTX-3", ["FX-B1"]),
    ("FX-B1,FX-B3 x CTX-4", "CTX-4", ["FX-B1", "FX-B3"]),
    ("FX-B1 x CTX-5a", "CTX-5a", ["FX-B1"]),
    ("FX-B1 x CTX-5b", "CTX-5b", ["FX-B1"]),
    ("{3xFX-B1,FX-B2} x CTX-6", "CTX-6", ["FX-B1", "FX-B2"]),
]


def main():
    fx = load_fixture()
    for label, ctx_id, cands in CASES:
        rec = recommend(fx, ctx_id, cands)
        print(f"\n{label}: {rec['outcome']} ({rec['status']}, rule {rec['rule']})")
        if "composition_criteria" in rec:
            print("  composition: " + " ".join(f"{k}={v['result'][0]}" for k, v in rec["composition_criteria"].items()))
        for res in rec["candidates"]:
            row = " ".join(f"{k}={res['criteria'][k]['result'][0]}:{res['criteria'][k]['reason']}" for k in CRITERIA)
            who = res.get("instance", res["block_id"])
            print(f"  {who} @ {res['context_id']}: {row}")
            d = res["derived"]
            nums = {k: (round(v * 1e3, 3) if k == "C_F" else round(v, 2)) for k, v in d.items() if isinstance(v, float)}
            if "calc_ref" in d:
                nums["calc_ref"] = d["calc_ref"]
            if nums:
                print(f"    derived: {nums}")
    try:
        evaluate(fx, fx["invalid_blocks"][0], resolve_context(fx, "CTX-1"))
        print("\nCTX-7: UNEXPECTED: invalid manifest accepted")
        return 1
    except ManifestInvalid as e:
        print(f"\nCTX-7 (invalid manifest): error {str(e).split(':')[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
