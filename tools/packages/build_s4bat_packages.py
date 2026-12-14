"""Build the S4-BAT package versions (task S4-BAT, DR-082): the G-05 battery methods on a FIXTURE battery string, as
knowledge plus three new frozen kernels (NFR-010; S4-NP Q5 allows new kernel files). Run from the repository root:
``python3 tools/packages/build_s4bat_packages.py``. Deterministic; the files are committed and checked by the package
loader and by ``tests/contracts/test_s4bat_packages.py``.

Source: Rev 3.0 G-05 (equations, assumptions, constraints, errors, TV-G05-001, TV-G05-N1, the FIXTURE string), E.13
(battery autonomy on ``sys/battery[1]`` against ``system.backup_duration``, HARD), the worksheets (``peep_methods``
``battery_energy_nominal``, ``constant_power_discharge``). Rev 3.0 gives no battery structure: the string below is a
FIXTURE structure approved by the owner (pre-build card Q1–Q8 all (a), 2026-12-14 17:01 IST,
``tasks/S4-BAT/DECISIONS.md``). Nothing here is manufacturer or chemistry data (OI-008 stays open).

- **params.core 1.12.0** = 1.11.0 plus the battery-string definitions ``bat.string.*`` (entered inputs and the derived
  energy, autonomy and discharge results).
- **methods.battery 1.0.0** (new package): ``bat.energy_nominal``, ``bat.autonomy`` (closed form, the G-05 equation
  solved for t, Q3 a) and ``bat.cp_discharge_ecm`` (linear OCV, Q6 a), each on its own frozen kernel.
- **topo.storage 1.0.0** (new package): position ``pos.battery`` and topology ``bat/string`` 1.0.0 (one DC_BUS_2W port,
  Q2 a) with the HARD rule ``bat.autonomy_vs_backup`` (Q4 a), the backup time entered as a MIN requirement.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
TAG = "S4-BAT, DR-082, PROPOSED"
STAGE = "bat.string.stage"
PORTTYPES = {"package_id": "vocab.porttypes", "version": "1.1.0"}
KWH = 3.6e6


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _sha(module: str) -> str:
    return hashlib.sha256((KERNELS / f"{module}.py").read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------------ params.core
def _d(key, unit, quantity, label, *, behaviour="INPUT", validity=None, source="Rev 3.0 G-05 item 5"):
    d = {"key": key, "bindable_kind": "DESIGN_OBJECT", "applies_to": [STAGE], "quantity_identity": quantity,
         "unit": unit, "value_forms": ["SCALAR"], "contexts": ["DESIGN_WIDE", "OPERATING_POINT"],
         "behaviour": behaviour, "configurability": "ENTERED" if behaviour == "INPUT" else "NOT_SETTABLE",
         "source": source, "label": f"{label} ({TAG})"}
    if validity:
        d["validity"] = validity
    return d


POS = {"min": 0, "min_exclusive": True}
FRACTION = {"min": 0, "min_exclusive": True, "max": 1}
NEW_DEFS = [
    _d("bat.string.p_load_ac", "W", "battery.p_load_ac", "AC load power the battery backs up (P_AC)", validity=POS),
    _d("bat.string.t_backup", "s", "battery.t_backup",
       "Backup time the battery is sized for; a MIN requirement allocated to it replaces the entered value (E.13 "
       "system.backup_duration; OI-009)", validity=POS, source="Rev 3.0 G-05 item 1; E.13"),
    _d("bat.string.eta_to_ac", "", "battery.eta_to_ac", "Efficiency of the path from the battery to the AC output "
       "(η_bat→AC)", validity=FRACTION),
    _d("bat.string.dod", "", "battery.dod", "Usable depth of discharge (DOD)", validity=FRACTION),
    _d("bat.string.k_rate", "", "battery.k_rate", "Capacity retention at the discharge rate, from manufacturer "
       "constant-power tables; 1.0 entered means not applied (Q5 a)", validity=FRACTION, source="Rev 3.0 G-05 item 4"),
    _d("bat.string.k_temp", "", "battery.k_temp", "Capacity retention at temperature, from manufacturer tables; 1.0 "
       "entered means not applied (Q5 a)", validity=FRACTION, source="Rev 3.0 G-05 item 4"),
    _d("bat.string.k_age", "", "battery.k_age", "Capacity retention at end of life, from manufacturer tables; 1.0 "
       "entered means not applied (Q5 a)", validity=FRACTION, source="Rev 3.0 G-05 item 4"),
    _d("bat.string.e_nom_installed", "J", "battery.e_nom", "Nominal energy of the installed battery", validity=POS),
    _d("bat.string.p_bat", "W", "battery.p_bat", "Battery-side discharge power (P_bat > 0 discharging)", validity=POS),
    _d("bat.string.capacity", "C", "battery.capacity", "Charge capacity of the string (enter in A*h or C)",
       validity=POS),
    _d("bat.string.r_int", "ohm", "battery.r_int", "Internal resistance of the string (ECM R)", validity={"min": 0}),
    _d("bat.string.v_oc0", "V", "battery.v_oc0", "Open-circuit voltage at SOC 0 of the linear OCV (Q6 a)",
       validity=POS),
    _d("bat.string.k_oc", "V", "battery.k_oc", "Rise of the open-circuit voltage from SOC 0 to SOC 1 of the linear OCV "
       "(Q6 a)", validity={"min": 0}),
    _d("bat.string.v_cutoff", "V", "battery.v_cutoff", "Cut-off voltage that ends the discharge", validity=POS),
    _d("bat.string.soc_start", "", "battery.soc_start", "State of charge at the start of the discharge (OI-008: the "
       "SOC window is not specified)", validity=FRACTION),
    _d("bat.string.e_nom_required", "J", "battery.e_nom_required", "Nominal energy needed for the backup "
       "(bat.energy_nominal output)", behaviour="DERIVED"),
    _d("bat.string.autonomy", "s", "battery.autonomy", "Autonomy of the installed battery, closed form "
       "(bat.autonomy output; E.13 battery.autonomy)", behaviour="DERIVED", source="Rev 3.0 G-05 items 1, 8; E.13"),
    _d("bat.string.t_cutoff", "s", "battery.t_cutoff", "Time to the cut-off voltage or SOC 0 under constant power "
       "(bat.cp_discharge_ecm output)", behaviour="DERIVED"),
    _d("bat.string.i_end", "A", "battery.i_end", "Battery current at the end of the discharge, its highest value "
       "(bat.cp_discharge_ecm output)", behaviour="DERIVED"),
    _d("bat.string.soc_end", "", "battery.soc_end", "State of charge at the end of the discharge "
       "(bat.cp_discharge_ecm output)", behaviour="DERIVED"),
]


def params_core() -> dict:
    old = load("params.core@1.11.0")
    pkg = copy.deepcopy(old)
    pkg["version"], pkg["change_class"] = "1.12.0", "MINOR"
    have = {d["key"] for d in pkg["definitions"]}
    assert not have & {d["key"] for d in NEW_DEFS}
    pkg["definitions"] += copy.deepcopy(NEW_DEFS)
    pkg["label"] = old["label"] + (
        " Version 1.12.0 (S4-BAT, DR-082; PROPOSED): adds the battery-string definitions bat.string.* for the G-05 "
        "methods (owner answers Q1–Q8 (a) of 2026-12-14).")
    return pkg


# --------------------------------------------------------------------------------------------------- methods.battery
def _io(name, definition, unit, **extra) -> dict:
    return {"name": name, "definition": definition, "bind": "self", "form": "SCALAR", "unit": unit, **extra}


def _in(name, definition, unit):
    return _io(name, definition, unit, required=True)


def _out(name, definition, unit):
    return _io(name, definition, unit, behaviour="DERIVED")


FACTORS = [_in("eta", "bat.string.eta_to_ac", ""), _in("dod", "bat.string.dod", ""),
           _in("k_rate", "bat.string.k_rate", ""), _in("k_temp", "bat.string.k_temp", ""),
           _in("k_age", "bat.string.k_age", "")]
NUMERIC = {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": {"rel": 1e-12, "abs": 1e-09}}
ERRORS = ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION"]
NO_K = {"k_rate": 1, "k_temp": 1, "k_age": 1}
E_131 = 100e3 * 3600 / (0.95 * 0.80)                                  # TV-G05-001 in J
STRING = {"p_bat": 104.2e3, "q": 200 * 3600, "r_int": 0.08, "v_oc0": 520, "k_oc": 160, "v_cut": 500, "soc_0": 1}


def _method(key, kind, fidelity, inputs, outputs, signature, assumptions, errors, module, vectors, extra_sources):
    return {"method": key, "version": "1.0.0", "status": "DRAFT", "kind": kind, "fidelity": fidelity,
            "applies_to": {"object_type": STAGE}, "axis": "context", "inputs": inputs, "outputs": outputs,
            "dimensional_signature": signature, "assumptions": assumptions, "numerical_policy": copy.deepcopy(NUMERIC),
            "errors": errors, "test_vectors": vectors,
            "implementation": {"entry": f"peep.analysis.methods.kernels.{module}:compute", "source_sha256": _sha(module)},
            "sources": ["Rev 3.0 Part G G-05", *extra_sources]}


def energy_nominal() -> dict:
    base = {"p_load": 100e3, "t": 3600, "eta": 0.95, "dod": 0.80}
    return _method(
        "bat.energy_nominal", "SCALAR_EQUATION", "L1",
        [_in("p_load", "bat.string.p_load_ac", "W"), _in("t", "bat.string.t_backup", "s"), *copy.deepcopy(FACTORS)],
        [_out("e_nom", "bat.string.e_nom_required", "J")],
        "e_nom[J] = f(p_load[W], t[s], eta, dod, k_rate, k_temp, k_age [1])",
        ["First-order energy balance through the conversion path: path efficiency and usable DOD (G-05 item 4)",
         ("k_rate, k_temp, k_age come from manufacturer constant-power discharge tables; 1.0 entered means not "
          "applied, never a guessed value (G-05 item 4; S4-BAT Q5 a: entered, an unknown is never defaulted)")],
        list(ERRORS), "bat_energy_nominal_v1_0_0",
        [{"id": "TV-G05-001", "inputs": {**base, **NO_K}, "expect": {"outputs": {"e_nom": round(E_131, 1)}},
          "tolerance_abs": 1.0, "source": "worksheets TV-G05-001 (SRC, G-05 example: 131.5789 kWh = 473.684 MJ)"},
         {"id": "TV-S4BAT-EN-01", "inputs": {**base, **NO_K, "k_rate": 0.8},
          "expect": {"outputs": {"e_nom": round(E_131 / 0.8, 1)}}, "tolerance_abs": 1.0,
          "source": "SRC G-05 example: FIXTURE k_rate 0.8 gives 164.47 kWh"},
         {"id": "TV-S4BAT-EN-N1", "inputs": {**base, **NO_K, "dod": 0}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
          "source": "DERIVED negative vector: DOD outside (0, 1]"},
         {"id": "TV-S4BAT-EN-N2", "inputs": {**base, **NO_K, "k_age": None}, "expect": {"status": "UNKNOWN_INPUT"},
          "source": "DERIVED negative vector: an unknown k factor is never defaulted (Q5 a)"}],
        ["worksheets peep_methods.battery_energy_nominal", "S4-BAT Q3 (a), Q5 (a)"])


def autonomy() -> dict:
    base = {"e_nom": E_131, "p_load": 100e3, "eta": 0.95, "dod": 0.80}
    return _method(
        "bat.autonomy", "SCALAR_EQUATION", "L1",
        [_in("e_nom", "bat.string.e_nom_installed", "J"), _in("p_load", "bat.string.p_load_ac", "W"),
         *copy.deepcopy(FACTORS)],
        [_out("t_aut", "bat.string.autonomy", "s")],
        "t_aut[s] = f(e_nom[J], p_load[W], eta, dod, k_rate, k_temp, k_age [1])",
        [("The G-05 energy equation solved for t (G-05 item 8 'a closed-form energy estimate'; the rearrangement is "
          "DERIVED, S4-BAT Q3 a)"),
         "Same first-order basis as bat.energy_nominal; rate, temperature and ageing enter only through the k factors",
         "The constant-power ECM discharge (bat.cp_discharge_ecm) is the L2 cross-check, not an input"],
        list(ERRORS), "bat_autonomy_v1_0_0",
        [{"id": "TV-S4BAT-AU-01", "inputs": {**base, **NO_K}, "expect": {"outputs": {"t_aut": 3600}},
          "tolerance_abs": 1e-6, "source": "DERIVED: the inverse of TV-G05-001 (131.5789 kWh at 100 kW → 1 h)"},
         {"id": "TV-S4BAT-AU-02", "inputs": {**base, **NO_K, "k_rate": 0.8}, "expect": {"outputs": {"t_aut": 2880}},
          "tolerance_abs": 1e-6, "source": "DERIVED: the same battery with FIXTURE k_rate 0.8 lasts 0.8 h"},
         {"id": "TV-S4BAT-AU-N1", "inputs": {**base, **NO_K, "p_load": 0}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
          "source": "DERIVED negative vector: P_AC ≤ 0"},
         {"id": "TV-S4BAT-AU-N2", "inputs": {**base, **NO_K, "e_nom": None}, "expect": {"status": "UNKNOWN_INPUT"},
          "source": "DERIVED negative vector: UNKNOWN is never defaulted"}],
        ["E.13 (battery.autonomy, DERIVED)", "S4-BAT Q3 (a)"])


def cp_discharge() -> dict:
    return _method(
        "bat.cp_discharge_ecm", "ITERATIVE_PROCEDURE", "L2",
        [_in("p_bat", "bat.string.p_bat", "W"), _in("q", "bat.string.capacity", "C"),
         _in("r_int", "bat.string.r_int", "ohm"), _in("v_oc0", "bat.string.v_oc0", "V"),
         _in("k_oc", "bat.string.k_oc", "V"), _in("v_cut", "bat.string.v_cutoff", "V"),
         _in("soc_0", "bat.string.soc_start", "")],
        [_out("t_cut", "bat.string.t_cutoff", "s"), _out("i_end", "bat.string.i_end", "A"),
         _out("soc_end", "bat.string.soc_end", "")],
        "t_cut[s], i_end[A], soc_end[1] = f(p_bat[W], q[C], r_int[ohm], v_oc0[V], k_oc[V], v_cut[V], soc_0[1])",
        ["Equivalent-circuit battery V = V_OC(SOC) − I·R under constant power, physical (smaller) current root (G-05)",
         "Linear OCV V_OC = V_OC0 + k_OC·SOC (S4-BAT Q6 a); an OCV table waits for a battery component class",
         ("Ends at the cut-off voltage or at SOC 0; the time integral is taken over SOC (composite Simpson, 2000 "
          "intervals), so the result is independent of a time step (the worksheet's 5 s step gives 67.5 min, the "
          "limit is 67.45 min)"),
         ("G-05 POWER_NOT_DELIVERABLE is returned as MODEL_NOT_APPLICABLE with a note naming the condition: the run "
          "status list has no POWER_NOT_DELIVERABLE (S4-BAT builder note, OI)"),
         "Fidelity L2 only with manufacturer parameters (G-05 item 12); FIXTURE values exercise the mathematics only"],
        [*ERRORS, "MODEL_NOT_APPLICABLE"], "bat_cp_discharge_ecm_v1_0_0",
        [{"id": "TV-S4BAT-CP-01", "inputs": dict(STRING),
          "expect": {"outputs": {"t_cut": 4046.874, "soc_end": 0.0}}, "tolerance_abs": 0.01,
          "source": "SRC G-05 FIXTURE string (520 + 160·SOC V, 200 Ah, 80 mΩ, 104.2 kW, 500 V): 67.45 min at SOC 0; "
                    "worksheet 67.5 min at its 5 s step"},
         {"id": "TV-S4BAT-CP-02", "inputs": {**STRING, "v_cut": 510},
          "expect": {"outputs": {"soc_end": round((510 + 0.08 * 104.2e3 / 510 - 520) / 160, 9)}},
          "tolerance_abs": 1e-9,
          "source": "DERIVED: cut-off at 510 V is reached at V_OC = V_cut + R·P/V_cut"},
         {"id": "TV-G05-N1", "inputs": {**STRING, "r_int": 0.5, "v_oc0": 300, "k_oc": 0, "v_cut": 100},
          "expect": {"status": "MODEL_NOT_APPLICABLE"},
          "source": "worksheets TV-G05-N1 (SRC: 300 V, 0.5 Ω, 104.2 kW is not deliverable; G-05 POWER_NOT_DELIVERABLE)"},
         {"id": "TV-S4BAT-CP-N1", "inputs": {**STRING, "r_int": 0.5, "v_oc0": 300, "k_oc": 200, "v_cut": 100},
          "expect": {"status": "MODEL_NOT_APPLICABLE"},
          "source": "DERIVED: the voltage collapses at SOC 0.78, before the 100 V cut-off"},
         {"id": "TV-S4BAT-CP-N2", "inputs": {**STRING, "soc_0": 0}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
          "source": "DERIVED negative vector: SOC_0 outside (0, 1]"},
         {"id": "TV-S4BAT-CP-N3", "inputs": {**STRING, "q": None}, "expect": {"status": "UNKNOWN_INPUT"},
          "source": "DERIVED negative vector: UNKNOWN is never defaulted"}],
        ["worksheets peep_methods.constant_power_discharge", "S4-BAT Q3 (a), Q6 (a)"])


def methods_battery() -> dict:
    return {
        "package": "methods.battery", "version": "1.0.0", "package_type": "METHOD", "change_class": "MINOR",
        "label": (f"S4-BAT ({TAG}). G-05 battery methods on the FIXTURE battery string {STAGE}: bat.energy_nominal, "
                  "bat.autonomy (closed form) and bat.cp_discharge_ecm (linear OCV), each on a new frozen kernel (owner "
                  "answers Q1–Q8 (a) of 2026-12-14). Status DRAFT until the owner publishes it (DR-055 item 2). "
                  "Equations and golden vectors SRC (Rev 3.0 Part G G-05); FIXTURE battery values only, no "
                  "manufacturer or chemistry data (OI-008)."),
        "requires": [{"package_id": "params.core", "version": "1.12.0"}],
        "methods": [energy_nominal(), autonomy(), cp_discharge()],
    }


# ------------------------------------------------------------------------------------------------------ topo.storage
def pos_battery() -> dict:
    return {"key": "pos.battery", "kind": "LEAF",
            "label": (f"Battery position: the whole string as one ECM (no cells modelled; FIXTURE, Q2 a). Terminals POS "
                      f"and NEG. Role BATTERY: no component type is assignable to it yet (OI). {TAG}"),
            "terminals": [{"name": "POS", "nature": "POWER", "direction": "PASSIVE"},
                          {"name": "NEG", "nature": "POWER", "direction": "PASSIVE"}]}


def _stage() -> dict:
    return {
        "key": STAGE, "kind": "COMPOSITE",
        "label": ("Stage root of bat/string: one battery string with one DC port (DC_BUS_2W, BIDIR) (FIXTURE structure, "
                  "no source gives one; owner answer Q2 (a) of 2026-12-14). sys.product_root 1.0.0 is unchanged and "
                  f"has no DC_BAT port. {TAG}"),
        "terminals": [{"name": "P", "nature": "POWER", "boundary": True},
                      {"name": "N", "nature": "POWER", "boundary": True}],
        "ports": [{"name": "DC", "type": "DC_BUS_2W", "members": {"pos": "P", "neg": "N"}, "power_flow": "BIDIR"}],
        "slots": [{"name": "battery", "type": "pos.battery", "role": "BATTERY", "ordinal": 1}],
        "nets": [{"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "battery.POS"]},
                 {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "battery.NEG"]}],
    }


AUTONOMY_RULE = {
    "key": "bat.autonomy_vs_backup", "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "STAGE",
    "scope_selector": {"call": "objects", "args": [], "filter": {"role": "STAGE", "within": "stage"}},
    "lhs": {"param": "bat.string.autonomy", "bind": "self"},
    "comparator": "GE",
    "rhs": {"param": "bat.string.t_backup", "bind": "self"},
    "units": "s", "context_mode": "EACH_CONTEXT", "severity": "HARD", "derived_inputs": ["bat.string.autonomy"],
    "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
    "justification": {
        "text": ("The battery's autonomy is at least the backup duration the system requires: autonomy ≥ "
                 "backup_duration, a HARD constraint (G-05 item 9; E.13). The backup time is entered as a MIN "
                 "requirement allocated to bat.string.t_backup (owner answer Q4 (a) of 2026-12-14). What backup time "
                 "means, its context and load basis stay open (OI-009)."),
        "sources": ["Rev 3.0 G-05 item 9", "Rev 3.0 E.13", "S4-BAT Q4 (a)"]},
    "source_kind": "TOPOLOGY",
}


def topo_storage() -> dict:
    return {
        "package": "topo.storage", "version": "1.0.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": (f"S4-BAT ({TAG}). The battery string bat/string 1.0.0 (FIXTURE structure; Rev 3.0 gives none; owner "
                  "answers Q1–Q8 (a) of 2026-12-14): one ECM position, one DC_BUS_2W port. Filed as conversion "
                  "function DC_LINK, family BATTERY: the schema and the database allow no storage function (S4-BAT "
                  "builder note). Methods: G-05 bat.* 1.0.0; rule bat.autonomy_vs_backup (HARD)."),
        "requires": [dict(PORTTYPES)],
        "object_types": [pos_battery(), _stage()],
        "topologies": [{
            "key": "bat", "conversion_function": "DC_LINK", "family": "BATTERY", "isolation": "NONE",
            "power_flow_capability": "BI", "variant": "string", "revision": "1.0.0", "change_class": "MINOR",
            "root": STAGE, "operating_modes": [],
            "constraints": [copy.deepcopy(AUTONOMY_RULE)],
            "method_bindings": [
                {"analysis": "BATTERY_ENERGY", "required": False,
                 "candidates": [{"method": "bat.energy_nominal", "version": "^1.0"}]},
                {"analysis": "BATTERY_AUTONOMY", "required": True,
                 "candidates": [{"method": "bat.autonomy", "version": "^1.0"}]},
                {"analysis": "BATTERY_DISCHARGE_ECM", "required": False,
                 "candidates": [{"method": "bat.cp_discharge_ecm", "version": "^1.0"}]},
            ],
        }],
    }


BUILDS = {"params.core@1.12.0": params_core, "methods.battery@1.0.0": methods_battery,
          "topo.storage@1.0.0": topo_storage}


def main() -> None:
    for ref, build in BUILDS.items():
        (FIX / f"{ref}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", ref)


if __name__ == "__main__":
    main()
