"""Build the S4-REC package versions (task S4-REC, DR-080): the six-pulse diode bridge as the first AC_DC stage, the G-02
rectifier methods on that stage and the active-front-end method ``rec.afe_boost``, as knowledge only (NFR-010). Run
from the repository root: ``python3 tools/packages/build_s4rec_packages.py``. Deterministic; the files are committed and
checked by the package loader and by ``tests/contracts/test_s4rec_packages.py``.

Source: Rev 3.0 G-02 (equations, assumptions, errors, TV-G02-001…004, the AFE paragraph), G-04 (the linear-modulation
relation the AFE paragraph points to), F.1 (conversion function AC_DC; ObjectType ``pos.diode``). Rev 3.0 gives no
rectifier structure: the bridge below is a FIXTURE structure approved by the owner (pre-build card Q1–Q7 all (a),
2026-12-14 03:28 IST, ``tasks/S4-REC/DECISIONS.md``). Nothing here is manufacturer data.

- **params.core 1.10.0** = 1.9.0 plus ``port.ac_3ph.l_c`` (commutation inductance at the AC input) and the three
  AFE definitions ``rec.afe.modulation``, ``rec.afe.headroom``, ``rec.afe.v_ll_in``, ``rec.afe.v_dc_min`` (for a future AFE stage type
  ``rec.afe.stage``; no topology carries it yet, Q2 a).
- **methods.rectifier 1.1.0**: ``rec.six_pulse_diode`` 1.1.0 and ``rec.six_pulse_with_overlap`` 1.1.0 on the rectifier
  stage ``rec.b6.stage`` (AC_IN in, DC_OUT out; Q3 a), same frozen kernels and vectors as 1.0.0 (which stays in 1.0.0
  for the inverter placement of S3); ``rec.afe_boost`` 1.0.0, method only (Q2 a), on the frozen ``dc.min_voltage_2l``
  kernel (G-02: "the same G-04 relation applies with the input as the output").
- **topo.rectifiers 1.0.0** (new package): ``cell.diode_leg`` (two ``pos.diode`` of topo.cells 1.5.0, role
  RECTIFIER_DIODE; kept out of topo.cells, Q1 a) and topology ``rec.b6/diode`` 1.0.0 with the HARD rule
  ``rec.tc01_dc_out`` (Q5 a). AC terminals are not required (Q4 a). No loss or thermal binding (Q6 a).
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
TAG = "S4-REC, DR-080, PROPOSED"
STAGE = "rec.b6.stage"
AFE = "rec.afe.stage"
PORTTYPES = {"package_id": "vocab.porttypes", "version": "1.1.0"}


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------------ params.core
NEW_DEFS = [
    {"key": "port.ac_3ph.l_c", "bindable_kind": "PORT_INSTANCE", "applies_to": ["AC_3PH_3W"],
     "quantity_identity": "ac.l_c", "unit": "H", "value_forms": ["SCALAR"], "contexts": ["DESIGN_WIDE", "OPERATING_POINT"],
     "behaviour": "INPUT", "configurability": "ENTERED", "source": "G-02 item 5 (L_c); S4-REC Q3 (a)",
     "label": f"Commutation (source) inductance per phase at the AC input of a rectifier ({TAG})"},
    {"key": "rec.afe.modulation", "bindable_kind": "DESIGN_OBJECT", "applies_to": [AFE],
     "quantity_identity": "stage.modulation", "value_forms": ["ENUM"], "enum_values": ["SPWM", "SPWM_3H", "SVPWM", "DPWM60"],
     "contexts": ["DESIGN_WIDE"], "behaviour": "INPUT", "configurability": "SELECTABLE",
     "source": "G-02 AFE paragraph (SPWM or SVPWM bound); G-04; S4-REC Q2 (a)",
     "label": f"Modulation of an active front end (no AFE stage type is shipped yet; {TAG})"},
    {"key": "rec.afe.headroom", "bindable_kind": "DESIGN_OBJECT", "applies_to": [AFE],
     "quantity_identity": "stage.headroom", "unit": "", "value_forms": ["SCALAR"], "contexts": ["DESIGN_WIDE"],
     "behaviour": "INPUT", "configurability": "ENTERED", "validity": {"min": 0},
     "source": "G-02 AFE paragraph ('plus headroom'); G-04 item 5",
     "label": f"Declared voltage headroom (fraction) of an active front end ({TAG})"},
    {"key": "rec.afe.v_ll_in", "bindable_kind": "DESIGN_OBJECT", "applies_to": [AFE],
     "quantity_identity": "ac.v_ll_rms", "unit": "V", "value_forms": ["SCALAR"],
     "contexts": ["DESIGN_WIDE", "OPERATING_POINT"], "behaviour": "INPUT", "configurability": "ENTERED",
     "validity": {"min": 0, "min_exclusive": True},
     "source": "G-02 AFE paragraph (V_LL the AFE boosts above); the method's validity limit v_ll_req > 0 is "
               "declared on its definition (PR-S2ST-003 class)",
     "label": f"Highest line-to-line RMS input voltage an active front end boosts above ({TAG})"},
    {"key": "rec.afe.v_dc_min", "bindable_kind": "DESIGN_OBJECT", "applies_to": [AFE],
     "quantity_identity": "stage.v_dc_min", "unit": "V", "value_forms": ["SCALAR"],
     "contexts": ["DESIGN_WIDE", "OPERATING_POINT"], "behaviour": "DERIVED", "configurability": "NOT_SETTABLE",
     "source": "G-02 AFE paragraph (rec.afe_boost output)",
     "label": f"Lowest DC voltage set-point of an active front end in linear modulation ({TAG})"},
]


def params_core() -> dict:
    old = load("params.core@1.9.0")
    pkg = copy.deepcopy(old)
    pkg["version"], pkg["change_class"] = "1.10.0", "MINOR"
    have = {d["key"] for d in pkg["definitions"]}
    assert not have & {d["key"] for d in NEW_DEFS}
    pkg["definitions"] += copy.deepcopy(NEW_DEFS)
    pkg["label"] = old["label"] + (
        " Version 1.10.0 (S4-REC, DR-080; PROPOSED): adds port.ac_3ph.l_c and the active-front-end definitions "
        "rec.afe.modulation, rec.afe.headroom, rec.afe.v_ll_in, rec.afe.v_dc_min (owner answers Q2 (a), Q3 (a) of 2026-12-14).")
    return pkg


# ------------------------------------------------------------------------------------------------ methods.rectifier
def _io(name, definition, bind, unit=None, form="SCALAR", **extra) -> dict:
    d = {"name": name, "definition": definition, "bind": bind, "form": form}
    if unit is not None:
        d["unit"] = unit
    d.update(extra)
    return d


def afe_vectors() -> list[dict]:
    """G-02 AFE paragraph through the G-04 relation: V_dc ≥ 2√2/(√3·m_max)·V_LL,max·(1 + headroom)."""
    v = 415 * 1.1
    spwm = 2 * math.sqrt(2) / math.sqrt(3) * v
    svpwm = math.sqrt(2) * v
    return [
        {"id": "TV-S4REC-AFE-01", "inputs": {"v_ll_req": v, "modulation": "SPWM", "headroom": 0},
         "expect": {"outputs": {"v_dc_min": round(spwm, 4)}}, "tolerance_abs": 0.01,
         "source": "DERIVED (G-02 AFE paragraph, SPWM bound V_LL,max·2√2/√3 at 415 V + 10 % = 456.5 V)"},
        {"id": "TV-S4REC-AFE-02", "inputs": {"v_ll_req": v, "modulation": "SVPWM", "headroom": 0},
         "expect": {"outputs": {"v_dc_min": round(svpwm, 4)}}, "tolerance_abs": 0.01,
         "source": "DERIVED (G-02 AFE paragraph, SVPWM bound √2·V_LL,max at 456.5 V)"},
        {"id": "TV-S4REC-AFE-03", "inputs": {"v_ll_req": v, "modulation": "SVPWM", "headroom": 0.05},
         "expect": {"outputs": {"v_dc_min": round(svpwm * 1.05, 4)}}, "tolerance_abs": 0.01,
         "source": "DERIVED (G-02 AFE paragraph 'plus headroom': 5 % headroom on the SVPWM bound)"},
        {"id": "TV-S4REC-AFE-N1", "inputs": {"v_ll_req": v, "modulation": "DPWM60", "headroom": 0},
         "expect": {"status": "MODEL_NOT_APPLICABLE"}, "source": "DERIVED negative vector (G-04 item 10: no linear closed form)"},
        {"id": "TV-S4REC-AFE-N2", "inputs": {"v_ll_req": 0, "modulation": "SVPWM", "headroom": 0},
         "expect": {"status": "PARAM_RANGE_VIOLATION"}, "source": "DERIVED negative vector: V_LL ≤ 0"},
        {"id": "TV-S4REC-AFE-N3", "inputs": {"v_ll_req": None, "modulation": "SVPWM", "headroom": 0},
         "expect": {"status": "UNKNOWN_INPUT"}, "source": "DERIVED negative vector: UNKNOWN is never defaulted"},
    ]


def methods_rectifier() -> dict:
    old = load("methods.rectifier@1.0.0")
    by = {m["method"]: m for m in old["methods"]}
    diode = copy.deepcopy(by["rec.six_pulse_diode"])
    diode["version"] = "1.1.0"
    diode["applies_to"] = {"object_type": STAGE}
    diode["inputs"] = [_io("v_ll", "port.ac_3ph.v_ll_rms", "port:AC_IN", "V", required=True)]
    diode["outputs"] = [_io("v_d0", "port.dc_bus.v_d0", "port:DC_OUT", "V", behaviour="DERIVED"),
                        _io("v_peak", "port.dc_bus.v_peak", "port:DC_OUT", "V", behaviour="DERIVED")]
    diode["sources"] = [*diode["sources"], "S4-REC Q3 (a): placed on the rectifier stage rec.b6.stage"]
    over = copy.deepcopy(by["rec.six_pulse_with_overlap"])
    over["version"] = "1.1.0"
    over["applies_to"] = {"object_type": STAGE}
    over["inputs"] = [_io("v_ll", "port.ac_3ph.v_ll_rms", "port:AC_IN", "V", required=True),
                      _io("f", "port.ac_3ph.f", "port:AC_IN", "Hz", required=True),
                      _io("l_c", "port.ac_3ph.l_c", "port:AC_IN", "H", required=True),
                      _io("i_d", "port.dc_bus.i_dc", "port:DC_OUT", "A", required=True)]
    over["outputs"] = [_io("v_d", "port.dc_bus.v_dc", "port:DC_OUT", "V", behaviour="DERIVED"),
                       _io("v_drop", "port.dc_bus.v_overlap_drop", "port:DC_OUT", "V", behaviour="DERIVED")]
    over["sources"] = [*over["sources"], "S4-REC Q3 (a): placed on the rectifier stage rec.b6.stage"]
    dcmin = next(m for m in load("methods.modulation@1.0.0")["methods"] if m["method"] == "dc.min_voltage_2l")
    afe = {
        "method": "rec.afe_boost", "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION", "fidelity": "L1",
        "applies_to": {"object_type": AFE}, "axis": "context",
        "inputs": [_io("v_ll_req", "rec.afe.v_ll_in", "self", "V", required=True),
                   _io("modulation", "rec.afe.modulation", "self", form="ENUM", required=True,
                       enum_values=["SPWM", "SPWM_3H", "SVPWM", "DPWM60"]),
                   _io("headroom", "rec.afe.headroom", "self", "", required=True)],
        "outputs": [_io("v_dc_min", "rec.afe.v_dc_min", "self", "V", behaviour="DERIVED")],
        "dimensional_signature": "v_dc_min[V] = f(v_ll_req[V], headroom[1], modulation)",
        "validity_domain": copy.deepcopy(dcmin["validity_domain"]),
        "assumptions": [
            ("Active front end in linear modulation; the DC voltage is a control set-point bounded below by the G-04 "
             "relation with the AC input as the 'output' (G-02 AFE paragraph)"),
            "V_LL is the input voltage of the operating point; the envelope corner with the highest input governs",
            "Input current THD and PF are controlled quantities with their own constraints, not computed here",
        ],
        "numerical_policy": copy.deepcopy(dcmin["numerical_policy"]),
        "errors": list(dcmin["errors"]),
        "implementation": copy.deepcopy(dcmin["implementation"]),
        "sources": ["Rev 3.0 Part G G-02 (AFE paragraph)", "Rev 3.0 Part G G-04", "RC-031",
                    "S4-REC Q2 (a): method only, on the frozen dc.min_voltage_2l kernel; no AFE topology yet"],
        "test_vectors": afe_vectors(),
    }
    return {
        "package": "methods.rectifier", "version": "1.1.0", "package_type": "METHOD", "change_class": "MINOR",
        "label": (f"S4-REC ({TAG}). rec.six_pulse_diode 1.1.0 and rec.six_pulse_with_overlap 1.1.0 on the rectifier "
                  "stage rec.b6.stage (AC_IN → DC_OUT; owner answer Q3 (a) of 2026-12-14), same frozen kernels and "
                  "vectors as 1.0.0, which keeps the S3 placement at the inverter's DC_IN. rec.afe_boost 1.0.0 (G-02 "
                  "AFE paragraph) as a method only (Q2 (a)) on the frozen dc.min_voltage_2l kernel. Status DRAFT until "
                  "the owner publishes it (DR-055 item 2). Equations and golden vectors SRC (Rev 3.0 Part G G-02); manifest "
                  "field values the sources do not state (tolerances, input bindings, object type) FIXTURE. No "
                  "manufacturer data."),
        "requires": [{"package_id": "params.core", "version": "1.10.0"}],
        "methods": [diode, over, afe],
    }


# --------------------------------------------------------------------------------------------------- topo.rectifiers
def cell_diode_leg() -> dict:
    return {
        "key": "cell.diode_leg",
        "kind": "COMPOSITE",
        "label": ("One phase leg of a six-pulse diode bridge: D_hi from MID to P and D_lo from N to MID (FIXTURE structure, "
                  "no source gives one; owner answer Q1 (a) of 2026-12-14). Role RECTIFIER_DIODE: no component type is "
                  f"assignable to it yet (no loss or thermal model, Q6 (a)). {TAG}"),
        "terminals": [{"name": n, "nature": "POWER", "boundary": True} for n in ("P", "N", "MID")],
        "slots": [{"name": "D_hi", "type": "pos.diode", "role": "RECTIFIER_DIODE", "ordinal": 1},
                  {"name": "D_lo", "type": "pos.diode", "role": "RECTIFIER_DIODE", "ordinal": 2}],
        "nets": [{"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "D_hi.K"]},
                 {"name": "MID", "domain": "AC_PHASE", "members": ["self.MID", "D_hi.A", "D_lo.K"]},
                 {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "D_lo.A"]}],
    }


def _stage() -> dict:
    return {
        "key": STAGE,
        "kind": "COMPOSITE",
        "label": ("Stage root of rec.b6/diode: three-phase six-pulse diode bridge (G-02; FIXTURE structure, owner answer "
                  "Q1 (a) of 2026-12-14). Ports AC_IN (AC_3PH_3W, power in) and DC_OUT (DC_BUS_2W, power out). The AC "
                  "terminals are not required (Q4 (a): sys.product_root 1.0.0 has no AC input, OI-173). "
                  f"{TAG}"),
        "terminals": [{"name": "P", "nature": "POWER", "boundary": True},
                      {"name": "N", "nature": "POWER", "boundary": True},
                      {"name": "AC", "nature": "POWER", "boundary": True, "index": "PHASE", "required": False}],
        "ports": [{"name": "AC_IN", "type": "AC_3PH_3W", "members": {"a": "AC[A]", "b": "AC[B]", "c": "AC[C]"},
                   "power_flow": "IN"},
                  {"name": "DC_OUT", "type": "DC_BUS_2W", "members": {"pos": "P", "neg": "N"}, "power_flow": "OUT"}],
        "slots": [{"name": "leg", "type": "cell.diode_leg", "index": "PHASE", "ordinal": 1}],
        "nets": [{"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "leg[*].P"]},
                 {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "leg[*].N"]},
                 {"name": "MID", "index": "PHASE", "domain": "AC_PHASE", "members": ["self.AC[p]", "leg[p].MID"]}],
    }


TC01_DC_OUT = {
    "key": "rec.tc01_dc_out", "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "STAGE",
    "scope_selector": {"call": "objects", "args": [], "filter": {"role": "STAGE", "within": "stage"}},
    "lhs": {"param": "port.dc_bus.v_dc", "bind": "self:DC_OUT"},
    "comparator": "GE",
    "rhs": {"param": "port.dc_bus.v_dc_lo", "bind": "self:DC_OUT"},
    "units": "V", "context_mode": "EACH_CONTEXT", "severity": "HARD", "derived_inputs": ["port.dc_bus.v_dc"],
    "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
    "justification": {
        "text": ("The rectified DC voltage at DC_OUT is at least the lowest DC-link voltage the design relies on, per "
                 "operating point: V_d ≥ V_dc,lo (G-02 item 9: the rectifier feeds TC-01 and TC-05; REV §11.2 "
                 "engineering consequence; owner answer Q5 (a) of 2026-12-14). Values are not carried across a port "
                 "binding, so the link to the inverter's TC-05 is OI-174."),
        "sources": ["Rev 3.0 G-02 item 9", "Rev 3.0 G-02 engineering consequence (REV §11.2)", "S4-REC Q5 (a)"]},
    "source_kind": "TOPOLOGY",
}


def topo_rectifiers() -> dict:
    return {
        "package": "topo.rectifiers", "version": "1.0.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": (f"S4-REC ({TAG}). The three-phase six-pulse diode bridge rec.b6/diode 1.0.0, the first AC_DC topology "
                  "(FIXTURE structure; Rev 3.0 gives none; owner answers Q1–Q7 (a) of 2026-12-14). Its leg type "
                  "cell.diode_leg is kept here, not in topo.cells (Q1 (a)). Methods: G-02 rec.six_pulse_* 1.1.0; rule "
                  "rec.tc01_dc_out (HARD). No loss or thermal model of the bridge diodes (Q6 (a), OI-175)."),
        "requires": [{"package_id": "topo.cells", "version": "1.5.0"}, dict(PORTTYPES)],
        "object_types": [cell_diode_leg(), _stage()],
        "topologies": [{
            "key": "rec.b6", "conversion_function": "AC_DC", "family": "RECTIFIER", "isolation": "NONE",
            "power_flow_capability": "UNI", "variant": "diode", "revision": "1.0.0", "change_class": "MINOR",
            "root": STAGE,
            "operating_modes": [{"key": "RECTIFYING", "flow": {"AC_IN": "IN", "DC_OUT": "OUT"}}],
            "constraints": [copy.deepcopy(TC01_DC_OUT)],
            "method_bindings": [
                {"analysis": "DC_SOURCE_RECTIFIER_IDEAL", "required": False,
                 "candidates": [{"method": "rec.six_pulse_diode", "version": "^1.1"}]},
                {"analysis": "DC_SOURCE_VOLTAGE", "required": True,
                 "candidates": [{"method": "rec.six_pulse_with_overlap", "version": "^1.1"}]},
            ],
        }],
    }


BUILDS = {"params.core@1.10.0": params_core, "methods.rectifier@1.1.0": methods_rectifier,
          "topo.rectifiers@1.0.0": topo_rectifiers}


def main() -> None:
    for ref, build in BUILDS.items():
        (FIX / f"{ref}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", ref)


if __name__ == "__main__":
    main()
