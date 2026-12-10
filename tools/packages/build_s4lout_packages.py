"""Build the S4-LOUT topology version (task S4-LOUT, DR-076): topo.inverters 2.14.0 / topology inv.vsi2l/3w 1.14.0.
Run from the repository root: ``python3 tools/packages/build_s4lout_packages.py``. Deterministic; the file is committed
and checked by the package loader and by ``tests/contracts/test_s4lout_packages.py``.

2.14.0 is the published 2.13.0 (read from its file, so the builder cannot drift from it) plus the connection of the
output inductor at ``l_out`` into the AC path (S3 stage review Q-7 (a), DR-074 item 5; owner answers of 2026-12-11,
``tasks/S4-LOUT/DECISIONS.md``):

- **one position for the three phases (Q1 a):** ``pos.inductor`` keeps its key, kind and role and gets per-phase
  terminals ``A[p]`` (bridge side) and ``B[p]`` (output side), index PHASE, both required. The slot ``l_out`` stays one
  un-indexed slot; the magnetics methods (``child:l_out``), the OBJECT-scoped rule ``mag.flux_limit`` over role
  OUTPUT_INDUCTOR and the parameter definitions bound to ``pos.inductor`` are unchanged;
- **nets of the stage:** ``MID[p]`` (SWITCHING_NODE) = ``leg[p].MID`` + ``l_out.A[p]`` (the switching node keeps its
  name, so values entered on it keep their net); new ``OUT[p]`` (AC_PHASE) = ``self.AC[p]`` + ``l_out.B[p]`` (the
  stage's AC terminals now sit after the inductor). Terminals, ports, slots, constraints and method bindings of the
  stage are unchanged.

2.12.0 and 2.13.0 stay published and byte-for-byte unchanged (frozen designs pin them; designs on 1.12.0 / 1.13.0 keep
their structure, Q2 a). The candidate-core position ``pos.core_candidate`` is unchanged (its terminal stays not
required: a catalogue entry is not a part, PR-S3MAG-011). Nothing here is manufacturer data.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
OLD, NEW, NEW_REV = "2.13.0", "2.14.0", "1.14.0"
STAGE, INDUCTOR, SLOT = "inv.vsi2l.stage", "pos.inductor", "l_out"
SWITCH_NET = "MID"                                                 # the 2.13.0 switching-node net (kept, re-membered)
OUT_NET = {"name": "OUT", "index": "PHASE", "domain": "AC_PHASE", "members": ["self.AC[p]", f"{SLOT}.B[p]"]}
OLD_TYPE_LABEL = ("terminals required but not yet in a net: CV-02 reports them until a topology version puts L into "
                  "the AC path (OI-101, PR-S3MAG-011)")
NEW_TYPE_LABEL = ("per-phase terminals A[p] (bridge side) and B[p] (output side), index PHASE, required; topology "
                  f"inv.vsi2l/3w {NEW_REV} puts them into the nets MID[p] and OUT[p] (S4-LOUT, DR-076, PROPOSED; "
                  "owner answer Q1 (a) of 2026-12-11: one position for the three phases)")


def load(version: str) -> dict:
    return json.loads((FIX / f"topo.inverters@{version}.json").read_text(encoding="utf-8"))


def topo_inverters() -> dict:
    old = load(OLD)
    pkg = copy.deepcopy(old)
    pkg["version"] = NEW
    types = {o["key"]: o for o in pkg["object_types"]}

    ind = types[INDUCTOR]
    assert ind["kind"] == "LEAF" and [t["name"] for t in ind["terminals"]] == ["A", "B"]
    assert all(t.get("required") is True and "index" not in t for t in ind["terminals"])
    for t in ind["terminals"]:
        t["index"] = "PHASE"
    assert ind["label"].endswith(OLD_TYPE_LABEL)
    ind["label"] = ind["label"][:-len(OLD_TYPE_LABEL)] + NEW_TYPE_LABEL

    stage = types[STAGE]
    (slot,) = [s for s in stage["slots"] if s["name"] == SLOT]
    assert slot["type"] == INDUCTOR and "index" not in slot and slot["role"] == "OUTPUT_INDUCTOR"
    (mid,) = [n for n in stage["nets"] if n["name"] == SWITCH_NET]
    assert mid == {"name": "MID", "index": "PHASE", "domain": "SWITCHING_NODE", "members": ["self.AC[p]", "leg[p].MID"]}
    mid["members"] = ["leg[p].MID", f"{SLOT}.A[p]"]
    assert OUT_NET["name"] not in {n["name"] for n in stage["nets"]}
    stage["nets"].append(copy.deepcopy(OUT_NET))

    # S4LOUT-N-01 (PROPOSED): the stage type is listed after the leaf types its nets now reference. The loader projects the
    # object types in file order and looks up a net member's terminal row when it projects the composite, so a stage
    # listed before pos.inductor fails publication (TypeError, OI-155); 2.13.0 never referenced l_out in a net.
    pkg["object_types"] = [o for o in pkg["object_types"] if o["key"] != STAGE] + [stage]

    t = pkg["topologies"][0]
    assert t["revision"] == "1.13.0"
    t["revision"] = NEW_REV
    pkg["label"] = old["label"] + (
        f" Version {NEW} (S4-LOUT, DR-076; PROPOSED): topology inv.vsi2l/3w {NEW_REV} is {OLD} / 1.13.0 plus the "
        "connection of the output inductor into the AC path (S3 stage review Q-7 (a), DR-074 item 5). pos.inductor "
        "gets per-phase terminals A[p] (bridge side) and B[p] (output side), index PHASE, required; the slot l_out stays "
        "one position for the three phases (owner answer Q1 (a), 2026-12-11), so the magnetics methods, mag.flux_limit, "
        "selection and the inductor's parameter definitions are unchanged. Nets: MID[p] (SWITCHING_NODE) = leg[p].MID + "
        "l_out.A[p], keeping its name; new OUT[p] (AC_PHASE) = self.AC[p] + l_out.B[p]. The stage's terminals, ports, "
        "slots, constraints and method bindings are unchanged; the inductor voltage drop is not part of the modulation "
        f"index (G-04 item 4). {OLD} and 2.12.0 stay published; designs on 1.12.0 / 1.13.0 keep their structure (Q2 (a)).")
    return pkg


def main() -> None:
    name = f"topo.inverters@{NEW}"
    (FIX / f"{name}.json").write_text(json.dumps(topo_inverters(), indent=2, ensure_ascii=False) + "\n",
                                      encoding="utf-8")
    print("wrote", name)


if __name__ == "__main__":
    main()
