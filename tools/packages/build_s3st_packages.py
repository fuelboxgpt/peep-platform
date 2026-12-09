"""Build the S3 stage-review fix packages (task S3-ST-FIX): methods.magnetics 1.1.0 and topo.inverters 2.13.0 /
topology inv.vsi2l/3w 1.13.0. Run from the repository root: ``python3 tools/packages/build_s3st_packages.py``.
Deterministic; the files are committed and checked by the package loader and by ``tests/contracts/test_s3st_packages.py``.

- **methods.magnetics 1.1.0** (PR-S3ST-002, OI-140 option a, PROPOSED): ``mag.core_choice_envelope`` 1.1.0 is 1.0.0
  with the same frozen kernel file and vectors, declaring ``context_scope: ENVELOPE`` (the value of one context depends
  on every operating context: the first candidate core that passes at every point, H.5). The impact engine then
  fingerprints its result with every context and the point list. 1.0.0 stays published and unchanged (frozen designs
  may pin it, DR-055). The other methods of methods.magnetics stay 1.0.0; the topology's candidate range ``^1.0``
  resolves the new version for a new resolution, so no topology change is needed for it.
- **topo.inverters 2.13.0 / inv.vsi2l/3w 1.13.0** (owner question Q-2 of the S3 stage review, built to the
  recommendation, PROPOSED): 2.12.0 plus the HARD rule ``mag.flux_limit`` at the output inductor ``l_out``:
  B̂ ≤ B_max per operating point (G-10 item 9 states it as a design limit). B̂ is ``pos.inductor.b_pk`` of
  ``mag.core_loss_igse`` (a derived input: an entered value gives UNKNOWN); B_max the entered stage limit
  ``inv.vsi2l.stage.l_f_b_max``. The core-loss kernel's OUT_OF_MODEL_RANGE flag above B_max stays as it is.
  2.12.0 stays published.

Nothing here is manufacturer data; the justification texts quote Rev 3.0 Part G.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
MAG_OLD, MAG_NEW = "1.0.0", "1.1.0"
TOPO_OLD, TOPO_NEW, REV_NEW = "2.12.0", "2.13.0", "1.13.0"
ENVELOPE_METHOD = "mag.core_choice_envelope"

FLUX_RULE = {
    "key": "mag.flux_limit", "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "OBJECT",
    "scope_selector": {"call": "objects", "args": [], "filter": {"role": "OUTPUT_INDUCTOR", "within": "stage"}},
    "lhs": {"param": "pos.inductor.b_pk", "bind": "self"},
    "comparator": "LE",
    "rhs": {"param": "inv.vsi2l.stage.l_f_b_max", "bind": "stage"},
    "units": "T", "context_mode": "EACH_CONTEXT", "severity": "HARD",
    "derived_inputs": ["pos.inductor.b_pk"],
    "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
    "justification": {"text": "Peak flux of the output inductor as built at l_out does not exceed the entered flux limit "
                              "per operating point: B̂ ≤ B_max (Rev 3.0 G-10 item 9). B̂ = L·Î/(N·A_e) with "
                              "Î = √2·I_rms + ΔI_pp/2 from mag.core_loss_igse; PROPOSED (S3 stage review Q-2, S3-MAG "
                              "owner question 1)",
                      "sources": ["Rev 3.0 G-10 item 9", "Rev 3.0 G-09"]},
    "source_kind": "TOPOLOGY"}


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def methods_magnetics() -> dict:
    old = load(f"methods.magnetics@{MAG_OLD}")
    (m,) = [copy.deepcopy(x) for x in old["methods"] if x["method"] == ENVELOPE_METHOD]
    assert "context_scope" not in m
    m["version"] = MAG_NEW
    m["context_scope"] = "ENVELOPE"
    m["assumptions"] = m["assumptions"] + [
        ("context_scope ENVELOPE: the value in every context depends on every operating context, so a change at one "
         "point, or of the point set, makes the result stale at every point (S3-ST, PR-S3ST-002, OI-140 a)")]
    return {"package": "methods.magnetics", "version": MAG_NEW, "package_type": "METHOD", "change_class": "MINOR",
            "label": "S3-ST (PR-S3ST-002, OI-140 option a; PROPOSED). mag.core_choice_envelope 1.1.0: the method of "
                     "methods.magnetics 1.0.0 with its unchanged frozen kernel and vectors, declaring context_scope "
                     "ENVELOPE so the impact engine fingerprints it with every operating context and the point list. "
                     "The other methods stay 1.0.0. Manifest field values the sources do not state are FIXTURE (as "
                     "1.0.0). Status DRAFT.",
            "requires": old["requires"], "methods": [m]}


def topo_inverters() -> dict:
    pkg = copy.deepcopy(load(f"topo.inverters@{TOPO_OLD}"))
    pkg["version"] = TOPO_NEW
    t = pkg["topologies"][0]
    t["revision"] = REV_NEW
    assert FLUX_RULE["key"] not in {c["key"] for c in t["constraints"]}
    t["constraints"] = t["constraints"] + [copy.deepcopy(FLUX_RULE)]
    pkg["label"] = pkg["label"] + (
        f" Version {TOPO_NEW} (S3-ST, owner question Q-2 built to the recommendation; PROPOSED): topology inv.vsi2l/3w "
        f"{REV_NEW} is {TOPO_OLD} / 1.12.0 plus the HARD rule mag.flux_limit at the output inductor (B̂ ≤ B_max per "
        "operating point, G-10 item 9; B̂ derived by mag.core_loss_igse). The core-loss OUT_OF_MODEL_RANGE flag above "
        f"B_max is kept. {TOPO_OLD} stays published.")
    return pkg


def main() -> None:
    for name, pkg in ((f"methods.magnetics@{MAG_NEW}", methods_magnetics()),
                      (f"topo.inverters@{TOPO_NEW}", topo_inverters())):
        (FIX / f"{name}.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
