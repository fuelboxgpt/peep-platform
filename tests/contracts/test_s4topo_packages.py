"""S4-TOPO (DR-077, PROPOSED): the three-level diode-clamped NPC and the split DC link as packages (owner answers Q1–Q8
(a) of 2026-12-12; pre-build answers 1b 2a 3a 4a of 2026-12-13). No database.

Known bug types KB-1 (an older version changed in place) and KB-8 (topology code slips into the core), the static half
of AC-1 (probe P7: counts from the package JSON by hand), AC-4 (switching table and interlocks through the production
check), and the builder reproducing the committed files.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from peep.analysis.switching import check_cell
from peep.knowledge.loader import load_file, package_hashes, schema_errors, semantic_errors

from ._history import skip_without_history

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
NEW = ("topo.cells@1.5.0", "topo.inverters@2.15.0", "topo.dclinks@1.2.0", "params.core@1.7.0")

# KB-1: sha256 of every older file of the four packages (and the port vocabulary) on main at 1dba409 (merge of PR #47)
OLDER = {
    "params.core@1.0.0.json": "0195dfe187662147a31b85132d658e11231a5ecf3d972a286d7ef9222ee495ae",
    "params.core@1.1.0.json": "55e2e7da9c7317878d3787c5ceae1e5121cf6de952f267c7d5937399e89fcd22",
    "params.core@1.2.0.json": "c8abe64486426d4109525415e3ffecd00567e89b3ceca0f0f099cab63c891b7f",
    "params.core@1.3.0.json": "ae71ab0ccf550db28412feae80787100f166687377a180ae457dd82894ecf46f",
    "params.core@1.4.0.json": "a16640a33e5235faa5cf689a21b55b19914f03e322f4564697ae4a90ff6e1644",
    "params.core@1.5.0.json": "5eb4918e04b09bdaf6cd212379e708a78d92e0b540a32395b6b8661bf0dfbe9b",
    "params.core@1.6.0.json": "6eb79473430d8535c23bd958a5a9f67b704663ee96ae7951044b5ddf8de0257e",
    "topo.cells@1.4.0.json": "40bfd1b711853a702e5fc5f53556f79c23942d00cde45ee237bea9dcdf685ba1",
    "topo.dclinks@1.0.0.json": "75910179d5d8beb885b8570357ecd9f1d9712841165211c474b3b4128ea081ec",
    "topo.dclinks@1.1.0.json": "e10ad7a1c570c1c13662a4441f70b04e347c52f7e6f7ae03eb516d62645e61c9",
    "topo.inverters@2.10.0.json": "41f99accb4440f900b756396ceed448528e0417840638cdfa00849643b155ac4",
    "topo.inverters@2.11.0.json": "07db4ca14a71a2ceb1056d82dba2f0153f58342bc436857c9dc778327b7d82c0",
    "topo.inverters@2.12.0.json": "ac9a3cc24761eafc7c4794bae117a4f68d4ee8e26dad1a7013bb469d46bc2846",
    "topo.inverters@2.13.0.json": "986325230e4c68cf51bc821f41b1c71873cd07366c5066ae2525de7b8ed5dbc4",
    "topo.inverters@2.14.0.json": "3aa762cf149fd411ddfdaa121baf56fd1bf75eb4622946087925bf2f054cca97",
    "topo.inverters@2.3.0.json": "9cb2dd13fe23733f5058d23f44635d4ae8992fe25ef23550ed54e829323decc9",
    "topo.inverters@2.4.0.json": "5d13f4204eccaa125ace18484efa04105bccb0a8f6be5088b5184b191b037dac",
    "topo.inverters@2.5.0.json": "34ff5190efe47908474f67b70cf3f95a62a3b625c6cf1ffa1bf4e9e29dde9fa5",
    "topo.inverters@2.6.0.json": "ce90a945f5a3e2dcb2bcfa1fe8e694870d202c33c82aed40b63d5c8bc77aefe1",
    "topo.inverters@2.7.0.json": "d2781c9fde91358f94b307ebaffcd43b1e5bcb327d1aa03afc9c4edea856a392",
    "vocab.porttypes@1.1.0.json": "2952a00d50e3b3cc3d3650c34b97b49635561b74e9775d225b051bec80c55486",
}
# KB-8 / AC-7 (owner answers Q7 (a), 1b, 3a): the only core change the task's commits may carry
ALLOWED_SRC = {"src/peep/design_model/assignments.py", "src/peep/design_model/catalogue.py"}
# owner answer of 2026-12-13 (CI fix, option 1): list_root_types treats a type as a slot child by key, not by row
ALLOWED_SRC_REMOVED = {'                "AND NOT EXISTS (SELECT 1 FROM wp4a.slot_def s WHERE s.child_type_id = o.id) "'}
ALLOWED_SRC_LINES = {
    ('                # S4-TOPO (owner answer of 2026-12-13, option 1): a slot child by key in any package version, '
     'so a'),
    ('                # newer package\'s copy of a cell type (topo.cells 1.5.0 cell.halfbridge) is not offered as a '
     'root'),
    ('                "AND NOT EXISTS (SELECT 1 FROM wp4a.slot_def s JOIN wp4a.object_type c ON c.id = '
     's.child_type_id "'),
    '                "WHERE c.key = o.key) "',
    ('    # S4-TOPO (DR-077, PROPOSED; owner answer 1b of 2026-12-13): the clamp positions Dc1, Dc2 of the '
     'diode-clamped NPC'),
    '    "CLAMP_PATH": frozenset({"DIODE"}),',
}


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s4topo_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pkg(ref: str) -> dict:
    path = FIX / f"{ref}.json"
    if not path.exists():
        pytest.fail(f"{ref} is not built (S4-TOPO)")
    return load_file(path)


def _required(pkg: dict) -> dict:
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def _types(pkg: dict) -> dict:
    return {o["key"]: o for o in pkg["object_types"]}


# ---------------------------------------------------------------------------------------------- KB-1, AC-6 (static)
def test_older_package_versions_are_byte_identical():
    """KB-1 / AC-6: every published version of topo.cells, topo.inverters, topo.dclinks, params.core and
    vocab.porttypes keeps its bytes of 1dba409; S4-TOPO adds new versions only."""
    for name, sha in OLDER.items():
        assert hashlib.sha256((FIX / name).read_bytes()).hexdigest() == sha, name
    present = {p.name for p in FIX.glob("*.json")
               if p.name.split("@")[0] in {"topo.cells", "topo.inverters", "topo.dclinks", "params.core",
                                           "vocab.porttypes"}}
    # later tasks add newer versions (S4-NP: params.core 1.8.0, topo.inverters 2.16.0); they are checked by their own task
    assert set(OLDER) | {f"{n}.json" for n in NEW} <= present


def test_the_builder_reproduces_the_committed_files():
    b = _builder()
    for ref, build in b.BUILDS.items():
        assert build() == json.loads((FIX / f"{ref}.json").read_text(encoding="utf-8")), ref


def test_the_new_versions_pass_the_loader_checks():
    for ref in NEW:
        pkg = _pkg(ref)
        assert schema_errors(pkg) == [], ref
        assert semantic_errors(pkg, _required(pkg)) == [], ref
    for ref in ("topo.inverters@2.15.0", "topo.dclinks@1.2.0", "topo.cells@1.5.0"):
        pkg = _pkg(ref)
        package_hashes(pkg, _required(pkg))                       # hashes compute (structure is complete)


def test_a_published_topology_revision_is_not_repeated():
    """S4TOPO-N-02: a topology revision is published once (loader PACKAGE_IMMUTABLE), so 2.15.0 and 1.2.0 carry only
    the new topologies; inv.vsi2l/3w 1.14.0 and dcl/2w 1.1.0 stay where they were."""
    inv, dcl = _pkg("topo.inverters@2.15.0"), _pkg("topo.dclinks@1.2.0")
    assert [(t["key"], t["variant"], t["revision"]) for t in inv["topologies"]] == [("inv.npc3l", "diode_clamped", "1.0.0")]
    assert [(t["key"], t["variant"], t["revision"]) for t in dcl["topologies"]] == [("dcl", "split", "1.0.0")]
    assert inv["requires"] == [{"package_id": "topo.cells", "version": "1.5.0"},
                               {"package_id": "vocab.porttypes", "version": "1.1.0"}]
    old_cells, cells = _types(load_file(FIX / "topo.cells@1.4.0.json")), _types(_pkg("topo.cells@1.5.0"))
    assert all(cells[k] == v for k, v in old_cells.items())        # pos.switch, pos.diode, cell.halfbridge unchanged
    old_core, core = load_file(FIX / "params.core@1.6.0.json"), _pkg("params.core@1.7.0")
    kept = {d["key"]: d for d in core["definitions"]}
    assert all(kept[d["key"]] == d for d in old_core["definitions"])
    assert set(kept) - {d["key"] for d in old_core["definitions"]} == {"pos.clamp.clamp_impl"}
    assert core["operating_variables"] == old_core["operating_variables"]


# ---------------------------------------------------------------------------------------------- AC-1 static (P7)
def _expand_counts(phases=("A", "B", "C"), discrete=False) -> dict:
    """Probe P7: the F.14 counts worked out by hand from the package JSON (no loader, no database)."""
    cells, inv = _types(_pkg("topo.cells@1.5.0")), _types(_pkg("topo.inverters@2.15.0"))
    stage, leg = inv["inv.npc3l.stage"], cells["cell.npc3l"]

    def present(slot):
        return "applicability" not in slot or discrete

    def nterms(t):
        return sum(len(phases) if x.get("index") else 1 for x in t["terminals"])

    kids = [s for s in leg["slots"] if present(s)]
    objects = 1 + len(phases) * (1 + len(kids))
    terminals = nterms(stage) + len(phases) * (nterms(leg) + sum(nterms(cells[s["type"]]) for s in kids))
    names = {s["name"] for s in kids}

    def live(members):
        return [m for m in members if m.startswith("self.") or m.split(".")[0].split("[")[0] in names | {"leg"}]

    power = [n for n in leg["nets"] if n["domain"] != "GATE_DRIVE"]
    gate = [n for n in leg["nets"] if n["domain"] == "GATE_DRIVE"]
    leg_power_members = sum(len(live(n["members"])) for n in power)
    # the stage nets join the leg's boundary terminals: P, NP, N rails over all legs, MID[p] per phase
    stage_members = sum(1 if not n.get("index") else len(phases) for n in stage["nets"])   # self.* terminals
    stage_members += sum(len(phases) for n in stage["nets"])                               # leg[*] / leg[p]
    rails = sum(1 for n in stage["nets"] if not n.get("index"))
    leg_rail_nets = sum(1 for n in power if n["name"] in {"P", "NP", "N", "MID"})
    # each leg rail/MID net merges into a stage net, so it adds its members but no net; the leg's own self terminal
    # was already counted once in the stage net, so drop it here
    power_members = stage_members + len(phases) * (leg_power_members - leg_rail_nets)
    power_nets = rails + len(phases) * (len(power) - leg_rail_nets + 1)
    gate_nets = len(phases) * len(gate)
    gate_members = len(phases) * sum(len(n["members"]) for n in gate)
    ports = sum(len(phases) if p.get("index") else 1 for p in stage["ports"])
    return {"design_objects": objects, "virtual_terminals": terminals, "power_nets": power_nets,
            "gate_nets": gate_nets, "net_memberships": power_members + gate_members,
            "terminals_in_no_net": terminals - power_members - gate_members, "ports": ports}


def test_npc_counts_by_hand_from_the_package_json():
    """AC-1 static, probe P7: 22 objects, 114 terminals, 12 power + 24 gate nets, 102 memberships (54 + 48), 12 in
    no net, 14 ports (F.14); with DISCRETE reverse diodes 12 more objects and 24 more memberships, no new net."""
    assert _expand_counts() == {"design_objects": 22, "virtual_terminals": 114, "power_nets": 12, "gate_nets": 24,
                                "net_memberships": 102, "terminals_in_no_net": 12, "ports": 14}
    d = _expand_counts(discrete=True)
    assert (d["design_objects"], d["virtual_terminals"], d["power_nets"], d["gate_nets"], d["net_memberships"]) == (
        34, 138, 12, 24, 126)


def test_the_npc_leg_wiring_is_the_f14_table():
    """AC-2 static: HV/cathode and LV/anode of every element on the net that F.14 'Connectivity' names."""
    leg = _types(_pkg("topo.cells@1.5.0"))["cell.npc3l"]
    on = {m: n["name"] for n in leg["nets"] for m in n["members"]}
    f14 = {"S1": ("P", "X1"), "S2": ("X1", "MID"), "S3": ("MID", "X2"), "S4": ("X2", "N")}
    for s, (hv, lv) in f14.items():
        assert (on[f"{s}.HV"], on[f"{s}.LV"]) == (hv, lv), s
    assert (on["Dc1.K"], on["Dc1.A"]) == ("X1", "NP") and (on["Dc2.K"], on["Dc2.A"]) == ("NP", "X2")
    for i, s in enumerate(("S1", "S2", "S3", "S4"), start=1):           # D_k anti-parallel to S_k: K on HV, A on LV
        assert (on[f"D{i}.K"], on[f"D{i}.A"]) == (on[f"{s}.HV"], on[f"{s}.LV"])
    slots = {s["name"]: s for s in leg["slots"]}
    assert {n: s["role"] for n, s in slots.items() if n.startswith("Dc")} == {"Dc1": "CLAMP_PATH", "Dc2": "CLAMP_PATH"}
    assert [t["name"] for t in _types(_pkg("topo.cells@1.5.0"))["pos.clamp"]["terminals"]] == ["A", "K"]   # Q5 (a)


# ---------------------------------------------------------------------------------------------- AC-4 (KB-5 static)
F14_STATES = {"P": ("1100", "VALID", "P"), "O": ("0110", "VALID", "NP"), "N": ("0011", "VALID", "N"),
              "PO_dead": ("0100", "TRANSITIONAL", "CURRENT_DEPENDENT"),
              "ON_dead": ("0010", "TRANSITIONAL", "CURRENT_DEPENDENT"),
              "ALL_OFF": ("0000", "TRANSITIONAL", "CURRENT_DEPENDENT")}


def _bits(gates: dict) -> str:
    return "".join("1" if gates[s] == "ON" else "0" for s in ("S1", "S2", "S3", "S4"))


def _f14_hazards(bits: str) -> set[str]:
    """The F.14 PROHIBITED rows ('—' = any value) that a complete gate vector falls under."""
    s1, s2, s3, s4 = (b == "1" for b in bits)
    out = set()
    if (s1 and s3) or (s2 and s4):
        out.add("DC_CAPACITOR_SHORT")
    if (s1 and not s2) or (s4 and not s3):
        out.add("UNEQUAL_VOLTAGE_SHARING")
    return out


def test_the_switching_table_and_interlocks_are_f14():
    """AC-4 / KB-5: the six allowed states as F.14; every other gate vector PROHIBITED with an F.14 hazard
    (S4TOPO-N-01); the production switching check finds each prohibited vector violating an interlock and each
    allowed one satisfying all four; every declared transition legal."""
    leg = _types(_pkg("topo.cells@1.5.0"))["cell.npc3l"]
    states = {s["key"]: s for s in leg["switching_states"]}
    for k, (bits, cls, out) in F14_STATES.items():
        assert (_bits(states[k]["gates"]), states[k]["class"], states[k]["output"]) == (bits, cls, out), k
    prohibited = [s for s in leg["switching_states"] if s["class"] == "PROHIBITED"]
    assert len(prohibited) == 10 and len(leg["switching_states"]) == 16
    for s in prohibited:
        bits = _bits(s["gates"])
        assert _f14_hazards(bits), bits
        want = "DC_CAPACITOR_SHORT" if "DC_CAPACITOR_SHORT" in _f14_hazards(bits) else "UNEQUAL_VOLTAGE_SHARING"
        assert s["hazard"] == want, bits
    assert len(leg["interlocks"]) == 4
    checked = check_cell(leg)
    for st in checked["states"]:
        assert st["interlocks_satisfied"] is (st["class"] != "PROHIBITED"), st["state"]
        assert st.get("finding") is None, st
    assert all(t["legal"] for t in checked["transitions"]) and len(checked["transitions"]) == 10
    # each F.14 interlock alone refuses its own row: S1+S3, S2+S4, S1 without S2, S4 without S3
    for il, bits in enumerate(("1110", "0111", "1000", "0001")):
        (st,) = [x for x in checked["states"] if _bits(x["gates"]) == bits]
        assert st["interlocks"][il]["result"] == "FALSE", (il, bits)


# ---------------------------------------------------------------------------------------------- KB-8, AC-7
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def test_change_set_touches_no_core_code():
    """KB-8 / AC-7 (NFR-010; owner answers Q7 (a), 3a): the files changed by the task's own commits (subject
    ``S4-TOPO: …``) include nothing under ``migrations/`` or ``contracts/``, and under ``src/`` only the one CLAMP_PATH
    line of the component role table that the owner allowed (answer 1b, 2026-12-13) and the root-type query line of
    the catalogue (CI fix, option 1, 2026-12-13)."""
    if shutil.which("git") is None:
        skip_without_history("git is not installed here")
    try:
        shallow = _git("rev-parse", "--is-shallow-repository").strip() == "true"
    except subprocess.CalledProcessError as e:
        if "not a git repository" in (e.stderr or ""):
            skip_without_history("not a git checkout (e.g. a git-archive copy)")
        raise
    commits = _git("log", "--no-merges", "--format=%H", "--grep=^S4-TOPO:", "HEAD").split()
    if shallow:
        cut = set(Path(_git("rev-parse", "--git-path", "shallow").strip()).read_text().split())
        if not commits or cut & set(commits):
            skip_without_history("shallow checkout without the complete S4-TOPO history")
    if not commits:
        pytest.fail("full history but no commit with subject 'S4-TOPO:' found")
    for c in commits:
        files = _git("diff-tree", "--no-commit-id", "--name-only", "-r", "-m", c).split()
        assert not [f for f in files if f.startswith(("migrations/", "contracts/"))], (c, files)
        core = [f for f in files if f.startswith("src/")]
        assert set(core) <= ALLOWED_SRC, (c, core)
        for f in core:
            diff = _git("show", "--format=", "-U0", c, "--", f).splitlines()
            added = [ln[1:] for ln in diff if ln[:1] == "+" and not ln.startswith("+++")]
            removed = [ln[1:] for ln in diff if ln[:1] == "-" and not ln.startswith("---")]
            assert set(added) <= ALLOWED_SRC_LINES and set(removed) <= ALLOWED_SRC_REMOVED, (c, added, removed)
