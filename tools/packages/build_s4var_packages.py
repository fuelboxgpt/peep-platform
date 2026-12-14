"""Build the S4-VAR package versions (task S4-VAR, DR-081): the active NPC and the common-emitter T-type, the two
three-level legs of the T2 drawing, as knowledge only (NFR-010). Run from the repository root:
``python3 tools/packages/build_s4var_packages.py``. Deterministic; the files are committed and checked by the package
loader and by ``tests/contracts/test_s4var_packages.py``.

Source: ``tasks/S4-entry/T2_N1_PROPOSAL.md`` T2-A and T2-B (points T2-1…T2-5 approved by the owner on 2026-12-13; Rev
3.0 has no structure for either variant, SG-1), F.14 as the pattern, F.1 TopologyVariant ``active_npc``, F TC-04,
TC-05, TC-08, G-04 "3L NPC", the N1 formula (approved 2026-12-13). Owner pre-build answers Q1–Q8 all (a) of
2026-12-14 13:59 IST (``tasks/S4-VAR/DECISIONS.md``). Nothing here is manufacturer data.

- **topo.cells 1.6.0** = the published 1.5.0 (read from its file) plus ``cell.anpc3l`` and ``cell.ttype3l``. All
  switches, the active clamps S5/S6 included, are ``pos.switch`` with role CONTROLLED_SWITCH (Q2 a: a gate vector may
  name only CONTROLLED_SWITCH slots, so this is the role that loads; ``clamp_impl`` = ACTIVE_SWITCH and the position
  class are stated in the slot's cell label). PROHIBITED states are the gate vectors that break an interlock
  (the switching check requires a PROHIBITED state to break one, S4VAR-N-01).
- **topo.inverters 2.18.0** holds the two new topologies only (a topology revision is published once, S4TOPO-N-02):
  ``inv.npc3l/active_npc`` 1.0.0 (stage ``inv.npc3l.anpc_stage``; TC-04 on the 18 switch positions, TC-05, TC-08) and
  ``inv.ttype3l/common_emitter`` 1.0.0 (stage ``inv.ttype3l.stage``; TC-05, TC-08; TC-04 as the owner answers the
  T-type question of 2026-12-14). No loss or thermal binding (Q1 a, OI-177).
- **params.core 1.11.0** = 1.10.0 plus the stage definitions of the two new stages (Q6 a: an existing definition
  cannot change its ``applies_to``).
- **methods.npc 1.2.0**: ``dc.min_voltage_3l``, ``stress.blocking_npc`` and ``np.balance_3l`` 1.1.0 on the active-NPC
  stage, ``dc.min_voltage_3l`` and ``np.balance_3l`` 1.2.0 on the T-type stage, all on the frozen kernels of 1.0.0
  (Q4 a, Q7 a); ``stress.blocking_ttype`` 1.0.0 on one new frozen kernel (Q5 a).
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
TAG = "S4-VAR, DR-081, PROPOSED"
NPC = "inv.npc3l.stage"
ANPC = "inv.npc3l.anpc_stage"
TT = "inv.ttype3l.stage"
PORTTYPES = {"package_id": "vocab.porttypes", "version": "1.1.0"}
# owner answer to S4VAR-N-02 of 2026-12-14 15:22 IST: option 1, no TC-04 on the T-type (OI-178 hands position-class
# selection to S4-FIX); "2" would add one TC-04 at the outer value
TTYPE_TC04: str | None = None


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _swap(obj, old: str, new: str):
    """A deep copy of ``obj`` with every string ``old`` replaced by ``new`` (keys and values)."""
    return json.loads(json.dumps(obj, ensure_ascii=False).replace(old, new))


def _gate(slot: str, value: str) -> dict:
    return {"op": "eq", "args": [{"param": "state.gate", "bind": f"self/{slot}"}, {"enum": value}]}


def _on(slot: str) -> dict:
    return _gate(slot, "ON")


def _not_both(a: str, b: str) -> dict:
    return {"op": "not", "args": [{"op": "and", "args": [_on(a), _on(b)]}]}


def _implies(a: str, b: str) -> dict:
    return {"op": "implies", "args": [_on(a), _on(b)]}


def _discrete(slot: str) -> dict:
    return {"op": "eq", "args": [{"param": "config.reverse_path_impl", "bind": f"self/{slot}"}, {"enum": "DISCRETE"}]}


def _terminals(sw, groups: dict) -> list[dict]:
    return [{"name": n, "nature": "POWER", "boundary": True} for n in ("P", "NP", "N", "MID")] + [
        {"name": f"{pre}_{s}", "nature": "SIGNAL", "domain": "GATE_DRIVE", "boundary": True,
         "isolation_group": groups[s]} for s in sw for pre in ("G", "GR")]


def _gate_nets(sw) -> list[dict]:
    return [n for s in sw for n in (
        {"name": f"G_{s}", "domain": "GATE_DRIVE", "members": [f"self.G_{s}", f"{s}.CTRL"]},
        {"name": f"GR_{s}", "domain": "GATE_DRIVE", "members": [f"self.GR_{s}", f"{s}.CTRL_REF"]})]


def _gates(sw, on: str) -> dict:
    return {s: ("ON" if s in on.split(",") else "OFF") for s in sw}


def _prohibited(sw, allowed: set[tuple], hazard) -> list[dict]:
    """Every gate vector that breaks an interlock and is not an allowed state, with its hazard (S4VAR-N-01)."""
    rows = []
    for v in itertools.product((False, True), repeat=len(sw)):
        g = dict(zip(sw, v, strict=True))
        h = hazard(g)
        if h is None:
            continue
        assert tuple(v) not in allowed
        bits = "".join("1" if x else "0" for x in v)
        rows.append({"key": "PROHIBITED_" + bits, "class": "PROHIBITED", "hazard": h,
                     "gates": {s: ("ON" if g[s] else "OFF") for s in sw}})
    return rows


def _cell(key, sw, label, slots, nets, allowed, transitions, interlocks, hazard, groups) -> dict:
    states = [{"key": k, "class": c, "gates": _gates(sw, on), "output": o, "paths": p} for k, c, on, o, p in allowed]
    vectors = {tuple(s["gates"][x] == "ON" for x in sw) for s in states}
    return {
        "key": key, "kind": "COMPOSITE", "is_switching_cell": True, "label": label,
        "terminals": _terminals(sw, groups), "slots": slots, "nets": nets + _gate_nets(sw),
        "switching_states": states + _prohibited(sw, vectors, hazard),
        "transitions": [{"from": a, "to": b, "sequence": s} for a, b, s in transitions],
        "interlocks": interlocks,
    }


# ------------------------------------------------------------------------------------------- T2-A cell.anpc3l
ASW = ("S1", "S2", "S3", "S4", "S5", "S6")
_A_NETS = [
    {"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "S1.HV", "D1.K"]},
    {"name": "X1", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
     "members": ["S1.LV", "S2.HV", "S5.HV", "D1.A", "D2.K", "D5.K"]},
    {"name": "MID", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
     "members": ["self.MID", "S2.LV", "S3.HV", "D2.A", "D3.K"]},
    {"name": "X2", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
     "members": ["S3.LV", "S4.HV", "S6.LV", "D3.A", "D4.K", "D6.A"]},
    {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "S4.LV", "D4.A"]},
    {"name": "NP", "domain": "DC_RAIL_MID", "potential": "NP", "members": ["self.NP", "S5.LV", "S6.HV", "D5.A", "D6.K"]},
]
_UP = {"pos": [["S5", "REVERSE_PATH"], ["S2", "CHANNEL_FWD"]], "neg": [["S2", "REVERSE_PATH"], ["S5", "CHANNEL_FWD"]]}
_LO = {"pos": [["S6", "CHANNEL_FWD"], ["S3", "REVERSE_PATH"]], "neg": [["S3", "CHANNEL_FWD"], ["S6", "REVERSE_PATH"]]}
_A_ALLOWED = [
    ("P", "VALID", "S1,S2", "P", {"pos": [["S1", "CHANNEL_FWD"], ["S2", "CHANNEL_FWD"]],
                                   "neg": [["S2", "REVERSE_PATH"], ["S1", "REVERSE_PATH"]]}),
    ("N", "VALID", "S3,S4", "N", {"pos": [["S4", "REVERSE_PATH"], ["S3", "REVERSE_PATH"]],
                                   "neg": [["S3", "CHANNEL_FWD"], ["S4", "CHANNEL_FWD"]]}),
    ("O_U", "VALID", "S2,S5", "NP", copy.deepcopy(_UP)),
    ("O_L", "VALID", "S3,S6", "NP", copy.deepcopy(_LO)),
    ("O_UL", "VALID", "S2,S3,S5,S6", "NP", {"pos": copy.deepcopy(_UP["pos"]), "neg": copy.deepcopy(_LO["neg"])}),
    ("PO_dead", "TRANSITIONAL", "S2", "CURRENT_DEPENDENT",
     {"pos": copy.deepcopy(_UP["pos"]), "neg": [["S2", "REVERSE_PATH"], ["S1", "REVERSE_PATH"]]}),
    ("ON_dead", "TRANSITIONAL", "S3", "CURRENT_DEPENDENT",
     {"pos": [["S4", "REVERSE_PATH"], ["S3", "REVERSE_PATH"]], "neg": copy.deepcopy(_LO["neg"])}),
    ("OU_S6", "TRANSITIONAL", "S2,S5,S6", "NP", copy.deepcopy(_UP)),
    ("OL_S5", "TRANSITIONAL", "S3,S5,S6", "NP", copy.deepcopy(_LO)),
    ("ALL_OFF", "TRANSITIONAL", "", "CURRENT_DEPENDENT",
     {"pos": [["S4", "REVERSE_PATH"], ["S3", "REVERSE_PATH"]], "neg": [["S2", "REVERSE_PATH"], ["S1", "REVERSE_PATH"]]}),
]
_A_TRANSITIONS = [
    ("P", "PO_dead", ["off:S1"]), ("PO_dead", "O_U", ["wait:t_dead", "on:S5"]),
    ("O_U", "PO_dead", ["off:S5"]), ("PO_dead", "P", ["wait:t_dead", "on:S1"]),
    ("N", "ON_dead", ["off:S4"]), ("ON_dead", "O_L", ["wait:t_dead", "on:S6"]),
    ("O_L", "ON_dead", ["off:S6"]), ("ON_dead", "N", ["wait:t_dead", "on:S4"]),
    ("O_U", "OU_S6", ["on:S6"]), ("OU_S6", "O_UL", ["on:S3"]),
    ("O_UL", "OU_S6", ["off:S3"]), ("OU_S6", "O_U", ["off:S6"]),
    ("O_L", "OL_S5", ["on:S5"]), ("OL_S5", "O_UL", ["on:S2"]),
    ("O_UL", "OL_S5", ["off:S2"]), ("OL_S5", "O_L", ["off:S5"]),
    ("PO_dead", "ALL_OFF", ["wait:t_seq", "off:S2"]), ("ON_dead", "ALL_OFF", ["wait:t_seq", "off:S3"]),
]


def _a_hazard(g: dict) -> str | None:
    if (g["S1"] and g["S3"]) or (g["S2"] and g["S4"]) or (g["S1"] and g["S5"]) or (g["S4"] and g["S6"]):
        return "DC_CAPACITOR_SHORT"
    if (g["S1"] and not g["S2"]) or (g["S4"] and not g["S3"]):
        return "UNEQUAL_VOLTAGE_SHARING"
    return None


def cell_anpc3l() -> dict:
    slots = [{"name": s, "type": "pos.switch", "role": "CONTROLLED_SWITCH", "ordinal": i}
             for i, s in enumerate(ASW, start=1)]
    slots += [{"name": f"D{i}", "type": "pos.diode", "role": "REVERSE_PATH_DIODE", "min": 0, "max": 1,
               "ordinal": 6 + i, "applicability": _discrete(f"S{i}")} for i in range(1, 7)]
    label = ("Three-level active NPC leg (T2-A of tasks/S4-entry/T2_N1_PROPOSAL.md, approved 2026-12-13; T2-1: a new "
             "cell, cell.npc3l unchanged). S1 and S4 OUTER, S2 and S3 INNER switch positions; S5 (X1–NP) and S6 (NP–X2) "
             "are the active clamp positions on the nets of Dc1/Dc2 of F.14, clamp_impl = ACTIVE_SWITCH (T2-2). All six "
             "are pos.switch with role CONTROLLED_SWITCH: a gate vector may name only CONTROLLED_SWITCH slots (owner "
             "answer Q2 (a) of 2026-12-14); the position class is stated here, not in a slot attribute (S4TOPO-N-03). "
             "D1…D6 only when config.reverse_path_impl is DISCRETE. Gate isolation groups per leg (T2-A): S1 referenced "
             "to X1, S2 to MID, S3 and S6 to X2, S4 to N, S5 to NP. VALID states P, N, O_U, O_L, O_UL (T2-3); the "
             "loss-balancing states (S1 on with S2 off) stay PROHIBITED under S1 IMPLIES S2. PROHIBITED rows are the "
             "gate vectors that break an interlock (S4VAR-N-01). In O_UL one of the two parallel branches is listed per "
             "current direction. Output strings and path labels FIXTURE. " + TAG)
    groups = {"S1": "X1", "S2": "MID", "S3": "X2", "S6": "X2", "S4": "N", "S5": "NP"}
    interlocks = [_not_both("S1", "S3"), _not_both("S2", "S4"), _implies("S1", "S2"), _implies("S4", "S3"),
                  _not_both("S1", "S5"), _not_both("S4", "S6")]
    return _cell("cell.anpc3l", ASW, label, slots, copy.deepcopy(_A_NETS), _A_ALLOWED, _A_TRANSITIONS, interlocks,
                 _a_hazard, groups)


# ------------------------------------------------------------------------------------------- T2-B cell.ttype3l
TSW = ("S1", "S2", "S3", "S4")
_T_NETS = [
    {"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "S1.HV", "D1.K"]},
    {"name": "MID", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
     "members": ["self.MID", "S1.LV", "S4.HV", "S3.HV", "D1.A", "D4.K", "D3.K"]},
    {"name": "X", "domain": "SWITCHING_NODE", "potential": "SWITCHING", "members": ["S3.LV", "S2.LV", "D3.A", "D2.A"]},
    {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "S4.LV", "D4.A"]},
    {"name": "NP", "domain": "DC_RAIL_MID", "potential": "NP", "members": ["self.NP", "S2.HV", "D2.K"]},
]
_T_ALLOWED = [
    ("P", "VALID", "S1,S2", "P", {"pos": [["S1", "CHANNEL_FWD"]], "neg": [["S1", "REVERSE_PATH"]]}),
    ("O", "VALID", "S2,S3", "NP", {"pos": [["S2", "CHANNEL_FWD"], ["S3", "REVERSE_PATH"]],
                                   "neg": [["S3", "CHANNEL_FWD"], ["S2", "REVERSE_PATH"]]}),
    ("N", "VALID", "S3,S4", "N", {"pos": [["S4", "REVERSE_PATH"]], "neg": [["S4", "CHANNEL_FWD"]]}),
    ("PO_dead", "TRANSITIONAL", "S2", "CURRENT_DEPENDENT",
     {"pos": [["S2", "CHANNEL_FWD"], ["S3", "REVERSE_PATH"]], "neg": [["S1", "REVERSE_PATH"]]}),
    ("ON_dead", "TRANSITIONAL", "S3", "CURRENT_DEPENDENT",
     {"pos": [["S4", "REVERSE_PATH"]], "neg": [["S3", "CHANNEL_FWD"], ["S2", "REVERSE_PATH"]]}),
    ("ALL_OFF", "TRANSITIONAL", "", "CURRENT_DEPENDENT", {"pos": [["S4", "REVERSE_PATH"]], "neg": [["S1", "REVERSE_PATH"]]}),
]
_T_TRANSITIONS = [
    ("P", "PO_dead", ["off:S1"]), ("PO_dead", "O", ["wait:t_dead", "on:S3"]),
    ("O", "PO_dead", ["off:S3"]), ("PO_dead", "P", ["wait:t_dead", "on:S1"]),
    ("O", "ON_dead", ["off:S2"]), ("ON_dead", "N", ["wait:t_dead", "on:S4"]),
    ("N", "ON_dead", ["off:S4"]), ("ON_dead", "O", ["wait:t_dead", "on:S2"]),
    ("PO_dead", "ALL_OFF", ["wait:t_seq", "off:S2"]), ("ON_dead", "ALL_OFF", ["wait:t_seq", "off:S3"]),
]


def _t_hazard(g: dict) -> str | None:
    if g["S1"] and g["S4"]:
        return "SHOOT_THROUGH"
    if (g["S1"] and g["S3"]) or (g["S2"] and g["S4"]):
        return "DC_CAPACITOR_SHORT"
    return None


def cell_ttype3l() -> dict:
    slots = [{"name": s, "type": "pos.switch", "role": "CONTROLLED_SWITCH", "ordinal": i}
             for i, s in enumerate(TSW, start=1)]
    slots += [{"name": f"D{i}", "type": "pos.diode", "role": "REVERSE_PATH_DIODE", "min": 0, "max": 1,
               "ordinal": 4 + i, "applicability": _discrete(f"S{i}")} for i in range(1, 5)]
    label = ("Three-level T-type leg with a common-emitter anti-series middle switch (T2-B of "
             "tasks/S4-entry/T2_N1_PROPOSAL.md, approved 2026-12-13; T2-4, T2-5: its own topology). S1 (P–MID) and S4 "
             "(MID–N) OUTER, blocking V_dc; S2 (collector on NP) and S3 (collector on MID), emitters at X, INNER, "
             "blocking V_dc/2. The position class is stated here, not in a slot attribute (S4TOPO-N-03). D1…D4 only "
             "when config.reverse_path_impl is DISCRETE. Gate isolation groups per leg: S1 referenced to MID, S2 and S3 "
             "to X, S4 to N. VALID states P (S1, S2), O (S2, S3), N (S3, S4) as F.14's names; interlocks NOT(S1 AND S4) "
             "(SHOOT_THROUGH), NOT(S1 AND S3) and NOT(S2 AND S4) (DC_CAPACITOR_SHORT). PROHIBITED rows are the gate "
             "vectors that break an interlock (S4VAR-N-01). Output strings and path labels FIXTURE. " + TAG)
    groups = {"S1": "MID", "S2": "X", "S3": "X", "S4": "N"}
    interlocks = [_not_both("S1", "S4"), _not_both("S1", "S3"), _not_both("S2", "S4")]
    return _cell("cell.ttype3l", TSW, label, slots, copy.deepcopy(_T_NETS), _T_ALLOWED, _T_TRANSITIONS, interlocks,
                 _t_hazard, groups)


def topo_cells() -> dict:
    old = load("topo.cells@1.5.0")
    pkg = copy.deepcopy(old)
    pkg["version"] = "1.6.0"
    pkg["change_class"] = "MINOR"
    assert [o["key"] for o in pkg["object_types"]] == ["pos.switch", "pos.diode", "cell.halfbridge", "pos.clamp",
                                                       "cell.npc3l"]
    pkg["object_types"] += [cell_anpc3l(), cell_ttype3l()]
    pkg["label"] = old["label"] + (
        " Version 1.6.0 (S4-VAR, DR-081; PROPOSED): adds cell.anpc3l (active NPC leg, T2-A) and cell.ttype3l "
        "(common-emitter T-type leg, T2-B), approved by the owner on 2026-12-13. The types of 1.5.0 are unchanged.")
    return pkg


# ------------------------------------------------------------------------------------------------- params.core
def _np_defs() -> list[dict]:
    spec = __import__("importlib.util").util.spec_from_file_location("s4np", ROOT / "tools/packages/build_s4np_packages.py")
    mod = __import__("importlib.util").util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return [d for d in mod.NEW_DEFS if d["key"].startswith(NPC + ".")]


def _stage_defs(stage: str, what: str) -> list[dict]:
    out = []
    for d in _np_defs():
        d = _swap(d, NPC, stage)
        d = _swap(d, "npc3l.stage.", stage.removeprefix("inv.") + ".")
        d["label"] = d["label"].replace("S4-NP, DR-078, PROPOSED", f"{what}; {TAG}").replace("the NPC stage",
                                                                                              f"the {what} stage")
        out.append(d)
    return out


def _new_defs() -> list[dict]:
    anpc = _stage_defs(ANPC, "active NPC")
    tt = []
    for d in _stage_defs(TT, "T-type"):
        if d["key"] == f"{TT}.v_block_req":
            for part, text in (("outer", "S1, S4: V_dc,hi + V_overshoot"),
                               ("inner", "S2, S3: V_dc,hi/2 + ΔV_np,max + V_overshoot")):
                x = copy.deepcopy(d)
                x["key"] = f"{TT}.v_block_req_{part}"
                x["quantity_identity"] = f"ttype3l.stage.v_block_req_{part}"
                x["source"] = "F TC-04 applied to the T-type (stress.blocking_ttype output); T2-B"
                x["label"] = f"Blocking voltage the {part.upper()} switch positions must hold, {text} ({TAG})"
                tt.append(x)
        elif d["key"] == f"{TT}.k_v_block" and TTYPE_TC04 not in ("2", "3"):
            continue                                       # read by TC-04 only, which the T-type does not carry yet
        else:
            tt.append(d)
    return anpc + tt


def params_core() -> dict:
    old = load("params.core@1.10.0")
    pkg = copy.deepcopy(old)
    pkg["version"] = "1.11.0"
    pkg["change_class"] = "MINOR"
    new = _new_defs()
    assert not {d["key"] for d in pkg["definitions"]} & {d["key"] for d in new}
    pkg["definitions"] += new
    pkg["label"] = old["label"] + (
        f" Version 1.11.0 (S4-VAR, DR-081; PROPOSED): adds the stage definitions of {ANPC} and {TT} (modulation, "
        "carrier arrangement, headroom, k_v, V_overshoot; DERIVED V_dc,min, V_block,req and NP ripple), owner answer "
        "Q6 (a): an existing definition cannot widen its applies_to. No numeric data. No existing definition is changed.")
    return pkg


# ------------------------------------------------------------------------------------------------- methods.npc
def _sha(name: str) -> str:
    return hashlib.sha256((KERNELS / f"{name}.py").read_bytes()).hexdigest()


def _on_stage(m: dict, stage: str, version: str, what: str) -> dict:
    m = _swap(m, NPC, stage)
    m["version"] = version
    m["assumptions"] = m["assumptions"] + [(f"Same frozen kernel and vectors as {m['method']} 1.0.0, applied to the "
                                            f"{what} stage {stage} (S4-VAR Q4 a, Q7 a)")]
    return m


def m_blocking_ttype(blocking: dict) -> dict:
    vi = lambda v, dv, vo: {"v_dc_hi": v, "dv_np_max": dv, "v_overshoot": vo}
    m = _swap(blocking, NPC, TT)
    m["method"], m["version"] = "stress.blocking_ttype", "1.0.0"
    m["outputs"] = [{"name": f"v_block_req_{p}", "definition": f"{TT}.v_block_req_{p}", "bind": "self",
                     "form": "SCALAR", "unit": "V", "behaviour": "DERIVED"} for p in ("outer", "inner")]
    m["dimensional_signature"] = ("v_block_req_outer[V], v_block_req_inner[V] = f(v_dc_hi[V], dv_np_max[V], "
                                  "v_overshoot[V])")
    m["assumptions"] = [
        "OUTER positions S1 (P–MID) and S4 (MID–N) block the whole DC link (T2-B)",
        ("INNER positions S2, S3 of the anti-series middle path block one DC-link half plus ΔV_np, as every position "
         "of the diode-clamped NPC (Rev 3.0 F TC-04)"),
        "ΔV_np is the entered limit ΔV_np,max (as stress.blocking_npc 1.0.0, owner answer 2a of 2026-12-14)",
        "V_overshoot is the entered commutation overshoot, the same for both kinds of position"]
    m["test_vectors"] = [
        {"id": "TV-S4VAR-BT-01", "inputs": vi(800, 40, 100),
         "expect": {"outputs": {"v_block_req_outer": 900.0, "v_block_req_inner": 540.0}}, "tolerance_abs": 1e-9,
         "source": "DERIVED: outer 800 + 100 = 900 V; inner 800/2 + 40 + 100 = 540 V"},
        {"id": "TV-S4VAR-BT-02", "inputs": vi(750, 32.1, 0),
         "expect": {"outputs": {"v_block_req_outer": 750.0, "v_block_req_inner": 407.1}}, "tolerance_abs": 1e-9,
         "source": "DERIVED: outer 750 + 0; inner 750/2 + 32.1 + 0 = 407.1 V"},
        {"id": "TV-S4VAR-BT-03", "inputs": vi(800, None, 100), "expect": {"status": "UNKNOWN_INPUT"},
         "source": "DERIVED: ΔV_np,max is required, never defaulted"},
        {"id": "TV-S4VAR-BT-04", "inputs": vi(800, 0, 100), "expect": {"status": "PARAM_RANGE_VIOLATION"},
         "source": "DERIVED: ΔV_np,max ≤ 0 is outside the domain"},
    ]
    m["implementation"] = {"entry": "peep.analysis.methods.kernels.stress_blocking_ttype_v1_0_0:compute",
                           "source_sha256": _sha("stress_blocking_ttype_v1_0_0")}
    m["sources"] = ["Rev 3.0 F TC-04", "Rev 3.0 F.12 DEVICE_VOLTAGE_STRESS (3L)",
                    "tasks/S4-entry/T2_N1_PROPOSAL.md T2-B (owner-approved 2026-12-13)"]
    return m


def methods_npc() -> dict:
    old = {m["method"]: m for m in load("methods.npc@1.0.0")["methods"]}
    dc, bl, np_ = old["dc.min_voltage_3l"], old["stress.blocking_npc"], old["np.balance_3l"]
    return {
        "package": "methods.npc", "version": "1.2.0", "package_type": "METHOD", "change_class": "MINOR",
        "label": ("S4-VAR (DR-081; PROPOSED). FIXTURE values in the vectors. The three-level DC-link methods on the "
                  f"active-NPC stage {ANPC} (dc.min_voltage_3l, stress.blocking_npc, np.balance_3l 1.1.0) and on the "
                  f"T-type stage {TT} (dc.min_voltage_3l, np.balance_3l 1.2.0), on the frozen kernels of methods.npc "
                  "1.0.0 (owner answers Q4 (a), Q7 (a) of 2026-12-14), and stress.blocking_ttype 1.0.0 on one new "
                  "frozen kernel (Q5 (a)). The methods of 1.0.0 and 1.1.0 stay where they are. No manufacturer data. "
                  "Status DRAFT until the owner publishes it."),
        "requires": [{"package_id": "params.core", "version": "1.11.0"}],
        "methods": [_on_stage(dc, ANPC, "1.1.0", "active NPC"), _on_stage(bl, ANPC, "1.1.0", "active NPC"),
                    _on_stage(np_, ANPC, "1.1.0", "active NPC"),
                    _on_stage(dc, TT, "1.2.0", "T-type"), _on_stage(np_, TT, "1.2.0", "T-type"),
                    m_blocking_ttype(bl)],
    }


# ---------------------------------------------------------------------------------------------- topo.inverters
def _npc_topology() -> dict:
    (top,) = load("topo.inverters@2.16.0")["topologies"]
    return top


def _stage(key: str, leg: str, sw, what: str, topology: str) -> dict:
    (base,) = load("topo.inverters@2.16.0")["object_types"]
    st = copy.deepcopy(base)
    st["key"] = key
    st["slots"] = [{"name": "leg", "type": leg, "index": "PHASE", "ordinal": 1}]
    st["ports"] = [p for p in st["ports"] if not p["name"].startswith("GATE_")] + [
        {"name": f"GATE_{s}", "type": "GATE_DRIVE", "index": "PHASE",
         "members": {"ctrl": f"leg[p].G_{s}", "ref": f"leg[p].GR_{s}"}} for s in sw]
    st["label"] = (f"Stage root of {topology} ({what}, T2 drawing approved 2026-12-13). Ports DC_IN (DC_BUS_3W: P, NP, "
                   f"N), AC_OUT (AC_3PH_3W) and GATE_{sw[0]}…GATE_{sw[-1]} per phase ({3 * len(sw)}). The optional "
                   "NP_SENSE port is not built (OI-157). Parameters modulation and carrier_arrangement as "
                   f"inv.npc3l.stage. {TAG}")
    return st


def _constraints(stage: str, tc04: bool) -> list[dict]:
    rules = _swap([c for c in _npc_topology()["constraints"] if c["key"] in ("TC-04", "TC-05", "TC-08")], NPC, stage)
    for r in rules:
        r["justification"]["sources"] = r["justification"]["sources"] + [
            "tasks/S4-entry/T2_N1_PROPOSAL.md (T2, owner-approved 2026-12-13)"]
    return [r for r in rules if tc04 or r["key"] != "TC-04"]


def _ttype_constraints() -> list[dict]:
    rules = _constraints(TT, tc04=False)
    if TTYPE_TC04 == "2":
        (tc04,) = _swap([c for c in _npc_topology()["constraints"] if c["key"] == "TC-04"], NPC, TT)
        tc04["rhs"] = {"op": "add", "args": [
            {"call": "max_over", "args": [{"lambda": {"var": "ctx", "body":
                                           {"param": "port.dc_bus.v_dc_hi", "bind": "stage:DC_IN"}}}]},
            {"param": f"{TT}.v_overshoot", "bind": "stage"}]}
        tc04["justification"]["text"] = ("T-type blocking voltage per switch position at the OUTER requirement: "
                                         "V_block,rated·k_v ≥ max_E(V_dc,hi) + V_overshoot (owner answer of 2026-12-14)")
        rules.insert(0, tc04)
    return rules


def _bindings(blocking: str) -> list[dict]:
    return [
        {"analysis": "DC_LINK_MIN_VOLTAGE", "required": False,
         "candidates": [{"method": "dc.min_voltage_3l", "version": "^1.0"}]},
        {"analysis": "DEVICE_VOLTAGE_STRESS", "required": False,
         "candidates": [{"method": blocking, "version": "^1.0"}]},
        {"analysis": "NP_BALANCE", "required": False, "candidates": [{"method": "np.balance_3l", "version": "^1.0"}]},
        {"analysis": "OUTPUT_FILTER", "required": False,
         "candidates": [{"method": "filter.lc_standalone", "version": "^1.0"}]}]


def topo_inverters() -> dict:
    npc = _npc_topology()
    base = {k: copy.deepcopy(npc[k]) for k in ("conversion_function", "family", "level_count", "isolation",
                                                "power_flow_capability", "operating_modes")}
    anpc = {"key": "inv.npc3l", **base, "variant": "active_npc", "revision": "1.0.0", "change_class": "MINOR",
            "root": ANPC, "constraints": _constraints(ANPC, tc04=True), "method_bindings": _bindings("stress.blocking_npc")}
    tt = {"key": "inv.ttype3l", **base, "variant": "common_emitter", "revision": "1.0.0", "change_class": "MINOR",
          "root": TT, "constraints": _ttype_constraints(), "method_bindings": _bindings("stress.blocking_ttype")}
    return {
        "package": "topo.inverters", "version": "2.18.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": ("FIXTURE structure (no Rev 3.0 source, SG-1): the T2 drawing approved by the owner on 2026-12-13. "
                  "Version 2.18.0 (S4-VAR, DR-081; PROPOSED): holds two new topologies only (a topology revision is "
                  "published once, S4TOPO-N-02): inv.npc3l/active_npc 1.0.0 (cell.anpc3l; TC-04 on the 18 switch "
                  "positions, TC-05, TC-08) and inv.ttype3l/common_emitter 1.0.0 (cell.ttype3l; TC-05, TC-08), with "
                  "the F.12 3L bindings DC_LINK_MIN_VOLTAGE, DEVICE_VOLTAGE_STRESS, NP_BALANCE (methods.npc 1.2.0) "
                  "and OUTPUT_FILTER. Losses and thermal of the two legs are not bound (owner answer Q1 (a), OI-177)."),
        "requires": [{"package_id": "topo.cells", "version": "1.6.0"}, dict(PORTTYPES)],
        "object_types": [_stage(ANPC, "cell.anpc3l", ASW, "active NPC", "inv.npc3l/active_npc"),
                         _stage(TT, "cell.ttype3l", TSW, "T-type", "inv.ttype3l/common_emitter")],
        "topologies": [anpc, tt],
    }


BUILDS = {"topo.cells@1.6.0": topo_cells, "params.core@1.11.0": params_core, "methods.npc@1.2.0": methods_npc,
          "topo.inverters@2.18.0": topo_inverters}


def main() -> None:
    for name, build in BUILDS.items():
        (FIX / f"{name}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
