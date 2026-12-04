import json
from pathlib import Path

import pytest
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"
SCHEMAS = CONTRACTS / "schemas"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def all_schema_files():
    return sorted(SCHEMAS.rglob("*.schema.json"))


@pytest.fixture(scope="session")
def registry() -> Registry:
    resources = []
    for f in all_schema_files():
        doc = load(f)
        resources.append((doc["$id"], Resource.from_contents(doc)))
    return Registry().with_resources(resources)
