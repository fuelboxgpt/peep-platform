"""Build the S3 integration topology version (task S3-INT): topo.inverters 2.12.0 / topology inv.vsi2l/3w 1.12.0.
Run from the repository root: ``python3 tools/packages/build_s3int_packages.py``. Deterministic; the file is committed
and checked by the package loader and by ``tests/contracts/test_s3int_packages.py``.

Two task branches each made a new inverter topology version from a different parent (PR-S3THERM-007, OI-097, OI-111):

- S3-THERM 2.11.0 / 1.11.0 is built on S3-LOSS 2.7.0, which is built on S3-COMP 2.6.0: the G-07 loss bindings
  (DEVICE_CURRENT_WAVEFORMS → wave.2l_carrier_based ^1.0, CONDUCTION_LOSS → loss.conduction_generic, SWITCHING_LOSS,
  DEVICE_LOSS_TOTALS, coupled ^1.1), JUNCTION_TEMPERATURE → thermal.foster_network and the T_j-limit rules (with
  ``derived_inputs``).
- S3-MAG 2.10.0 / 1.10.0 is built on 2.6.0: the object types pos.inductor and pos.core_candidate, the stage slots
  l_out and l_core_1…3, five analyses and the rule mag.core_choice. Its DEVICE_CURRENT_WAVEFORMS (^2.0, which no
  shipped method satisfies) and CONDUCTION_LOSS (capability only) are 2.6.0's, unchanged.

2.12.0 is S3-THERM's 2.11.0 plus exactly what S3-MAG added to 2.6.0, computed from the published files (so the
builder cannot drift from them). Where both sides bind the same analysis, the S3-LOSS/THERM binding is kept, and the
builder asserts that S3-MAG's binding there is 2.6.0's unchanged. One change on top: the output inductor's terminals
A and B are required again (PR-S3MAG-011: F T-3 / CV-02 must report a physical series part that is in no net; the
candidate-core terminal stays not required, a catalogue entry is not a part). Versions 2.10.0 and 2.11.0 stay
published as history (frozen designs may pin them). Nothing here is manufacturer data.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
BASE, MAG, THERM, NEW, NEW_REV = "2.6.0", "2.10.0", "2.11.0", "2.12.0", "1.12.0"
REQUIRED_AGAIN = {"pos.inductor": ("A", "B")}                      # PR-S3MAG-011


def load(version: str) -> dict:
    return json.loads((FIX / f"topo.inverters@{version}.json").read_text(encoding="utf-8"))


def mag_delta(base: dict, mag: dict) -> dict:
    """What S3-MAG's 2.10.0 adds to 2.6.0, with the check that it changes nothing of 2.6.0."""
    tb, tm = base["topologies"][0], mag["topologies"][0]
    old_analyses = {b["analysis"]: b for b in tb["method_bindings"]}
    for b in tm["method_bindings"]:
        if b["analysis"] in old_analyses:
            assert b == old_analyses[b["analysis"]], f"S3-MAG changed the 2.6.0 binding {b['analysis']}"
    old_keys = {c["key"] for c in tb["constraints"]}
    assert tm["constraints"][:len(tb["constraints"])] == tb["constraints"]
    old_types = {o["key"]: o for o in base["object_types"]}
    for o in mag["object_types"]:
        if o["key"] in old_types and o["key"] != "inv.vsi2l.stage":
            assert o == old_types[o["key"]]
    stage_b = old_types["inv.vsi2l.stage"]
    stage_m = next(o for o in mag["object_types"] if o["key"] == "inv.vsi2l.stage")
    assert stage_m["slots"][:len(stage_b["slots"])] == stage_b["slots"]
    assert {k: v for k, v in stage_m.items() if k != "slots"} == {k: v for k, v in stage_b.items() if k != "slots"}
    assert {k: v for k, v in tm.items() if k not in ("revision", "method_bindings", "constraints")} == \
        {k: v for k, v in tb.items() if k not in ("revision", "method_bindings", "constraints")}
    return {"object_types": [o for o in mag["object_types"] if o["key"] not in old_types],
            "slots": stage_m["slots"][len(stage_b["slots"]):],
            "bindings": [b for b in tm["method_bindings"] if b["analysis"] not in old_analyses],
            "constraints": [c for c in tm["constraints"] if c["key"] not in old_keys],
            "label": mag["label"][len(base["label"]):]}


def topo_inverters() -> dict:
    base, mag, therm = load(BASE), load(MAG), load(THERM)
    assert therm["label"].startswith(base["label"]) and mag["label"].startswith(base["label"])
    delta = mag_delta(base, mag)
    pkg = copy.deepcopy(therm)
    pkg["version"] = NEW
    types = []
    for o in copy.deepcopy(delta["object_types"]):
        for term in o.get("terminals", []):
            if term["name"] in REQUIRED_AGAIN.get(o["key"], ()):
                term["required"] = True
        if o["key"] in REQUIRED_AGAIN:
            o["label"] = o["label"].replace("terminals not yet in a net (OI-101)",
                                            "terminals required but not yet in a net: CV-02 reports them until a "
                                            "topology version puts L into the AC path (OI-101, PR-S3MAG-011)")
        types.append(o)
    assert not {o["key"] for o in pkg["object_types"]} & {o["key"] for o in types}
    pkg["object_types"] = pkg["object_types"] + types
    stage = next(o for o in pkg["object_types"] if o["key"] == "inv.vsi2l.stage")
    assert not {s["name"] for s in stage["slots"]} & {s["name"] for s in delta["slots"]}
    stage["slots"] = stage["slots"] + copy.deepcopy(delta["slots"])
    t = pkg["topologies"][0]
    t["revision"] = NEW_REV
    assert not {b["analysis"] for b in t["method_bindings"]} & {b["analysis"] for b in delta["bindings"]}
    t["method_bindings"] = t["method_bindings"] + copy.deepcopy(delta["bindings"])
    assert not {c["key"] for c in t["constraints"]} & {c["key"] for c in delta["constraints"]}
    t["constraints"] = t["constraints"] + copy.deepcopy(delta["constraints"])
    pkg["label"] = therm["label"] + delta["label"] + (
        f" Version {NEW} (S3-INT, integration of S3-LOSS, S3-THERM and S3-MAG; PROPOSED): topology inv.vsi2l/3w "
        f"{NEW_REV} is {THERM} / 1.11.0 (losses, SG-ET thermal loop, T_j-limit rules) plus everything {MAG} / 1.10.0 "
        "added to 2.6.0 (pos.inductor, pos.core_candidate, slots l_out and l_core_1…3, OUTPUT_FILTER, "
        "OUTPUT_INDUCTOR_DESIGN, OUTPUT_INDUCTOR_CORE_LOSS, OUTPUT_INDUCTOR_WINDING_LOSS, OUTPUT_INDUCTOR_CORE_CHOICE and "
        "the rule mag.core_choice). DEVICE_CURRENT_WAVEFORMS and CONDUCTION_LOSS are bound as in 1.11.0. The output "
        "inductor's terminals A and B are required again (PR-S3MAG-011). Numbered after 2.10.0 and 2.11.0, which stay "
        "published; 2.8.x and 2.9.x are left to test fixtures (OI-097, OI-111).")
    return pkg


def main() -> None:
    name = f"topo.inverters@{NEW}"
    (FIX / f"{name}.json").write_text(json.dumps(topo_inverters(), indent=2, ensure_ascii=False) + "\n",
                                      encoding="utf-8")
    print("wrote", name)


if __name__ == "__main__":
    main()
