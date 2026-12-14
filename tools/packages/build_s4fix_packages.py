"""Build the S4-FIX package versions (task S4-FIX, DR-086): the common-emitter T-type with TC-04 as two rules, outer and
inner, selected by slot (OI-178). Run from the repository root: ``python3 tools/packages/build_s4fix_packages.py``.
Deterministic; the files are committed and checked by the package loader and by ``tests/contracts/test_s4fix_packages.py``.

Owner answers 2026-12-14 21:01 IST (``tasks/S4-FIX/DECISIONS.md``), Q1 (a): a ``slot`` key in the existing selector
filter (comma-separated slot names, exact match; no contract or migration change), and the T-type TC-04 as two rules in
a new ``topo.inverters`` 2.19.0 (``inv.ttype3l/common_emitter`` 1.1.0; 1.0.0 unchanged), in a packages-only commit.

- **topo.inverters 2.19.0** holds one topology revision only (a topology revision is published once, S4TOPO-N-02):
  ``inv.ttype3l/common_emitter`` 1.1.0 = 1.0.0 of topo.inverters 2.18.0 (stage type, operating modes, TC-05, TC-08 and
  the method bindings unchanged) plus

  * ``TC-04`` on the INNER positions S2, S3 (selector slot ``S2,S3``): V_block,rated·k_v ≥ max_E(V_dc,hi)/2 +
    ΔV_np,max + V_overshoot — Rev 3.0 F TC-04 as the NPC carries it, the ``v_block_req_inner`` value of
    ``stress.blocking_ttype`` (T2-B, DR-081);
  * ``ttype.tc04_outer`` on the OUTER positions S1, S4 (selector slot ``S1,S4``): V_block,rated·k_v ≥ max_E(V_dc,hi) +
    V_overshoot — the ``v_block_req_outer`` value of ``stress.blocking_ttype`` (T2-B: the outer switches block the whole
    DC link). The rule keys are builder proposal S4FIX-N-01 (PROPOSED).

- **params.core 1.14.0** = 1.13.0 plus ``inv.ttype3l.stage.k_v_block``, which both rules read (left out of 1.11.0 because
  no rule read it then; S4-VAR builder ``TTYPE_TC04``). No other definition changes.

Every published version stays byte-for-byte as it is (topo.inverters 2.18.0, params.core 1.13.0 are read, never
written). Nothing here is manufacturer data.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
TAG = "S4-FIX, DR-086, PROPOSED"
TT = "inv.ttype3l.stage"
ANPC = "inv.npc3l.anpc_stage"
SOURCES = ["Rev 3.0 F TC-04", "tasks/S4-entry/T2_N1_PROPOSAL.md T2-B (owner-approved 2026-12-13)",
           "tasks/S4-FIX/DECISIONS.md Q1 (a) (owner, 2026-12-14)"]


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def _swap(obj, old: str, new: str):
    """A deep copy of ``obj`` with every string ``old`` replaced by ``new`` (keys and values)."""
    return json.loads(json.dumps(obj, ensure_ascii=False).replace(old, new))


def _s4var():
    spec = importlib.util.spec_from_file_location("s4var", ROOT / "tools" / "packages" / "build_s4var_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------------------------------------ params.core
def k_v_block() -> dict:
    """``inv.ttype3l.stage.k_v_block``, the T-type stage definition the S4-VAR builder derives from the NPC stage's
    (as for the active-NPC stage in params.core 1.11.0), with this task's tag."""
    (d,) = [x for x in _s4var()._stage_defs(TT, "T-type") if x["key"] == f"{TT}.k_v_block"]
    d["label"] = d["label"].replace("S4-VAR, DR-081, PROPOSED", TAG)
    return d


def params_core() -> dict:
    old = load("params.core@1.13.0")
    pkg = copy.deepcopy(old)
    pkg["version"], pkg["change_class"] = "1.14.0", "MINOR"
    new = k_v_block()
    assert new["key"] not in {d["key"] for d in pkg["definitions"]}
    pkg["definitions"].append(new)
    pkg["label"] = old["label"] + (
        f" Version 1.14.0 (S4-FIX, DR-086; PROPOSED): adds {TT}.k_v_block, the derating factor the T-type TC-04 rules "
        "of inv.ttype3l/common_emitter 1.1.0 read (owner answer Q1 (a) of 2026-12-14). No existing definition changes.")
    return pkg


# ---------------------------------------------------------------------------------------------- topo.inverters
def _filter(slots: str) -> dict:
    return {"call": "objects", "args": [], "filter": {"role": "CONTROLLED_SWITCH", "slot": slots, "within": "stage"}}


def tc04_inner(anpc_tc04: dict) -> dict:
    r = _swap(anpc_tc04, ANPC, TT)
    r["scope_selector"] = _filter("S2,S3")
    r["justification"] = {
        "text": ("T-type blocking voltage of the INNER positions S2, S3 (the anti-series middle path): V_block,rated·k_v "
                 "≥ max_E(V_dc,hi)/2 + ΔV_np,max + V_overshoot, Rev 3.0 F TC-04 as the NPC carries it; the "
                 "v_block_req_inner value of stress.blocking_ttype (T2-B, DR-081)"),
        "sources": list(SOURCES)}
    return r


def tc04_outer(anpc_tc04: dict) -> dict:
    r = _swap(anpc_tc04, ANPC, TT)
    r["key"] = "ttype.tc04_outer"
    r["scope_selector"] = _filter("S1,S4")
    r["rhs"] = {"op": "add", "args": [
        {"call": "max_over", "args": [{"lambda": {"var": "ctx", "body":
                                                  {"param": "port.dc_bus.v_dc_hi", "bind": "stage:DC_IN"}}}]},
        {"param": f"{TT}.v_overshoot", "bind": "stage"}]}
    r["justification"] = {
        "text": ("T-type blocking voltage of the OUTER positions S1 (P–MID) and S4 (MID–N), which block the whole DC "
                 "link: V_block,rated·k_v ≥ max_E(V_dc,hi) + V_overshoot; the v_block_req_outer value of "
                 "stress.blocking_ttype (T2-B, DR-081)"),
        "sources": list(SOURCES)}
    return r


def topo_inverters() -> dict:
    old = load("topo.inverters@2.18.0")
    tops = {t["variant"]: t for t in old["topologies"]}
    (stage,) = [o for o in old["object_types"] if o["key"] == TT]
    (anpc_tc04,) = [c for c in tops["active_npc"]["constraints"] if c["key"] == "TC-04"]
    tt = copy.deepcopy(tops["common_emitter"])
    assert [c["key"] for c in tt["constraints"]] == ["TC-05", "TC-08"]
    tt["revision"] = "1.1.0"
    tt["constraints"] = [tc04_inner(anpc_tc04), tc04_outer(anpc_tc04)] + tt["constraints"]
    return {
        "package": "topo.inverters", "version": "2.19.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": ("FIXTURE structure (no Rev 3.0 source, SG-1): the T2 drawing approved by the owner on 2026-12-13. "
                  "Version 2.19.0 (S4-FIX, DR-086; PROPOSED): holds one topology revision only (a topology revision is "
                  "published once, S4TOPO-N-02): inv.ttype3l/common_emitter 1.1.0 = 1.0.0 (topo.inverters 2.18.0) "
                  "plus TC-04 on the inner positions S2, S3 (V_dc,hi/2 + ΔV_np,max + V_overshoot) and "
                  "ttype.tc04_outer on the outer positions S1, S4 (V_dc,hi + V_overshoot), selected by slot (owner "
                  "answer Q1 (a) of 2026-12-14, OI-178). Inverter 1.0.0 is unchanged."),
        "requires": copy.deepcopy(old["requires"]),
        "object_types": [copy.deepcopy(stage)],
        "topologies": [tt],
    }


BUILDS = {"params.core@1.14.0": params_core, "topo.inverters@2.19.0": topo_inverters}


def main() -> None:
    for ref, build in BUILDS.items():
        (FIX / f"{ref}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", ref)


if __name__ == "__main__":
    main()
