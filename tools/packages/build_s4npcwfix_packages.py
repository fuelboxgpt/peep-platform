"""Build the S4-NPCW-FIX package versions (PR-S4ST-001; owner answer Q-1 a of 2026-12-15, pre-build answers A a and
B a, ``tasks/S4-NPCW-FIX/DECISIONS.md``): the NPC switching and recovery losses at the upper DC voltage. Run from the
repository root: ``python3 tools/packages/build_s4npcwfix_packages.py``. Deterministic; the files are committed and
checked by the package loader and by ``tests/contracts/test_s4npcwfix_packages.py``.

- **methods.npc 1.3.0** holds one new method version only (a method key@version is defined once):
  ``loss.switching_npc3l`` **2.0.0** on the new frozen kernel ``loss_switching_npc3l_v2_0_0.py`` = 1.0.0 (methods.npc
  1.1.0, read from its file) plus the input ``v_dc_comm`` bound to ``port.dc_bus.v_dc_hi``: the commutated voltage is
  V_dc,hi/2, while the modulation index and the device currents keep ``v_dc`` = ``port.dc_bus.v_dc_lo``. The version
  is a new major (builder proposal S4NPCWFIX-N-01): revision 1.2.0 binds ``^1.0``, so a 1.x version would be taken by
  every 1.2.0 design resolved after publication, against owner answer A (1.2.0 designs keep reading V_dc,lo).
- **topo.inverters 2.20.0** holds one topology revision only (a topology revision is published once, S4TOPO-N-02):
  ``inv.npc3l/diode_clamped`` **1.3.0** = 1.2.0 (topo.inverters 2.17.0, read from its file) with SWITCHING_LOSS bound
  to ``loss.switching_npc3l ^2.0``; every other binding, rule and the structure unchanged, so DEVICE_LOSS_TOTALS,
  JUNCTION_TEMPERATURE (SG-ET) and the three HARD T_j rules read the new switching outputs.

params.core is not versioned: ``port.dc_bus.v_dc_hi`` exists for DC_BUS_3W in params.core 1.9.0, which methods.npc 1.1.0
already requires. Every published version stays byte for byte as it is (read, never written). The numeric vectors at
V_dc,hi ≠ V_dc,lo come from the independent time-domain simulation ``worksheets/npc3l_losses_check.py``
(``vectors_comm``); the curves are the FIXTURE curves of methods.losses 1.1.0. Nothing here is manufacturer data.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
METHOD, VERSION, KERNEL = "loss.switching_npc3l", "2.0.0", "loss_switching_npc3l_v2_0_0"
TAG = "S4-NPCW-FIX, PR-S4ST-001, DR-079 PROPOSED"


def _npcw():
    """The S4-NPCW builder (read only, never changed): the device-input helpers and the mirror averaging."""
    spec = importlib.util.spec_from_file_location("build_s4npcw", ROOT / "tools" / "packages" / "build_s4npcw_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


NPCW = _npcw()
ws = NPCW.ws


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _sha(name: str) -> str:
    return hashlib.sha256((KERNELS / f"{name}.py").read_bytes()).hexdigest()


def _old() -> dict:
    (m,) = [m for m in load("methods.npc@1.1.0")["methods"] if m["method"] == METHOD]
    return m


# ------------------------------------------------------------------------------------------------ methods.npc 1.3.0
V_DC_COMM = {"name": "v_dc_comm", "definition": "port.dc_bus.v_dc_hi", "bind": "port:DC_IN", "form": "SCALAR",
             "unit": "V", "required": True}

ASSUMPTIONS = [
    "Diode-clamped three-level NPC, three balanced phases, sinusoidal phase currents; f_sw ≫ f₁; dead time neglected",
    ("Sine-triangle PWM with phase-disposition carriers and no zero-sequence term (S4-NPCW Q4 a): other modulations or "
     "carriers → MODEL_NOT_APPLICABLE, not entered → UNKNOWN_INPUT; N = 720 samples over 2π (G-07 item 8)"),
    ("Which DC voltage is used for what (S4-NPCW-FIX, owner answer Q-1 a of 2026-12-15; DR-079 item 2): the context's "
     "V_dc,lo gives the operating point — the modulation index m = 2√2·V_LL/(√3·V_dc,lo), the device currents and so "
     "which commutation happens when, as wave.npc3l_carrier_based, loss.conduction_npc3l and the NP ripple "
     "(S4NPCW-N-01); the context's V_dc,hi is the commutated voltage: each commutation switches V_dc,hi/2, the worst "
     "case for the switching and recovery energy. m > 1 → OUT_OF_MODEL_RANGE without values"),
    ("Co-packed reverse diodes D1…D4 on the switch positions' components (Q5 a); a discrete reverse path is not "
     "modelled (OI-167)"),
    ("Each commutation is between one transistor and one diode of the same phase and switches V_dc,hi/2: T1/Dc1 "
     "(u > 0, i > 0), T3/D1 (u > 0, i < 0), T4/Dc2 (u < 0, i < 0), T2/D4 (u < 0, i > 0); one commutation per carrier "
     "period"),
    "Switching energy from the device curve at T_j, scaled by ((V_dc,hi/2)/V_ref)^k_v (D.8)",
    ("V_dc,hi below V_dc,lo (or not > 0) is an inconsistent operating point → PARAM_RANGE_VIOLATION with a note "
     "(builder proposal S4NPCWFIX-N-02)"),
    "n equal parallel devices share the current equally (OD-08 a); outputs are per device",
    NPCW.SG,
]

COMM_NOTES = {"TV-S4NPCWFIX-01": "100 kW, 415 V, pf 0.9, V_dc,lo 700 V (m = 0.968), V_dc,hi 800 V",
              "TV-S4NPCWFIX-02": "100 kW, 415 V, pf −0.9 (regenerating), V_dc,lo 700 V, V_dc,hi 900 V"}
SIM_SOURCE = ("INDEPENDENT: worksheets/npc3l_losses_check.py vectors_comm, a time-domain PWM simulation (carrier ratio "
              "200, 400 steps per carrier period, no peep import; references and currents from V_dc,lo, every switching "
              "and recovery energy at V_dc,hi/2), FIXTURE curves at T_j = 125 °C; values of phase A, the mean of each "
              "mirror pair (S1/S4, S2/S3, D1/D4, D2/D3, Dc1/Dc2); {}; f_sw 10 kHz, E_sw split evenly into E_on and E_off "
              "in the simulation; tolerance 0.75 W for the finite carrier ratio (the kernel is the switching-averaged "
              "limit)")


def _device_values() -> dict:
    return NPCW._device_vector_inputs(
        {"e_sw": "FIX_ESW", "e_rr": "FIX_ERR", "k_v": 1.0, "k_vd": 1.0, "t_j": 125.0, "t_jd": 125.0, "n": 1},
        {"e_rr": "FIX_ERR", "k_vd": 1.0, "t_j": 125.0, "n": 1})


def _expect(result: dict) -> dict:
    x = NPCW._mirror(result["p_sw"])
    exp = {f"p_sw_t_a_{s}": NPCW._r(x[NPCW._dev(s, "t")]) for s in NPCW.SWITCHES}
    exp |= {f"p_rr_d_a_{s}": NPCW._r(x[NPCW._dev(s, "d")]) for s in NPCW.SWITCHES}
    return exp | {f"p_rr_a_{c}": NPCW._r(x[c]) for c in NPCW.CLAMPS}


def vectors() -> list[dict]:
    dev = _device_values()
    out = []
    # 1. the 1.0.0 vectors with V_dc,hi = V_dc,lo: 2.0.0 gives what 1.0.0 gave (same ids, same expectations)
    for vec in copy.deepcopy(_old()["test_vectors"]):
        vec["inputs"] = {**vec["inputs"], "v_dc_comm": vec["inputs"].get("v_dc", 700.0)}
        if vec["id"] == "TV-S4NPCW-S-N3":           # m > 1 at V_dc 600 V; V_dc,hi stays at the base 700 V
            vec["inputs"]["v_dc_comm"] = 700.0
        out.append(vec)
    # 2. the independent simulation at V_dc,hi ≠ V_dc,lo (acceptance 5)
    for sim in ws.vectors_comm():
        i = sim["inputs"]
        op = {"modulation": "SPWM", "carrier": "PD", "p": i["p"], "v_ll": i["v_ll"], "pf": i["pf"], "v_dc": i["v_dc"],
              "f_sw": i["f_sw"], "v_dc_comm": i["v_dc_comm"]}
        out.append({"id": f"{sim['id']}-S", "inputs": op | dev, "expect": {"outputs": _expect(sim["result"])},
                    "tolerance_abs": 0.75, "source": SIM_SOURCE.format(COMM_NOTES[sim["id"]])})
    # 3. hand values and negative vectors at V_dc,lo 700 V, V_dc,hi 800 V
    base = {"modulation": "SPWM", "carrier": "PD", "p": 100000.0, "v_ll": 415.0, "pf": 0.9, "v_dc": 700.0,
            "f_sw": 10000.0, "v_dc_comm": 800.0} | dev
    i_pk = math.sqrt(2) * 1e5 / (math.sqrt(3) * 415.0 * 0.9)
    p_t1 = 1e4 * (400.0 / 600.0) * 2e-4 * i_pk * 1.9 / (2 * math.pi)
    out += [
        {"id": "TV-S4NPCWFIX-S-HI", "inputs": base, "expect": {"outputs": {"p_sw_t_a_s1": NPCW._r(p_t1)}},
         "tolerance_abs": 0.1,
         "source": ("DERIVED, closed form at V_dc,lo 700 V, V_dc,hi 800 V: T1 switches V_dc,hi/2 = 400 V while u > 0 "
                    "and i > 0 (which samples those are follows from m at V_dc,lo, but the set u > 0 does not depend "
                    "on m), so with E_sw = 2e-4·I J at 600 V (FIXTURE, 125 °C) and k_v = 1, "
                    f"P = f_sw·(400/600)·2e-4·Î·(1 + pf)/(2π) = {p_t1:.3f} W for Î = {i_pk:.3f} A; tolerance 0.1 W "
                    "for the 720-sample sum")},
        {"id": "TV-S4NPCWFIX-S-N1", "inputs": base | {"v_dc_comm": None}, "expect": {"status": "UNKNOWN_INPUT"},
         "source": "DERIVED: V_dc,hi not entered is UNKNOWN, never defaulted to V_dc,lo"},
        {"id": "TV-S4NPCWFIX-S-N2", "inputs": base | {"v_dc_comm": 650.0}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
         "source": "DERIVED: V_dc,hi 650 V below V_dc,lo 700 V is not an operating point (S4NPCWFIX-N-02)"},
        {"id": "TV-S4NPCWFIX-S-N3", "inputs": base | {"v_dc_comm": "OUT_OF_MODEL_RANGE"},
         "expect": {"status": "OUT_OF_MODEL_RANGE"}, "source": "DERIVED: an upstream status passes through"},
    ]
    return out


def m_switching() -> dict:
    m = copy.deepcopy(_old())
    names = [i["name"] for i in m["inputs"]]
    m["inputs"].insert(names.index("f_sw") + 1, copy.deepcopy(V_DC_COMM))
    m["version"] = VERSION
    m["dimensional_signature"] = ("p_sw[W] = f(p[W], v_ll[V], pf[1], v_dc[V], f_sw[Hz], v_dc_comm[V], modulation, "
                                  "carrier, E_sw(I_C[A], T_j[degC])[J], E_rr(I_F[A], T_j[degC])[J], k_v[1], t_j[degC], "
                                  "n[1])")
    m["assumptions"] = copy.deepcopy(ASSUMPTIONS)
    m["test_vectors"] = vectors()
    m["implementation"] = {"entry": f"peep.analysis.methods.kernels.{KERNEL}:compute", "source_sha256": _sha(KERNEL)}
    m["sources"] = ["Rev 3.0 F.12 SWITCHING_LOSS (3L, V_dc,hi/2 per commutation loop)", "Rev 3.0 Part G G-07",
                    "Rev 3.0 Part D D.8, D.11.3", "worksheets/npc3l_losses_check.py",
                    "tasks/S4/REVIEW_claude_S4ST_r1.md PR-S4ST-001; tasks/S4/DECISIONS.md Q-1 (a)"]
    return m


def methods_npc() -> dict:
    return {
        "package": "methods.npc", "version": "1.3.0", "package_type": "METHOD", "change_class": "MINOR",
        "label": ("S4-NPCW-FIX (PR-S4ST-001; owner answer Q-1 a of 2026-12-15; DR-079 PROPOSED). loss.switching_npc3l "
                  "2.0.0: the NPC switching and recovery losses with the commutated voltage V_dc,hi/2 (input "
                  "v_dc_comm = port.dc_bus.v_dc_hi) and the modulation index and currents from V_dc,lo as before. "
                  "1.0.0 stays in methods.npc 1.1.0, the other methods in 1.0.0–1.2.0. Vector curves FIXTURE "
                  "(methods.losses 1.1.0). No manufacturer data. Status DRAFT until the owner publishes it."),
        "requires": [{"package_id": "params.core", "version": "1.9.0"}],
        "methods": [m_switching()],
    }


# --------------------------------------------------------------------------------------------- topo.inverters 2.20.0
def topo_inverters() -> dict:
    old = load("topo.inverters@2.17.0")
    (top,) = copy.deepcopy(old["topologies"])
    assert (top["key"], top["variant"], top["revision"]) == ("inv.npc3l", "diode_clamped", "1.2.0")
    top["revision"] = "1.3.0"
    (b,) = [b for b in top["method_bindings"] if b["analysis"] == "SWITCHING_LOSS"]
    assert b["candidates"] == [{"method": METHOD, "version": "^1.0"}]
    b["candidates"] = [{"method": METHOD, "version": "^2.0"}]
    return {
        "package": "topo.inverters", "version": "2.20.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": (old["label"] + " Version 2.20.0 (S4-NPCW-FIX, PR-S4ST-001, owner answer "
                  "Q-1 a of 2026-12-15; DR-079 PROPOSED): holds inv.npc3l/diode_clamped 1.3.0 only (1.2.0 stays in "
                  "2.17.0 and its designs stay as they are, owner answer A a) = 1.2.0 with SWITCHING_LOSS bound to "
                  "loss.switching_npc3l ^2.0 (methods.npc 1.3.0: the commutated voltage V_dc,hi/2); structure, rules "
                  "and every other binding unchanged, so DEVICE_LOSS_TOTALS, JUNCTION_TEMPERATURE (SG-ET) and the "
                  "junction-temperature rules follow."),
        "requires": copy.deepcopy(old["requires"]),
        "object_types": copy.deepcopy(old["object_types"]),
        "topologies": [top],
    }


BUILDS = {"methods.npc@1.3.0": methods_npc, "topo.inverters@2.20.0": topo_inverters}


def main() -> None:
    for name, build in BUILDS.items():
        (FIX / f"{name}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
