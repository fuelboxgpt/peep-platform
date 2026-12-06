"""The WP4A change sheet and its regression tests stay in step (task CL-04b, register D-07).

Rules checked (docs/decisions/CS-001_WP4A_Change_Sheet.md, "How to read the sheet"):
- every row enforced in code names at least one positive and one negative test;
- every named test exists (file and function; a parametrised ID must name an existing function);
- every test in the two change-sheet test files is named by the row its docstring starts with;
- the Appendix A rows the owner had corrected in place say so (Q-5), and the k_mod values are owner-approved (Q-6).
"""

import ast
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / "docs" / "decisions" / "CS-001_WP4A_Change_Sheet.md"
OWN_TESTS = [ROOT / "tests" / "db" / "test_wp4a_change_sheet.py",
             ROOT / "tests" / "contracts" / "test_wp4a_change_sheet_rules.py"]
NODE = re.compile(r"`(tests/[\w/]+\.py)::(\w+)(\[[^`]*\])?`")


def rows() -> dict[str, dict[str, str]]:
    out = {}
    for line in SHEET.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| ([WC]-\d\d) \|", line)
        if not m:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        assert len(cells) == 7, f"{m.group(1)}: expected 7 columns, got {len(cells)}"
        out[m.group(1)] = dict(zip(["row", "wp4a", "peep", "decision", "enforced", "positive", "negative"], cells))
    return out


def functions(path: Path) -> dict[str, str]:
    """Test function name → docstring."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {n.name: ast.get_docstring(n) or "" for n in tree.body if isinstance(n, ast.FunctionDef)}


ROWS = rows()


def test_the_sheet_has_the_rows_the_packet_requires():
    expected = {f"W-{i:02d}" for i in range(1, 19)} | {f"C-{i:02d}" for i in range(1, 9)}
    assert set(ROWS) == expected
    assert "C-09 excluded" in SHEET.read_text(encoding="utf-8")


def test_n40_is_listed_with_the_owners_words():
    assert "Recorded deviation from WP4A §16.3 (NOT NULL): PEEP never defaults an unknown value (CLAUDE.md)" \
        in ROWS["W-01"]["decision"]


@pytest.mark.parametrize("rid", sorted(ROWS))
def test_rows_enforced_in_code_have_existing_positive_and_negative_tests(rid):
    r = ROWS[rid]
    assert r["wp4a"].count('"') >= 2 and re.search(r"\bp\d+\b", r["wp4a"]), f"{rid}: WP4A rule not quoted with a page"
    if not r["enforced"].startswith("code"):
        assert r["positive"] == r["negative"] == "—" and r["enforced"].startswith(("prose", "not in S1")), rid
        return
    for side in ("positive", "negative"):
        nodes = NODE.findall(r[side])
        assert nodes, f"{rid}: no {side} test"
        for file, func, _param in nodes:
            path = ROOT / file
            assert path.exists(), f"{rid}: {file} does not exist"
            assert func in functions(path), f"{rid}: {file}::{func} does not exist"


@pytest.mark.parametrize("path", OWN_TESTS, ids=[p.name for p in OWN_TESTS])
def test_every_change_sheet_test_is_named_by_its_row(path):
    named = {(f, fn) for r in ROWS.values() for side in ("positive", "negative") for f, fn, _ in NODE.findall(r[side])}
    rel = str(path.relative_to(ROOT))
    for name, doc in functions(path).items():
        if not name.startswith("test_"):
            continue
        m = re.match(r"([WC]-\d\d): ", doc)
        assert m, f"{name}: docstring must start with its row ID"
        assert m.group(1) in ROWS, f"{name}: row {m.group(1)} is not in the sheet"
        mine = {fn for side in ("positive", "negative") for f, fn, _ in NODE.findall(ROWS[m.group(1)][side]) if f == rel}
        assert name in mine, f"{name} is not named by row {m.group(1)}"
        assert (rel, name) in named


def _recon():
    sys.path.insert(0, str(ROOT / "docs" / "architecture" / "registers"))
    try:
        import register_data
    finally:
        sys.path.remove(str(ROOT / "docs" / "architecture" / "registers"))
    return {r[0]: r for r in register_data.RECON}


@pytest.mark.parametrize("rid", ["RC-003", "RC-006", "RC-029", "RC-030", "RC-033", "RC-035", "RC-046"])
def test_d16_rows_are_corrected_in_place_with_the_lineage_item(rid):
    """Owner answer Q-5: correct in place, the reason noting 'corrected in CL-04b, lineage <item>'."""
    assert re.search(r"corrected in CL-04b, lineage C-01/V-03", _recon()[rid][7]), rid


@pytest.mark.parametrize("rid", ["RC-028", "RC-031", "RC-067"])
def test_exact_k_mod_values_are_recorded_as_owner_approved(rid):
    """Owner answer Q-6 ('Approve exact values'). The RECON Status column is the status of the *source* statement at
    intake (Appendix A legend), so the owner's approval is pinned in the Consequence column, not in OWNER_RECORD."""
    assert "APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md" in _recon()[rid][8], rid
