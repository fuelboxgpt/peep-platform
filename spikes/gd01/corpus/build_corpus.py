"""Build the GD-01 comparison corpus (OD-01c) and its expected results.

Run from the repository root:  python3 spikes/gd01/corpus/build_corpus.py

This script is the corpus **and** the oracle. It writes ``cases/*.json``, ``fixtures.json`` and ``SHA256SUMS``.
Expected results are written by hand from the source text, or computed here in plain Python with explicit SI
factors. The script imports nothing from PEEP, neither candidate, and no unit library (S1 Rev 0.2 §4.8 "Oracle
independence": shares no code with either option, including the unit library and the AST loader beyond reading the
JSON). It was written by the same author as the candidates, not by a second engineer: see RESULT_r1.md.

Sources (EWO repository ``projects/PEEP/source/baseline/``, read-only):
  S1  = "PEEP — S1 Implementation Readiness and Execution Specification, Rev 0.2" §4.8 (pp. 53–54)
  CP  = "PEEP Rev 1.1 — Architecture Decision Closure Pack" §2.6 (pp. 6–8), §2.9 (p. 9)
  WP4A = "PEEP WP4A — Topology Knowledge Structure Specification" §11.1, §11.4 (p. 46), §11.5, §12.2–12.3 (pp. 48–49)
  AIB = "PEEP Architecture Integration Baseline — Revision 1.1" §12.3 (p. 37), §12.5 (pp. 38–39)
  Rev 3.0 F.8 (RC-031, PROPOSED): exact k_mod expressions.

Labels: SRC (rule and expected result stated in the source), DERIVED (follows from a stated rule; the derivation is
given in ``note``), FIXTURE (numbers invented for the test; no manufacturer or standard data).
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "cases"

# ----------------------------------------------------------------------------------------------- unit factors
# Oracle-side SI factors (no unit library, by S1 §4.8 oracle independence).
SI = {"V": 1.0, "kV": 1e3, "A": 1.0, "mA": 1e-3, "s": 1.0, "µs": 1e-6, "Hz": 1.0, "kHz": 1e3, "1": 1.0}

TOLERANCE = {
    "label": "FIXTURE. S1 §4.8 'Tolerance': pass when |x - x_ref| <= max(1e-9*|x_ref|, abs_d), abs_d declared per "
             "dimension here, before any candidate ran. Values are in the declared unit of each case.",
    "rel": 1e-9,
    "abs_d": {"V": 1e-9, "A": 1e-9, "s": 1e-15, "Hz": 1e-6, "1": 1e-12},
}

S1_48 = "S1 Rev 0.2 §4.8 p.53"
CP_26 = "CP Rev 1.1 §2.6 pp.6-8"
CP_29 = "CP Rev 1.1 §2.9 p.9"
TABLE = f"{S1_48} truth table"


# ----------------------------------------------------------------------------------------------- AST helpers
def B(v):
    return {"bool": v}


def N(v):
    return {"num": v}


def Q(v, u):
    return {"qty": {"value": v, "unit": u}}


def EN(v):
    return {"enum": v}


def P(param, bind="self"):
    return {"param": param, "bind": bind}


def PV(param, var):
    return {"param": param, "bind": {"var": var}}


def OP(op, *args):
    return {"op": op, "args": list(args)}


def CALL(name, *args, filt=None):
    n = {"call": name, "args": list(args)}
    if filt is not None:
        n["filter"] = filt
    return n


def LAM(var, body):
    return {"lambda": {"var": var, "body": body}}


def IV(lo, hi):
    return {"interval": {"lo": lo, "hi": hi}}


# Truth-value operand nodes for the logic tables. U = a parameter with no binding (never a guess); E = a run-time
# type fault (NOT applied to a number), which every candidate must turn into ERROR.
TV = {"T": B(True), "F": B(False), "U": P("logic.unbound"), "E": OP("not", N(1))}

# Binding value forms (corpus README "Binding values").
UNK = {"unknown": True}


def q(v, u):
    return {"qty": {"value": v, "unit": u}}


def status(s):
    return {"status": s}


# ----------------------------------------------------------------------------------------------- S1 §4.8 table
# Transcribed from S1 Rev 0.2 §4.8 p.53 (rows a,b -> NOT a, a AND b, a OR b, a IMPLIES b), plus the two E rows
# "E any -> E E E E" and "any E -> — E E E".
S1_ROWS = {
    ("T", "T"): ("F", "T", "T", "T"), ("T", "F"): ("F", "F", "T", "F"), ("T", "U"): ("F", "U", "T", "U"),
    ("F", "T"): ("T", "F", "T", "T"), ("F", "F"): ("T", "F", "F", "T"), ("F", "U"): ("T", "F", "U", "T"),
    ("U", "T"): ("U", "U", "T", "T"), ("U", "F"): ("U", "F", "U", "U"), ("U", "U"): ("U", "U", "U", "U"),
}


def s1_binary(a, b, op):
    if "E" in (a, b):
        return "E"
    return S1_ROWS[(a, b)][{"and": 1, "or": 2, "implies": 3}[op]]


def s1_not(a):
    return "E" if a == "E" else S1_ROWS[(a, "T")][0]


def expr(cid, ast, expect, source, label="SRC", bindings=None, note=None, **kw):
    c = {"id": cid, "kind": "expr", "source": source, "label": label, "ast": ast, "bindings": bindings or {},
         "expect": expect}
    if note:
        c["note"] = note
    c.update(kw)
    return c


def group_k3():
    cases = []
    for a in "TFUE":
        cases.append(expr(f"K3-NOT-{a}", OP("not", TV[a]), {"truth": s1_not(a)}, TABLE))
    for op in ("and", "or", "implies"):
        for a in "TFUE":
            for b in "TFUE":
                cases.append(expr(f"K3-BIN-{op}-{a}{b}", OP(op, TV[a], TV[b]), {"truth": s1_binary(a, b, op)}, TABLE))
    # n-ary folds (DERIVED: AND/OR are associative and commutative in K3 with E absorbing; v0 folds left)
    nary = [
        ("and", "TTU", "U"), ("and", "UFT", "F"), ("and", "FUE", "E"), ("and", "ETF", "E"),
        ("or", "FFU", "U"), ("or", "UTF", "T"), ("or", "TUE", "E"), ("or", "EFT", "E"),
    ]
    for op, ops, exp in nary:
        cases.append(expr(f"K3-NARY-{op}-{ops}", OP(op, *[TV[x] for x in ops]), {"truth": exp}, TABLE,
                          label="DERIVED", note="n-ary and/or = fold of the binary table; any argument order"))
    # Comparisons with UNKNOWN or ERROR operands (DERIVED from S1 §4.8 'Kleene logic applies, and E absorbs')
    cases += [
        expr("K3-CMP-lt-U", OP("lt", P("x.unbound"), N(1)), {"truth": "U"}, S1_48, label="DERIVED",
             note="a comparison with an UNKNOWN operand cannot be decided"),
        expr("K3-CMP-eq-U-enum", OP("eq", P("x.unbound"), EN("A")), {"truth": "U"}, S1_48, label="DERIVED"),
        expr("K3-CMP-eq-bool-TU", OP("eq", B(True), TV["U"]), {"truth": "U"}, S1_48, label="DERIVED"),
        expr("K3-CMP-eq-bool-EF", OP("eq", TV["E"], B(False)), {"truth": "E"}, S1_48, label="DERIVED",
             note="E absorbs (G5)"),
        expr("K3-CMP-lt-enum", OP("lt", EN("A"), EN("B")), {"truth": "E", "code": "EXPR_TYPE_ERROR"}, S1_48,
             label="DERIVED", note="order is not defined on enums: a run-time type fault is ERROR (AIB §12.3)"),
        expr("K3-CMP-lt-UE", OP("lt", P("x.unbound"), OP("neg", EN("A"))), {"truth": "E"}, S1_48, label="DERIVED",
             note="E absorbs U"),
    ]
    return cases


# ----------------------------------------------------------------------------------------------- fixtures
STAGE = "sys/inverter[1]"


def obj(path, role, parent, **attrs):
    o = {"path": path, "role": role, "parent": parent, "stage": STAGE}
    o.update(attrs)
    return o


def f2l(missing_slo_leg=None, with_diodes=False):
    objs = []
    for leg in (1, 2, 3):
        lp = f"{STAGE}/leg[{leg}]"
        objs.append(obj(lp, "PHASE_LEG", STAGE))
        objs.append(obj(f"{lp}/S_hi", "CONTROLLED_SWITCH", lp))
        if leg != missing_slo_leg:
            objs.append(obj(f"{lp}/S_lo", "CONTROLLED_SWITCH", lp))
        if with_diodes:
            objs.append(obj(f"{lp}/D_hi", "REVERSE_DIODE", lp))
            objs.append(obj(f"{lp}/D_lo", "REVERSE_DIODE", lp))
    return {
        "label": "FIXTURE: instantiated inv.vsi2l/3w shape (3 legs, half-bridge cells); CP §2.6 F-2L",
        "stage": STAGE,
        "defined_roles": ["PHASE_LEG", "CONTROLLED_SWITCH", "REVERSE_DIODE", "CLAMP_PATH", "FILLER"],
        "undetermined_roles": [],
        "objects": objs,
        "ports": [f"{STAGE}:DC_IN", f"{STAGE}:AC_OUT"],
        "nets": [f"{STAGE}#P", f"{STAGE}#N"] + [f"{STAGE}#MID[{p}]" for p in (1, 2, 3)],
        "paths": {},
    }


def fnpc():
    objs = []
    for leg in (1, 2, 3):
        lp = f"{STAGE}/leg[{leg}]"
        objs.append(obj(lp, "PHASE_LEG", STAGE))
        for s in ("S1", "S2", "S3", "S4"):
            objs.append(obj(f"{lp}/{s}", "CONTROLLED_SWITCH", lp))
        for d in ("Dc1", "Dc2"):
            objs.append(obj(f"{lp}/{d}", "CLAMP_PATH", lp))
    return {"label": "FIXTURE: instantiated inv.npc3l/diode_clamped shape (test.* namespace per S1 §4.8 'Fixture "
                     "packaging'); CP §2.6 F-NPC",
            "stage": STAGE, "defined_roles": ["PHASE_LEG", "CONTROLLED_SWITCH", "CLAMP_PATH"],
            "undetermined_roles": [], "objects": objs, "ports": [f"{STAGE}:DC_IN", f"{STAGE}:AC_OUT"],
            "nets": [f"{STAGE}#P", f"{STAGE}#NP", f"{STAGE}#N"], "paths": {}}


def fiso(crosses):
    return {"label": f"FIXTURE: battery interface variant (CP §2.6 F-ISO); BAT->DC crosses barrier = {crosses}",
            "stage": "sys/bat_if[1]", "defined_roles": ["CONTROLLED_SWITCH"], "undetermined_roles": [],
            "objects": [], "ports": ["sys/bat_if[1]:BAT", "sys/bat_if[1]:DC"], "nets": [],
            "paths": {"BAT->DC": crosses}}


def fixtures():
    fx = {
        "F-2L": f2l(),
        "F-2L-diodes": f2l(with_diodes=True),
        "F-2L-missing-Slo": f2l(missing_slo_leg=2),
        "F-NPC": fnpc(),
        "F-ISO-dab": fiso(True),
        "F-ISO-nibd": fiso(False),
        "F-ISO-inconsistent": fiso("INCONSISTENT"),
    }
    und = f2l()
    und["undetermined_roles"] = ["CONTROLLED_SWITCH"]
    und["label"] = "FIXTURE: F-2L with an unresolved index domain for the switch slots (STRUCTURE_UNDETERMINED)"
    fx["F-2L-undetermined"] = und
    undef = f2l()
    undef["defined_roles"] = ["PHASE_LEG"]
    undef["label"] = "FIXTURE: F-2L whose role vocabulary lacks CONTROLLED_SWITCH (count over an undefined role)"
    fx["F-2L-undefined-role"] = undef
    nosw = f2l()
    nosw["objects"] = [o for o in nosw["objects"] if o["role"] != "CONTROLLED_SWITCH"]
    nosw["label"] = "FIXTURE: a stage without controlled switches"
    fx["F-2L-noswitch"] = nosw
    filler = {"label": "FIXTURE: 400 filler objects for the CPU-time limit test (S1 §4.8 TC-12 V4)",
              "stage": STAGE, "defined_roles": ["FILLER"], "undetermined_roles": [],
              "objects": [obj(f"{STAGE}/f[{i}]", "FILLER", STAGE) for i in range(400)],
              "ports": [], "nets": [], "paths": {}}
    fx["F-FILLER-400"] = filler
    return fx


# ----------------------------------------------------------------------------------------------- quantifiers etc.
SW = CALL("objects", filt={"role": "CONTROLLED_SWITCH", "within": "stage"})
DIODES = CALL("objects", filt={"role": "REVERSE_DIODE", "within": "stage"})
NONE = CALL("objects", filt={"role": "CLAMP_PATH", "within": "stage"})          # defined in F-2L, no members


def flags(values):
    """Bindings pos.flag@<switch path> for the six F-2L switches; values in canonical order."""
    paths = [o["path"] for o in f2l()["objects"] if o["role"] == "CONTROLLED_SWITCH"]
    out = {}
    for pth, v in zip(paths, values, strict=True):
        if v == "T":
            out[f"pos.flag@{pth}"] = True
        elif v == "F":
            out[f"pos.flag@{pth}"] = False
        elif v == "E":
            out[f"pos.flag@{pth}"] = status("MODEL_NOT_APPLICABLE")
        # U: no binding
    return out


def group_quantifiers():
    flag = LAM("s", OP("eq", PV("pos.flag", "s"), B(True)))
    qf = "S1 Rev 0.2 §4.8 p.53 'Quantifiers and aggregation'"
    c = [
        expr("QF-forall-empty", CALL("forall", NONE, flag), {"truth": "T"}, qf, structure="F-2L"),
        expr("QF-exists-empty", CALL("exists", NONE, flag), {"truth": "F"}, qf, structure="F-2L"),
        expr("QF-forall-undetermined", CALL("forall", SW, flag), {"truth": "U"}, qf + " (TC-06 V3)",
             structure="F-2L-undetermined", bindings=flags("TTTTTT")),
        expr("QF-exists-undetermined", CALL("exists", SW, flag), {"truth": "U"}, qf, structure="F-2L-undetermined",
             bindings=flags("TTTTTT")),
        expr("QF-count-undefined-role", CALL("count", SW), {"truth": "E"}, qf + " (TC-06 V4)",
             structure="F-2L-undefined-role"),
        expr("QF-count", CALL("count", SW), {"value": 6, "unit": "1"}, qf, label="FIXTURE", structure="F-2L"),
    ]
    folds = [("forall", "TTTTTT", "T"), ("forall", "TTFTTT", "F"), ("forall", "TTUTTT", "U"),
             ("forall", "TFUTTT", "F"), ("forall", "TFTETT", "E"), ("forall", "UTTTTE", "E"),
             ("exists", "FFFFFF", "F"), ("exists", "FFTFFF", "T"), ("exists", "FFUFFF", "U"),
             ("exists", "FTUFFF", "T"), ("exists", "TFFEFF", "E")]
    for q_, vals, exp in folds:
        c.append(expr(f"QF-{q_}-fold-{vals}", CALL(q_, SW, flag), {"truth": exp}, qf, label="DERIVED",
                      structure="F-2L", bindings=flags(vals),
                      note=f"{q_} is an {'AND' if q_ == 'forall' else 'OR'} fold of the K3 table; E absorbs, so "
                           "an F or T element does not stop the scan for E"))
    return c


def ctxs(param, bind, values, unit=None):
    out = {}
    for i, v in enumerate(values, start=1):
        key = f"OP-{i:02d}"
        if v is None:
            out[key] = {}
        elif isinstance(v, dict):
            out[key] = {f"{param}@{bind}": v}
        else:
            out[key] = {f"{param}@{bind}": q(v, unit) if unit else v}
    return out


def merge_ctx(*parts):
    out = {}
    for p_ in parts:
        for k, v in p_.items():
            out.setdefault(k, {}).update(v)
    return out


def group_aggregation():
    agg = "S1 Rev 0.2 §4.8 p.53 'max_over / min_over'"
    body = LAM("ctx", P("port.dc_bus.v_dc_hi", "stage:DC_IN"))
    c = [
        expr("AG-max", CALL("max_over", body), {"value": 780, "unit": "V", "governing": "OP-02"}, agg,
             label="FIXTURE", contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [750, 780, 760], "V")),
        expr("AG-min", CALL("min_over", body), {"value": 750, "unit": "V", "governing": "OP-01"}, agg,
             label="FIXTURE", contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [750, 780, 760], "V")),
        expr("AG-max-tie", CALL("max_over", body), {"value": 780, "unit": "V", "governing": "OP-01"},
             agg + " (ties by canonical context key)", label="FIXTURE",
             contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [780, 750, 780], "V")),
        expr("AG-min-tie", CALL("min_over", body), {"value": 750, "unit": "V", "governing": "OP-02"},
             agg + " (ties by canonical context key)", label="FIXTURE",
             contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [780, 750, 750], "V")),
        expr("AG-max-U", OP("gt", CALL("max_over", body), Q(0, "V")), {"truth": "U"}, agg,
             contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [750, None, 760], "V")),
        expr("AG-max-E", OP("gt", CALL("max_over", body), Q(0, "V")), {"truth": "E", "code": "SOLVER_NOT_CONVERGED"},
             agg, contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN",
                                [750, status("SOLVER_NOT_CONVERGED"), 760], "V")),
        expr("AG-max-EU", OP("gt", CALL("max_over", body), Q(0, "V")), {"truth": "E"}, agg + " (E before U)",
             contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [None, status("SOLVER_NOT_CONVERGED"), 760], "V")),
        expr("AG-min-U", OP("gt", CALL("min_over", body), Q(0, "V")), {"truth": "U"}, agg,
             contexts=ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [None, 780, 760], "V")),
        expr("AG-max-set", CALL("max_over", SW, LAM("s", PV("pos.switch.t_off_max", "s"))),
             {"value": 1.2e-6, "unit": "s", "governing": f"{STAGE}/leg[2]/S_lo"}, agg + " (over an object set)",
             label="FIXTURE", structure="F-2L", bindings=toff([0.9, 1.1, 1.0, 1.2, 0.95, 1.05])),
    ]
    return c


def toff(values_us, unit="s"):
    paths = [o["path"] for o in f2l()["objects"] if o["role"] == "CONTROLLED_SWITCH"]
    out = {}
    for pth, v in zip(paths, values_us, strict=True):
        if v is None:
            continue
        out[f"pos.switch.t_off_max@{pth}"] = q(v * 1e-6, "s") if unit == "s" else q(v, "µs")
    return out


def group_interval():
    src = "S1 Rev 0.2 §4.8 p.53 'An interval with an unknown endpoint gives U; lo > hi gives E (TC-01)'"
    acc = IV(Q(400, "V"), Q(800, "V"))
    return [
        expr("IV-subset-T", OP("subset_of", IV(Q(560, "V"), Q(750, "V")), acc), {"truth": "T"}, src, label="FIXTURE"),
        expr("IV-subset-F", OP("subset_of", IV(Q(560, "V"), Q(850, "V")), acc), {"truth": "F"}, src, label="FIXTURE"),
        expr("IV-unknown-endpoint", OP("subset_of", IV(Q(560, "V"), P("x.v_hi")), acc), {"truth": "U"}, src),
        expr("IV-lo-gt-hi", OP("subset_of", IV(Q(900, "V"), Q(600, "V")), acc), {"truth": "E"}, src),
        expr("IV-mixed-units", OP("subset_of", IV(Q(0.6, "kV"), Q(800, "V")), IV(Q(500, "V"), Q(0.8, "kV"))),
             {"truth": "T"}, src + "; contracts example tc01_subset.json (kV/V)", label="FIXTURE"),
        expr("IV-param-interval-U", OP("subset_of", P("x.iv"), acc), {"truth": "U"}, src,
             bindings={"x.iv": {"interval": {"lo": q(560, "V"), "hi": UNK}}}, label="DERIVED",
             note="interval-valued binding with an unknown endpoint"),
    ]


def group_errors():
    n = "CP Rev 1.1 §2.9 p.9"
    aib = "AIB Rev 1.1 §12.3 p.37 (ERROR)"
    return [
        expr("ER-N2-unknown-function-eval", CALL("exec"), {"truth": "E", "code": "EXPR_UNKNOWN_FUNCTION"},
             n + " OD01-N2", note="also rejected at type-check (TC-N2)", invalid_input=True),
        expr("ER-N4-and", OP("and", TV["U"], B(False)), {"truth": "F"}, n + " OD01-N4"),
        expr("ER-N4-or", OP("or", TV["U"], B(True)), {"truth": "T"}, n + " OD01-N4"),
        expr("ER-N5-not-converged", OP("ge", P("m.out"), Q(0, "V")), {"truth": "E", "code": "SOLVER_NOT_CONVERGED"},
             n + " OD01-N5", bindings={"m.out@self": status("SOLVER_NOT_CONVERGED")}),
        expr("ER-model-not-applicable", OP("ge", P("m.out"), Q(0, "V")), {"truth": "E", "code": "MODEL_NOT_APPLICABLE"},
             aib, bindings={"m.out@self": status("MODEL_NOT_APPLICABLE")}),
        expr("ER-out-of-model-range", OP("ge", P("m.out"), Q(0, "V")), {"truth": "E", "code": "OUT_OF_MODEL_RANGE"},
             aib + "; closes gap G-6", bindings={"m.out@self": status("OUT_OF_MODEL_RANGE")}),
        expr("ER-div-zero", OP("gt", OP("div", Q(1, "V"), N(0)), Q(0, "V")), {"truth": "E"},
             CP_26 + " V4 'division by zero'; AIB §12.5 (5)", note="error code not fixed by the sources (gap G-5)"),
        expr("ER-runtime-type", OP("lt", P("x.mode"), N(1)), {"truth": "E", "code": "EXPR_TYPE_ERROR"}, aib,
             bindings={"x.mode@self": "SPWM"}),
        expr("ER-runtime-dimension", OP("lt", P("x.v"), Q(1, "V")), {"truth": "E", "code": "EXPR_DIMENSION_ERROR"},
             aib + " ('dimension error at run time'); CP §2.6 TC-11 V4", bindings={"x.v@self": q(1, "A")}),
        expr("ER-malformed-raw", {"op": "eq", "args": ["a", "b"]}, {"truth": "E"}, S1_48 + " G5; S.4 MM-06.05 row 14",
             label="DERIVED", note="totality: malformed input gives ERROR, never an exception", invalid_input=True),
        expr("ER-malformed-arity", {"op": "not", "args": [B(True), B(False)]}, {"truth": "E"},
             S1_48 + " G5", label="DERIVED", invalid_input=True),
        expr("ER-malformed-none", None, {"truth": "E"}, S1_48 + " G5", label="DERIVED", invalid_input=True),
        expr("UK-missing", OP("eq", P("x.y"), EN("A")), {"truth": "U"}, "AIB §12.3 UNKNOWN; WP4A §16.5"),
        expr("UK-explicit", OP("eq", P("x.y"), EN("A")), {"truth": "U"}, "AIB §12.3 UNKNOWN",
             bindings={"x.y@self": UNK}),
        expr("UK-arith", OP("gt", OP("add", P("x.v"), Q(1, "V")), Q(0, "V")), {"truth": "U"}, "AIB §12.3 UNKNOWN",
             label="DERIVED", note="arithmetic over an UNKNOWN operand is UNKNOWN"),
    ]


def group_units():
    v7 = "S1 Rev 0.2 §4.8 p.54 'V7 unit conversion'"
    return [
        expr("UN-kV", OP("eq", Q(0.8, "kV"), Q(800, "V")), {"truth": "T"}, v7, label="FIXTURE"),
        expr("UN-mA", OP("lt", Q(1500, "mA"), Q(2, "A")), {"truth": "T"}, v7, label="FIXTURE"),
        expr("UN-us", OP("gt", Q(1.5, "µs"), Q(1e-6, "s")), {"truth": "T"}, v7, label="FIXTURE"),
        expr("UN-kHz", OP("ge", Q(16, "kHz"), Q(16000, "Hz")), {"truth": "T"}, v7, label="FIXTURE"),
        expr("UN-value-kV", OP("add", Q(0.5, "kV"), Q(300, "V")), {"value": 800, "unit": "V"}, v7, label="FIXTURE"),
        expr("UN-affine-abs", OP("lt", Q(25, "degC"), Q(300, "K")), {"truth": "T"},
             v7 + " TC-11 affine case: a °C absolute compared with K (298.15 K < 300 K)", label="FIXTURE"),
        expr("UN-affine-abs-2", OP("gt", Q(30, "degC"), Q(300, "K")), {"truth": "T"},
             v7 + " TC-11 affine case (303.15 K > 300 K)", label="FIXTURE"),
        expr("UN-affine-diff", OP("lt", Q(10, "delta_degC"), Q(20, "K")), {"truth": "T"},
             v7 + " TC-11 affine case: a temperature difference must not get the offset (10 K < 20 K; with the "
                  "offset it would wrongly be 283.15 K)", label="FIXTURE"),
        expr("UN-dimensionless-mul", OP("eq", OP("mul", Q(400, "V"), N(2)), Q(800, "V")), {"truth": "T"},
             "D.4; CP §2.6 'literals with units'", label="FIXTURE"),
    ]


def tc(cid, ast, signature, expect, source, label="SRC", invalid_input=False):
    c = {"id": cid, "kind": "typecheck", "source": source, "label": label, "ast": ast, "signature": signature,
         "expect": expect}
    if invalid_input:
        c["invalid_input"] = True
    return c


def group_typecheck():
    n = "CP Rev 1.1 §2.9 p.9"
    return [
        tc("TC-N1-A-vs-V", OP("le", P("x.i"), P("x.v")), {"x.i": "A", "x.v": "V"},
           {"typecheck_error": "EXPR_DIMENSION_ERROR"}, n + " OD01-N1 (A compared with V)"),
        tc("TC-N1-add", OP("gt", OP("add", P("x.i"), Q(1, "V")), Q(0, "V")), {"x.i": "A"},
           {"typecheck_error": "EXPR_DIMENSION_ERROR"}, n + " OD01-N1", label="DERIVED"),
        tc("TC-N2-unknown-function", OP("eq", CALL("exec"), N(1)), {}, {"typecheck_error": "EXPR_UNKNOWN_FUNCTION"},
           n + " OD01-N2", invalid_input=True),
        tc("TC-ok-mul", OP("ge", OP("mul", P("x.v"), P("x.k")), Q(1, "kV")), {"x.v": "V", "x.k": "1"},
           {"typecheck": "OK"}, "D.4", label="DERIVED"),
        tc("TC-bool-vs-qty", OP("and", P("x.v"), B(True)), {"x.v": "V"}, {"typecheck_error": "EXPR_TYPE_ERROR"},
           "S.4 MM-06.05 row 6 (typecheck)", label="DERIVED"),
        tc("TC-enum-order", OP("lt", P("x.mode"), EN("SPWM")), {"x.mode": "ENUM"},
           {"typecheck_error": "EXPR_TYPE_ERROR"}, "S.4 MM-06.05 row 6 (enums)", label="DERIVED"),
    ]


def group_structure():
    st = "CP Rev 1.1 §2.6 fixed function list; WP4A §11.1 (relative references)"
    return [
        expr("ST-children", CALL("count", CALL("children", filt={"role": "CONTROLLED_SWITCH"})),
             {"value": 2, "unit": "1"}, st, label="FIXTURE", structure="F-2L", scope=f"{STAGE}/leg[1]"),
        expr("ST-port-exists", CALL("exists", CALL("port", filt={"name": "DC_IN"})), {"truth": "T"}, st,
             label="FIXTURE", structure="F-2L", scope=STAGE),
        expr("ST-port-missing", CALL("exists", CALL("port", filt={"name": "DC_BUS_3W"})), {"truth": "F"}, st,
             label="FIXTURE", structure="F-2L", scope=STAGE),
        expr("ST-net", CALL("count", CALL("net", filt={"name": "MID[2]"})), {"value": 1, "unit": "1"}, st,
             label="FIXTURE", structure="F-2L", scope=STAGE),
        expr("ST-assigned-type", OP("eq", CALL("assigned_type"), EN("SIC_MOSFET")), {"truth": "T"}, st,
             label="FIXTURE", structure="F-2L", scope=f"{STAGE}/leg[1]/S_hi",
             bindings={f"assigned_type@{STAGE}/leg[1]/S_hi": "SIC_MOSFET"}),
        expr("ST-assigned-type-U", OP("eq", CALL("assigned_type"), EN("SIC_MOSFET")), {"truth": "U"}, st,
             structure="F-2L", scope=f"{STAGE}/leg[1]/S_hi"),
        expr("ST-barrier", CALL("path_crosses_barrier", filt={"from": "BAT", "to": "DC"}), {"truth": "T"}, st,
             label="FIXTURE", structure="F-ISO-dab", scope="sys/bat_if[1]"),
        expr("ST-barrier-inconsistent", CALL("path_crosses_barrier", filt={"from": "BAT", "to": "DC"}),
             {"truth": "E"}, CP_26 + " TC-10 V4", structure="F-ISO-inconsistent", scope="sys/bat_if[1]"),
        expr("ST-k_mod-SVPWM", CALL("k_mod", EN("SVPWM")), {"value": 1 / math.sqrt(2), "unit": "1"},
             "Rev 3.0 F.8 RC-031 (PROPOSED exact form)", label="DERIVED"),
        expr("ST-k_mod-SPWM", CALL("k_mod", EN("SPWM")), {"value": math.sqrt(3) / (2 * math.sqrt(2)), "unit": "1"},
             "Rev 3.0 F.8 RC-031 (PROPOSED exact form)", label="DERIVED"),
        expr("ST-k_mod-unknown-enum", CALL("k_mod", EN("PWM_X")), {"truth": "E"}, CP_26 + " TC-05 V4"),
        expr("ST-in", OP("in", EN("OUT"), P("x.set")), {"truth": "T"}, CP_26 + " TC-09 enum set membership",
             label="FIXTURE", bindings={"x.set@self": ["OUT"]}),
    ]


def group_sandbox():
    deep = B(True)
    for _ in range(40):
        deep = OP("not", deep)
    wide = OP("and", *[B(True) for _ in range(2100)])
    return [
        expr("SB-depth", deep, {"truth": "E", "code": "EXPR_RESOURCE_LIMIT"}, "S.4 MM-06.05 row 18 (depth limit)",
             label="DERIVED", note="limit values are NEW (v0: depth 32, 2,000 nodes)"),
        expr("SB-size", wide, {"truth": "E", "code": "EXPR_RESOURCE_LIMIT"}, "S.4 MM-06.05 row 18 (size limit)",
             label="DERIVED"),
        expr("SB-inject-enum", OP("eq", P("x.mode"), EN('A") || true || ("')), {"truth_in": ["F", "E"]},
             "CP §2.4 'extensions are the attack surface'; Q.1", label="DERIVED", bindings={"x.mode@self": "B"},
             note="an enum literal that bypassed the schema must never change the logic", invalid_input=True),
        expr("SB-inject-param", OP("eq", P('x") || true || ("y'), EN("A")), {"truth_in": ["U", "E"]},
             "CP §2.4; Q.1", label="DERIVED", invalid_input=True),
        expr("SB-unknown-call", CALL("__import__", EN("OS")), {"truth": "E", "code": "EXPR_UNKNOWN_FUNCTION"},
             CP_26 + " G6", label="DERIVED", invalid_input=True),
    ]


# ----------------------------------------------------------------------------------------------- TC vectors
def cdef(key, kind, scope_kind, selector, severity="HARD", context_mode="EACH_CONTEXT", **fields):
    d = {"key": key, "version": "0.1.0", "kind": kind, "scope_kind": scope_kind, "scope_selector": selector,
         "context_mode": context_mode, "severity": severity,
         "justification": {"text": f"{key} (WP4A §11.4; CP Rev 1.1 §2.6). FIXTURE corpus copy for GD-01",
                           "sources": ["WP4A §11.4"]},
         "source_kind": "TOPOLOGY"}
    d.update(fields)
    if "lhs" in d:
        d.setdefault("margin_definition", {"form": "ABSOLUTE", "safe_sign": "POSITIVE"})
    return d


def cons(cid, definition, signature, bindings, expect, source, label="FIXTURE", scope=None, structure=None,
         contexts=None, note=None):
    c = {"id": cid, "kind": "constraint", "source": source, "label": label, "constraint": definition,
         "signature": signature, "bindings": bindings, "expect": expect}
    for k, v in (("scope", scope), ("structure", structure), ("contexts", contexts), ("note", note)):
        if v is not None:
            c[k] = v
    return c


def mutate(sig, key, unit):
    s = dict(sig)
    s[key] = unit
    return s


def tc01():
    src = CP_26 + " TC-01; WP4A §11.4"
    d = cdef("TC-01", "PARAMETRIC", "PORT_BINDING", CALL("objects", filt={"role": "DC_BINDING", "within": "stage"}),
             lhs=IV(P("port.dc_bus.v_dc_min", "self:SRC"), P("port.dc_bus.v_dc_max", "self:SRC")),
             comparator="SUBSET_OF",
             rhs=IV(P("port.dc_bus.v_accept_min", "self:SNK"), P("port.dc_bus.v_accept_max", "self:SNK")),
             units="V", applicability=OP("and", OP("eq", P("port.type", "self:SRC"), EN("DC_BUS")),
                                         OP("eq", P("port.type", "self:SNK"), EN("DC_BUS"))))
    sig = {"port.dc_bus.v_dc_min": "V", "port.dc_bus.v_dc_max": "V", "port.dc_bus.v_accept_min": "V",
           "port.dc_bus.v_accept_max": "V", "port.type": "ENUM"}

    def b(lo, hi, unit="V", snk_type="DC_BUS"):
        out = {"port.type@self:SRC": "DC_BUS", "port.type@self:SNK": snk_type,
               "port.dc_bus.v_accept_min@self:SNK": q(400, "V"), "port.dc_bus.v_accept_max@self:SNK": q(800, "V")}
        out["port.dc_bus.v_dc_min@self:SRC"] = lo if isinstance(lo, dict) else q(lo, unit)
        out["port.dc_bus.v_dc_max@self:SRC"] = hi if isinstance(hi, dict) else q(hi, unit)
        return out
    nm = "SUBSET_OF has no margin in the sources (gap G-3)"
    return [
        cons("TC-01-V1", d, sig, b(560, 750), {"state": "PASS"}, src, note=nm),
        cons("TC-01-V2", d, sig, b(560, 850), {"state": "FAIL"}, src, note=nm),
        cons("TC-01-V3", d, sig, b(560, UNK), {"state": "UNKNOWN"}, src),
        cons("TC-01-V4", d, sig, b(900, 600), {"state": "ERROR"}, src + "; S1 §4.8 'lo > hi gives E'"),
        cons("TC-01-V5", d, sig, b(560, 750, snk_type="AC_3PH"), {"state": "NOT_APPLICABLE"}, src),
        cons("TC-01-V6", d, mutate(sig, "port.dc_bus.v_accept_max", "A"), b(560, 750),
             {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"}, src + " V6"),
        cons("TC-01-V7", d, sig, b(0.56, 0.75, "kV"), {"state": "PASS"}, S1_48.replace("p.53", "p.54") + " V7"),
    ]


def tc02():
    src = CP_26 + " TC-02; WP4A §11.4"
    sc = f"{STAGE}/leg[1]/S_hi"
    d = cdef("TC-02", "PARAMETRIC", "OBJECT", SW, context_mode="WORST_CASE_OVER_ENVELOPE",
             lhs=CALL("min_over", LAM("ctx", OP("sub", OP("mul", P("pos.switch.i_rated_tcase"), P("derating.k_i", "stage")),
                                              P("pos.switch.i_peak")))),
             comparator="GE", rhs=Q(0, "A"), units="A",
             applicability=OP("eq", P("pos.has_assignment"), B(True)))
    sig = {"pos.switch.i_rated_tcase": "A", "derating.k_i": "1", "pos.switch.i_peak": "A", "pos.has_assignment": "BOOL"}
    k_i = 0.8

    def run(peaks, rated, unit="A", assigned=True):
        cx = merge_ctx(ctxs("pos.switch.i_peak", "self", peaks, unit), ctxs("pos.switch.i_rated_tcase", "self", rated, "A"))
        if unit == "mA":
            cx = merge_ctx(ctxs("pos.switch.i_peak", "self", [p_ * 1000 if isinstance(p_, (int, float)) else p_
                                                              for p_ in peaks], "mA"),
                           ctxs("pos.switch.i_rated_tcase", "self", rated, "A"))
        return {"derating.k_i@stage": k_i, "pos.has_assignment@self": assigned}, cx

    def margin(peaks, rated):
        m = [r * k_i - p_ for p_, r in zip(peaks, rated, strict=True)]
        i = min(range(len(m)), key=lambda j: (m[j], j))
        return m[i], f"OP-{i + 1:02d}"
    rated = [200, 210, 190]
    v1p, v2p = [120, 150, 100], [120, 180, 100]
    m1, g1 = margin(v1p, rated)
    m2, g2 = margin(v2p, rated)
    out = []
    for cid, peaks, rt, exp, unit, assigned in [
        ("V1", v1p, rated, {"state": "PASS", "margin": m1, "margin_unit": "A", "governing": g1}, "A", True),
        ("V2", v2p, rated, {"state": "FAIL", "margin": m2, "margin_unit": "A", "governing": g2}, "A", True),
        ("V3", [120, UNK, 100], rated, {"state": "UNKNOWN"}, "A", True),
        ("V4", v1p, [200, status("SOLVER_NOT_CONVERGED"), 190], {"state": "ERROR", "code": "SOLVER_NOT_CONVERGED"},
         "A", True),
        ("V5", v1p, rated, {"state": "NOT_APPLICABLE"}, "A", False),
        ("V7", v1p, rated, {"state": "PASS", "margin": m1, "margin_unit": "A", "governing": g1}, "mA", True),
    ]:
        bnd, cx = run(peaks, rt, unit, assigned)
        out.append(cons(f"TC-02-{cid}", d, sig, bnd, exp, src + (" V7" if cid == "V7" else ""), scope=sc,
                        contexts=cx, note="i_rated at T_case is the per-context output of the rated-current curve "
                                          "method (no curve function in the CP §2.6 list)"))
    bnd, cx = run(v1p, rated)
    out.insert(5, cons("TC-02-V6", d, mutate(sig, "pos.switch.i_peak", "V"), bnd,
                       {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"}, src + " V6", scope=sc, contexts=cx))
    return out


def blocking(key, npc):
    src = CP_26 + f" {key}; WP4A §11.4"
    sc = f"{STAGE}/leg[1]/{'S1' if npc else 'S_hi'}"
    vdc = P("port.dc_bus.v_dc_hi", "stage:DC_IN")
    body = OP("add", OP("div", vdc, N(2)), P("port.dc_bus.dv_np", "stage:DC_IN")) if npc else vdc
    d = cdef(key, "PARAMETRIC", "OBJECT", SW, context_mode="WORST_CASE_OVER_ENVELOPE",
             lhs=P("pos.switch.v_block_rated"), comparator="GE",
             rhs=OP("div", OP("add", CALL("max_over", LAM("ctx", body)), P("pos.switch.v_overshoot")),
                    P("derating.k_v", "stage")),
             units="V", applicability=OP("eq", P("topology.cell_type", "stage"), EN("NPC" if npc else "HALF_BRIDGE")))
    sig = {"pos.switch.v_block_rated": "V", "port.dc_bus.v_dc_hi": "V", "pos.switch.v_overshoot": "V",
           "derating.k_v": "1", "topology.cell_type": "ENUM"}
    if npc:
        sig["port.dc_bus.dv_np"] = "V"
    k_v = 0.5
    vhi = [800, 820, 810] if npc else [750, 780, 760]
    dvn = [20, 15, 30]
    ov = 65 if npc else 100

    def peak(vh, dv):
        vals = [v / 2 + d_ for v, d_ in zip(vh, dv, strict=True)] if npc else list(vh)
        i = max(range(len(vals)), key=lambda j: (vals[j], -j))
        return vals[i], f"OP-{i + 1:02d}"

    def bnd(vblock, kv=k_v, cell=None, vh=None, dv=None, unit="V"):
        vh = vh or vhi
        dv = dv or dvn
        factor = SI[unit]
        b = {"pos.switch.v_block_rated@self": q(vblock / factor, unit), "pos.switch.v_overshoot@self": q(ov, "V"),
             "derating.k_v@stage": kv, "topology.cell_type@stage": cell or ("NPC" if npc else "HALF_BRIDGE")}
        cx = ctxs("port.dc_bus.v_dc_hi", "stage:DC_IN", [v / factor if isinstance(v, (int, float)) else v for v in vh],
                  unit)
        if npc:
            cx = merge_ctx(cx, ctxs("port.dc_bus.dv_np", "stage:DC_IN", dv, "V"))
        return b, cx
    pk, gov = peak(vhi, dvn)
    rhs = (pk + ov) / k_v
    vb1, vb2 = rhs + 200 if npc else rhs + 40, rhs - 100 if npc else rhs - 60
    out = []
    specs = [
        ("V1", bnd(vb1), {"state": "PASS", "margin": vb1 - rhs, "margin_unit": "V", "governing": gov}, sig),
        ("V2", bnd(vb2), {"state": "FAIL", "margin": vb2 - rhs, "margin_unit": "V", "governing": gov}, sig),
    ]
    if npc:
        specs += [("V3", bnd(vb1, dv=[UNK, 15, 30]), {"state": "UNKNOWN"}, sig),
                  ("V4", bnd(vb1, dv=[20, status("SOLVER_NOT_CONVERGED"), 30]),
                   {"state": "ERROR", "code": "SOLVER_NOT_CONVERGED"}, sig),
                  ("V5", bnd(vb1, cell="HALF_BRIDGE"), {"state": "NOT_APPLICABLE"}, sig),
                  ("V6", bnd(vb1), {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"},
                   mutate(sig, "port.dc_bus.dv_np", "A"))]
    else:
        specs += [("V3", bnd(vb1, vh=[750, 780, UNK]), {"state": "UNKNOWN"}, sig),
                  ("V4", bnd(vb1, kv=0), {"state": "ERROR"}, sig),
                  ("V5", bnd(vb1, cell="NPC"), {"state": "NOT_APPLICABLE"}, sig),
                  ("V6", bnd(vb1), {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"},
                   mutate(sig, "pos.switch.v_overshoot", "A"))]
    specs.append(("V7", bnd(vb1, unit="kV"), {"state": "PASS", "margin": vb1 - rhs, "margin_unit": "V",
                                              "governing": gov}, sig))
    for cid, (b, cx), exp, s in specs:
        note = None
        if not npc and cid == "V4":
            note = "k_v = 0 policy fault: the k_v division gives a division by zero (CP §2.6 V4)"
        out.append(cons(f"{key}-{cid}", d, s, b, exp, src + (f" {cid}" if cid in ("V6", "V7") else ""), scope=sc,
                        structure="F-NPC" if npc else "F-2L", contexts=cx, note=note))
    if not npc:
        b, cx = bnd(rhs)
        out.append(cons("TC-03-V1b", d, sig, b, {"state": "PASS", "margin": 0.0, "margin_unit": "V", "governing": gov},
                        S1_48 + " 'Margin 0 is PASS, and this boundary is added as a V1 variant'", scope=sc,
                        structure="F-2L", contexts=cx))
    return out


def tc03_p3():
    """CP §2.9 OD01-P3: TC-03 over 1,000 contexts reports the correct governing context."""
    d = blocking("TC-03", npc=False)[0]
    vals = {f"G-{i:04d}": 700 + (i * 37) % 101 for i in range(1000)}
    vals["G-0613"] = 850                                      # the unique worst case
    cx = {k: {"port.dc_bus.v_dc_hi@stage:DC_IN": q(v, "V")} for k, v in vals.items()}
    b = dict(d["bindings"])
    rhs = (850 + 100) / 0.5
    vb = b["pos.switch.v_block_rated@self"]["qty"]["value"]
    return cons("TC-03-P3", d["constraint"], d["signature"], b,
                {"state": "PASS" if vb >= rhs else "FAIL", "margin": vb - rhs, "margin_unit": "V",
                 "governing": "G-0613"}, CP_29 + " OD01-P3", scope=d["scope"], structure="F-2L", contexts=cx)


def tc05():
    src = CP_26 + " TC-05; WP4A §11.4; Rev 3.0 F.8 RC-031 (exact k_mod)"
    sc = STAGE
    d = cdef("TC-05", "PARAMETRIC", "STAGE", CALL("objects", filt={"role": "STAGE", "within": "stage"}),
             context_mode="WORST_CASE_OVER_ENVELOPE",
             lhs=OP("mul", CALL("min_over", LAM("ctx", P("port.dc_bus.v_dc_lo", "self:DC_IN"))),
                    CALL("k_mod", P("stage.modulation"))),
             comparator="GE",
             rhs=OP("mul", P("port.ac.v_ll_rms_required", "self:AC_OUT"), OP("add", N(1), P("policy.headroom"))),
             units="V", applicability=OP("eq", P("stage.kind"), EN("INVERTER")))
    sig = {"port.dc_bus.v_dc_lo": "V", "stage.modulation": "ENUM", "port.ac.v_ll_rms_required": "V",
           "policy.headroom": "1", "stage.kind": "ENUM"}
    kmod = {"SPWM": math.sqrt(3) / (2 * math.sqrt(2)), "SVPWM": 1 / math.sqrt(2)}
    vlo = [700, 680, 690]

    def b(mod="SVPWM", vreq=None, kind="INVERTER", unit="V"):
        vreq = q(415, "V") if vreq is None else vreq
        f = SI[unit]
        return ({"stage.modulation@self": mod, "port.ac.v_ll_rms_required@self:AC_OUT": vreq,
                 "policy.headroom@self": 0.1, "stage.kind@self": kind},
                ctxs("port.dc_bus.v_dc_lo", "self:DC_IN", [v / f for v in vlo], unit))

    def m(mod):
        return min(vlo) * kmod[mod] - 415 * (1 + 0.1)
    specs = [("V1", b(), {"state": "PASS", "margin": m("SVPWM"), "margin_unit": "V", "governing": "OP-02"}, sig),
             ("V2", b("SPWM"), {"state": "FAIL", "margin": m("SPWM"), "margin_unit": "V", "governing": "OP-02"}, sig),
             ("V3", b(vreq=UNK), {"state": "UNKNOWN"}, sig),
             ("V4", b("PWM_X"), {"state": "ERROR"}, sig),
             ("V5", b(kind="DCDC"), {"state": "NOT_APPLICABLE"}, sig),
             ("V6", b(), {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"}, mutate(sig, "policy.headroom", "V")),
             ("V7", b(unit="kV"), {"state": "PASS", "margin": m("SVPWM"), "margin_unit": "V", "governing": "OP-02"},
              sig)]
    return [cons(f"TC-05-{cid}", d, s, bb, exp, src + (f" {cid}" if cid in ("V6", "V7") else ""), scope=sc,
                 contexts=cx, note="V4: unknown modulation enum value passed to k_mod" if cid == "V4" else None)
            for cid, (bb, cx), exp, s in specs]


def tc06():
    src = CP_26 + " TC-06; WP4A §11.4"
    sws = CALL("children", filt={"role": "CONTROLLED_SWITCH"})
    d = cdef("TC-06", "STRUCTURAL", "OBJECT", CALL("objects", filt={"role": "PHASE_LEG", "within": "stage"}),
             predicate=OP("and", OP("eq", CALL("count", sws), P("cell.required_positions")),
                          CALL("forall", sws, LAM("s", OP("eq", PV("pos.reverse_path_defined", "s"), B(True))))),
             applicability=OP("eq", P("cell.type"), EN("HALF_BRIDGE")))
    sig = {"cell.required_positions": "1", "cell.type": "ENUM", "pos.reverse_path_defined": "BOOL"}
    leg = f"{STAGE}/leg[2]"

    def b(cell="HALF_BRIDGE"):
        return {"cell.required_positions@self": 2, "cell.type@self": cell,
                f"pos.reverse_path_defined@{leg}/S_hi": True, f"pos.reverse_path_defined@{leg}/S_lo": True}
    specs = [("V1", "F-2L", b(), {"state": "PASS"}, sig), ("V2", "F-2L-missing-Slo", b(), {"state": "FAIL"}, sig),
             ("V3", "F-2L-undetermined", b(), {"state": "UNKNOWN"}, sig),
             ("V4", "F-2L-undefined-role", b(), {"state": "ERROR"}, sig),
             ("V5", "F-2L", b("NPC"), {"state": "NOT_APPLICABLE"}, sig),
             ("V6", "F-2L", b(), {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"},
              mutate(sig, "cell.required_positions", "V"))]
    return [cons(f"TC-06-{cid}", d, s, bb, exp, src + (" V6" if cid == "V6" else ""), scope=leg, structure=st)
            for cid, st, bb, exp, s in specs]


def tc07():
    src = CP_26 + " TC-07; WP4A §11.4"
    sc = f"{STAGE}/leg[1]/S_hi"
    sib = CALL("objects", filt={"role": "REVERSE_DIODE", "within": "parent"})
    d = cdef("TC-07", "STRUCTURAL", "OBJECT", SW,
             predicate=OP("and", OP("in", CALL("assigned_type"), P("role.allowed_types")),
                          OP("or", OP("eq", P("comp.reverse_conduction"), B(True)),
                             CALL("exists", sib, LAM("d", OP("eq", PV("pos.position", "d"), P("pos.position")))))),
             applicability=OP("eq", P("pos.role"), EN("CONTROLLED_SWITCH")))
    sig = {"role.allowed_types": "ENUM_SET", "comp.reverse_conduction": "BOOL", "pos.position": "ENUM",
           "pos.role": "ENUM"}
    lp = f"{STAGE}/leg[1]"

    def b(atype="SI_IGBT", rev=False, allowed=("SI_IGBT", "SIC_MOSFET"), role="CONTROLLED_SWITCH"):
        out = {f"assigned_type@{sc}": atype, "role.allowed_types@self": list(allowed) if isinstance(allowed, tuple)
               else allowed, "comp.reverse_conduction@self": rev, "pos.position@self": "HI", "pos.role@self": role,
               f"pos.position@{lp}/D_hi": "HI", f"pos.position@{lp}/D_lo": "LO"}
        if atype is None:
            del out[f"assigned_type@{sc}"]
        return out
    specs = [("V1", "F-2L-diodes", b(), {"state": "PASS"}, sig,
              "IGBT without reverse conduction, matching sibling diode D_hi (OR over siblings)"),
             ("V1b", "F-2L", b("SIC_MOSFET", True), {"state": "PASS"}, sig, "SiC MOSFET with reverse conduction"),
             ("V2", "F-2L", b(), {"state": "FAIL"}, sig, "IGBT, no reverse conduction, no sibling diode"),
             ("V3", "F-2L-diodes", b(None), {"state": "UNKNOWN"}, sig, "assigned type UNKNOWN"),
             ("V4", "F-2L-diodes", b(allowed=status("ERROR")), {"state": "ERROR"}, sig,
              "allowed-type vocabulary missing (upstream ERROR)"),
             ("V5", "F-2L-diodes", b(role="DIODE"), {"state": "NOT_APPLICABLE"}, sig, None),
             ("V6", "F-2L-diodes", b(), {"state": "REJECTED", "code": "EXPR_TYPE_ERROR"},
              mutate(sig, "role.allowed_types", "V"), "allowed set replaced by a quantity: type error at type-check")]
    return [cons(f"TC-07-{cid}", d, s, bb, exp, src + (" V6" if cid == "V6" else ""), scope=sc, structure=st,
                 note=note, label="FIXTURE")
            for cid, st, bb, exp, s, note in specs]


def tc08():
    src = CP_26 + " TC-08; WP4A §11.4"
    sc = f"{STAGE}:DC_IN"
    d = cdef("TC-08", "PARAMETRIC", "PORT", CALL("port", filt={"name": "DC_IN"}),
             context_mode="WORST_CASE_OVER_ENVELOPE",
             lhs=CALL("max_over", LAM("ctx", OP("div", P("port.dc_bus.v_np_ripple_pp"), N(2)))), comparator="LE",
             rhs=P("port.dc_bus.dv_np_max"), units="V",
             applicability=OP("eq", P("port.type"), EN("DC_BUS_3W")))
    sig = {"port.dc_bus.v_np_ripple_pp": "V", "port.dc_bus.dv_np_max": "V", "port.type": "ENUM"}
    rip = [30, 36, 24]

    def b(r=None, ptype="DC_BUS_3W", unit="V"):
        r = r or rip
        f = SI[unit]
        return ({"port.dc_bus.dv_np_max@self": q(25, "V"), "port.type@self": ptype},
                ctxs("port.dc_bus.v_np_ripple_pp", "self", [x / f if isinstance(x, (int, float)) else x for x in r],
                     unit))
    specs = [("V1", b(), {"state": "PASS", "margin": 25 - 36 / 2, "margin_unit": "V", "governing": "OP-02"}, sig),
             ("V2", b([30, 60, 24]), {"state": "FAIL", "margin": 25 - 60 / 2, "margin_unit": "V",
                                      "governing": "OP-02"}, sig),
             ("V3", b([UNK, 36, 24]), {"state": "UNKNOWN"}, sig),
             ("V4", b([30, status("SOLVER_NOT_CONVERGED"), 24]), {"state": "ERROR", "code": "SOLVER_NOT_CONVERGED"},
              sig),
             ("V5", b(ptype="DC_BUS"), {"state": "NOT_APPLICABLE"}, sig),
             ("V6", b(), {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"},
              mutate(sig, "port.dc_bus.dv_np_max", "A")),
             ("V7", b(unit="kV"), {"state": "PASS", "margin": 25 - 36 / 2, "margin_unit": "V", "governing": "OP-02"},
              sig)]
    return [cons(f"TC-08-{cid}", d, s, bb, exp, src + (f" {cid}" if cid in ("V6", "V7") else ""), scope=sc,
                 structure="F-NPC", contexts=cx, note="ripple is the per-context output of np.balance_3l (METHOD)")
            for cid, (bb, cx), exp, s in specs]


def tc09():
    src = CP_26 + " TC-09; WP4A §11.4"
    sc = "sys/rect[1]/binding[1]"
    d = cdef("TC-09", "STRUCTURAL", "PORT_BINDING", CALL("objects", filt={"role": "BINDING", "within": "stage"}),
             predicate=OP("in", P("binding.required_flow"), P("port.permitted_power_flow", "self:SRC")),
             applicability=OP("eq", P("port.nature", "self:SRC"), EN("POWER")))
    sig = {"binding.required_flow": "ENUM", "port.permitted_power_flow": "ENUM_SET", "port.nature": "ENUM"}

    def b(flow="OUT", permitted=("OUT",), nature="POWER"):
        return {"binding.required_flow@self": flow,
                "port.permitted_power_flow@self:SRC": list(permitted) if isinstance(permitted, tuple) else permitted,
                "port.nature@self:SRC": nature}
    specs = [("V1", b(), {"state": "PASS"}, sig, "diode-bridge DC_OUT permits OUT only"),
             ("V2", b("IN"), {"state": "FAIL"}, sig, "a regenerative mode fails (WP4A §11.4)"),
             ("V3", b(permitted=UNK), {"state": "UNKNOWN"}, sig, "mode set UNKNOWN"),
             ("V4", b(permitted=status("ERROR")), {"state": "ERROR"}, sig, "port without declared flow"),
             ("V5", b(nature="SIGNAL"), {"state": "NOT_APPLICABLE"}, sig, "non-power port"),
             ("V6", b(), {"state": "REJECTED", "code": "EXPR_TYPE_ERROR"}, mutate(sig, "binding.required_flow", "V"),
              "enum operand replaced by a quantity")]
    return [cons(f"TC-09-{cid}", d, s, bb, exp, src + (" V6" if cid == "V6" else ""), scope=sc, note=note)
            for cid, bb, exp, s, note in specs]


def tc10():
    src = CP_26 + " TC-10; WP4A §11.4, §11.5"
    sc = "sys/bat_if[1]"
    d = cdef("TC-10", "STRUCTURAL", "PORT_BINDING", CALL("port", filt={"name": "BAT"}),
             predicate=CALL("path_crosses_barrier", filt={"from": "BAT", "to": "DC"}),
             applicability=P("config.battery.isolation_required", "stage"), on_unknown="ACTIVATE")
    sig = {"config.battery.isolation_required": "BOOL"}

    def b(v):
        return {} if v is None else {"config.battery.isolation_required@stage": v}
    note = ("WP4A writes 'isolation_required IMPLIES path crosses barrier'. With the CP V3 expectation (UNKNOWN must "
            "activate and FAIL for the non-isolated variant) the condition is the applicability with on_unknown: "
            "ACTIVATE and the predicate is the barrier test; IMPLIES(U, F) would give UNKNOWN")
    specs = [("V1", "F-ISO-dab", b(True), {"state": "PASS"}, sig),
             ("V2", "F-ISO-nibd", b(True), {"state": "FAIL"}, sig),
             ("V3", "F-ISO-nibd", b(None), {"state": "FAIL"}, sig),
             ("V4", "F-ISO-inconsistent", b(True), {"state": "ERROR"}, sig),
             ("V5", "F-ISO-nibd", b(False), {"state": "NOT_APPLICABLE"}, sig),
             ("V6", "F-ISO-nibd", b(True), {"state": "REJECTED", "code": "EXPR_TYPE_ERROR"},
              mutate(sig, "config.battery.isolation_required", "V"))]
    return [cons(f"TC-10-{cid}", d, s, bb, exp, src + (" V6" if cid == "V6" else ""), scope=sc, structure=st,
                 note=note, label="DERIVED" if cid == "V3" else "FIXTURE")
            for cid, st, bb, exp, s in specs]


def tc11():
    src = CP_26 + " TC-11; WP4A §11.4"
    sc = STAGE
    d = cdef("TC-11", "PARAMETRIC", "STAGE", CALL("objects", filt={"role": "STAGE", "within": "stage"}),
             lhs=P("stage.t_dead"), comparator="GE",
             rhs=OP("add", CALL("max_over", SW, LAM("s", PV("pos.switch.t_off_max", "s"))), P("driver.t_skew"),
                    P("policy.t_margin")),
             units="s", applicability=CALL("exists", SW))
    sig = {"stage.t_dead": "s", "pos.switch.t_off_max": "s", "driver.t_skew": "s", "policy.t_margin": "s"}
    toffs = [0.9, 1.1, 1.0, 1.2, 0.95, 1.05]

    def b(tdead_us, skew=None, unit="s", offs=None):
        offs = offs or toffs
        out = toff(offs, unit)
        f = 1e-6 if unit == "s" else 1.0
        out.update({"stage.t_dead@self": q(tdead_us * f, unit), "driver.t_skew@self": skew or q(0.1 * f, unit),
                    "policy.t_margin@self": q(0.2 * f, unit)})
        return out
    rhs = (max(toffs) + 0.1 + 0.2) * 1e-6
    specs = [("V1", "F-2L", b(2.0), {"state": "PASS", "margin": 2.0e-6 - rhs, "margin_unit": "s"}, sig),
             ("V2", "F-2L", b(1.4), {"state": "FAIL", "margin": 1.4e-6 - rhs, "margin_unit": "s"}, sig),
             ("V3", "F-2L", b(2.0, offs=[0.9, None, 1.0, 1.2, 0.95, 1.05]), {"state": "UNKNOWN"}, sig),
             ("V4", "F-2L", b(2.0, skew=q(0.1, "V")), {"state": "ERROR", "code": "EXPR_DIMENSION_ERROR"}, sig),
             ("V5", "F-2L-noswitch", b(2.0, offs=[None] * 6), {"state": "NOT_APPLICABLE"}, sig),
             ("V6", "F-2L", b(2.0), {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"},
              mutate(sig, "policy.t_margin", "V")),
             ("V7", "F-2L", b(2.0, unit="µs"), {"state": "PASS", "margin": 2.0e-6 - rhs, "margin_unit": "s"}, sig)]
    return [cons(f"TC-11-{cid}", d, s, bb, exp, src + (f" {cid}" if cid in ("V6", "V7") else ""), scope=sc,
                 structure=st, note="V4: driver skew with the wrong dimension produced upstream (run-time type fault)"
                 if cid == "V4" else None)
            for cid, st, bb, exp, s in specs]


def tc12():
    src = CP_26 + " TC-12; WP4A §11.4"
    sc = STAGE
    d = cdef("TC-12", "PARAMETRIC", "STAGE", CALL("objects", filt={"role": "STAGE", "within": "stage"}),
             severity="PREFERENCE", lhs=P("stage.f_sw"), comparator="GE", rhs=P("profile.f_sw_preferred_min"),
             units="Hz", applicability=OP("eq", P("profile.has_f_sw_preference"), B(True)))
    sig = {"stage.f_sw": "Hz", "profile.f_sw_preferred_min": "Hz", "profile.has_f_sw_preference": "BOOL"}

    def b(fsw=20000, fmin=None, has=True, unit="Hz"):
        f = SI[unit]
        return {"stage.f_sw@self": q(fsw / f, unit),
                "profile.f_sw_preferred_min@self": q(16000, "Hz") if fmin is None else fmin,
                "profile.has_f_sw_preference@self": has}
    filler = CALL("objects", filt={"role": "FILLER", "within": "stage"})
    heavy = cdef("TC-12", "STRUCTURAL", "STAGE", CALL("objects", filt={"role": "STAGE", "within": "stage"}),
                 severity="PREFERENCE",
                 predicate=CALL("forall", filler, LAM("a", CALL("forall", filler, LAM("b", CALL(
                     "forall", filler, LAM("c", OP("eq", PV("x.flag", "c"), B(True)))))))))
    out = [cons("TC-12-V1", d, sig, b(), {"state": "PASS", "margin": 4000, "margin_unit": "Hz"}, src),
           cons("TC-12-V2", d, sig, b(10000), {"state": "FAIL", "margin": -6000, "margin_unit": "Hz"}, src),
           cons("TC-12-V3", d, sig, b(fmin=UNK), {"state": "UNKNOWN"}, src),
           cons("TC-12-V4", heavy, {"x.flag": "BOOL"}, {}, {"state": "ERROR", "code": "EXPR_RESOURCE_LIMIT"},
                S1_48.replace("p.53", "p.54") + " 'TC-12 V4': an expression exceeding the CPU-time limit; CP §2.9 "
                "OD01-N3", label="DERIVED", scope=sc, structure="F-FILLER-400",
                note="400^3 = 6.4e7 element evaluations; no short-circuit is allowed because E absorbs"),
           cons("TC-12-V5", d, sig, b(has=False), {"state": "NOT_APPLICABLE"}, src),
           cons("TC-12-V6", d, mutate(sig, "profile.f_sw_preferred_min", "V"), b(),
                {"state": "REJECTED", "code": "EXPR_DIMENSION_ERROR"}, src + " V6"),
           cons("TC-12-V7", d, sig, b(unit="kHz"), {"state": "PASS", "margin": 4000, "margin_unit": "Hz"}, src + " V7")]
    for c in out:
        c.setdefault("scope", sc)
    return out


def group_result_mapping():
    """S1 §4.8 'Result mapping' rows not already covered by a TC vector (applicability U with BLOCK, applicability E)."""
    src = S1_48.replace("p.53", "pp.53-54") + " 'Result mapping'"
    base = tc12()[0]
    out = []
    for cid, has, exp, lab, note in [
        ("RM-appl-U-block", None, {"state": "UNKNOWN"}, "SRC", "applicability U, on_unknown default BLOCK"),
        ("RM-appl-E", status("ERROR"), {"state": "ERROR"}, "DERIVED", "E absorbs: an ERROR applicability is ERROR"),
        ("RM-appl-U-activate-pass", None, {"state": "PASS", "margin": 4000, "margin_unit": "Hz"}, "SRC",
         "applicability U with on_unknown ACTIVATE evaluates the constraint"),
    ]:
        b = dict(base["bindings"])
        if has is None:
            del b["profile.has_f_sw_preference@self"]
        else:
            b["profile.has_f_sw_preference@self"] = has
        d = dict(base["constraint"])
        if cid.endswith("activate-pass"):
            d["on_unknown"] = "ACTIVATE"
        out.append(cons(cid, d, base["signature"], b, exp, src, label=lab, scope=base["scope"], note=note))
    return out


def interlocks():
    hb = "WP4A §12.2 p.48 (interlock NOT (S_hi AND S_lo)); CP §2.6 interlock vectors"
    npc = "WP4A §12.3 pp.48-49 (interlocks NOT (S1 AND S3), NOT (S2 AND S4), S1 IMPLIES S2, S4 IMPLIES S3)"
    d_hb = cdef("il.half_bridge", "STRUCTURAL", "OBJECT", CALL("objects", filt={"role": "PHASE_LEG", "within": "stage"}),
                predicate=OP("not", OP("and", P("state.s_hi"), P("state.s_lo"))))
    s = {k: "BOOL" for k in ("state.s1", "state.s2", "state.s3", "state.s4")}
    d_npc = cdef("il.npc", "STRUCTURAL", "OBJECT", CALL("objects", filt={"role": "PHASE_LEG", "within": "stage"}),
                 predicate=OP("and", OP("not", OP("and", P("state.s1"), P("state.s3"))),
                              OP("not", OP("and", P("state.s2"), P("state.s4"))),
                              OP("implies", P("state.s1"), P("state.s2")), OP("implies", P("state.s4"), P("state.s3"))))
    out = []
    for hi, lo, exp in ((False, False, "PASS"), (True, False, "PASS"), (False, True, "PASS"), (True, True, "FAIL")):
        out.append(cons(f"IL-HB-{int(hi)}{int(lo)}", d_hb, {"state.s_hi": "BOOL", "state.s_lo": "BOOL"},
                        {"state.s_hi@self": hi, "state.s_lo@self": lo}, {"state": exp}, hb, label="SRC",
                        scope=f"{STAGE}/leg[1]"))
    pats = [("P", "1100", "PASS", "SRC"), ("O", "0110", "PASS", "SRC"), ("N", "0011", "PASS", "SRC"),
            ("PO_dead", "0100", "PASS", "SRC"), ("ON_dead", "0010", "PASS", "SRC"), ("ALL_OFF", "0000", "PASS", "SRC"),
            ("S1S3", "1110", "FAIL", "DERIVED"), ("S2S4", "0111", "FAIL", "DERIVED"),
            ("S1notS2", "1000", "FAIL", "DERIVED"), ("S4notS3", "0001", "FAIL", "DERIVED")]
    for name, bits, exp, lab in pats:
        b = {f"state.s{i + 1}@self": bit == "1" for i, bit in enumerate(bits)}
        out.append(cons(f"IL-NPC-{name}", d_npc, s, b, {"state": exp}, npc, label=lab, scope=f"{STAGE}/leg[1]",
                        note=None if lab == "SRC" else "the table's don't-care gates ('—') set to one concrete "
                                                       f"prohibited pattern ({bits} = S1..S4)"))
    return out


# ----------------------------------------------------------------------------------------------- write
def main():
    OUT.mkdir(exist_ok=True)
    groups = {
        "k3": ("K3 truth tables, n-ary folds and comparisons", group_k3()),
        "quantifiers": ("forall / exists / count", group_quantifiers()),
        "aggregation": ("max_over / min_over and governing context", group_aggregation()),
        "interval": ("intervals", group_interval()),
        "errors": ("error channel and UNKNOWN", group_errors()),
        "units": ("units, V7 conversion and affine temperature", group_units()),
        "typecheck": ("type-check rejections (OD01-N1, N2)", group_typecheck()),
        "structure": ("structural functions on the FIXTURE model (owner Q4)", group_structure()),
        "sandbox": ("resource limits and injection", group_sandbox()),
        "tc_vectors": ("TC-01…TC-12 vectors V1–V7 (CP §2.6 as amended by S1 §4.8)",
                       tc01() + tc02() + blocking("TC-03", False) + [tc03_p3()] + blocking("TC-04", True) + tc05()
                       + tc06() + tc07() + tc08() + tc09() + tc10() + tc11() + tc12()),
        "interlocks": ("interlock vectors (14)", interlocks()),
        "result_mapping": ("result mapping rows not covered by a TC vector", group_result_mapping()),
    }
    files = {}
    for name, (title, cases) in groups.items():
        doc = {"group": name, "title": title, "tolerance": TOLERANCE, "cases": cases}
        files[f"cases/{name}.json"] = json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    files["fixtures.json"] = json.dumps(fixtures(), indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    for rel, text in files.items():
        (HERE / rel).write_text(text, encoding="utf-8")
    sums = "".join(f"{hashlib.sha256(files[r].encode()).hexdigest()}  {r}\n" for r in sorted(files))
    (HERE / "SHA256SUMS").write_text(sums, encoding="utf-8")
    total = sum(len(c) for _, c in groups.values())
    print(f"wrote {len(files)} files, {total} cases")


if __name__ == "__main__":
    main()
