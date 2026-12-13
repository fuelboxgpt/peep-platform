"""Build the S4-TOPO package versions (task S4-TOPO, DR-077): the three-phase three-level diode-clamped NPC and the split
DC link as knowledge only (NFR-010). Run from the repository root: ``python3 tools/packages/build_s4topo_packages.py``.
Deterministic; the files are committed and checked by the package loader and by
``tests/contracts/test_s4topo_packages.py``.

Source: Rev 3.0 F.14 (object hierarchy, "Connectivity, verified device by device", instance counts, switching cell and
interlocks; WP4A §9.1, §9.2, §9.4, §12.3), F.1 (ObjectType ``pos.clamp``, ``cell.npc3l``; TopologyVariant
``diode_clamped``; PortDef "DC_BUS_3W conforms to DC_BUS_2W"). Owner answers: brief Q1–Q8 (a) of 2026-12-12 and the
pre-build answers 1b 2a 3a 4a of 2026-12-13 (``tasks/S4-TOPO/DECISIONS.md``). Nothing here is manufacturer data.

- **topo.cells 1.5.0** = the published 1.4.0 (read from its file, so the builder cannot drift from it) plus the leaf
  ``pos.clamp`` (terminals A and K only, Q5 a) and the composite ``cell.npc3l``. The F.14 prohibited rows give
  "—" (any value) for two switches; the loader needs a gate value for every controlled switch and a different gate
  vector per state (WP4A §12.1), so the four rows become the ten complete gate vectors that are neither VALID nor
  TRANSITIONAL (S4TOPO-N-01). DC_CAPACITOR_SHORT is named where S1+S3 or S2+S4 are on, otherwise
  UNEQUAL_VOLTAGE_SHARING. ``position_class`` OUTER/INNER has no slot attribute in the package schema; it is stated
  in the cell's label (S4TOPO-N-03).
- **topo.inverters 2.15.0** holds the new topology ``inv.npc3l/diode_clamped`` 1.0.0 only. A topology revision is
  published once (loader: PACKAGE_IMMUTABLE), so inv.vsi2l/3w 1.14.0 stays in 2.14.0, byte-for-byte (S4TOPO-N-02).
- **topo.dclinks 1.2.0** holds the new topology ``dcl/split`` 1.0.0 only (same reason; dcl/2w 1.1.0 stays in 1.1.0):
  two capacitor bank positions and an explicit NP net (Q4 a); a DC_BUS_3W port and a DC_BUS_2W port on the same
  P and N terminals (Q8 a).
- **params.core 1.7.0** = 1.6.0 plus ``pos.clamp.clamp_impl`` (ENUM, SELECTABLE, values DIODE). ``reverse_path_impl``
  stays the configuration option ``config.reverse_path_impl`` read at instantiation, as for the 2L cell (GB-04).
"""

from __future__ import annotations

import copy
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
SW = ("S1", "S2", "S3", "S4")
PORTTYPES = {"package_id": "vocab.porttypes", "version": "1.1.0"}


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _gate(slot: str, value: str) -> dict:
    return {"op": "eq", "args": [{"param": "state.gate", "bind": f"self/{slot}"}, {"enum": value}]}


def _on(slot: str) -> dict:
    return _gate(slot, "ON")


def _discrete(slot: str) -> dict:
    return {"op": "eq", "args": [{"param": "config.reverse_path_impl", "bind": f"self/{slot}"}, {"enum": "DISCRETE"}]}


POS_CLAMP = {
    "key": "pos.clamp",
    "kind": "LEAF",
    "label": ("Clamp path position of the diode-clamped NPC (Rev 3.0 F.14, F.1 ObjectType; role CLAMP_PATH). Terminals "
              "A (anode) and K (cathode) only, no thermal terminal (owner answer Q5 (a), 2026-12-12; F.14 count of 114 "
              "terminals, OI-034). Terminal directions not stated by the source. clamp_impl DIODE is the only value of "
              "the diode-clamped variant (F.14 hierarchy). S4-TOPO, DR-077, PROPOSED"),
    "terminals": [
        {"name": "A", "nature": "POWER", "direction": "PASSIVE"},
        {"name": "K", "nature": "POWER", "direction": "PASSIVE"},
    ],
    "parameters": [
        {"key": "clamp_impl", "form": "ENUM", "values": ["DIODE"], "configurability": "SELECTABLE"},
    ],
}

_LEG_TERMINALS = [{"name": n, "nature": "POWER", "boundary": True} for n in ("P", "NP", "N", "MID")] + [
    {"name": f"{pre}_{s}", "nature": "SIGNAL", "domain": "GATE_DRIVE", "boundary": True, "isolation_group": s}
    for s in SW for pre in ("G", "GR")]

# F.14 "Connectivity, verified device by device": HV/cathode and LV/anode net of every element (WP4A §9.1)
_NETS = [
    {"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "S1.HV", "D1.K"]},
    {"name": "X1", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
     "members": ["S1.LV", "S2.HV", "Dc1.K", "D1.A", "D2.K"]},
    {"name": "MID", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
     "members": ["self.MID", "S2.LV", "S3.HV", "D2.A", "D3.K"]},
    {"name": "X2", "domain": "SWITCHING_NODE", "potential": "SWITCHING",
     "members": ["S3.LV", "S4.HV", "Dc2.A", "D3.A", "D4.K"]},
    {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "S4.LV", "D4.A"]},
    {"name": "NP", "domain": "DC_RAIL_MID", "potential": "NP", "members": ["self.NP", "Dc1.A", "Dc2.K"]},
] + [n for s in SW for n in (
    {"name": f"G_{s}", "domain": "GATE_DRIVE", "members": [f"self.G_{s}", f"{s}.CTRL"]},
    {"name": f"GR_{s}", "domain": "GATE_DRIVE", "members": [f"self.GR_{s}", f"{s}.CTRL_REF"]})]

# F.14 "Switching cell" (WP4A §12.3); outputs and conduction paths of the VALID and TRANSITIONAL rows
_ALLOWED = [
    ("P", "VALID", "1100", "P", {"pos": [["S1", "CHANNEL_FWD"], ["S2", "CHANNEL_FWD"]],
                                  "neg": [["S2", "REVERSE_PATH"], ["S1", "REVERSE_PATH"]]}),
    ("O", "VALID", "0110", "NP", {"pos": [["Dc1", "CLAMP_PATH"], ["S2", "CHANNEL_FWD"]],
                                   "neg": [["S3", "CHANNEL_FWD"], ["Dc2", "CLAMP_PATH"]]}),
    ("N", "VALID", "0011", "N", {"pos": [["S4", "REVERSE_PATH"], ["S3", "REVERSE_PATH"]],
                                  "neg": [["S3", "CHANNEL_FWD"], ["S4", "CHANNEL_FWD"]]}),
    ("PO_dead", "TRANSITIONAL", "0100", "CURRENT_DEPENDENT",
     {"pos": [["Dc1", "CLAMP_PATH"], ["S2", "CHANNEL_FWD"]], "neg": [["S2", "REVERSE_PATH"], ["S1", "REVERSE_PATH"]]}),
    ("ON_dead", "TRANSITIONAL", "0010", "CURRENT_DEPENDENT",
     {"pos": [["S4", "REVERSE_PATH"], ["S3", "REVERSE_PATH"]], "neg": [["S3", "CHANNEL_FWD"], ["Dc2", "CLAMP_PATH"]]}),
    ("ALL_OFF", "TRANSITIONAL", "0000", "CURRENT_DEPENDENT",
     {"pos": [["S4", "REVERSE_PATH"], ["S3", "REVERSE_PATH"]], "neg": [["S2", "REVERSE_PATH"], ["S1", "REVERSE_PATH"]]}),
]


def _gates(bits: str) -> dict:
    return {s: ("ON" if b == "1" else "OFF") for s, b in zip(SW, bits, strict=True)}


def _prohibited() -> list[dict]:
    """The ten gate vectors that are neither VALID nor TRANSITIONAL (S4TOPO-N-01), each with its F.14 hazard."""
    allowed = {bits for _, _, bits, _, _ in _ALLOWED}
    rows = []
    for v in itertools.product("01", repeat=4):
        bits = "".join(v)
        if bits in allowed:
            continue
        g = dict(zip(SW, (b == "1" for b in bits), strict=True))
        short = (g["S1"] and g["S3"]) or (g["S2"] and g["S4"])
        rows.append({"key": "PROHIBITED_" + bits, "class": "PROHIBITED",
                     "hazard": "DC_CAPACITOR_SHORT" if short else "UNEQUAL_VOLTAGE_SHARING", "gates": _gates(bits)})
    assert len(rows) == 10
    return rows


# legal changes of one gate each, through TRANSITIONAL states (D-08); fault shutdown turns the outer device off first
# and the inner one after t_seq (F.14)
_TRANSITIONS = [
    ("P", "PO_dead", ["off:S1"]), ("PO_dead", "O", ["wait:t_dead", "on:S3"]),
    ("O", "PO_dead", ["off:S3"]), ("PO_dead", "P", ["wait:t_dead", "on:S1"]),
    ("O", "ON_dead", ["off:S2"]), ("ON_dead", "N", ["wait:t_dead", "on:S4"]),
    ("N", "ON_dead", ["off:S4"]), ("ON_dead", "O", ["wait:t_dead", "on:S2"]),
    ("PO_dead", "ALL_OFF", ["wait:t_seq", "off:S2"]), ("ON_dead", "ALL_OFF", ["wait:t_seq", "off:S3"]),
]


def cell_npc3l() -> dict:
    slots = [{"name": s, "type": "pos.switch", "role": "CONTROLLED_SWITCH", "ordinal": i}
             for i, s in enumerate(SW, start=1)]
    slots += [{"name": "Dc1", "type": "pos.clamp", "role": "CLAMP_PATH", "ordinal": 5},
              {"name": "Dc2", "type": "pos.clamp", "role": "CLAMP_PATH", "ordinal": 6}]
    slots += [{"name": f"D{i}", "type": "pos.diode", "role": "REVERSE_PATH_DIODE", "min": 0, "max": 1,
               "ordinal": 6 + i, "applicability": _discrete(f"S{i}")} for i in range(1, 5)]
    states = [{"key": k, "class": c, "gates": _gates(b), "output": o, "paths": p} for k, c, b, o, p in _ALLOWED]
    return {
        "key": "cell.npc3l",
        "kind": "COMPOSITE",
        "is_switching_cell": True,
        "label": ("Three-level diode-clamped NPC leg (Rev 3.0 F.14; WP4A §9.1, §9.2, §12.3). S1 and S4 are the OUTER, "
                  "S2 and S3 the INNER switch positions (position_class; the package schema has no slot attribute for "
                  "it, S4TOPO-N-03). Dc1 and Dc2 are the clamp positions (clamp_impl DIODE); D1…D4 only when "
                  "config.reverse_path_impl is DISCRETE (CV-04: they add no net). Gate isolation groups per leg: S1 "
                  "referenced to X1, S2 to MID, S3 to X2, S4 to N. The four F.14 PROHIBITED rows are stored as the ten "
                  "complete gate vectors that are neither VALID nor TRANSITIONAL (S4TOPO-N-01). Output strings and "
                  "conduction-path labels of the states FIXTURE (F.14 states the output net, not the label words). "
                  "S4-TOPO, DR-077, PROPOSED"),
        "terminals": copy.deepcopy(_LEG_TERMINALS),
        "slots": slots,
        "nets": copy.deepcopy(_NETS),
        "switching_states": states + _prohibited(),
        "transitions": [{"from": a, "to": b, "sequence": s} for a, b, s in _TRANSITIONS],
        "interlocks": [
            {"op": "not", "args": [{"op": "and", "args": [_on("S1"), _on("S3")]}]},
            {"op": "not", "args": [{"op": "and", "args": [_on("S2"), _on("S4")]}]},
            {"op": "implies", "args": [_on("S1"), _on("S2")]},
            {"op": "implies", "args": [_on("S4"), _on("S3")]},
        ],
    }


def topo_cells() -> dict:
    old = load("topo.cells@1.4.0")
    pkg = copy.deepcopy(old)
    pkg["version"] = "1.5.0"
    pkg["change_class"] = "MINOR"
    assert [o["key"] for o in pkg["object_types"]] == ["pos.switch", "pos.diode", "cell.halfbridge"]
    pkg["object_types"] += [copy.deepcopy(POS_CLAMP), cell_npc3l()]
    pkg["label"] = old["label"] + (
        " Version 1.5.0 (S4-TOPO, DR-077; PROPOSED): adds pos.clamp (terminals A, K only, owner answer Q5 (a)) and "
        "cell.npc3l, the three-level diode-clamped NPC leg of Rev 3.0 F.14 (owner answers Q1–Q8 (a) of 2026-12-12). "
        "pos.switch, pos.diode and cell.halfbridge are unchanged from 1.4.0.")
    return pkg


def _stage() -> dict:
    ports = [{"name": "DC_IN", "type": "DC_BUS_3W", "members": {"pos": "P", "np": "NP", "neg": "N"},
              "power_flow": "BIDIR"},
             {"name": "AC_OUT", "type": "AC_3PH_3W", "members": {"a": "AC[A]", "b": "AC[B]", "c": "AC[C]"},
              "power_flow": "BIDIR"}]
    ports += [{"name": f"GATE_{s}", "type": "GATE_DRIVE", "index": "PHASE",
               "members": {"ctrl": f"leg[p].G_{s}", "ref": f"leg[p].GR_{s}"}} for s in SW]
    return {
        "key": "inv.npc3l.stage",
        "kind": "COMPOSITE",
        "label": ("Stage root of inv.npc3l/diode_clamped (Rev 3.0 F.14 object hierarchy). Ports DC_IN (DC_BUS_3W: P, "
                  "NP, N), AC_OUT (AC_3PH_3W) and GATE_S1…GATE_S4 per phase (12). The optional NP_SENSE port of F.14 "
                  "is not in 1.0.0: vocab.porttypes 1.1.0 has no sensing port type (owner answer 2a, 2026-12-13). "
                  "S4-TOPO, DR-077, PROPOSED"),
        "terminals": [{"name": "P", "nature": "POWER", "boundary": True},
                      {"name": "NP", "nature": "POWER", "boundary": True},
                      {"name": "N", "nature": "POWER", "boundary": True},
                      {"name": "AC", "nature": "POWER", "boundary": True, "index": "PHASE"}],
        "ports": ports,
        "slots": [{"name": "leg", "type": "cell.npc3l", "index": "PHASE", "ordinal": 1}],
        "nets": [{"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "leg[*].P"]},
                 {"name": "NP", "domain": "DC_RAIL_MID", "potential": "NP", "members": ["self.NP", "leg[*].NP"]},
                 {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "leg[*].N"]},
                 {"name": "MID", "index": "PHASE", "domain": "SWITCHING_NODE",
                  "members": ["self.AC[p]", "leg[p].MID"]}],
        "parameters": [{"key": "f_sw", "quantity": "frequency", "default_role": "DESIGN_VARIABLE"},
                       {"key": "t_dead", "quantity": "time", "default_role": "DESIGN_VARIABLE"},
                       {"key": "t_seq", "quantity": "time", "default_role": "DESIGN_VARIABLE"}],
    }


def topo_inverters() -> dict:
    old = load("topo.inverters@2.14.0")
    return {
        "package": "topo.inverters",
        "version": "2.15.0",
        "package_type": "TOPOLOGY",
        "change_class": "MINOR",
        "label": (old["label"] + " Version 2.15.0 (S4-TOPO, DR-077; PROPOSED): adds topology inv.npc3l/diode_clamped "
                  "1.0.0, the three-phase three-level diode-clamped NPC of Rev 3.0 F.14 (owner answers Q1–Q8 (a) of "
                  "2026-12-12), built from topo.cells 1.5.0 cell.npc3l. A topology revision is published once, so "
                  "inv.vsi2l/3w 1.14.0 stays in 2.14.0 and is not repeated here (S4TOPO-N-02). Method bindings: "
                  "OUTPUT_FILTER only (filter.lc_standalone via AC_OUT, F.12 'shared'); loss, thermal and 3L methods "
                  "come with S4-NPCW and S4-NP."),
        "requires": [{"package_id": "topo.cells", "version": "1.5.0"}, dict(PORTTYPES)],
        "object_types": [_stage()],
        "topologies": [{
            "key": "inv.npc3l", "conversion_function": "DC_AC", "family": "VSI", "level_count": 3, "isolation": "NONE",
            "power_flow_capability": "BI", "variant": "diode_clamped", "revision": "1.0.0", "change_class": "MINOR",
            "root": "inv.npc3l.stage",
            "operating_modes": [{"key": "INVERTING", "flow": {"DC_IN": "IN", "AC_OUT": "OUT"}},
                                {"key": "REGENERATING", "flow": {"DC_IN": "OUT", "AC_OUT": "IN"}}],
            "constraints": [],
            "method_bindings": [{"analysis": "OUTPUT_FILTER", "required": False,
                                 "candidates": [{"method": "filter.lc_standalone", "version": "^1.0"}]}],
        }],
    }


def topo_dclinks() -> dict:
    old = load("topo.dclinks@1.1.0")
    (bank,) = [o for o in old["object_types"] if o["key"] == "pos.cap_bank"]
    stage = {
        "key": "dcl.split.stage",
        "kind": "COMPOSITE",
        "label": ("Split DC link (S4-TOPO, DR-077, PROPOSED; FIXTURE structure, no source defines it): two capacitor bank "
                  "positions (top, bottom) and an explicit neutral-point net (owner answer Q4 (a), 2026-12-12). Port "
                  "DC_3W (DC_BUS_3W: P, NP, N) for a three-level inverter and port DC_2W (DC_BUS_2W: P, N) on the same "
                  "terminals for a two-level one (owner answer Q8 (a); the general DC_BUS_3W → DC_BUS_2W conformance "
                  "rule of F.1 is not built in port binding)"),
        "terminals": [{"name": "P", "nature": "POWER", "boundary": True},
                      {"name": "NP", "nature": "POWER", "boundary": True},
                      {"name": "N", "nature": "POWER", "boundary": True}],
        "ports": [{"name": "DC_3W", "type": "DC_BUS_3W", "members": {"pos": "P", "np": "NP", "neg": "N"},
                   "power_flow": "BIDIR"},
                  {"name": "DC_2W", "type": "DC_BUS_2W", "members": {"pos": "P", "neg": "N"}, "power_flow": "BIDIR"}],
        "slots": [{"name": "cap_top", "type": "pos.cap_bank", "role": "CAPACITOR_BANK", "ordinal": 1},
                  {"name": "cap_bot", "type": "pos.cap_bank", "role": "CAPACITOR_BANK", "ordinal": 2}],
        "nets": [{"name": "P", "domain": "DC_RAIL_POS", "potential": "P", "members": ["self.P", "cap_top.A"]},
                 {"name": "NP", "domain": "DC_RAIL_MID", "potential": "NP",
                  "members": ["self.NP", "cap_top.K", "cap_bot.A"]},
                 {"name": "N", "domain": "DC_RAIL_NEG", "potential": "N", "members": ["self.N", "cap_bot.K"]}],
    }
    return {
        "package": "topo.dclinks",
        "version": "1.2.0",
        "package_type": "TOPOLOGY",
        "change_class": "MINOR",
        "label": (old["label"] + " Version 1.2.0 (S4-TOPO, DR-077; PROPOSED): adds topology dcl/split 1.0.0, the split "
                  "DC link with a neutral point for the three-level NPC (owner answers Q4 (a), Q8 (a) of 2026-12-12). "
                  "dcl/2w 1.1.0 stays in 1.1.0 and is not repeated here (a topology revision is published once, "
                  "S4TOPO-N-02); pos.cap_bank is carried unchanged."),
        "requires": [dict(PORTTYPES)],
        "object_types": [copy.deepcopy(bank), stage],
        "topologies": [{"key": "dcl", "conversion_function": "DC_LINK", "family": "DC_LINK", "isolation": "NONE",
                        "power_flow_capability": "BI", "variant": "split", "revision": "1.0.0", "change_class": "MINOR",
                        "root": "dcl.split.stage", "operating_modes": [], "method_bindings": []}],
    }


CLAMP_IMPL = {"key": "pos.clamp.clamp_impl", "bindable_kind": "DESIGN_OBJECT", "applies_to": ["pos.clamp"],
              "quantity_identity": "clamp.clamp_impl", "value_forms": ["ENUM"], "enum_values": ["DIODE"],
              "contexts": ["DESIGN_WIDE"], "behaviour": "INPUT", "configurability": "SELECTABLE",
              "source": "Rev 3.0 F.14 (Dc1, Dc2: clamp_impl = DIODE); S4-TOPO brief item 5",
              "label": "Implementation of the clamp path of the diode-clamped NPC (DIODE only in inv.npc3l/diode_clamped)"}


def params_core() -> dict:
    old = load("params.core@1.6.0")
    pkg = copy.deepcopy(old)
    pkg["version"] = "1.7.0"
    pkg["change_class"] = "MINOR"
    assert CLAMP_IMPL["key"] not in {d["key"] for d in pkg["definitions"]}
    pkg["definitions"].append(copy.deepcopy(CLAMP_IMPL))
    pkg["label"] = old["label"] + (
        " Version 1.7.0 (S4-TOPO, DR-077; PROPOSED): adds pos.clamp.clamp_impl (ENUM DIODE, SELECTABLE), the clamp "
        "implementation of the diode-clamped NPC (Rev 3.0 F.14). No numeric data. No existing definition is changed.")
    return pkg


BUILDS = {"topo.cells@1.5.0": topo_cells, "topo.inverters@2.15.0": topo_inverters,
          "topo.dclinks@1.2.0": topo_dclinks, "params.core@1.7.0": params_core}


def main() -> None:
    for name, build in BUILDS.items():
        (FIX / f"{name}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
