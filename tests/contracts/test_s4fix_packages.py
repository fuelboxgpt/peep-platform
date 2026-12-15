"""S4-FIX (DR-086, PROPOSED): topo.inverters 2.19.0 (inv.ttype3l/common_emitter 1.1.0, TC-04 as two rules selected by
slot) and params.core 1.14.0 (inv.ttype3l.stage.k_v_block) as packages; owner answer Q1 (a) of 2026-12-14 21:01 IST.
No database.

The builder reproducing the files, the loader checks, params.core only adding the one definition, the T-type 1.1.0 being
1.0.0 plus the two rules, the rules' selectors and right-hand sides written out by hand from T2-B (outer V_dc,hi +
V_overshoot, inner V_dc,hi/2 + ΔV_np,max + V_overshoot), every published version left byte-for-byte as it is, and the
packages commit touching no ``src/`` file.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
NEW = ("params.core@1.14.0", "topo.inverters@2.19.0")
TT = "inv.ttype3l.stage"
V_DC_HI = {"param": "port.dc_bus.v_dc_hi", "bind": "stage:DC_IN"}
MAX_V_DC_HI = {"call": "max_over", "args": [{"lambda": {"var": "ctx", "body": V_DC_HI}}]}
V_OS = {"param": f"{TT}.v_overshoot", "bind": "stage"}
LHS = {"op": "mul", "args": [{"param": "pos.switch.v_block_rated", "bind": "self"}, {"param": f"{TT}.k_v_block",
                                                                                    "bind": "stage"}]}


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4fix_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-FIX)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _tops(ref: str) -> dict:
    return {t["variant"]: t for t in _pkg(ref)["topologies"]}


def _rules() -> dict:
    return {c["key"]: c for c in _tops("topo.inverters@2.19.0")["common_emitter"]["constraints"]}


# ------------------------------------------------------------------------------------------- builder and loader
def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    assert tuple(sorted(b.BUILDS)) == tuple(sorted(NEW))
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks_and_are_labelled_fixture():
    from peep.knowledge.shipped import is_fixture
    for ref in NEW:
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
    top = _pkg("topo.inverters@2.19.0")
    package_hashes(top, _required(top))
    assert is_fixture(top.get("label"))
    assert "S4-FIX" in _pkg("params.core@1.14.0")["label"]


def test_params_core_1_14_0_only_adds_the_ttype_k_v_block():
    old, new = _pkg("params.core@1.13.0"), _pkg("params.core@1.14.0")
    old_defs = {d["key"]: d for d in old["definitions"]}
    new_defs = {d["key"]: d for d in new["definitions"]}
    assert all(new_defs[k] == v for k, v in old_defs.items())
    assert set(new_defs) - set(old_defs) == {f"{TT}.k_v_block"}
    assert new.get("operating_variables") == old.get("operating_variables")
    d, anpc = new_defs[f"{TT}.k_v_block"], old_defs["inv.npc3l.anpc_stage.k_v_block"]
    assert d["applies_to"] == [TT] and d["unit"] == "" and d["behaviour"] == "CONSTRAINT"
    assert d["validity"] == anpc["validity"] == {"min": 0, "min_exclusive": True, "max": 1}     # 0 < k_v ≤ 1, TC-04


# ------------------------------------------------------------------------------------------- the T-type 1.1.0
def test_2_19_0_holds_the_ttype_1_1_0_only_with_the_stage_of_1_0_0():
    new, old = _pkg("topo.inverters@2.19.0"), _pkg("topo.inverters@2.18.0")
    assert [(t["key"], t["variant"], t["revision"]) for t in new["topologies"]] == [
        ("inv.ttype3l", "common_emitter", "1.1.0")]
    assert new["object_types"] == [o for o in old["object_types"] if o["key"] == TT]
    assert new["requires"] == old["requires"]
    t11, t10 = _tops("topo.inverters@2.19.0")["common_emitter"], _tops("topo.inverters@2.18.0")["common_emitter"]
    assert {k: v for k, v in t11.items() if k not in ("revision", "constraints")} == \
        {k: v for k, v in t10.items() if k not in ("revision", "constraints")}
    assert [c for c in t11["constraints"] if c["key"] not in ("TC-04", "ttype.tc04_outer")] == t10["constraints"]


def test_tc04_inner_and_outer_select_by_slot_with_the_t2b_right_hand_sides():
    """Written out by hand from T2-B / stress.blocking_ttype (DR-081): inner V_dc,hi/2 + ΔV_np,max + V_os on S2, S3;
    outer V_dc,hi + V_os on S1, S4; both V_block,rated·k_v on the left, worst case over the envelope, HARD."""
    r = _rules()
    assert list(r) == ["TC-04", "ttype.tc04_outer", "TC-05", "TC-08"]
    inner, outer = r["TC-04"], r["ttype.tc04_outer"]
    assert inner["scope_selector"]["filter"] == {"role": "CONTROLLED_SWITCH", "slot": "S2,S3", "within": "stage"}
    assert outer["scope_selector"]["filter"] == {"role": "CONTROLLED_SWITCH", "slot": "S1,S4", "within": "stage"}
    assert inner["rhs"] == {"op": "add", "args": [{"op": "div", "args": [MAX_V_DC_HI, {"num": 2}]},
                                                  {"param": "port.dc_bus.dv_np_max", "bind": "stage:DC_IN"}, V_OS]}
    assert outer["rhs"] == {"op": "add", "args": [MAX_V_DC_HI, V_OS]}
    for x in (inner, outer):
        assert (x["scope_kind"], x["lhs"], x["comparator"], x["units"]) == ("OBJECT", LHS, "GE", "V")
        assert (x["context_mode"], x["severity"]) == ("WORST_CASE_OVER_ENVELOPE", "HARD")
        assert "Rev 3.0 F TC-04" in x["justification"]["sources"]


def test_the_two_slot_lists_split_the_four_switches_of_the_leg():
    cells = load_file(FIX / "topo.cells@1.6.0.json")
    (cell,) = [o for o in cells["object_types"] if o["key"] == "cell.ttype3l"]
    switches = {s["name"] for s in cell["slots"] if s.get("role") == "CONTROLLED_SWITCH"}
    r = _rules()
    inner = set(r["TC-04"]["scope_selector"]["filter"]["slot"].split(","))
    outer = set(r["ttype.tc04_outer"]["scope_selector"]["filter"]["slot"].split(","))
    assert inner | outer == switches == {"S1", "S2", "S3", "S4"} and not inner & outer


@pytest.mark.parametrize("slot", [["S1", "S4"], 14, None])
def test_a_slot_filter_that_is_not_a_string_is_refused_by_the_package_schema(slot):
    """Q1 (a) keeps the contract: the selector filter's extra keys are strings, so a list or a number never reaches the
    rule-instance service (which reads the string form only)."""
    pkg = json.loads((FIX / "topo.inverters@2.19.0.json").read_text(encoding="utf-8"))
    pkg["topologies"][0]["constraints"][0]["scope_selector"]["filter"]["slot"] = slot
    assert schema_errors(pkg), slot


def test_ttype_1_0_0_and_every_other_published_topology_keep_their_rules():
    assert [c["key"] for c in _tops("topo.inverters@2.18.0")["common_emitter"]["constraints"]] == ["TC-05", "TC-08"]
    for f in sorted(FIX.glob("topo.*.json")):
        if f.name == "topo.inverters@2.19.0.json":
            continue
        for t in load_file(f).get("topologies", []):
            for c in t.get("constraints", []):
                assert "slot" not in (c.get("scope_selector") or {}).get("filter", {}), (f.name, c["key"])


# ------------------------------------------------------------------------------------------- change set
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_adds_packages_without_touching_published_ones_and_no_contract_or_migration():
    """Every commit with subject ``S4-FIX: …``: a package file under ``packages/fixtures/`` is only ever added (published
    versions stay byte-for-byte), nothing under ``migrations/`` or ``contracts/`` changes (Q1 a), and the commit that
    adds the package files touches no ``src/`` file (the packages-only commit)."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-FIX:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-FIX history")
    if not commits:
        skip_without_history("no commit with subject 'S4-FIX:' yet (working tree before the first commit)")
    for c in commits:
        changed = [line.split("\t", 1) for line in
                   _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines()]
        for status, path in changed:
            assert not path.startswith(("migrations/", "contracts/")), (c, path)
            if path.startswith("packages/fixtures/") and path.endswith(".json"):
                assert status == "A" and Path(path).stem in NEW, (c, status, path)
        if any(p.startswith("packages/fixtures/") for _, p in changed):
            assert not [p for _, p in changed if p.startswith("src/")], c
