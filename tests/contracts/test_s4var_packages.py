"""S4-VAR (DR-081, PROPOSED): the active NPC and the common-emitter T-type legs of the T2 drawing as packages (owner
answers Q1–Q8 (a) of 2026-12-14). No database.

KB-1 (an older version changed in place), KB-5 / AC-4 (switching table and interlocks through the production check),
KB-8 (topology code slips into the core; only one new frozen kernel file is allowed), the static counts of T2-A and
T2-B worked out by hand from the package JSON, and the builder reproducing the committed files.
"""

from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry, source_sha256, verify_kernel
from peep.analysis.methods.base import foreign_imports
from peep.analysis.methods.catalogue import run_vector
from peep.analysis.methods.catalogue import semantic_errors as method_errors
from peep.analysis.switching import check_cell
from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
NEW = ("topo.cells@1.6.0", "params.core@1.11.0", "methods.npc@1.2.0", "topo.inverters@2.18.0")
NEW_KERNEL = "stress_blocking_ttype_v1_0_0.py"
ANPC, TT = "inv.npc3l.anpc_stage", "inv.ttype3l.stage"

# KB-1: sha256 of the versions S4-VAR builds on, on main at 45a67f4 (merge of PR #55)
OLDER = {
    "topo.cells@1.5.0.json": "ea21b88447ba89244a190fc6bb1cde985088f9d2daf0b7d767e2f12f1fa922fc",
    "topo.inverters@2.16.0.json": "5a6372a7e7df957ae69a18aaf96943fd19fb188927d5956be226356cc42cd42e",
    "topo.inverters@2.17.0.json": "f8e5b97e012309fdb4ecd50e2aa83c470a24695c062cd1a528ebca1c169c4084",
    "params.core@1.10.0.json": "79fba8efead47d620f33e3a9001d49af52f12ad0f385bb27baaa8af29ca2a154",
    "methods.npc@1.0.0.json": "6e648cca5761d2f9c93c7ba0b384cb6a66841e20c26bd97ff72c68dac771a957",
    "methods.npc@1.1.0.json": "6b27fc7bd4dd23ba53eeb96b19d41b3ce0b96a869122601eba61190dd50e1dc7",
    "vocab.porttypes@1.1.0.json": "2952a00d50e3b3cc3d3650c34b97b49635561b74e9775d225b051bec80c55486",
}


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4var_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-VAR)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _types(pkg: dict) -> dict:
    return {o["key"]: o for o in pkg["object_types"]}


def _cells() -> dict:
    return _types(_pkg("topo.cells@1.6.0"))


def _tops() -> dict:
    return {t["key"]: t for t in _pkg("topo.inverters@2.18.0")["topologies"]}


# ------------------------------------------------------------------------------------------- builder and loader
def test_older_package_versions_are_byte_identical():
    for name, sha in OLDER.items():
        assert hashlib.sha256((FIX / name).read_bytes()).hexdigest() == sha, name


def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    assert set(b.BUILDS) == set(NEW)
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks():
    for ref in ("topo.cells@1.6.0", "params.core@1.11.0", "topo.inverters@2.18.0"):
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
        assert "FIXTURE" in pkg["label"], ref                       # smoke_stack is_fixture (S4-REC CI fix)
    inv = _pkg("topo.inverters@2.18.0")
    package_hashes(inv, _required(inv))
    m = _pkg("methods.npc@1.2.0")
    assert schema_errors(m) == [] and method_errors(m, _required(m)) == [] and "FIXTURE" in m["label"]


def test_new_versions_only_add():
    """The types of topo.cells 1.5.0 and the definitions of params.core 1.10.0 are carried unchanged; 2.18.0 holds the
    two new topologies only (S4TOPO-N-02)."""
    old_cells = _types(load_file(FIX / "topo.cells@1.5.0.json"))
    cells = _cells()
    assert all(cells[k] == v for k, v in old_cells.items())
    assert set(cells) - set(old_cells) == {"cell.anpc3l", "cell.ttype3l"}
    old_core, core = load_file(FIX / "params.core@1.10.0.json"), _pkg("params.core@1.11.0")
    kept = {d["key"]: d for d in core["definitions"]}
    assert all(kept[d["key"]] == d for d in old_core["definitions"])
    added = set(kept) - {d["key"] for d in old_core["definitions"]}
    assert added and all(k.startswith((ANPC + ".", TT + ".")) for k in added)
    assert all(kept[k]["applies_to"] == [k.rsplit(".", 1)[0]] for k in added)            # Q6 (a)
    assert core["operating_variables"] == old_core["operating_variables"]
    inv = _pkg("topo.inverters@2.18.0")
    assert [(t["key"], t["variant"], t["revision"]) for t in inv["topologies"]] == [
        ("inv.npc3l", "active_npc", "1.0.0"), ("inv.ttype3l", "common_emitter", "1.0.0")]
    assert inv["requires"] == [{"package_id": "topo.cells", "version": "1.6.0"},
                               {"package_id": "vocab.porttypes", "version": "1.1.0"}]


# ------------------------------------------------------------------------------------------- counts (T2, P7)
def _counts(leg_key: str, stage_key: str, phases=("A", "B", "C"), discrete=False) -> dict:
    """Probe P7 for a T2 leg: the counts worked out by hand from the package JSON (no loader, no database)."""
    cells, stage = _cells(), _types(_pkg("topo.inverters@2.18.0"))[stage_key]
    leg = cells[leg_key]
    kids = [s for s in leg["slots"] if "applicability" not in s or discrete]
    names = {s["name"] for s in kids}

    def nterms(t):
        return sum(len(phases) if x.get("index") else 1 for x in t["terminals"])

    def live(members):
        return [m for m in members if m.startswith("self.") or m.split(".")[0] in names]

    objects = 1 + len(phases) * (1 + len(kids))
    terminals = nterms(stage) + len(phases) * (nterms(leg) + sum(nterms(cells[s["type"]]) for s in kids))
    power = [n for n in leg["nets"] if n["domain"] != "GATE_DRIVE"]
    gate = [n for n in leg["nets"] if n["domain"] == "GATE_DRIVE"]
    stage_members = sum(1 if not n.get("index") else len(phases) for n in stage["nets"]) + len(phases) * len(stage["nets"])
    rails = sum(1 for n in stage["nets"] if not n.get("index"))
    leg_rail_nets = sum(1 for n in power if n["name"] in {"P", "NP", "N", "MID"})
    power_members = stage_members + len(phases) * (sum(len(live(n["members"])) for n in power) - leg_rail_nets)
    power_nets = rails + len(phases) * (len(power) - leg_rail_nets + 1)
    gate_members = len(phases) * sum(len(n["members"]) for n in gate)
    return {"design_objects": objects, "virtual_terminals": terminals, "power_nets": power_nets,
            "gate_nets": len(phases) * len(gate), "net_memberships": power_members + gate_members,
            "terminals_in_no_net": terminals - power_members - gate_members,
            "ports": sum(len(phases) if p.get("index") else 1 for p in stage["ports"])}


def test_anpc_counts_by_hand_are_t2a():
    """T2-A: 22 objects, 144 terminals, 12 power + 36 gate nets, 126 memberships (54 + 72), 18 in no net, 20 ports."""
    assert _counts("cell.anpc3l", ANPC) == {"design_objects": 22, "virtual_terminals": 144, "power_nets": 12,
                                            "gate_nets": 36, "net_memberships": 126, "terminals_in_no_net": 18,
                                            "ports": 20}


def test_ttype_counts_by_hand_are_t2b():
    """T2-B: 16 objects, 102 terminals, 9 power + 24 gate nets, 90 memberships (42 + 48), 12 in no net, 14 ports."""
    assert _counts("cell.ttype3l", TT) == {"design_objects": 16, "virtual_terminals": 102, "power_nets": 9,
                                           "gate_nets": 24, "net_memberships": 90, "terminals_in_no_net": 12,
                                           "ports": 14}


def test_the_leg_wiring_is_the_t2_drawing():
    on = {k: {m: n["name"] for n in c["nets"] for m in n["members"]} for k, c in _cells().items()
          if k in ("cell.anpc3l", "cell.ttype3l")}
    t2a = {"S1": ("P", "X1"), "S2": ("X1", "MID"), "S3": ("MID", "X2"), "S4": ("X2", "N"), "S5": ("X1", "NP"),
           "S6": ("NP", "X2")}
    t2b = {"S1": ("P", "MID"), "S4": ("MID", "N"), "S3": ("MID", "X"), "S2": ("NP", "X")}
    for key, table in (("cell.anpc3l", t2a), ("cell.ttype3l", t2b)):
        for s, (hv, lv) in table.items():
            assert (on[key][f"{s}.HV"], on[key][f"{s}.LV"]) == (hv, lv), (key, s)
            i = s[1:]                                                  # D_k anti-parallel to S_k
            assert (on[key][f"D{i}.K"], on[key][f"D{i}.A"]) == (hv, lv), (key, s)
    for key in ("cell.anpc3l", "cell.ttype3l"):                         # Q2 (a): every switch is a CONTROLLED_SWITCH
        sw = [s for s in _cells()[key]["slots"] if s["type"] == "pos.switch"]
        assert {s["role"] for s in sw} == {"CONTROLLED_SWITCH"}


# ------------------------------------------------------------------------------------------- switching (AC-4)
def _bits(sw, gates):
    return "".join("1" if gates[s] == "ON" else "0" for s in sw)


ANPC_VALID = {"P": "110000", "N": "001100", "O_U": "010010", "O_L": "001001", "O_UL": "011011"}
TT_VALID = {"P": "1100", "O": "0110", "N": "0011"}


def _anpc_breaks(b: str) -> bool:
    s1, s2, s3, s4, s5, s6 = (x == "1" for x in b)
    return (s1 and s3) or (s2 and s4) or (s1 and not s2) or (s4 and not s3) or (s1 and s5) or (s4 and s6)


def _tt_breaks(b: str) -> bool:
    s1, s2, s3, s4 = (x == "1" for x in b)
    return (s1 and s4) or (s1 and s3) or (s2 and s4)


@pytest.mark.parametrize("key,sw,valid,breaks,n_il,n_tr", [
    ("cell.anpc3l", ("S1", "S2", "S3", "S4", "S5", "S6"), ANPC_VALID, _anpc_breaks, 6, 18),
    ("cell.ttype3l", ("S1", "S2", "S3", "S4"), TT_VALID, _tt_breaks, 3, 10)])
def test_the_switching_table_is_t2(key, sw, valid, breaks, n_il, n_tr):
    """T2-3 / T2-B: the VALID states; PROHIBITED rows are exactly the gate vectors that break an interlock
    (S4VAR-N-01); the production check finds every PROHIBITED row breaking an interlock and every other row keeping
    all of them; every declared transition legal."""
    cell = _cells()[key]
    states = {s["key"]: s for s in cell["switching_states"]}
    for k, bits in valid.items():
        assert (_bits(sw, states[k]["gates"]), states[k]["class"]) == (bits, "VALID"), k
    prohibited = {_bits(sw, s["gates"]) for s in cell["switching_states"] if s["class"] == "PROHIBITED"}
    every = {"".join(v) for v in itertools.product("01", repeat=len(sw))}
    assert prohibited == {b for b in every if breaks(b)}
    assert len(cell["interlocks"]) == n_il
    checked = check_cell(cell)
    for st in checked["states"]:
        assert st["interlocks_satisfied"] is (st["class"] != "PROHIBITED"), st["state"]
        assert st.get("finding") is None, st
    assert len(checked["transitions"]) == n_tr and all(t["legal"] for t in checked["transitions"])


def test_ttype_outer_overlap_is_a_shoot_through():
    cell = _cells()["cell.ttype3l"]
    hz = {_bits(("S1", "S2", "S3", "S4"), s["gates"]): s["hazard"] for s in cell["switching_states"]
          if s["class"] == "PROHIBITED"}
    assert hz["1001"] == "SHOOT_THROUGH" and hz["1010"] == "DC_CAPACITOR_SHORT" and hz["0101"] == "DC_CAPACITOR_SHORT"


# ------------------------------------------------------------------------------------------- rules and methods
def test_rules_and_bindings_of_the_two_topologies():
    tops = _tops()
    a, t = tops["inv.npc3l"], tops["inv.ttype3l"]
    assert a["root"] == ANPC and t["root"] == TT
    assert [c["key"] for c in a["constraints"]] == ["TC-04", "TC-05", "TC-08"]
    assert {c["key"] for c in t["constraints"]} >= {"TC-05", "TC-08"}
    (tc04,) = [c for c in a["constraints"] if c["key"] == "TC-04"]
    assert tc04["scope_selector"]["filter"] == {"role": "CONTROLLED_SWITCH", "within": "stage"}   # S1…S6, 18 positions
    for top, stage in ((a, ANPC), (t, TT)):
        text = json.dumps(top["constraints"])
        assert "inv.npc3l.stage" not in text and stage in text
        analyses = {b["analysis"] for b in top["method_bindings"]}
        assert not {"LOSS", "THERMAL", "CONDUCTION_LOSS", "SWITCHING_LOSS"} & analyses       # Q1 (a), OI-177
    (dvs,) = [b for b in t["method_bindings"] if b["analysis"] == "DEVICE_VOLTAGE_STRESS"]
    assert dvs["candidates"] == [{"method": "stress.blocking_ttype", "version": "^1.0"}]


def _methods() -> dict:
    return {(m["method"], m["version"]): m for m in _pkg("methods.npc@1.2.0")["methods"]}


def test_methods_reuse_the_frozen_kernels_on_the_new_stages():
    old = {m["method"]: m for m in load_file(FIX / "methods.npc@1.0.0.json")["methods"]}
    want = {("dc.min_voltage_3l", "1.1.0"): ANPC, ("stress.blocking_npc", "1.1.0"): ANPC,
            ("np.balance_3l", "1.1.0"): ANPC, ("dc.min_voltage_3l", "1.2.0"): TT, ("np.balance_3l", "1.2.0"): TT,
            ("stress.blocking_ttype", "1.0.0"): TT}
    ms = _methods()
    assert set(ms) == set(want)
    for (name, _), stage in want.items():
        m = ms[(name, _)]
        assert m["applies_to"] == {"object_type": stage}
        if name in old:
            assert m["implementation"] == old[name]["implementation"]
            assert m["test_vectors"] == old[name]["test_vectors"]


@pytest.mark.parametrize("ref", [(k, v["id"]) for k, m in
                                 {(m["method"], m["version"]): m for m in
                                  load_file(FIX / "methods.npc@1.2.0.json")["methods"]}.items()
                                 for v in m["test_vectors"]], ids=lambda r: f"{r[0][0]}@{r[0][1]}:{r[1]}")
def test_every_package_vector_passes_through_the_kernel(ref):
    m = _methods()[ref[0]]
    (vec,) = [v for v in m["test_vectors"] if v["id"] == ref[1]]
    assert run_vector(resolve_entry(m["implementation"]["entry"]), m, vec) is None


def test_ttype_blocking_kernel_outer_and_inner():
    m = _methods()[("stress.blocking_ttype", "1.0.0")]
    k = resolve_entry(m["implementation"]["entry"])
    r = k({"v_dc_hi": [800, 750], "dv_np_max": [40, 32.1], "v_overshoot": [100, 0]})
    assert r.status == ("OK", "OK")
    assert list(r.outputs["v_block_req_outer"]) == [900.0, 750.0]
    assert [round(x, 6) for x in r.outputs["v_block_req_inner"]] == [540.0, 407.1]


def test_the_new_kernel_is_frozen_and_hashed():
    for m in _methods().values():
        assert m["implementation"]["source_sha256"] == source_sha256(m["implementation"]["entry"])
        assert verify_kernel(m["implementation"]) is None
    assert (KERNELS / NEW_KERNEL).exists() and foreign_imports(KERNELS / NEW_KERNEL) == []


# ------------------------------------------------------------------------------------------- KB-8
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_adds_code_only_as_the_new_kernel():
    """KB-8 / NFR-010: the task's own commits (subject ``S4-VAR: …``) touch nothing under ``migrations/`` or
    ``contracts/``, and under ``src/`` only add the new frozen kernel file."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-VAR:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-VAR history")
    if not commits:
        pytest.fail("full history but no commit with subject 'S4-VAR:' found")
    for c in commits:
        rows = _git("diff-tree", "--no-commit-id", "--name-status", "-r", "-m", c).splitlines()
        for row in rows:
            status, path = row.split("\t", 1)
            assert not path.startswith(("migrations/", "contracts/")), (c, path)
            if path.startswith("src/"):
                assert (status, path) == ("A", f"src/peep/analysis/methods/kernels/{NEW_KERNEL}"), (c, row)
