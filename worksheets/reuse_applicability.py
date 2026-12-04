"""Reference applicability evaluator and reuse recommendation for engineering blocks (Rev 3.1 Part U).

Status: PROPOSED worksheet, executable example for task CL-01 (packet CL-01-02 §5.1, U-AC-08).
All data are FIXTURE (worksheets/fixtures/reuse_blocks.json). This is a reference oracle for the
architecture, not the production evaluator: production evaluation goes through the single evaluator
(Rev 3.0 D.5, MM-06.05) with criteria expressed in the neutral AST.

Run: python3 reuse_applicability.py  (prints the result matrix; exit code 0)
"""
from __future__ import annotations

import copy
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


def crit(result, reason, failed=None, values=None):
    return {"result": result, "reason": reason, "failed_quantities": failed or [], "values": values or {}}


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
    if all(k in op for k in ("P_W", "V_LL_V", "PF")):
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
        q["Tj_solver_status"] = r["status"]
        if r["status"] == "CONVERGED":
            q["Tj_C"] = max(r["Tj_T"], r["Tj_D"])
            q["Tj_T_C"], q["Tj_D_C"] = r["Tj_T"], r["Tj_D"]
    if "C_F" in block.get("ratings", {}) and "I_rms_A" in q and "V_dc_V" in op:
        m = pm.modulation_index(op["V_LL_V"], op["V_dc_V"])
        q["I_cap_rms_A"] = pm.dclink_cap_rms_2l_spwm(q["I_rms_A"], m, math.acos(op["PF"]))
        if all(k in op for k in ("t_hold_s", "V_dc_min_V")):
            q["C_F"] = pm.holdup_capacitance(op["P_W"], op["t_hold_s"], op["V_dc_V"], op["V_dc_min_V"])
    return q


# ---------------------------------------------------------------- criteria C1..C9
def c1_function(block, ctx):
    req = ctx.get("function_required")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED")
    if req in block["function"]["provides"]:
        return crit(T, "OK")
    return crit(F, "FUNCTION_NOT_PROVIDED", ["function"], {"required": req, "provided": block["function"]["provides"]})


def c2_interfaces(block, ctx):
    req = ctx.get("required_ports")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED")
    available = [i["port_type"] for i in block["interfaces"]]
    missing = []
    pool = list(available)
    for p in req:
        if p in pool:
            pool.remove(p)
        else:
            missing.append(p)
    if missing:
        return crit(F, "PORT_MISSING", missing, {"required": req, "available": available})
    return crit(T, "OK")


def _limit_criterion(block, ctx, q, block_key, quantities_of_interest, reason_fail):
    """Shared logic for C3 (ratings) and C4 (envelope)."""
    limits = block.get(block_key)
    if not limits:
        return crit(U, "BLOCK_UNSPECIFIED")
    op = ctx.get("operating", {})
    if not op:
        return crit(U, "TARGET_UNSPECIFIED")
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
    if res == F:
        return crit(F, reason_fail, failed, values)
    if res == U:
        return crit(U, "TARGET_UNSPECIFIED", [], {**values, "unknown": unknown})
    return crit(T, "OK", [], values)


def c3_ratings(block, ctx, q):
    return _limit_criterion(block, ctx, q, "ratings", {"I_rms_A", "Tj_C", "I_cap_rms_A", "C_F"}, "EXCEEDS_RATING")


def c4_envelope(block, ctx, q):
    return _limit_criterion(block, ctx, q, "envelope", {"V_dc_V", "f_sw_Hz", "T_amb_C"}, "OUTSIDE_ENVELOPE")


def c5_dependencies(block, ctx):
    lock = ctx.get("lockfile")
    if lock is None:
        return crit(U, "TARGET_UNSPECIFIED")
    missing = [f"{d['package']}@{d['version']}" for d in block["dependencies"]
               if f"{d['package']}@{d['version']}" not in lock]
    if missing:
        return crit(F, "DEPENDENCY_UNRESOLVED", missing)
    return crit(T, "OK")


def c6_method_validity(block, ctx, q):
    if not block["methods"]:
        return crit(U, "BLOCK_UNSPECIFIED")
    op = ctx.get("operating", {})
    if not op:
        return crit(U, "TARGET_UNSPECIFIED")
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
    if res == F:
        return crit(F, "OUTSIDE_VALIDITY", failed, values)
    if res == U:
        return crit(U, "TARGET_UNSPECIFIED", [], {**values, "unknown": unknown})
    return crit(T, "OK", [], values)


def c7_standards(block, ctx):
    req = ctx.get("standards_required")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED")
    if req == []:
        return crit(T, "NO_REQUIREMENT")
    covered = {e["standard"] for e in block["standards"]["evidence"] if e["status"] != "NOT_ASSESSED"}
    missing = [s for s in req if s not in covered]
    if missing:
        return crit(F, "STANDARD_NOT_COVERED", missing)
    return crit(T, "OK")


def c8_maturity(block, ctx):
    req = ctx.get("maturity_required")
    if req is None:
        return crit(U, "TARGET_UNSPECIFIED")
    if MATURITY_ORDER.index(block["maturity"]) >= MATURITY_ORDER.index(req):
        return crit(T, "OK", values={"block": block["maturity"], "required": req})
    return crit(F, "MATURITY_INSUFFICIENT", ["maturity"], {"block": block["maturity"], "required": req})


def c9_licence(block, ctx):
    scope = ctx.get("scope")
    if scope is None:
        return crit(U, "TARGET_UNSPECIFIED")
    if scope in block["licence"]["reuse_scopes"]:
        return crit(T, "OK")
    return crit(F, "LICENCE_NOT_PERMITTED", ["licence"], {"scope": scope})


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



def composition_criteria(ctx, members, results):
    """Composition-level criteria: C1 = the recipe provides the target function; C2 = every internal
    binding joins ports of the same port type; C3..C9 = K3 AND over the members."""
    roles = {slot["role"]: block for slot, block, _ in members}
    c1 = crit(T, "OK") if ctx.get("function_required") else crit(U, "TARGET_UNSPECIFIED")
    bad = []
    for a, b in ctx.get("internal_bindings", []):
        (ra, pa), (rb, pb) = a.split("."), b.split(".")
        ta = {i["port"]: i["port_type"] for i in roles[ra]["interfaces"]}.get(pa)
        tb = {i["port"]: i["port_type"] for i in roles[rb]["interfaces"]}.get(pb)
        if ta is None or tb is None or ta != tb:
            bad.append(f"{a}<->{b}")
    c2 = crit(F, "PORT_INCOMPATIBLE", bad) if bad else crit(T, "OK")
    out = {"C1": c1, "C2": c2}
    for k in CRITERIA[2:]:
        out[k] = crit(k3_and(r["criteria"][k]["result"] for r in results), "MEMBERS")
    return out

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
    return [f"{result['block_id']}:{k}" for k in CRITERIA if result["criteria"][k]["result"] == U]


def recommend(fx, ctx_id, candidate_ids):
    """Recommend REUSE / ADAPT / COMPOSE / CREATE for a target context (packet §5.1 rules 1-7)."""
    ctx = resolve_context(fx, ctx_id)
    blocks = {b["block_id"]: b for b in fx["blocks"]}
    record = {"context_id": ctx_id, "candidates": [], "unknown_checks": [], "failed_checks": [], "mismatches": [],
              "reverification_required": [], "alternatives_considered": list(candidate_ids),
              "assumptions": ["All data FIXTURE; code-verified reference methods only; no physical validation"],
              "human_override": None, "selected": None}

    if "composition" in ctx:
        members, all_results = [], []
        for slot in ctx["composition"]:
            sub = resolve_context(fx, slot["context"])
            sub["function_required"] = slot["function"]
            match = [b for b in candidate_ids if slot["function"] in blocks[b]["function"]["provides"]]
            if not match:
                break
            b = blocks[match[0]]
            res = evaluate(fx, b, sub)
            all_results.append(res)
            members.append((slot, b, res))
        if len(members) == len(ctx["composition"]):
            comp = composition_criteria(ctx, members, all_results)
            record["composition_criteria"] = comp
            vals = [r["criteria"][k]["result"] for r in all_results for k in CRITERIA]
            vals += [c["result"] for c in comp.values()]
            if F not in vals:
                record.update(outcome="COMPOSE", rule=3,
                              selected=[f"{s['count']}x{b['block_id']}" for s, b, _ in members])
                record["candidates"] = all_results
                record["unknown_checks"] = [u for r in all_results for u in unknowns_of(r)]
                record["status"] = "UNRESOLVED" if record["unknown_checks"] else "RESOLVED"
                return record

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

    rule = 2 if all(cls == "BLOCKED" for _, _, cls, _ in outcomes) else 5
    record.update(outcome="CREATE", rule=rule, status="RESOLVED")
    record["mismatches"] = [f"{bid}:{q}" for bid, res, cls, falses in outcomes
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
            print(f"  {res['block_id']} @ {res['context_id']}: {row}")
            d = res["derived"]
            nums = {k: (round(v * 1e3, 3) if k == "C_F" else round(v, 2)) for k, v in d.items() if isinstance(v, float)}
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
