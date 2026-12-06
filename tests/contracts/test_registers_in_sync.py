"""The decision registers cannot drift from their single source (S1-CX, Codex CX-S1-D-001/002).

`docs/architecture/registers/register_data.py` is the one place where decisions are recorded (CLAUDE.md). Part T,
Appendix A and the CSV copies are generated from it, and each `docs/adr/DR-nnn.md` repeats its row's status and
closure gate. These tests fail when a generated file was not regenerated or an ADR file disagrees with its row.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / "docs" / "architecture"
REG = ARCH / "registers"


@pytest.fixture(scope="module")
def regenerated(tmp_path_factory):
    """Run the real generator on a copy of the registers folder and return the copy's root."""
    tmp = tmp_path_factory.mktemp("arch")
    shutil.copytree(REG, tmp / "registers", ignore=shutil.ignore_patterns("__pycache__"))
    (tmp / "src").mkdir()
    subprocess.run([sys.executable, str(tmp / "registers" / "build_registers.py")], check=True,
                   capture_output=True, cwd=tmp)
    return tmp


@pytest.mark.parametrize("name", ["T_governance.md", "Y_appendix_A.md"])
def test_generated_markdown_matches_register_data(regenerated, name):
    assert (regenerated / "src" / name).read_bytes() == (ARCH / "src" / name).read_bytes(), (
        f"src/{name} is out of date: run docs/architecture/registers/build_registers.py")


def test_csv_copies_match_register_data(regenerated):
    fresh = sorted(p.name for p in (regenerated / "registers" / "csv").glob("*.csv"))
    committed = sorted(p.name for p in (REG / "csv").glob("*.csv"))
    assert fresh == committed
    stale = [n for n in fresh
             if (regenerated / "registers" / "csv" / n).read_bytes() != (REG / "csv" / n).read_bytes()]
    assert not stale, f"CSV copies out of date: {stale}; run docs/architecture/registers/build_registers.py"


def _adr_rows():
    sys.path.insert(0, str(REG))
    try:
        import register_data
    finally:
        sys.path.remove(str(REG))
    # ADR columns: ID, title, decision, alternatives, status, owner, source, closure gate
    return {r[0]: r for r in register_data.ADR}


def _field(text, label):
    m = re.search(rf"^\| {re.escape(label)} \| (.*) \|$", text, re.MULTILINE)
    return m.group(1).strip() if m else None


ADR_FILES = sorted((ROOT / "docs" / "adr").glob("DR-*.md"))


@pytest.mark.parametrize("path", ADR_FILES, ids=[p.stem for p in ADR_FILES])
def test_adr_file_status_and_gate_match_the_register(path):
    row = _adr_rows().get(path.stem)
    assert row is not None, f"{path.stem} has an ADR file but no row in register_data.ADR"
    text = path.read_text(encoding="utf-8")
    status, gate = _field(text, "Status"), _field(text, "Closure gate")
    # The register may hold a shorter status than the ADR file (which can list items); it must not disagree.
    assert status is not None and gate is not None
    # Compare the gate codes (the text may add a note such as "(S1 exit)").
    def codes(g):
        return g.split(" ")[0], re.findall(r"\bG[A-F]\b", g)

    assert codes(gate) == codes(row[7]), (
        f"{path.stem}: closure gate '{gate}' in the ADR file, '{row[7]}' in the register")
    assert status.split(" ")[0].rstrip(":") in row[4] or row[4].split(" ")[0] in status, (
        f"{path.stem}: status '{status}' in the ADR file, '{row[4]}' in the register")
