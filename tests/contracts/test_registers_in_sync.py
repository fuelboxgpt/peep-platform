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
    run = subprocess.run([sys.executable, str(tmp / "registers" / "build_registers.py")],
                         capture_output=True, text=True, cwd=tmp, check=False)
    assert run.returncode == 0, f"build_registers.py failed:\n{run.stderr}"
    return tmp


@pytest.mark.parametrize("name", ["T_governance.md", "Y_appendix_A.md"])
def test_generated_markdown_matches_register_data(regenerated, name):
    # byte for byte: the generator writes LF on every operating system (.gitattributes keeps *.md at LF)
    assert (regenerated / "src" / name).read_bytes() == (ARCH / "src" / name).read_bytes(), (
        f"src/{name} is out of date: run docs/architecture/registers/build_registers.py")


def test_csv_copies_match_register_data(regenerated):
    fresh = sorted(p.name for p in (regenerated / "registers" / "csv").glob("*.csv"))
    committed = sorted(p.name for p in (REG / "csv").glob("*.csv"))
    assert fresh == committed
    stale = [n for n in fresh
             if (regenerated / "registers" / "csv" / n).read_bytes() != (REG / "csv" / n).read_bytes()]
    assert not stale, f"CSV copies out of date: {stale}; run docs/architecture/registers/build_registers.py"


def _field(text, label):
    m = re.search(rf"^\| {re.escape(label)} \| (.*) \|$", text, re.MULTILINE)
    return m.group(1).strip() if m else None


# DR-nnn.md, and from ADR-089 on ADR-nnn-SLUG.md (one number space; the register ID is ADR-nnn without the slug).
ADR_FILES = sorted((ROOT / "docs" / "adr").glob("DR-*.md")) + sorted((ROOT / "docs" / "adr").glob("ADR-*.md"))
ADR_FILE_ID = re.compile(r"^((?:DR|ADR)-\d{3,})(?:-[A-Z0-9]+)*$")


@pytest.mark.parametrize("path", ADR_FILES, ids=[p.stem for p in ADR_FILES])
def test_adr_file_status_and_gate_match_the_register(path):
    m = ADR_FILE_ID.match(path.stem)
    assert m, f"{path.name}: not DR-nnn.md or ADR-nnn-SLUG.md (ADR-089 §2)"
    assert path.stem.startswith("DR-") or path.stem != m.group(1), f"{path.name}: an ADR file name carries a slug"
    row = _rows("ADR").get(m.group(1))
    assert row is not None, f"{path.stem} has an ADR file but no row in register_data.ADR"
    text = path.read_text(encoding="utf-8")
    status, gate = _field(text, "Status"), _field(text, "Closure gate")
    # The register may hold a shorter status than the ADR file (which can list items); it must not disagree.
    assert status is not None and gate is not None
    # Compare the gate codes (the text may add a note such as "(S1 exit)").
    def codes(g):
        return g.split(" ")[0], _gate_codes(g)

    assert codes(gate) == codes(row[7]), (
        f"{path.stem}: closure gate '{gate}' in the ADR file, '{row[7]}' in the register")
    assert _word(status) == _word(row[4]), (
        f"{path.stem}: status '{status}' in the ADR file, '{row[4]}' in the register")


DECISION_ID = re.compile(r"(?:DR|ADR)-\d{3,}")
# every list of register_data whose rows start with an ID (review r1 run 4 of PH-05-GOV)
REGISTER_TABLES = ["ADR", "OPEN", "RECON", "ASSUMPTIONS", "INTERFACES", "MODEL_VAL", "MODULES", "QUALITY", "RISKS",
                   "RTM", "VERIF"]


def _repeated(values):
    """The values that occur more than once, each once, in order of first repetition."""
    seen, twice = set(), []
    for v in values:
        if v in seen and v not in twice:
            twice.append(v)
        seen.add(v)
    return twice


def _decision_id_defects(ids):
    """What is wrong with a list of decision IDs as they stand in the register, one row after the other.

    ADR-089 §2: DR-nnn and ADR-nnn share one number space. Counted over the raw list, never over a dict keyed by
    ID, so that the same ID on two rows is seen (review r1 of PH-05-GOV, PR-PH-05-GOV-003, plants 17b and 18b).
    """
    ids = list(ids)
    malformed = [i for i in ids if not DECISION_ID.fullmatch(i)]
    numbers = [int(i.split("-")[1]) for i in ids if DECISION_ID.fullmatch(i)]
    return {"malformed": malformed, "duplicate_ids": _repeated(ids), "reused_numbers": _repeated(numbers)}


def test_adr_and_dr_share_one_number_space():
    """ADR-089 §2: an ADR-nnn never reuses the number of a DR-nnn (or of another ADR), nor an ID its own."""
    ids = _ids("ADR")
    assert _decision_id_defects(ids) == {"malformed": [], "duplicate_ids": [], "reused_numbers": []}
    assert "ADR-089" in ids and "DR-001" in ids


@pytest.mark.parametrize("table", REGISTER_TABLES)
def test_register_ids_are_unique(table):
    """No register list holds the same ID on two rows (a dict keyed by ID would hide the second row)."""
    ids = _ids(table)
    assert ids and all(isinstance(i, str) and i.strip() == i and i for i in ids), table
    assert _repeated(ids) == [], f"register_data.{table}: duplicate IDs {_repeated(ids)}"


@pytest.mark.parametrize("planted,defects", [
    # r1 plant 17b: row DR-001 relabelled DR-002 — the exact ID twice
    (["DR-002", "DR-002", "DR-003", "ADR-089"],
     {"malformed": [], "duplicate_ids": ["DR-002"], "reused_numbers": [2]}),
    # r1 plant 18b: row DR-001 relabelled ADR-089 — the exact ADR ID twice
    (["ADR-089", "DR-002", "DR-003", "ADR-089"],
     {"malformed": [], "duplicate_ids": ["ADR-089"], "reused_numbers": [89]}),
    # r1 plant 19b: row DR-001 relabelled ADR-002 — another type, the number of DR-002
    (["ADR-002", "DR-002", "DR-003", "ADR-089"],
     {"malformed": [], "duplicate_ids": [], "reused_numbers": [2]}),
    (["DR-001", "DR-01", "ADR-089-NAMING", "dr-004"],
     {"malformed": ["DR-01", "ADR-089-NAMING", "dr-004"], "duplicate_ids": [], "reused_numbers": []}),
    (["DR-001", "DR-002", "ADR-089", "ADR-1000"], {"malformed": [], "duplicate_ids": [], "reused_numbers": []}),
])
def test_the_number_space_check_sees_planted_duplicates(planted, defects):
    assert _decision_id_defects(planted) == defects


def test_a_duplicate_row_planted_in_the_register_fails_the_real_checks(monkeypatch):
    """r1 plants 17b and 18b through the real register: relabel the first row, then run the same checks."""
    data = _register_data()
    real = list(data.ADR)
    assert real[0][0] == "DR-001" and real[1][0] == "DR-002"
    for clone in ("DR-002", "ADR-089"):
        monkeypatch.setattr(data, "ADR", [(clone, *real[0][1:]), *real[1:]])
        assert len(_ids("ADR")) == len(real)
        assert _decision_id_defects(_ids("ADR"))["duplicate_ids"] == [clone]
        assert _repeated(_ids("ADR")) == [clone]
        with pytest.raises(AssertionError, match=f"duplicate IDs .*{clone}"):
            _rows("ADR")
    monkeypatch.setattr(data, "ADR", real)
    assert _decision_id_defects(_ids("ADR"))["duplicate_ids"] == [] and len(_rows("ADR")) == len(real)


def _word(status):
    """The leading status word (APPROVED, PROPOSED, ACCEPTED, OPEN …); 'Items 1–6: APPROVED' gives APPROVED."""
    m = re.match(r"(?:Items [^:]*: )?([A-Z][A-Z_]{2,})\b", status)
    assert m, f"status does not start with a status word: '{status}'"
    return m.group(1)


def _gate_codes(gate):
    return re.findall(r"\bG[A-F]\b(?!-)|\bS\d entry\b", gate)


def _register_data():
    sys.path.insert(0, str(REG))
    try:
        import register_data
    finally:
        sys.path.remove(str(REG))
    return register_data


def _ids(table):
    """The IDs of a register list as they stand, row by row (duplicates kept)."""
    return [r[0] for r in getattr(_register_data(), table)]


def _rows(table):
    ids = _ids(table)
    assert _repeated(ids) == [], f"register_data.{table}: duplicate IDs {_repeated(ids)}"
    return {r[0]: r for r in getattr(_register_data(), table)}


# The owner's record, pinned (DCP-001 §3–§6 and §10, owner message 2026-12-05; tasks/S1-CX/DECISIONS.md for OD-05).
# (table, ID, status column, gate column, expected status word, expected gate codes)
OWNER_RECORD = [
    ("OPEN", "D-1", 8, 7, "APPROVED", ["GA"]),         # GA-06
    ("OPEN", "D-2", 8, 7, "APPROVED", ["GC", "GA"]),   # GC-01; "Rev 3.0 planned GA" kept as history
    ("ADR", "DR-018", 4, 7, "APPROVED", ["GA"]),       # GA-06
    ("ADR", "DR-019", 4, 7, "APPROVED", ["GC", "GB"]), # GC-03; "Rev 3.0 planned GB" kept as history
    ("ADR", "DR-046", 4, 7, "APPROVED", ["GA", "GD"]), # §6: OD-01a GA; OD-01b, OD-01c GD
    ("OPEN", "OD-01", 8, 7, "SPLIT", ["GA", "GD", "GA"]),
    ("ADR", "DR-050", 4, 7, "APPROVED", ["GD"]),       # OD-01b, owner 2026-12-07 (tasks/GD-01/DECISIONS.md)
    ("OPEN", "OD-05", 8, 7, "PROPOSED", ["S5 entry", "GB"]),  # owner: defer to S5, stays PROPOSED
    ("OPEN", "OI-031", 8, 7, "CLOSED", ["GC"]),        # GC-02
    ("OPEN", "OI-032", 8, 7, "CLOSED", ["GC"]),        # GC-04
    ("OPEN", "OI-033", 8, 7, "CLOSED", ["GC"]),        # GC-03
    ("OPEN", "OI-034", 8, 7, "CLOSED", ["GC"]),        # GC-05
    ("OPEN", "OD-TEN-1", 8, 7, "APPROVED", []),        # owner card 2026-12-06: Docker Desktop (gate S0)
    ("OPEN", "OD-TEN-2", 8, 7, "APPROVED", []),        # owner card 2026-12-06: Windows user + optional passkey (gate S1)
    ("OPEN", "OD-12", 8, 7, "APPROVED", ["S2 entry"]),  # S2-entry card: PE designer
    ("OPEN", "OD-LIB-1", 8, 7, "OPEN", ["S5 entry", "S2 entry"]),  # deferred to library work
    ("OPEN", "OI-041", 8, 7, "OPEN", ["S2 entry"]),    # deferred to multi-user mode; "planned S2 entry" kept as history
    ("ADR", "DR-015", 4, 7, "APPROVED", ["S2 entry"]),  # approved at S2-METH start (2026-12-08); "planned S2 entry" kept as history
    ("ADR", "DR-035", 4, 7, "PROPOSED", ["S5 entry", "S2 entry"]),
    ("ADR", "DR-036", 4, 7, "PROPOSED", ["S5 entry", "S2 entry"]),
    ("ADR", "DR-051", 4, 7, "APPROVED", ["S2 entry"]),
]


@pytest.mark.parametrize("table,rid,scol,gcol,word,gates", OWNER_RECORD, ids=[r[1] for r in OWNER_RECORD])
def test_register_rows_match_the_owner_record(table, rid, scol, gcol, word, gates):
    row = _rows(table)[rid]
    assert _word(row[scol]) == word, f"{rid}: status '{row[scol]}', owner record says {word}"
    assert _gate_codes(row[gcol]) == gates, f"{rid}: gate '{row[gcol]}', owner record says {gates}"


def test_od01c_is_at_gate_gd():
    """DCP-001 §6: OD-01c (comparison plan) has gate GD, only OD-01a has GA."""
    for table, rid, col in [("ADR", "DR-046", 7), ("OPEN", "OD-01", 7)]:
        gate = _rows(table)[rid][col]
        assert re.search(r"GA \(OD-01a\); GD \(OD-01b, OD-01c\)", gate), f"{rid}: '{gate}'"


# The chosen option, pinned by text (S2-entry review PR-S2E-010: a status word alone would pass "APPROVED … Podman").
OWNER_CHOICES = [
    ("OPEN", "OD-TEN-1", 8, "Docker Desktop"),
    ("OPEN", "OD-TEN-2", 8, "Windows user binding plus optional passkey"),
    ("OPEN", "OD-TEN-2", 8, "install key in the Windows profile plus launcher one-time link"),
    ("OPEN", "OD-12", 8, "PE designer"),
    ("OPEN", "OD-LIB-1", 8, "DEFERRED to reuse library work"),
    ("OPEN", "OI-041", 8, "DEFERRED to multi-user mode"),
    ("ADR", "DR-015", 4, "DEFERRED to the first method package task S2-METH"),
    ("ADR", "DR-036", 4, "DEFERRED to reuse library work"),
    ("ADR", "DR-051", 2, "TypeScript + React"),
    ("ADR", "DR-051", 2, "REST routes exactly as N.2 incl. colon action routes"),
    ("ADR", "DR-051", 2, "optional passkey built in UI-01, off by default"),
    ("ADR", "DR-051", 2, "install key saved in the Windows profile"),
    ("ADR", "DR-035", 4, "DEFERRED to reuse library work"),
    ("OPEN", "OI-041", 7, "Multi-user mode"),
    ("ADR", "DR-015", 7, "S2-METH start"),
    ("RECON", "RC-062", 8, "OD-TEN-1 Docker Desktop and OD-TEN-2 Windows user binding plus optional passkey APPROVED"),
    ("RECON", "RC-080", 8, "TypeScript + React APPROVED"),
    ("RECON", "RC-081", 8, "OIDC applies to the OIDC mode only"),
    ("RECON", "RC-031", 8, "APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md, Q-6)"),  # CL-04b Q-6
    ("RECON", "RC-063", 8, "Corrected mapping APPROVED (owner, 2026-12-06, tasks/CL-04b/DECISIONS.md, OQ-4"),  # CL-04b
    ("RECON", "RC-069", 8, "DR-002 decision and status unchanged (APPROVED)"),  # CL-04b OQ-3
    ("ADR", "DR-050", 2, "PEEP's own evaluator"),                       # GD-01 decision 1, 2026-12-07
    ("OPEN", "OD-01", 8, "OD-01b APPROVED (owner, 2026-12-07"),
    ("OPEN", "OD-01", 8, "PEEP's own evaluator"),
    ("RECON", "RC-071", 8, "Yes, my rule replaces them"),              # GD-01 decision 2, 2026-12-07
]


@pytest.mark.parametrize("table,rid,col,text", OWNER_CHOICES, ids=[f"{r[1]}:{r[3][:20]}" for r in OWNER_CHOICES])
def test_register_rows_state_the_owner_choice(table, rid, col, text):
    row = _rows(table).get(rid)
    assert row is not None, f"{rid} missing from register_data.{table}"
    assert text in row[col], f"{rid}: '{row[col]}' does not state the owner's choice '{text}'"
