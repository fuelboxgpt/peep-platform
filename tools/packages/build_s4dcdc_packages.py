"""Build the S4-DCDC package versions (task S4-DCDC, DR-083): the G-06 DC–DC methods on two FIXTURE converter stages,
as knowledge plus two new frozen kernels (NFR-010; S4-NP Q5 allows new kernel files). Run from the repository root:
``python3 tools/packages/build_s4dcdc_packages.py``. Deterministic; the files are committed and checked by the package
loader and by ``tests/contracts/test_s4dcdc_packages.py``.

Owner answers 2026-12-14 20:13 IST: 1b 2a 3a 4a 5a 6a 7a 8a (boost and buck now, the dual active bridge to an OI).

- **Boost** ``dcdc.boost_ccm``: SRC, Rev 3.0 G-06 (equations, assumptions, errors, TV-G06-001) and the worksheets
  (``peep_methods.boost_ccm``).
- **Buck** ``dcdc.buck_ccm``: **FIXTURE equations** — Rev 3.0 G-06 names the method but gives no buck equation and no
  vector; the standard CCM buck relations are used (owner answer Q1 b), and its vectors are FIXTURE, worked by hand.
- **Dual active bridge** ``dcdc.dab_phase_shift``: not built (OI-186) until G-06 gives its equations and vectors.
- The two converter structures are FIXTURE structures (Rev 3.0 gives none; Q2 a): a half-bridge cell, one DC inductor
  and two DC_BUS_2W ports with a common negative rail. No rule (Q5 a); inputs entered on the stage (Q6 a, OI-174).

- **params.core 1.13.0** = 1.12.0 plus ``dcdc.boost.*`` and ``dcdc.buck.*`` (5 entered inputs and 6 derived results
  each).
- **methods.dcdc 1.0.0** (new package): ``dcdc.boost_ccm``, ``dcdc.buck_ccm``, each on its own frozen kernel.
- **topo.dcdc 1.0.0** (new package): position ``pos.dc_inductor``; topologies ``dcdc/boost`` 1.0.0 and ``dcdc/buck``
  1.0.0 (conversion function DC_DC).
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
TAG = "S4-DCDC, DR-083, PROPOSED"
CELLS = {"package_id": "topo.cells", "version": "1.6.0"}
PORTTYPES = {"package_id": "vocab.porttypes", "version": "1.1.0"}
KINDS = {"boost": ("dcdc.boost.stage", "dcdc_boost_ccm_v1_0_0", "dcdc.boost_ccm"),
         "buck": ("dcdc.buck.stage", "dcdc_buck_ccm_v1_0_0", "dcdc.buck_ccm")}
SRC_BOOST = "Rev 3.0 G-06 item 5"
SRC_BUCK = "FIXTURE: standard CCM buck relations (Rev 3.0 G-06 gives none; S4-DCDC Q1 b)"


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _sha(module: str) -> str:
    return hashlib.sha256((KERNELS / f"{module}.py").read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------------ params.core
POS = {"min": 0, "min_exclusive": True}
RIPPLE = {"min": 0, "min_exclusive": True}


def _d(kind, name, unit, quantity, label, *, behaviour="INPUT", validity=None):
    stage = KINDS[kind][0]
    d = {"key": f"dcdc.{kind}.{name}", "bindable_kind": "DESIGN_OBJECT", "applies_to": [stage],
         "quantity_identity": f"dcdc.{quantity}", "unit": unit, "value_forms": ["SCALAR"],
         "contexts": ["DESIGN_WIDE", "OPERATING_POINT"], "behaviour": behaviour,
         "configurability": "ENTERED" if behaviour == "INPUT" else "NOT_SETTABLE",
         "source": SRC_BOOST if kind == "boost" else SRC_BUCK, "label": f"{label} ({TAG})"}
    if validity:
        d["validity"] = validity
    return d


def _defs(kind: str) -> list[dict]:
    lo, hi = ("input", "output") if kind == "boost" else ("output", "input")
    cur = "i_in" if kind == "boost" else "i_out"
    return [
        _d(kind, "v_lo", "V", "v_lo", f"Low-side DC voltage, the converter {lo} (port DC_LO)", validity=POS),
        _d(kind, "v_hi", "V", "v_hi", f"High-side DC voltage, the converter {hi} (port DC_HI)", validity=POS),
        _d(kind, "p", "W", "p", "Power through the converter, ideal switches (input = output)", validity=POS),
        _d(kind, "f_sw", "Hz", "f_sw", "Switching frequency", validity=POS),
        _d(kind, "ripple_frac", "", "ripple_frac", "Peak-to-peak inductor ripple as a fraction of the mean inductor "
           "current (design variable; 2 or more is not CCM)", validity=RIPPLE),
        _d(kind, "duty", "", "duty", "Duty cycle of the controlled switch", behaviour="DERIVED"),
        _d(kind, cur, "A", cur, f"Mean inductor current (the {lo} current)",
           behaviour="DERIVED"),
        _d(kind, "di", "A", "di", "Peak-to-peak inductor ripple current", behaviour="DERIVED"),
        _d(kind, "l", "H", "l", "Inductance needed for the ripple", behaviour="DERIVED"),
        _d(kind, "i_pk", "A", "i_pk", "Peak inductor current", behaviour="DERIVED"),
        _d(kind, "i_l_rms", "A", "i_l_rms", "RMS inductor current", behaviour="DERIVED"),
    ]


NEW_DEFS = _defs("boost") + _defs("buck")


def params_core() -> dict:
    old = load("params.core@1.12.0")
    pkg = copy.deepcopy(old)
    pkg["version"], pkg["change_class"] = "1.13.0", "MINOR"
    have = {d["key"] for d in pkg["definitions"]}
    assert not have & {d["key"] for d in NEW_DEFS}
    pkg["definitions"] += copy.deepcopy(NEW_DEFS)
    pkg["label"] = old["label"] + (
        " Version 1.13.0 (S4-DCDC, DR-083; PROPOSED): adds the DC–DC definitions dcdc.boost.* (G-06, SRC) and "
        "dcdc.buck.* (FIXTURE equations) (owner answers 1b 2a–8a of 2026-12-14).")
    return pkg


# ------------------------------------------------------------------------------------------------------ methods.dcdc
NUMERIC = {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": {"rel": 1e-12, "abs": 1e-09}}
ERRORS = ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MODEL_NOT_APPLICABLE"]


def _io(name, definition, unit, **extra) -> dict:
    return {"name": name, "definition": definition, "bind": "self", "form": "SCALAR", "unit": unit, **extra}


def _expect(d, cur, di, l_h, ipk, rms, cur_name):
    return {"outputs": {"d": d, cur_name: cur, "di": di, "l": l_h, "i_pk": ipk, "i_l_rms": rms}}


def boost() -> dict:
    stage, module, key = KINDS["boost"]
    base = {"v_in": 480, "v_out": 750, "p": 104.2e3, "f_sw": 20e3, "ripple": 0.3}
    return {
        "method": key, "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION", "fidelity": "L1",
        "applies_to": {"object_type": stage}, "axis": "context",
        "inputs": [_io("v_in", "dcdc.boost.v_lo", "V", required=True), _io("v_out", "dcdc.boost.v_hi", "V", required=True),
                   _io("p", "dcdc.boost.p", "W", required=True), _io("f_sw", "dcdc.boost.f_sw", "Hz", required=True),
                   _io("ripple", "dcdc.boost.ripple_frac", "", required=True)],
        "outputs": [_io("d", "dcdc.boost.duty", "", behaviour="DERIVED"),
                    _io("i_in", "dcdc.boost.i_in", "A", behaviour="DERIVED"),
                    _io("di", "dcdc.boost.di", "A", behaviour="DERIVED"),
                    _io("l", "dcdc.boost.l", "H", behaviour="DERIVED"),
                    _io("i_pk", "dcdc.boost.i_pk", "A", behaviour="DERIVED"),
                    _io("i_l_rms", "dcdc.boost.i_l_rms", "A", behaviour="DERIVED")],
        "dimensional_signature": "d[1], i_in[A], di[A], l[H], i_pk[A], i_l_rms[A] = f(v_in[V], v_out[V], p[W], f_sw[Hz], "
                                 "ripple[1])",
        "assumptions": ["Continuous conduction, ideal switches, volt-second balance (G-06 items 2, 4)",
                        "Ripple fraction is a design variable: ΔI = r·I_in (G-06 item 4)",
                        "V_out ≤ V_in and r ≥ 2 (not CCM) are MODEL_NOT_APPLICABLE with a note (G-06 item 10; Q4 a)",
                        "Device stresses go to G-07 and the inductor design to G-10; no rule here (Q5 a)"],
        "numerical_policy": copy.deepcopy(NUMERIC), "errors": list(ERRORS),
        "test_vectors": [
            {"id": "TV-G06-001", "inputs": dict(base),
             "expect": _expect(0.36, 217.083333333, 65.125, 1.326679463e-4, 249.645833333, 217.895875163, "i_in"),
             "tolerance_abs": 1e-6,
             "source": "worksheets TV-G06-001 (SRC, G-06 example: D 0.36, I_in 217.08 A, ΔI 65.12 A, L 133 µH, "
                       "Î 249.65 A, I_L,rms 217.9 A)"},
            {"id": "TV-S4DCDC-BO-N1", "inputs": {**base, "v_out": 480}, "expect": {"status": "MODEL_NOT_APPLICABLE"},
             "source": "SRC G-06 item 10: boost with V_out ≤ V_in"},
            {"id": "TV-S4DCDC-BO-N2", "inputs": {**base, "ripple": 2.0}, "expect": {"status": "MODEL_NOT_APPLICABLE"},
             "source": "SRC G-06 item 10 (DCM detected): ripple fraction 2 reaches zero current"},
            {"id": "TV-S4DCDC-BO-N3", "inputs": {**base, "f_sw": 0}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
             "source": "DERIVED negative vector: f_sw ≤ 0"},
            {"id": "TV-S4DCDC-BO-N4", "inputs": {**base, "p": None}, "expect": {"status": "UNKNOWN_INPUT"},
             "source": "DERIVED negative vector: UNKNOWN is never defaulted"}],
        "implementation": {"entry": f"peep.analysis.methods.kernels.{module}:compute", "source_sha256": _sha(module)},
        "sources": ["Rev 3.0 Part G G-06", "worksheets peep_methods.boost_ccm", "S4-DCDC Q3 (a), Q4 (a)"],
    }


def buck() -> dict:
    stage, module, key = KINDS["buck"]
    base = {"v_in": 750, "v_out": 480, "p": 104.2e3, "f_sw": 20e3, "ripple": 0.3}
    second = {"v_in": 800, "v_out": 600, "p": 60e3, "f_sw": 50e3, "ripple": 0.4}
    return {
        "method": key, "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION", "fidelity": "L1",
        "applies_to": {"object_type": stage}, "axis": "context",
        "inputs": [_io("v_in", "dcdc.buck.v_hi", "V", required=True), _io("v_out", "dcdc.buck.v_lo", "V", required=True),
                   _io("p", "dcdc.buck.p", "W", required=True), _io("f_sw", "dcdc.buck.f_sw", "Hz", required=True),
                   _io("ripple", "dcdc.buck.ripple_frac", "", required=True)],
        "outputs": [_io("d", "dcdc.buck.duty", "", behaviour="DERIVED"),
                    _io("i_out", "dcdc.buck.i_out", "A", behaviour="DERIVED"),
                    _io("di", "dcdc.buck.di", "A", behaviour="DERIVED"),
                    _io("l", "dcdc.buck.l", "H", behaviour="DERIVED"),
                    _io("i_pk", "dcdc.buck.i_pk", "A", behaviour="DERIVED"),
                    _io("i_l_rms", "dcdc.buck.i_l_rms", "A", behaviour="DERIVED")],
        "dimensional_signature": "d[1], i_out[A], di[A], l[H], i_pk[A], i_l_rms[A] = f(v_in[V], v_out[V], p[W], "
                                 "f_sw[Hz], ripple[1])",
        "assumptions": [("FIXTURE equations: Rev 3.0 G-06 names dcdc.buck_ccm but gives no buck equation or vector; "
                         "standard CCM buck relations D = V_out/V_in, L = V_out(1 − D)/(f_sw·ΔI) (owner answer Q1 b)"),
                        "Continuous conduction, ideal switches; ΔI = r·I_out (the ripple fraction is a design variable)",
                        "V_in ≤ V_out and r ≥ 2 (not CCM) are MODEL_NOT_APPLICABLE with a note (Q4 a)",
                        "Device stresses go to G-07 and the inductor design to G-10; no rule here (Q5 a)"],
        "numerical_policy": copy.deepcopy(NUMERIC), "errors": list(ERRORS),
        "test_vectors": [
            {"id": "TV-S4DCDC-BU-01", "inputs": dict(base),
             "expect": _expect(0.64, 217.083333333, 65.125, 1.326679463e-4, 249.645833333, 217.895875163, "i_out"),
             "tolerance_abs": 1e-6,
             "source": "FIXTURE by hand (standard CCM buck): the TV-G06-001 boost run backwards, 750 V → 480 V; D 0.64"},
            {"id": "TV-S4DCDC-BU-02", "inputs": dict(second),
             "expect": _expect(0.75, 100.0, 40.0, 7.5e-5, 120.0, 100.664459135, "i_out"), "tolerance_abs": 1e-6,
             "source": "FIXTURE by hand: 800 V → 600 V, 60 kW, 50 kHz, r 0.4: D 0.75, ΔI 40 A, L 75 µH, "
                       "I_L,rms √(100² + 40²/12) A"},
            {"id": "TV-S4DCDC-BU-N1", "inputs": {**base, "v_out": 750}, "expect": {"status": "MODEL_NOT_APPLICABLE"},
             "source": "FIXTURE negative vector: buck with V_in ≤ V_out"},
            {"id": "TV-S4DCDC-BU-N2", "inputs": {**base, "ripple": 2.5}, "expect": {"status": "MODEL_NOT_APPLICABLE"},
             "source": "FIXTURE negative vector: ripple fraction ≥ 2 is not CCM"},
            {"id": "TV-S4DCDC-BU-N3", "inputs": {**base, "v_in": -750}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
             "source": "DERIVED negative vector: V_in ≤ 0"},
            {"id": "TV-S4DCDC-BU-N4", "inputs": {**base, "ripple": None}, "expect": {"status": "UNKNOWN_INPUT"},
             "source": "DERIVED negative vector: UNKNOWN is never defaulted"}],
        "implementation": {"entry": f"peep.analysis.methods.kernels.{module}:compute", "source_sha256": _sha(module)},
        "sources": ["Rev 3.0 Part G G-06 (method name only)", "FIXTURE: standard CCM buck relations",
                    "S4-DCDC Q1 (b), Q3 (a), Q4 (a)"],
    }


def methods_dcdc() -> dict:
    return {
        "package": "methods.dcdc", "version": "1.0.0", "package_type": "METHOD", "change_class": "MINOR",
        "label": (f"S4-DCDC ({TAG}). G-06 DC–DC methods on two FIXTURE converter stages: dcdc.boost_ccm (equations and "
                  "golden vector SRC, Rev 3.0 G-06 / TV-G06-001) and dcdc.buck_ccm (FIXTURE equations and vectors: the "
                  "standard CCM buck relations, Rev 3.0 gives none; owner answer Q1 b of 2026-12-14), each on a new "
                  "frozen kernel. dcdc.dab_phase_shift is not built (OI-186). Status DRAFT until the owner publishes "
                  "it (DR-055 item 2)."),
        "requires": [{"package_id": "params.core", "version": "1.13.0"}],
        "methods": [boost(), buck()],
    }


# ------------------------------------------------------------------------------------------------------ topo.dcdc
def pos_inductor() -> dict:
    return {"key": "pos.dc_inductor", "kind": "LEAF",
            "label": (f"DC inductor of a DC–DC converter (the input inductor of the boost, the output inductor of the "
                      f"buck); terminals A and B. No component type is assignable to its roles yet (OI-187). {TAG}"),
            "terminals": [{"name": "A", "nature": "POWER", "direction": "PASSIVE"},
                          {"name": "B", "nature": "POWER", "direction": "PASSIVE"}]}


def _stage(kind: str) -> dict:
    key = KINDS[kind][0]
    role, slot = ("INPUT_INDUCTOR", "l_in") if kind == "boost" else ("OUTPUT_INDUCTOR", "l_out")
    side = "low side (input) → high side (output)" if kind == "boost" else "high side (input) → low side (output)"
    flow = ("DC_LO", "DC_HI") if kind == "boost" else ("DC_HI", "DC_LO")
    return {
        "key": key, "kind": "COMPOSITE",
        "label": (f"Stage root of dcdc/{kind}: one half-bridge cell and one DC inductor, {side}, common negative rail; "
                  "two DC_BUS_2W ports (FIXTURE structure, no source gives one; owner answer Q2 (a) of 2026-12-14). "
                  f"{TAG}"),
        "terminals": [{"name": "LO_P", "nature": "POWER", "boundary": True},
                      {"name": "HI_P", "nature": "POWER", "boundary": True},
                      {"name": "N", "nature": "POWER", "boundary": True}],
        "ports": [{"name": "DC_LO", "type": "DC_BUS_2W", "members": {"pos": "LO_P", "neg": "N"},
                   "power_flow": "IN" if flow[0] == "DC_LO" else "OUT"},
                  {"name": "DC_HI", "type": "DC_BUS_2W", "members": {"pos": "HI_P", "neg": "N"},
                   "power_flow": "IN" if flow[0] == "DC_HI" else "OUT"},
                  {"name": "GATE_HI", "type": "GATE_DRIVE", "members": {"ctrl": "cell.G_HI", "ref": "cell.GR_HI"}},
                  {"name": "GATE_LO", "type": "GATE_DRIVE", "members": {"ctrl": "cell.G_LO", "ref": "cell.GR_LO"}}],
        "slots": [{"name": "cell", "type": "cell.halfbridge", "ordinal": 1},
                  {"name": slot, "type": "pos.dc_inductor", "role": role, "ordinal": 2}],
        "nets": [{"name": "HI_P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.HI_P", "cell.P"]},
                 {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "cell.N"]},
                 {"name": "SW", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
                  "members": ["cell.MID", f"{slot}.B" if kind == "boost" else f"{slot}.A"]},
                 {"name": "LO_P", "domain": "DC_RAIL_LO", "potential": "FLOATING",
                  "members": ["self.LO_P", f"{slot}.A" if kind == "boost" else f"{slot}.B"]}],
    }


def _topology(kind: str) -> dict:
    stage, _, method = KINDS[kind]
    flow = {"DC_LO": "IN", "DC_HI": "OUT"} if kind == "boost" else {"DC_HI": "IN", "DC_LO": "OUT"}
    return {"key": "dcdc", "conversion_function": "DC_DC", "family": "NON_ISOLATED", "isolation": "NONE",
            "power_flow_capability": "UNI", "variant": kind, "revision": "1.0.0", "change_class": "MINOR",
            "root": stage, "operating_modes": [{"key": "BOOSTING" if kind == "boost" else "BUCKING", "flow": flow}],
            "constraints": [],
            "method_bindings": [{"analysis": "DCDC_CCM", "required": True,
                                 "candidates": [{"method": method, "version": "^1.0"}]}]}


def topo_dcdc() -> dict:
    return {
        "package": "topo.dcdc", "version": "1.0.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": (f"S4-DCDC ({TAG}). FIXTURE non-isolated DC–DC converters (Rev 3.0 gives no structure; owner answers "
                  "1b 2a–8a of 2026-12-14): dcdc/boost 1.0.0 (G-06 SRC method) and dcdc/buck 1.0.0 (FIXTURE "
                  "equations), each a half-bridge cell, one DC inductor and two DC_BUS_2W ports. No rule (Q5 a). The "
                  "dual active bridge is not built (OI-186)."),
        "requires": [dict(CELLS), dict(PORTTYPES)],
        "object_types": [pos_inductor(), _stage("boost"), _stage("buck")],
        "topologies": [_topology("boost"), _topology("buck")],
    }


BUILDS = {"params.core@1.13.0": params_core, "methods.dcdc@1.0.0": methods_dcdc, "topo.dcdc@1.0.0": topo_dcdc}


def main() -> None:
    for ref, build in BUILDS.items():
        (FIX / f"{ref}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", ref)


if __name__ == "__main__":
    main()
