"""S4-FIX (DR-086, PROPOSED), owner answers Q6 (a) and Q7 (a) of 2026-12-14 21:01 IST: no topology key string
(``vsi2l``, ``npc3l``, ``ttype3l``) in the platform code under ``src/``, outside the frozen method kernels in
``src/peep/analysis/methods/kernels/`` (frozen files allowed by S4-NP Q5; exit criterion 3 as Q7 words it). The platform
reads topology knowledge from packages; a topology name in the code is knowledge in the wrong place (SG-7). No database.

Generated install metadata (``*.egg-info``, written by ``pip install -e``, ignored by git) and byte-code caches are not
source and are not scanned.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
KERNELS = SRC / "peep" / "analysis" / "methods" / "kernels"
BANNED = re.compile(r"vsi2l|npc3l|ttype3l")


def _sources() -> list[Path]:
    out = []
    for p in sorted(SRC.rglob("*")):
        if not p.is_file() or KERNELS in p.parents or "__pycache__" in p.parts:
            continue
        if any(part.endswith(".egg-info") for part in p.relative_to(SRC).parts):
            continue
        out.append(p)
    return out


def test_no_topology_key_string_in_src_outside_the_frozen_kernels():
    hits = [f"{p.relative_to(ROOT)}:{n}: {line.strip()}"
            for p in _sources() for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
            if BANNED.search(line)]
    assert hits == [], "\n".join(hits)


def test_the_scan_sees_the_platform_code_and_the_kernels_hold_the_allowed_names():
    """The scan is not vacuous: it reads the modules that held the strings before S4-FIX, and the frozen NPC kernels it
    leaves out do carry ``npc3l`` (S4-NP Q5: they cannot be edited)."""
    scanned = {p.relative_to(SRC).as_posix() for p in _sources()}
    assert {"peep/components/selection.py", "peep/shared/ids.py", "peep/design_model/catalogue.py",
            "peep/analysis/allocations.py"} <= scanned
    assert any(BANNED.search(p.name) for p in KERNELS.glob("*.py"))
