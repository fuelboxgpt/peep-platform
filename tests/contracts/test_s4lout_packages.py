"""S4-LOUT (DR-076, PROPOSED): topo.inverters 2.14.0 / inv.vsi2l/3w 1.14.0 connects the output inductor ``l_out`` into
the AC path (S3 stage review Q-7 (a), DR-074 item 5; owner answers Q1–Q3 (a) of 2026-12-11). No database.

Known bug type KB-1 (an older version changed in place) and the static half of AC-1 / AC-2 and probe P7 (nets,
memberships and terminals counted by hand from the package JSON).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors
from peep.knowledge.shipped import SHIPPED_DIR, read_directory

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"

# Recorded on main at 2c05262 (merge of PR #40), before S4-LOUT: sha256 of the file bytes and the loader's
# (content hash, structure hash, {topology: (structure, content)}) — computed there with that commit's loader.
OLDER = {
    "2.12.0": ("ac9a3cc24761eafc7c4794bae117a4f68d4ee8e26dad1a7013bb469d46bc2846",
               "57f19a2fb3fecc21b23d820212fed4deda4603011240266c6eed566faee40cec",
               "d188213c34a745f42291bb3a73f4fe2130992d9ac0c9140f39038fa9a8f467f7",
               ("19be0787629054c14aba2b054c17ffe90ae638738897bee4570f3d719d159356",
                "2946cf4982d9ef425840e8ffaa3e2779868e7c0cca0a98a4255f94b96084be87")),
    "2.13.0": ("986325230e4c68cf51bc821f41b1c71873cd07366c5066ae2525de7b8ed5dbc4",
               "b0ec5319856efe5fcef64a2960eaf1781d43587111d271b689a68d9654685474",
               "7232c092a4dfa1e6e3b48cf6f8cc1ae28e30edac9d98d52c6a05256f02d0e21b",
               ("d4520cceb0c87e16b82e3c6e3e5d4a34ded14a9ad098e1e2b981716f4e2cad67",
                "6d081a3df3deebde24bca747b614aad22ed690794f93f9f40b981d6c52067440")),
}
NEW_FILE = FIX / "topo.inverters@2.14.0.json"


def _builder(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / "packages" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _required(pkg):
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _new():
    if not NEW_FILE.exists():
        pytest.fail("topo.inverters@2.14.0.json is not built (S4-LOUT)")
    return load_file(NEW_FILE)


def _types(pkg):
    return {o["key"]: o for o in pkg["object_types"]}


# ---------------------------------------------------------------------------------------------- KB-1
def test_older_inverter_versions_are_byte_identical():
    """KB-1: 2.12.0 and 2.13.0 are published (frozen designs pin them, DR-055); S4-LOUT makes a new version and never
    edits them. File bytes, loader hashes and both builders' output are what they were on 2c05262."""
    for version, (file_sha, content, structure, topo) in OLDER.items():
        path = FIX / f"topo.inverters@{version}.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == file_sha, version
        pkg = load_file(path)
        c, s, tops = package_hashes(pkg, _required(pkg))
        assert (c, s, tops) == (content, structure, {("inv.vsi2l", "3w"): topo}), version
    assert _builder("build_s3st_packages").topo_inverters() == load_file(FIX / "topo.inverters@2.13.0.json")
    assert _builder("build_s3int_packages").topo_inverters() == load_file(FIX / "topo.inverters@2.12.0.json")


# ---------------------------------------------------------------------------------------------- AC-1, AC-2 (static)
def test_the_builder_reproduces_the_committed_file():
    _new()
    assert _builder("build_s4lout_packages").topo_inverters() == json.loads(NEW_FILE.read_text(encoding="utf-8"))


def test_the_new_package_passes_the_schema_and_the_semantic_checks_and_is_shipped():
    pkg = _new()
    assert schema_errors(pkg) == []
    assert semantic_errors(pkg, _required(pkg)) == []
    good, problems = read_directory(SHIPPED_DIR)
    assert problems == [] and ("topo.inverters", "2.14.0") in {(p["package"], p["version"]) for _, p in good}


def test_topology_1_14_0_is_1_13_0_plus_the_inductor_in_the_ac_path():
    old, new = load_file(FIX / "topo.inverters@2.13.0.json"), _new()
    assert (new["version"], new["topologies"][0]["revision"]) == ("2.14.0", "1.14.0")
    to, tn = old["topologies"][0], new["topologies"][0]
    assert {k: v for k, v in tn.items() if k != "revision"} == {k: v for k, v in to.items() if k != "revision"}
    assert new["requires"] == old["requires"]
    ot, nt = _types(old), _types(new)
    assert set(ot) == set(nt) and nt["pos.core_candidate"] == ot["pos.core_candidate"]
    # the inductor position: same key, kind and terminal names; per-phase A[p] / B[p], required (Q1 a)
    ind = nt["pos.inductor"]
    assert ind["terminals"] == [{**t, "index": "PHASE"} for t in ot["pos.inductor"]["terminals"]]
    assert all(t["required"] is True for t in ind["terminals"])
    assert {k: v for k, v in ind.items() if k not in ("terminals", "label")} == \
        {k: v for k, v in ot["pos.inductor"].items() if k not in ("terminals", "label")}
    # the type's own label describes the connected terminals, not "not yet in a net" (planted defect 12)
    assert "not yet in a net" in ot["pos.inductor"]["label"] and "not yet in a net" not in ind["label"]
    assert "A[p] (bridge side) and B[p] (output side)" in ind["label"] and "MID[p] and OUT[p]" in ind["label"]
    # the stage: only the nets change; the slot l_out stays one un-indexed OUTPUT_INDUCTOR slot
    so, sn = ot["inv.vsi2l.stage"], nt["inv.vsi2l.stage"]
    assert {k: v for k, v in sn.items() if k != "nets"} == {k: v for k, v in so.items() if k != "nets"}
    (slot,) = [s for s in sn["slots"] if s["name"] == "l_out"]
    assert slot == {"name": "l_out", "type": "pos.inductor", "role": "OUTPUT_INDUCTOR", "ordinal": 2}
    nets = {n["name"]: n for n in sn["nets"]}
    assert list(nets) == ["P", "N", "MID", "OUT"]
    assert nets["P"] == {n["name"]: n for n in so["nets"]}["P"] and nets["N"] == {n["name"]: n for n in so["nets"]}["N"]
    assert nets["MID"] == {"name": "MID", "index": "PHASE", "domain": "SWITCHING_NODE",
                           "members": ["leg[p].MID", "l_out.A[p]"]}
    assert nets["OUT"] == {"name": "OUT", "index": "PHASE", "domain": "AC_PHASE", "members": ["self.AC[p]", "l_out.B[p]"]}
    assert "Version 2.14.0 (S4-LOUT, DR-076; PROPOSED)" in new["label"] and new["label"].startswith(old["label"])


def test_the_stage_type_is_listed_after_the_types_its_nets_reference():
    """S4LOUT-N-01 (PROPOSED), OI-155: the published 2.14.0 file lists the stage after pos.inductor because the loader of
    S4-LOUT projected each type's terminals together with the type, so a stage listed first failed publication. Since
    S4-LDR (DR-084, two-pass projection) any type order publishes (``tests/db/test_s4ldr_loader.py``); this guard stays
    (owner answer S4-LDR Q3 (a)) because a published file is never edited and its build script must keep reproducing it."""
    keys = [o["key"] for o in _new()["object_types"]]
    assert keys.index("inv.vsi2l.stage") > keys.index("pos.inductor")


# ---------------------------------------------------------------------------------------------- P7 hand count
def test_nets_memberships_and_terminals_counted_by_hand_from_the_package():
    """P7: from the package JSON alone, with PHASE = A, B, C: l_out has 2 terminals × 3 phases = 6 virtual terminals;
    the stage templates give MID[A..C] with 2 members each and OUT[A..C] with 2 members each (12 memberships), and every
    l_out terminal appears in exactly one template instance (A[p] in MID[p], B[p] in OUT[p])."""
    phases = ["A", "B", "C"]
    st = _types(_new())["inv.vsi2l.stage"]
    ind = _types(_new())["pos.inductor"]
    virtual = [f"l_out.{t['name']}[{p}]" for t in ind["terminals"] for p in phases]
    assert len(virtual) == 6
    instances = {}
    for n in st["nets"]:
        for p in (phases if n.get("index") else [None]):
            name = f"{n['name']}[{p}]" if p else n["name"]
            instances[name] = [m.replace("[p]", f"[{p}]") if p else m for m in n["members"]]
    seen = [m for ms in instances.values() for m in ms if m.startswith("l_out.")]
    assert sorted(seen) == sorted(virtual)                                 # each exactly once
    assert {k: v for k, v in instances.items() if k.startswith(("MID", "OUT"))} == {
        **{f"MID[{p}]": [f"leg[{p}].MID", f"l_out.A[{p}]"] for p in phases},
        **{f"OUT[{p}]": [f"self.AC[{p}]", f"l_out.B[{p}]"] for p in phases}}
