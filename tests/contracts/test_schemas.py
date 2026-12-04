"""Every schema is valid 2020-12, every $ref resolves, and every example behaves."""

from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from .conftest import CONTRACTS, SCHEMAS, all_schema_files, load

BASE = "https://peep.local/contracts/schemas/"
EXAMPLES = CONTRACTS / "fixtures" / "examples"


def schema_uri(example_dir: str) -> str:
    """Map an example folder name to the schema it exercises."""
    if example_dir.startswith("ids."):
        return BASE + "common/ids.schema.json#/$defs/" + example_dir.split(".", 1)[1]
    if example_dir.startswith("events."):
        return BASE + "events/" + example_dir.split(".", 1)[1] + ".schema.json"
    for sub in ("common", "domain"):
        if (SCHEMAS / sub / f"{example_dir}.schema.json").exists():
            return BASE + f"{sub}/{example_dir}.schema.json"
    raise AssertionError(f"no schema for example folder {example_dir}")


def validator(registry, uri: str) -> Draft202012Validator:
    return Draft202012Validator({"$ref": uri}, registry=registry, format_checker=FormatChecker())


NEW_SCHEMAS = [f for f in all_schema_files() if load(f)["$id"].startswith(BASE)]


@pytest.mark.parametrize("path", all_schema_files(), ids=lambda p: str(p.relative_to(SCHEMAS)))
def test_schema_is_valid_2020_12(path: Path):
    Draft202012Validator.check_schema(load(path))


@pytest.mark.parametrize("path", NEW_SCHEMAS, ids=lambda p: str(p.relative_to(SCHEMAS)))
def test_id_matches_file_location(path: Path):
    assert load(path)["$id"] == BASE + str(path.relative_to(SCHEMAS)).replace("\\", "/")


def _cases(kind: str):
    out = []
    for d in sorted(EXAMPLES.iterdir()):
        for f in sorted((d / kind).glob("*.json")) if (d / kind).exists() else []:
            out.append(pytest.param(d.name, f, id=f"{d.name}/{f.stem}"))
    return out


@pytest.mark.parametrize("folder,path", _cases("valid"))
def test_valid_examples_pass(registry, folder, path):
    errors = list(validator(registry, schema_uri(folder)).iter_errors(load(path)))
    assert not errors, [e.message for e in errors]


@pytest.mark.parametrize("folder,path", _cases("invalid"))
def test_invalid_examples_fail_for_a_stated_reason(registry, folder, path):
    assert path.with_suffix(".why.txt").exists(), "every invalid example states why it is invalid"
    assert not validator(registry, schema_uri(folder)).is_valid(load(path))


def test_every_new_schema_has_valid_and_invalid_examples():
    covered = {}
    for d in EXAMPLES.iterdir():
        uri = schema_uri(d.name).split("#")[0]
        kinds = covered.setdefault(uri, set())
        for k in ("valid", "invalid"):
            if (d / k).exists() and any((d / k).glob("*.json")):
                kinds.add(k)
    for f in NEW_SCHEMAS:
        uri = load(f)["$id"]
        assert covered.get(uri) == {"valid", "invalid"}, f"{f.name} needs valid and invalid examples"


def test_all_refs_resolve(registry):
    """Walk every $ref in the new schemas and resolve it through the registry."""
    def refs(node, out):
        if isinstance(node, dict):
            if "$ref" in node:
                out.append(node["$ref"])
            for v in node.values():
                refs(v, out)
        elif isinstance(node, list):
            for v in node:
                refs(v, out)
        return out

    for f in NEW_SCHEMAS:
        doc = load(f)
        resolver = registry.resolver(base_uri=doc["$id"])
        for ref in refs(doc, []):
            resolver.lookup(ref)  # raises if unresolvable
