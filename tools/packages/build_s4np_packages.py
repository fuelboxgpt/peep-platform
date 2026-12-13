"""Build the S4-NP package versions (task S4-NP, DR-078): the three-level DC-link methods of the diode-clamped NPC.
Run from the repository root: ``python3 tools/packages/build_s4np_packages.py``. Deterministic; the files are committed
and checked by the package loader and by ``tests/contracts/test_s4np_packages.py``.

Owner answers: brief Q1–Q6 (a) of 2026-12-12 (``tasks/S4-NP/DECISIONS.md``), N1 points N1-1…N1-4 approved 2026-12-13,
pre-build answers 1a 2a 3a 4a 5a of 2026-12-14. Nothing here is manufacturer data.

- **params.core 1.8.0** = 1.7.0 plus the definitions the 3L methods and rules read and write: stage modulation,
  carrier arrangement, headroom, k_v, V_overshoot and three DERIVED outputs on ``inv.npc3l.stage``; ΔV_np,max and
  C_NP on DC_BUS_3W ports (entered in volts and farads, required, no default: Q3 a, S4NP-N-01); the fundamental
  frequency on AC_3PH_3W ports; the read-through blocking rating of ``pos.clamp``.
- **methods.npc 1.0.0**: ``dc.min_voltage_3l`` (G-04 "3L NPC"), ``stress.blocking_npc`` (F TC-04) and
  ``np.balance_3l`` (F.12 NP_BALANCE, the approved N1 formula), each with a frozen kernel file.
- **topo.inverters 2.16.0** holds ``inv.npc3l/diode_clamped`` 1.1.0 only (answer 1a: 1.0.0 in 2.15.0 is published and
  immutable): the same structure plus the stage parameters, TC-04 on the 12 switch and 6 clamp positions, TC-05 and
  TC-08 (HARD, Q2 a), and the method bindings of F.12.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
STAGE = "inv.npc3l.stage"
MODS = ["SPWM", "SPWM_3H", "SVPWM", "DPWM60"]
CARRIERS = ["PD", "POD", "APOD"]
TAG = "S4-NP, DR-078, PROPOSED"


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _d(key, bindable, applies, qid, behaviour, configurability, contexts, source, label, unit=None, forms=("SCALAR",),
       **extra) -> dict:
    d = {"key": key, "bindable_kind": bindable, "applies_to": list(applies), "quantity_identity": qid}
    if unit is not None:
        d["unit"] = unit
    d |= {"value_forms": list(forms), "contexts": list(contexts), "behaviour": behaviour,
          "configurability": configurability, "source": source, "label": label}
    return d | extra


DW, DWOP = ("DESIGN_WIDE",), ("DESIGN_WIDE", "OPERATING_POINT")

NEW_DEFS = [
    _d(f"{STAGE}.modulation", "DESIGN_OBJECT", [STAGE], "npc3l.stage.modulation", "INPUT", "SELECTABLE", DW,
       "WP4A §8.5; G-04 '3L NPC'; S4-NP Q6 (a)", f"Modulation of the NPC stage ({TAG})", forms=("ENUM",),
       enum_values=MODS),
    _d(f"{STAGE}.carrier_arrangement", "DESIGN_OBJECT", [STAGE], "npc3l.stage.carrier_arrangement", "INPUT",
       "SELECTABLE", DW, "S4-NP Q6 (a): phase disposition (PD) only is modelled",
       f"Carrier arrangement of the multilevel carrier modulation: PD, POD or APOD ({TAG})", forms=("ENUM",),
       enum_values=CARRIERS),
    _d(f"{STAGE}.headroom", "DESIGN_OBJECT", [STAGE], "npc3l.stage.headroom", "INPUT", "ENTERED", DW,
       "WP4A §11.4 TC-05 (headroom); G-04 item 5; AS-12", f"Declared voltage headroom (fraction) of TC-05 ({TAG})",
       unit="", validity={"min": 0}),
    _d(f"{STAGE}.k_v_block", "DESIGN_OBJECT", [STAGE], "npc3l.stage.k_v_block", "CONSTRAINT", "ENTERED", DW,
       "F_topology TC-04 (k_v); OI-063", f"Blocking-voltage derating factor k_v of TC-04 (0 < k_v ≤ 1) ({TAG})",
       unit="", validity={"min": 0, "min_exclusive": True, "max": 1}),
    _d(f"{STAGE}.v_overshoot", "DESIGN_OBJECT", [STAGE], "npc3l.stage.v_overshoot", "CONSTRAINT", "ENTERED", DW,
       "F_topology TC-04 (V_overshoot); K_pcb commutation loop", f"Switching overshoot voltage of TC-04 ({TAG})",
       unit="V", validity={"min": 0}),
    _d(f"{STAGE}.v_dc_min", "DESIGN_OBJECT", [STAGE], "npc3l.stage.v_dc_min", "DERIVED", "NOT_SETTABLE", DWOP,
       "G-04 '3L NPC' (dc.min_voltage_3l output)", f"Minimum DC-link voltage for linear modulation ({TAG})", unit="V"),
    _d(f"{STAGE}.v_block_req", "DESIGN_OBJECT", [STAGE], "npc3l.stage.v_block_req", "DERIVED", "NOT_SETTABLE", DWOP,
       "F TC-04 (stress.blocking_npc output)",
       f"Blocking voltage every switch and clamp position must hold: V_dc,hi/2 + ΔV_np,max + V_overshoot ({TAG})",
       unit="V"),
    _d(f"{STAGE}.np_ripple_pp", "DESIGN_OBJECT", [STAGE], "npc3l.stage.np_ripple_pp", "DERIVED", "NOT_SETTABLE",
       DWOP, "F.12 NP_BALANCE (np.balance_3l output); tasks/S4-entry/T2_N1_PROPOSAL.md §2",
       f"Peak-to-peak low-frequency neutral-point voltage ripple at 3·f₁ ({TAG})", unit="V"),
    _d("port.dc_bus.dv_np_max", "PORT_INSTANCE", ["DC_BUS_3W"], "dc_bus.dv_np_max", "CONSTRAINT", "ENTERED", DW,
       "F TC-08 (ΔV_np,max); S4-NP Q3 (a): volts, required, no default",
       f"Allowed neutral-point voltage deviation ΔV_np,max of a three-wire DC bus ({TAG})", unit="V",
       validity={"min": 0, "min_exclusive": True}),
    _d("port.dc_bus.c_np", "PORT_INSTANCE", ["DC_BUS_3W"], "dc_bus.c_np", "INPUT", "ENTERED", DW,
       "T2_N1_PROPOSAL §2.2 (C_NP = C_top + C_bottom); S4NP-N-01 (entered on the stage port: a method binds only to "
       "its own stage)", f"Capacitance seen by the neutral point, C_top + C_bottom ({TAG})", unit="F",
       validity={"min": 0, "min_exclusive": True}),
    _d("port.ac_3ph.f", "PORT_INSTANCE", ["AC_3PH_3W"], "ac.f", "INPUT", "ENTERED", DWOP,
       "T2_N1_PROPOSAL §2.2 (ω₁ = 2π·f₁)", f"Fundamental frequency f₁ at the AC port ({TAG})", unit="Hz",
       validity={"min": 0, "min_exclusive": True}),
    _d("pos.clamp.v_block_rated", "DESIGN_OBJECT", ["pos.clamp"], "clamp.v_block_rated", "CONSTRAINT",
       "NOT_SETTABLE", DW, "E.4 (read-through, DATASHEET, lockfile D); B.8; F TC-04 (clamp positions)",
       f"Rated blocking voltage of the assigned clamp diode (V_RRM, per device) ({TAG})", unit="V",
       read_through={"fact": "v_block_rated", "designator": "MAX"}),
]


def params_core() -> dict:
    old = load("params.core@1.7.0")
    pkg = copy.deepcopy(old)
    pkg["version"] = "1.8.0"
    pkg["change_class"] = "MINOR"
    have = {d["key"] for d in pkg["definitions"]}
    assert not have & {d["key"] for d in NEW_DEFS}
    pkg["definitions"] += copy.deepcopy(NEW_DEFS)
    pkg["label"] = old["label"] + (
        " Version 1.8.0 (S4-NP, DR-078; PROPOSED): adds the definitions of the three-level DC-link methods of "
        "inv.npc3l.stage (modulation, carrier arrangement, headroom, k_v, V_overshoot; DERIVED V_dc,min, V_block,req, "
        "NP ripple), ΔV_np,max and C_NP on DC_BUS_3W ports, f₁ on AC_3PH_3W ports and the read-through blocking "
        "rating of pos.clamp. No numeric data. No existing definition is changed.")
    return pkg


def _sha(name: str) -> str:
    return hashlib.sha256((KERNELS / f"{name}.py").read_bytes()).hexdigest()


def _in(name, definition, bind, unit=None, form="SCALAR", enum=None):
    d = {"name": name, "definition": definition, "bind": bind, "form": form}
    if unit is not None:
        d["unit"] = unit
    d["required"] = True
    if enum:
        d["enum_values"] = list(enum)
    return d


def _out(name, definition, unit):
    return {"name": name, "definition": definition, "bind": "self", "form": "SCALAR", "unit": unit,
            "behaviour": "DERIVED"}


POLICY = {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": {"rel": 1e-12, "abs": 1e-09}}


def _vec(vid, inputs, outputs=None, status=None, tol=None, source=""):
    v = {"id": vid, "inputs": inputs, "expect": {"outputs": outputs} if outputs is not None else {"status": status}}
    if tol is not None:
        v["tolerance_abs"] = tol
    v["source"] = source
    return v


def m_dc_min() -> dict:
    vi = lambda v, mod, h: {"v_ll_req": v, "modulation": mod, "headroom": h}
    return {
        "method": "dc.min_voltage_3l", "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION",
        "fidelity": "L1", "applies_to": {"object_type": STAGE}, "axis": "context",
        "inputs": [_in("v_ll_req", "port.ac_3ph.v_ll_rms_required", "port:AC_OUT", "V"),
                   _in("modulation", f"{STAGE}.modulation", "self", form="ENUM", enum=MODS),
                   _in("headroom", f"{STAGE}.headroom", "self", "")],
        "outputs": [_out("v_dc_min", f"{STAGE}.v_dc_min", "V")],
        "dimensional_signature": "v_dc_min[V] = f(v_ll_req[V], headroom[1], modulation)",
        "assumptions": [("Linear-region modulation; phase-leg fundamental peak m·V_dc/2 against the DC midpoint "
                        "(G-04 '3L NPC': V_dc,min unchanged for the same output)"),
                        "Ideal switches; no dead-time or device-drop compensation (G-04 item 4)",
                        "m_max = 1 (SPWM), 2/√3 (SVPWM, SPWM_3H)"],
        "validity_domain": {"v_ll_req": {"min": 0, "min_exclusive": True}, "headroom": {"min": 0}},
        "numerical_policy": POLICY,
        "errors": ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MODEL_NOT_APPLICABLE"],
        "test_vectors": [
            _vec("TV-G04-001", vi(415, "SPWM", 0), {"v_dc_min": 677.69}, tol=0.01,
                 source="worksheets TV-G04-001 (SRC, G-04; holds for 3L, S4-NP AC-1)"),
            _vec("TV-G04-002", vi(415, "SVPWM", 0), {"v_dc_min": 586.89}, tol=0.01,
                 source="worksheets TV-G04-002 (SRC, G-04; holds for 3L, S4-NP AC-1)"),
            _vec("TV-G04-N1", vi(415, "DPWM60", 0), status="MODEL_NOT_APPLICABLE",
                 source="worksheets TV-G04-N1 (SRC, G-04 item 10)"),
            _vec("TV-S4NP-DC-01", vi(415, "SPWM", 0.05), {"v_dc_min": 711.58}, tol=0.01,
                 source="DERIVED: 677.69216 × 1.05 = 711.577 (headroom term, G-04 item 5)"),
            _vec("TV-S4NP-DC-02", vi(None, "SPWM", 0), status="UNKNOWN_INPUT",
                 source="DERIVED: UNKNOWN is never defaulted"),
        ],
        "implementation": {"entry": "peep.analysis.methods.kernels.dc_min_voltage_3l_v1_0_0:compute",
                           "source_sha256": _sha("dc_min_voltage_3l_v1_0_0")},
        "sources": ["Rev 3.0 Part G G-04 '3L NPC'", "worksheets/peep_methods.py vdc_min_2l", "RC-031"],
    }


def m_blocking() -> dict:
    vi = lambda v, dv, vo: {"v_dc_hi": v, "dv_np_max": dv, "v_overshoot": vo}
    return {
        "method": "stress.blocking_npc", "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION",
        "fidelity": "L1", "applies_to": {"object_type": STAGE}, "axis": "context",
        "inputs": [_in("v_dc_hi", "port.dc_bus.v_dc_hi", "port:DC_IN", "V"),
                   _in("dv_np_max", "port.dc_bus.dv_np_max", "port:DC_IN", "V"),
                   _in("v_overshoot", f"{STAGE}.v_overshoot", "self", "V")],
        "outputs": [_out("v_block_req", f"{STAGE}.v_block_req", "V")],
        "dimensional_signature": "v_block_req[V] = f(v_dc_hi[V], dv_np_max[V], v_overshoot[V])",
        "assumptions": [("Every switch and clamp position of the diode-clamped NPC blocks one DC-link half "
                        "(Rev 3.0 F TC-04)"),
                        ("ΔV_np is the entered limit ΔV_np,max; TC-08 keeps the computed ripple below it "
                        "(owner answer 2a, 2026-12-14)"),
                        "V_overshoot is the entered commutation overshoot, as for TC-03"],
        # only limits the input's parameter definition also declares (PR-S2ST-003 sweep); V_dc,hi > 0 in the kernel
        "validity_domain": {"dv_np_max": {"min": 0, "min_exclusive": True}, "v_overshoot": {"min": 0}},
        "numerical_policy": POLICY,
        "errors": ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION"],
        "test_vectors": [
            _vec("TV-S4NP-BL-01", vi(800, 40, 100), {"v_block_req": 540.0}, tol=1e-9,
                 source="DERIVED: 800/2 + 40 + 100 = 540 V (F TC-04)"),
            _vec("TV-S4NP-BL-02", vi(750, 32.1, 0), {"v_block_req": 407.1}, tol=1e-9,
                 source="DERIVED: 750/2 + 32.1 + 0 = 407.1 V"),
            _vec("TV-S4NP-BL-03", vi(800, None, 100), status="UNKNOWN_INPUT",
                 source="DERIVED: ΔV_np,max is required, never defaulted (S4-NP Q3 a, KB-1)"),
            _vec("TV-S4NP-BL-04", vi(800, 0, 100), status="PARAM_RANGE_VIOLATION",
                 source="DERIVED: ΔV_np,max ≤ 0 is outside the domain"),
        ],
        "implementation": {"entry": "peep.analysis.methods.kernels.stress_blocking_npc_v1_0_0:compute",
                           "source_sha256": _sha("stress_blocking_npc_v1_0_0")},
        "sources": ["Rev 3.0 F TC-04", "Rev 3.0 F.12 DEVICE_VOLTAGE_STRESS (3L)"],
    }


NP_BASE = {"p": 100000.0, "v_ll": 415.0, "f1": 50.0, "c_np": 0.004, "modulation": "SPWM", "carrier": "PD"}
NP_POINTS = [  # (id, v_dc, pf, expected ripple_pp [V] from worksheets/np_balance_3l_check.py, note)
    ("TV-S4NP-NP-01", 700.0, 0.9, 64.20626, "worked example T2_N1 §2.5, m = 0.9681, φ = 25.84°"),
    ("TV-S4NP-NP-02", 700.0, 1.0, 51.90371, "φ = 0"),
    ("TV-S4NP-NP-03", 700.0, 0.5, 141.72475, "φ = 60°"),
    ("TV-S4NP-NP-04", 700.0, 0.25881904510252074, 287.86976, "φ = 75°"),
    ("TV-S4NP-NP-05", 700.0, -0.5, 141.72475, "φ = 120°, regenerating"),
    ("TV-S4NP-NP-06", 700.0, -1.0, 51.90371, "φ = 180°, regenerating"),
    ("TV-S4NP-NP-07", 1355.3843243400254, 0.8660254037844387, 35.42104, "m = 0.5, φ = 30°"),
    ("TV-S4NP-NP-08", 847.1152027125159, 0.8660254037844387, 56.67366, "m = 0.8, φ = 30°"),
    ("TV-S4NP-NP-09", 677.6921621700127, 0.7071067811865476, 95.63970, "m = 1.0, φ = 45°"),
]


def m_np_balance() -> dict:
    vecs = [_vec(i, NP_BASE | {"v_dc": v, "pf": pf}, {"np_ripple_pp": r}, tol=1e-4,
                 source=f"INDEPENDENT: worksheets/np_balance_3l_check.py (numerical integration, no peep import); {n}")
            for i, v, pf, r, n in NP_POINTS]
    vecs += [
        _vec("TV-S4NP-NP-N1", NP_BASE | {"v_dc": 600.0, "pf": 0.9}, status="OUT_OF_MODEL_RANGE",
             source="DERIVED: m = 1.13 > 1, outside linear modulation (T2_N1 §2.3), never extrapolated (KB-2)"),
        _vec("TV-S4NP-NP-N2", NP_BASE | {"v_dc": 700.0, "pf": 0.9, "modulation": "SVPWM"},
             status="MODEL_NOT_APPLICABLE", source="DERIVED: only SPWM-PD is modelled (S4-NP Q6 a)"),
        _vec("TV-S4NP-NP-N3", NP_BASE | {"v_dc": 700.0, "pf": 0.9, "carrier": "POD"},
             status="MODEL_NOT_APPLICABLE", source="DERIVED: only phase-disposition carriers (S4-NP Q6 a)"),
        _vec("TV-S4NP-NP-N4", NP_BASE | {"v_dc": 700.0, "pf": 0.9, "c_np": None}, status="UNKNOWN_INPUT",
             source="DERIVED: C_NP is required, never defaulted"),
        _vec("TV-S4NP-NP-N5", NP_BASE | {"v_dc": 700.0, "pf": 0.0}, status="PARAM_RANGE_VIOLATION",
             source="DERIVED: pf = 0 gives no current from P"),
    ]
    return {
        "method": "np.balance_3l", "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION",
        "fidelity": "L1", "applies_to": {"object_type": STAGE}, "axis": "context",
        "inputs": [_in("p", "port.ac_3ph.p", "port:AC_OUT", "W"),
                   _in("v_ll", "port.ac_3ph.v_ll_rms", "port:AC_OUT", "V"),
                   _in("pf", "port.ac_3ph.pf", "port:AC_OUT", ""),
                   _in("f1", "port.ac_3ph.f", "port:AC_OUT", "Hz"),
                   _in("v_dc", "port.dc_bus.v_dc_lo", "port:DC_IN", "V"),
                   _in("c_np", "port.dc_bus.c_np", "port:DC_IN", "F"),
                   _in("modulation", f"{STAGE}.modulation", "self", form="ENUM", enum=MODS),
                   _in("carrier", f"{STAGE}.carrier_arrangement", "self", form="ENUM", enum=CARRIERS)],
        "outputs": [_out("np_ripple_pp", f"{STAGE}.np_ripple_pp", "V")],
        "dimensional_signature": ("np_ripple_pp[V] = f(p[W], v_ll[V], pf[1], f1[Hz], v_dc[V], c_np[F], modulation, "
                                  "carrier)"),
        "assumptions": [
            ("Averaged model over a switching period, f_sw ≫ f₁: switching-frequency ripple is not included "
            "(T2_N1 §2.3)"),
            ("Balanced sinusoidal three-phase currents; stiff P–N source; ideal capacitors, only C_NP = C_top + "
            "C_bottom enters; no active NP balancing control; dead time ignored"),
            "SPWM with phase-disposition carriers and no zero-sequence injection (S4-NP Q6 a)",
            "V_dc is the lowest DC-link voltage of the context (V_dc,lo): m and the ripple are largest there",
            ("Intended to follow Pou, Pindado, Boroyevich, Rodríguez, IEEE TIE 52(6), 2005; closed form derived by "
            "Claude, not yet checked term by term against the paper or a simulation (Part L)")],
        # only limits the input's parameter definition also declares (PR-S2ST-003 sweep); V_LL, V_dc > 0, 0 < |pf| ≤ 1
        # and the model domain 0 < m ≤ 1 (OUT_OF_MODEL_RANGE above it) are checked in the kernel (T2_N1 §2.3)
        "validity_domain": {"f1": {"min": 0, "min_exclusive": True}, "c_np": {"min": 0, "min_exclusive": True}},
        "numerical_policy": POLICY,
        "errors": ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MODEL_NOT_APPLICABLE",
                   "OUT_OF_MODEL_RANGE"],
        "test_vectors": vecs,
        "implementation": {"entry": "peep.analysis.methods.kernels.np_balance_3l_v1_0_0:compute",
                           "source_sha256": _sha("np_balance_3l_v1_0_0")},
        "sources": ["Rev 3.0 F.12 NP_BALANCE", "Rev 3.0 F TC-08", ("tasks/S4-entry/T2_N1_PROPOSAL.md §2 (owner-approved "
                    "2026-12-13)"), "Pou et al., IEEE TIE 52(6), 2005", "worksheets/np_balance_3l_check.py"],
    }


def methods_npc() -> dict:
    return {
        "package": "methods.npc", "version": "1.0.0", "package_type": "METHOD", "change_class": "MINOR",
        "label": ("S4-NP (DR-078; PROPOSED). Three-level DC-link methods of the diode-clamped NPC stage "
                  "inv.npc3l.stage: dc.min_voltage_3l (Rev 3.0 G-04 '3L NPC'), stress.blocking_npc (F TC-04) and "
                  "np.balance_3l (F.12 NP_BALANCE; the N1 formula approved by the owner on 2026-12-13, intended to "
                  "follow Pou et al. 2005, vectors from an independent script). SPWM with phase-disposition carriers "
                  "only (Q6 a). Values in the vectors FIXTURE. No manufacturer data. Status DRAFT until the owner "
                  "publishes it."),
        "requires": [{"package_id": "params.core", "version": "1.8.0"}],
        "methods": [m_dc_min(), m_blocking(), m_np_balance()],
    }


def _p(key, bind):
    return {"param": key, "bind": bind}


def _tc04(key, role, rated, text) -> dict:
    return {
        "key": key, "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "OBJECT",
        "scope_selector": {"call": "objects", "args": [], "filter": {"role": role, "within": "stage"}},
        "lhs": {"op": "mul", "args": [_p(rated, "self"), _p(f"{STAGE}.k_v_block", "stage")]},
        "comparator": "GE",
        "rhs": {"op": "add", "args": [
            {"op": "div", "args": [{"call": "max_over", "args": [{"lambda": {"var": "ctx", "body":
                                   _p("port.dc_bus.v_dc_hi", "stage:DC_IN")}}]}, {"num": 2}]},
            _p("port.dc_bus.dv_np_max", "stage:DC_IN"),
            _p(f"{STAGE}.v_overshoot", "stage")]},
        "units": "V", "context_mode": "WORST_CASE_OVER_ENVELOPE", "severity": "HARD",
        "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
        "justification": {"text": text, "sources": ["Rev 3.0 F TC-04", "S4-NP decision 2a (2026-12-14)"]},
        "source_kind": "TOPOLOGY"}


def constraints() -> list[dict]:
    tc04 = ("NPC blocking voltage per {}: V_block,rated·k_v ≥ max_E(V_dc,hi)/2 + ΔV_np,max + V_overshoot (Rev 3.0 F "
            "TC-04; ΔV_np is the entered limit, owner answer 2a of 2026-12-14)")
    tc05 = {
        "key": "TC-05", "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "STAGE",
        "scope_selector": {"call": "objects", "args": [], "filter": {"role": "STAGE", "within": "stage"}},
        "lhs": {"op": "mul", "args": [
            {"call": "min_over", "args": [{"lambda": {"var": "ctx", "body": _p("port.dc_bus.v_dc_lo", "self:DC_IN")}}]},
            {"call": "k_mod", "args": [_p(f"{STAGE}.modulation", "self")]}]},
        "comparator": "GE",
        "rhs": {"op": "mul", "args": [_p("port.ac_3ph.v_ll_rms_required", "self:AC_OUT"),
                                      {"op": "add", "args": [{"num": 1}, _p(f"{STAGE}.headroom", "self")]}]},
        "units": "V", "context_mode": "WORST_CASE_OVER_ENVELOPE", "severity": "HARD",
        "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
        "justification": {"text": ("DC link sufficient for linear modulation of the NPC over the envelope: "
                                   "min_E(V_dc,lo)·k_mod ≥ V_LL,req·(1 + headroom); G-04 '3L NPC': unchanged from 2L "
                                   "(WP4A §11.4 TC-05; exact k_mod per RC-031)"),
                          "sources": ["Rev 3.0 F TC-05", "Rev 3.0 G-04", "RC-031"]},
        "source_kind": "TOPOLOGY"}
    tc08 = {
        "key": "TC-08", "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "STAGE",
        "scope_selector": {"call": "objects", "args": [], "filter": {"role": "STAGE", "within": "stage"}},
        "lhs": {"op": "div", "args": [_p(f"{STAGE}.np_ripple_pp", "self"), {"num": 2}]},
        "comparator": "LE",
        "rhs": _p("port.dc_bus.dv_np_max", "self:DC_IN"),
        "units": "V", "context_mode": "EACH_CONTEXT", "severity": "HARD",
        "derived_inputs": [f"{STAGE}.np_ripple_pp"],
        "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
        "justification": {"text": ("NPC neutral-point balance per operating point: ripple_pp/2 ≤ ΔV_np,max on DC_IN "
                                   "(Rev 3.0 F TC-08; HARD, owner answer Q2 (a); ΔV_np,max entered in volts, required, "
                                   "no default, Q3 (a))"),
                          "sources": ["Rev 3.0 F TC-08", "Rev 3.0 F.12 NP_BALANCE"]},
        "source_kind": "TOPOLOGY"}
    return [_tc04("TC-04", "CONTROLLED_SWITCH", "pos.switch.v_block_rated", tc04.format("switch position")),
            _tc04("npc.tc04_clamp", "CLAMP_PATH", "pos.clamp.v_block_rated", tc04.format("clamp position")),
            tc05, tc08]


def topo_inverters() -> dict:
    old = load("topo.inverters@2.15.0")
    (stage,) = copy.deepcopy(old["object_types"])
    stage["label"] = stage["label"].replace("S4-TOPO, DR-077, PROPOSED", "S4-TOPO, DR-077; parameters modulation and "
                                            "carrier_arrangement added by S4-NP, DR-078; PROPOSED")
    stage["parameters"] += [
        {"key": "modulation", "form": "ENUM", "values": MODS, "configurability": "SELECTABLE"},
        {"key": "carrier_arrangement", "form": "ENUM", "values": CARRIERS, "configurability": "SELECTABLE"}]
    (top,) = copy.deepcopy(old["topologies"])
    top["revision"] = "1.1.0"
    top["constraints"] = constraints()
    top["method_bindings"] = [
        {"analysis": "DC_LINK_MIN_VOLTAGE", "required": False,
         "candidates": [{"method": "dc.min_voltage_3l", "version": "^1.0"}]},
        {"analysis": "DEVICE_VOLTAGE_STRESS", "required": False,
         "candidates": [{"method": "stress.blocking_npc", "version": "^1.0"}]},
        {"analysis": "NP_BALANCE", "required": False, "candidates": [{"method": "np.balance_3l", "version": "^1.0"}]},
        *old["topologies"][0]["method_bindings"]]
    return {
        "package": "topo.inverters", "version": "2.16.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": (old["label"] + " Version 2.16.0 (S4-NP, DR-078; PROPOSED): holds inv.npc3l/diode_clamped 1.1.0 "
                  "only (1.0.0 stays in 2.15.0; owner answer 1a of 2026-12-14): the same structure, the stage "
                  "parameters modulation and carrier_arrangement, rules TC-04 on the 12 switch and 6 clamp positions, "
                  "TC-05 and TC-08 (HARD), and the F.12 3L method bindings DC_LINK_MIN_VOLTAGE, "
                  "DEVICE_VOLTAGE_STRESS and NP_BALANCE (methods.npc 1.0.0)."),
        "requires": copy.deepcopy(old["requires"]),
        "object_types": [stage],
        "topologies": [top],
    }


BUILDS = {"params.core@1.8.0": params_core, "methods.npc@1.0.0": methods_npc,
          "topo.inverters@2.16.0": topo_inverters}


def main() -> None:
    for name, build in BUILDS.items():
        (FIX / f"{name}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
