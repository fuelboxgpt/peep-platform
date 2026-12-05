"""Every error or finding code the code base can emit is in the catalogue (sweep added in CL-11c)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOGUE = {c["code"] for c in json.loads((ROOT / "contracts/errors/error_codes.json").read_text())["codes"]}
PATTERNS = [re.compile(r'PortError\(\s*"([A-Z][A-Z0-9_]+)"'), re.compile(r"raise_code\('([A-Z][A-Z0-9_]+)'"),
            re.compile(r'Finding\(\s*"([A-Z][A-Z0-9_-]+)"'), re.compile(r'_Err\(\s*"([A-Z][A-Z0-9_]+)"')]


def emitted() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    files = list((ROOT / "src").rglob("*.py")) + list((ROOT / "migrations" / "sql").glob("*.sql"))
    for f in files:
        text = f.read_text(encoding="utf-8")
        for p in PATTERNS:
            for code in p.findall(text):
                out.setdefault(code, set()).add(str(f.relative_to(ROOT)))
    return out


def test_every_emitted_code_is_catalogued():
    missing = {c: sorted(f) for c, f in emitted().items() if c not in CATALOGUE}
    assert not missing, missing
