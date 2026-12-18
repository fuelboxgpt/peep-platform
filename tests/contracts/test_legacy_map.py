"""LEGACY_MAP (ADR-089 section 3): new IDs match their pattern, legacy IDs exist, no ID is mapped twice."""

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REG = ROOT / "docs" / "architecture" / "registers"

PATTERNS = {
    "phase": r"PH-\d{2}(-[A-Z]+)?",
    "work_package": r"WP-\d{2}-\d{3}-[A-Z]+",
    "ops_task": r"OPS-\d{3}-[A-Z]+",
    "plan_task": r"S[5-9]-[A-Z]+",  # PLAN-S5-S9 task names kept as IDs (owner A-74, A-80, 2026-12-18)
}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _legacy_map():
    sys.path.insert(0, str(REG))
    try:
        return _load(REG / "register_data.py", "register_data_legacy_test").LEGACY_MAP
    finally:
        sys.path.remove(str(REG))


def test_rows_have_four_fields_and_known_kind():
    for row in _legacy_map():
        assert len(row) == 4 and all(isinstance(x, str) and x for x in row), row
        assert row[2] in PATTERNS, row


def test_new_ids_match_their_pattern():
    for legacy, new, kind, _ in _legacy_map():
        assert re.fullmatch(PATTERNS[kind], new), (legacy, new)


def test_no_id_is_mapped_twice():
    rows = _legacy_map()
    assert len({r[0] for r in rows}) == len(rows)
    assert len({r[1] for r in rows}) == len(rows)


def test_every_legacy_id_exists():
    phases = {p[0] for p in _load(ROOT / "tools" / "dashboard" / "status.py", "status_legacy_test").PHASES}
    for legacy, new, kind, _ in _legacy_map():
        if kind == "phase":
            assert legacy in phases, legacy
        elif kind == "plan_task":
            assert legacy == new and (ROOT / "tasks" / "PLAN-S5-S9" / "briefs" / f"{legacy}.md").is_file(), legacy
        elif kind == "ops_task":
            assert (ROOT / "tasks" / legacy).is_dir(), legacy  # earlier folder names stay (ADR-093)
        else:
            assert re.fullmatch(r"WT-\d", legacy), legacy
            if new == "WP-05-002-STANDARDS":
                assert (ROOT / "tasks" / new).is_dir()
