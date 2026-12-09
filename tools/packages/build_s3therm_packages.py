"""Build the S3-THERM fixture packages (task S3-THERM, DR-069): params.core 1.6.0, methods.losses 1.1.0 (the loss
methods of 1.0.0 with the SG-ET coupling declared; same frozen kernels), methods.thermal 1.0.0 (G-08
thermal.foster_network with the SG-ET solver policy) and topo.inverters 2.11.0. Run from the repository root:
``python3 tools/packages/build_s3therm_packages.py``. Deterministic; the files are committed and checked by the loader.

SRC: G-08 (equations, item 8 policy ω 0.7 / 0.01 K / 100 iterations / Broyden fallback, item 9 limit), D.14.2 (FIXTURE
thermal data and trace), worksheets ``electrothermal_solve`` (initial guess T_amb + 40 K). Author-chosen and labelled:
the Broyden switch after 5 non-decreasing iterations and the divergence factor 1000 (D.6 gives no values), keys and
placements of the new definitions. No manufacturer data.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
POS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
BIND = {p: f"child:leg[{p[0].upper()}]/S_{p[2:]}" for p in POS}
GROUP = "SG-ET"
TOL = {"rel": 1e-9, "abs": 1e-6}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _def(key, unit, behaviour, label, source, contexts=("DESIGN_WIDE", "OPERATING_POINT"), applies="pos.switch",
         configurability="NOT_SETTABLE", **kw):
    return {"key": key, "bindable_kind": "DESIGN_OBJECT", "applies_to": [applies],
            "quantity_identity": key.split(".", 1)[1], "unit": unit, "value_forms": ["SCALAR"], "contexts": list(contexts),
            "behaviour": behaviour, "configurability": configurability, "source": source, "label": label} | kw


NEW_DEFS = [
    _def("pos.switch.t_case", "degC", "DERIVED", "Case temperature of a device of the position", "G-08 item 5 (T_c)",
         contexts=("OPERATING_POINT",)),
    _def("inv.vsi2l.stage.t_heatsink", "degC", "DERIVED", "Temperature of the heatsink shared by the six positions",
         "G-08 item 5 (T_h)", contexts=("OPERATING_POINT",), applies="inv.vsi2l.stage"),
    _def("pos.switch.r_th_ch", "K/W", "CONSTRAINT", "Case-to-heatsink thermal resistance per device",
         "G-08 item 5 (R_th,ch); H.2", contexts=("DESIGN_WIDE",), read_through={"fact": "r_th_ch"}),
    _def("pos.switch.r_th_jc_diode", "K/W", "CONSTRAINT", "Junction-to-case thermal resistance of the co-packed diode "
         "per device", "G-08 item 5 (R_th,jc,D); H.2", contexts=("DESIGN_WIDE",),
         read_through={"fact": "r_th_jc_diode", "designator": "MAX"}),
    _def("inv.vsi2l.stage.r_th_ha", "K/W", "DESIGN_VARIABLE", "Heatsink-to-ambient thermal resistance of the heatsink "
         "shared by the six positions (no heatsink component model yet)", "G-08 item 5 (R_th,ha)",
         contexts=("DESIGN_WIDE",), applies="inv.vsi2l.stage", configurability="ENTERED", validity={"min": 0}),
    _def("inv.vsi2l.stage.t_amb", "degC", "INPUT", "Ambient (cooling-air) temperature at the stage's heatsink",
         "G-08 item 5 (T_amb); OI-011 (ambient)", contexts=("OPERATING_POINT",), applies="inv.vsi2l.stage",
         configurability="ENTERED"),
    _def("inv.vsi2l.stage.t_j_margin", "K", "CONSTRAINT", "Junction-temperature derating margin below T_j,max "
         "(temperature difference)", "G-08 item 9 ('T_j ≤ T_j,max − derating margin'); entered until a rules.derating "
         "package exists", contexts=("DESIGN_WIDE",), applies="inv.vsi2l.stage", configurability="ENTERED",
         validity={"min": 0}),
]


def params_core() -> dict:
    old = json.loads((FIX / "params.core@1.5.0.json").read_text())
    pkg = copy.deepcopy(old)
    pkg["version"] = "1.6.0"
    pkg["label"] = old["label"] + (
        " Version 1.6.0 (S3-THERM, DR-069; PROPOSED): inputs and outputs of G-08 thermal.foster_network (SRC: G-08 item "
        "5 'P_T(T_j), P_D(T_j), R_th,jc, R_th,ch, R_th,ha, n_positions, T_amb → T_j,T, T_j,D, T_c, T_h'; item 9 "
        "'T_j ≤ T_j,max − derating margin'): case and heatsink temperatures, read-through R_th,ch and R_th,jc of the "
        "diode, the entered heatsink resistance R_th,ha (≥ 0), ambient temperature, and the derating margin (≥ 0, a "
        "temperature difference in K). Keys, units, contexts and attributes FIXTURE where the sources do not state "
        "them. No existing definition is changed.")
    assert not {d["key"] for d in pkg["definitions"]} & {d["key"] for d in NEW_DEFS}
    pkg["definitions"] = pkg["definitions"] + NEW_DEFS
    return pkg


def coupled_losses() -> dict:
    old = json.loads((FIX / "methods.losses@1.0.0.json").read_text())
    keep = []
    for m in old["methods"]:
        if m["method"] == "wave.2l_carrier_based":
            continue                                        # not in the loop: stays 1.0.0
        m = copy.deepcopy(m)
        m["version"] = "1.1.0"
        side = "outputs" if m["method"] == "loss.position_total" else "inputs"
        names = ("p_t_", "p_d_") if side == "outputs" else ("t_j_", "t_jd_")
        for io in m[side]:
            if io["name"].startswith(names):
                io["coupling"] = GROUP
        m["assumptions"] = m["assumptions"] + [
            ("Takes part in solver group SG-ET (D.14.2; G-08 item 8): when thermal.foster_network is resolved the junction "
             "temperatures come from the group; otherwise from entered values (S3-THERM, DR-069)")]
        m["sources"] = m["sources"] + ["Rev 3.0 Part G G-08, Part D D.6, D.11.2, D.14.2"]
        keep.append(m)
    return {"package": "methods.losses", "version": "1.1.0", "package_type": "METHOD", "change_class": "MINOR",
            "label": "S3-THERM (DR-069; PROPOSED). loss.conduction_generic, loss.switching_generic and "
                     "loss.position_total 1.1.0: the methods of methods.losses 1.0.0 with their unchanged frozen kernels "
                     "and vectors, declaring the coupling SG-ET on the junction-temperature inputs and on the device-loss "
                     "totals (D.3.1 'coupling: SG-ET'), so the cycle with thermal.foster_network is a declared solver "
                     "group (D.11.2). wave.2l_carrier_based is not in the loop and stays 1.0.0. Vector curves and manifest "
                     "field values the sources do not state are FIXTURE (as 1.0.0). Status DRAFT.",
            "requires": old["requires"], "methods": keep}


def scalar(name, definition, bind, unit, coupling=None):
    io = {"name": name, "definition": definition, "bind": bind, "form": "SCALAR", "unit": unit, "required": True}
    return io | ({"coupling": coupling} if coupling else {})


def out(name, definition, bind, unit, coupling=None):
    io = {"name": name, "definition": definition, "bind": bind, "form": "SCALAR", "unit": unit, "behaviour": "DERIVED"}
    return io | ({"coupling": coupling} if coupling else {})


def pp(**per):
    o = {}
    for p in POS:
        for k, v in per.items():
            o[f"{k}_{p}"] = v[p] if isinstance(v, dict) else v
    return o


def vec(vid, inputs, expect, source, tol=None):
    v = {"id": vid, "inputs": inputs, "expect": expect, "source": source}
    return v | ({"tolerance_abs": tol} if tol is not None else {})


def thermal_method() -> dict:
    ins = [scalar("t_amb", "inv.vsi2l.stage.t_amb", "self", "degC"),
           scalar("r_th_ha", "inv.vsi2l.stage.r_th_ha", "self", "K/W")]
    outs = []
    for p in POS:
        ins += [scalar(f"p_t_{p}", "pos.switch.p_t", BIND[p], "W", GROUP),
                scalar(f"p_d_{p}", "pos.switch.p_d", BIND[p], "W", GROUP),
                scalar(f"n_{p}", "pos.switch.n_parallel", BIND[p], ""),
                scalar(f"r_jc_{p}", "pos.switch.r_th_jc", BIND[p], "K/W"),
                scalar(f"r_jcd_{p}", "pos.switch.r_th_jc_diode", BIND[p], "K/W"),
                scalar(f"r_ch_{p}", "pos.switch.r_th_ch", BIND[p], "K/W")]
        outs += [out(f"t_j_{p}", "pos.switch.t_j", BIND[p], "degC", GROUP),
                 out(f"t_jd_{p}", "pos.switch.t_j_diode", BIND[p], "degC", GROUP),
                 out(f"t_c_{p}", "pos.switch.t_case", BIND[p], "degC")]
    outs.append(out("t_h", "inv.vsi2l.stage.t_heatsink", "self", "degC"))
    d142 = {"t_amb": 40.0, "r_th_ha": 0.015} | pp(p_t=325.4, p_d=82.9, n=1, r_jc=0.09, r_jcd=0.15, r_ch=0.03)
    t_h = 40.0 + 0.015 * 6 * (325.4 + 82.9)
    t_c = t_h + 0.03 * (325.4 + 82.9)
    two = d142 | {"n_a_hi": 2}
    t_h2 = 40.0 + 0.015 * 7 * (325.4 + 82.9)
    vectors = [
        vec("TV-G08-S3T-01", d142, {"outputs": {"t_h": 76.75, "t_j_a_hi": 118.28, "t_jd_a_hi": 101.44,
                                                "t_j_c_lo": 118.28}},
            "D.14.2 / worksheets TV-G08-001 converged point (SRC): P_T 325.4 W, P_D 82.9 W (rounded), R_th,jc 0.09 / "
            "0.15 K/W, R_th,ch 0.03 K/W, R_th,ha 0.015 K/W, six positions, T_amb 40 °C → T_h 76.75, T_j,T 118.28, "
            "T_j,D 101.44 °C; tolerance 0.05 K for the rounded losses", tol=0.05),
        vec("TV-G08-S3T-02", d142, {"outputs": {"t_c_b_lo": round(t_c, 6), "t_h": round(t_h, 6)}},
            "DERIVED: the G-08 network equations with the D.14.2 data (T_c = T_h + R_th,ch(P_T + P_D))", tol=1e-9),
        vec("TV-G08-S3T-03", two, {"outputs": {"t_h": round(t_h2, 6),
                                               "t_j_a_hi": round(t_h2 + 0.03 * 408.3 + 0.09 * 325.4, 6)}},
            "DERIVED: two parallel devices at one position put twice the device loss on the heatsink (OD-08 a); each "
            "device keeps its own junction and case rise", tol=1e-9),
        vec("TV-G08-S3T-04", d142 | {"t_amb": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown ambient temperature is UNKNOWN_INPUT, never defaulted"),
        vec("TV-G08-S3T-05", d142 | {"r_ch_b_hi": -0.01}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: a negative thermal resistance"),
        vec("TV-G08-S3T-06", d142 | {"n_c_hi": 0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: zero parallel devices"),
        vec("TV-G08-S3T-07", d142 | {"p_t_a_lo": "OUT_OF_MODEL_RANGE"}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED: a withheld loss passes its status on (no temperature without it)"),
    ]
    kfile = KERNELS / "thermal_foster_network_v1_0_0.py"
    return {"method": "thermal.foster_network", "version": "1.0.0", "status": "DRAFT", "kind": "COUPLED",
            "fidelity": "L3", "applies_to": {"object_type": "inv.vsi2l.stage"}, "axis": "context",
            "inputs": ins, "outputs": outs,
            "dimensional_signature": "t_j[degC], t_c[degC], t_h[degC] = f(t_amb[degC], r_th_ha[K/W], p_t[W], p_d[W], "
                                     "n[1], r_jc[K/W], r_jcd[K/W], r_ch[K/W])",
            "assumptions": ["Lumped steady-state network; a shared heatsink for the six positions (G-08 item 4)",
                            "Steady state: the Foster network of each device reduces to R_th,jc (time constants: G-13)",
                            "Per device: T_c = T_h + R_th,ch(P_T + P_D), T_j = T_c + R_th,jc·P (D.14.2)",
                            "n equal parallel devices per position, each with its own R_th,jc and R_th,ch (OD-08 a)",
                            "Owner of solver group SG-ET: one evaluation of Φ; the platform runner iterates (G-08 item 8)"],
            "numerical_policy": {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": TOL},
            "errors": ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "SOLVER_NOT_CONVERGED",
                       "SOLVER_DIVERGED", "OUT_OF_MODEL_RANGE"],
            "solver_group": {
                "group": GROUP, "unknowns": [f"{q}_{p}" for p in POS for q in ("t_j", "t_jd")],
                "method": "FIXED_POINT_RELAXED", "relaxation": 0.7, "tol_abs": 0.01, "tol_rel": 0.0, "max_iter": 100,
                "initial_guess": {"input": "t_amb", "offset": 40.0,
                                  "source": "worksheets electrothermal_solve: T_j = T_amb + 40 K (D.14.2 k = 1: 80 °C at "
                                            "T_amb 40 °C)"},
                "fallback": {"method": "BROYDEN", "after_non_decreasing": 5, "diverge_factor": 1000.0,
                             "source": "D.6 'after k_fp fixed-point iterations without monotone residual decrease'; k_fp "
                                       "= 5 and the divergence factor 1000 are author-chosen (PROPOSED, S3-THERM T-04)"},
                "sources": [("G-08 item 8: fixed point with relaxation ω = 0.7, tolerance 0.01 K, budget 100 iterations; "
                             "Broyden fallback (D.6)")]},
            "test_vectors": vectors,
            "implementation": {"entry": "peep.analysis.methods.kernels.thermal_foster_network_v1_0_0:compute",
                               "source_sha256": sha(kfile)},
            "sources": ["Rev 3.0 Part G G-08", "Rev 3.0 Part D D.6, D.11.3, D.14.2",
                        "worksheets/peep_methods.py electrothermal_solve"]}


def methods_thermal() -> dict:
    return {"package": "methods.thermal", "version": "1.0.0", "package_type": "METHOD", "change_class": "MINOR",
            "label": "S3-THERM (DR-069; PROPOSED). G-08 thermal.foster_network (steady-state network of the six switch "
                     "positions on a shared heatsink) and the policy of solver group SG-ET it owns (G-08 item 8). "
                     "Equations, policy and vectors SRC (Rev 3.0 G-08, D.14.2, worksheets/); fallback thresholds and keys "
                     "FIXTURE / author-chosen. No manufacturer data. Status DRAFT until the owner publishes it.",
            "requires": [{"package_id": "params.core", "version": "1.6.0"}], "methods": [thermal_method()]}


def tj_rule(key, param, label):
    return {"key": key, "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "OBJECT",
            "scope_selector": {"call": "objects", "args": [], "filter": {"role": "CONTROLLED_SWITCH", "within": "stage"}},
            "lhs": {"param": param, "bind": "self"}, "comparator": "LE",
            "rhs": {"op": "sub", "args": [{"param": "pos.switch.t_j_max", "bind": "self"},
                                          {"param": "inv.vsi2l.stage.t_j_margin", "bind": "stage"}]},
            "units": "degC", "context_mode": "EACH_CONTEXT", "severity": "HARD",
            # N-09 "UNKNOWN wherever it depends on … Tj": an entered (ASSUMED) T_j gives UNKNOWN (PR-S3THERM-006)
            "derived_inputs": [param],
            "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
            "justification": {"text": f"Junction-temperature limit of the {label} per switch position and operating point: "
                                      "T_j ≤ T_j,max − derating margin (Rev 3.0 G-08 item 9; S1 T2-08 / N-09, OI-071). "
                                      "T_j,max is the module's rating, read through for transistor and diode",
                              "sources": ["Rev 3.0 G-08 item 9", "S1 Rev 0.2 §8.2 T2-08 (N-09)"]},
            "source_kind": "TOPOLOGY"}


def topo_inverters() -> dict:
    pkg = copy.deepcopy(json.loads((FIX / "topo.inverters@2.7.0.json").read_text()))
    pkg["version"] = "2.11.0"
    pkg["label"] = pkg["label"] + (
        " Version 2.11.0 (S3-THERM, DR-069; PROPOSED; numbered after the 2.8.x and 2.9.x versions that test fixtures publish and 2.10.0 of S3-MAG): topology inv.vsi2l/3w 1.11.0 binds JUNCTION_TEMPERATURE → "
        "thermal.foster_network ^1.0 (G-08; owner of solver group SG-ET), takes the coupled loss methods ^1.1 "
        "(CONDUCTION_LOSS, SWITCHING_LOSS, DEVICE_LOSS_TOTALS), and adds the OBJECT-scoped rules thermal.tj_limit_t and "
        "thermal.tj_limit_d (G-08 item 9; N-09 second half). Nothing else changed.")
    t = pkg["topologies"][0]
    t["revision"] = "1.11.0"
    newer = {"CONDUCTION_LOSS": "loss.conduction_generic", "SWITCHING_LOSS": "loss.switching_generic",
             "DEVICE_LOSS_TOTALS": "loss.position_total"}
    bindings = []
    for b in t["method_bindings"]:
        if b["analysis"] in newer:
            b = b | {"candidates": [{"method": newer[b["analysis"]], "version": "^1.1"}]}
        bindings.append(b)
        if b["analysis"] == "DEVICE_LOSS_TOTALS":
            bindings.append({"analysis": "JUNCTION_TEMPERATURE", "required": False,
                             "candidates": [{"method": "thermal.foster_network", "version": "^1.0"}]})
    t["method_bindings"] = bindings
    t["constraints"] = t["constraints"] + [tj_rule("thermal.tj_limit_t", "pos.switch.t_j", "transistor"),
                                           tj_rule("thermal.tj_limit_d", "pos.switch.t_j_diode", "co-packed diode")]
    return pkg


def main() -> None:
    for name, pkg in (("params.core@1.6.0", params_core()), ("methods.losses@1.1.0", coupled_losses()),
                      ("methods.thermal@1.0.0", methods_thermal()), ("topo.inverters@2.11.0", topo_inverters())):
        (FIX / f"{name}.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
