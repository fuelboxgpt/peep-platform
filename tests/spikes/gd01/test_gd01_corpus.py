"""GD-01 corpus checks (packet AC 1–3): sources, labels, schema validity, counts against the K3 fixture, hashes."""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[3]
CORPUS = ROOT / "spikes" / "gd01" / "corpus"
SCHEMAS = ROOT / "contracts" / "schemas"
K3 = json.loads((ROOT / "contracts" / "fixtures" / "k3_truth_table.json").read_text(encoding="utf-8"))
GROUPS = sorted((CORPUS / "cases").glob("*.json"))
CASES = [c for g in GROUPS for c in json.loads(g.read_text(encoding="utf-8"))["cases"]]
BY_ID = {c["id"]: c for c in CASES}


def _registry():
    res = []
    for f in sorted(SCHEMAS.rglob("*.schema.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        res.append((doc["$id"], Resource.from_contents(doc)))
    return Registry().with_resources(res)


REG = _registry()


def _validator(name):
    schema = json.loads((SCHEMAS / "domain" / name).read_text(encoding="utf-8"))
    return Draft202012Validator(schema, registry=REG)


AST = _validator("expression_ast.schema.json")
CONS = _validator("constraint_definition.schema.json")


def test_ids_unique_and_every_case_cites_a_source_and_label():
    assert len(BY_ID) == len(CASES)
    for c in CASES:
        assert c["source"].strip(), c["id"]
        assert c["label"] in {"SRC", "DERIVED", "FIXTURE"}, c["id"]
        assert c["kind"] in {"expr", "typecheck", "constraint"}, c["id"]
        assert "expect" in c


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_case_validates_against_the_contract_schemas_unless_marked_invalid_input(case):
    if case["kind"] == "constraint":
        errors = list(CONS.iter_errors(case["constraint"]))
    else:
        errors = list(AST.iter_errors(case["ast"]))
    if case.get("invalid_input"):
        assert errors, f"{case['id']} is marked invalid_input but validates"
    else:
        assert not errors, f"{case['id']}: {errors[0].message if errors else ''}"


def test_k3_cases_equal_the_contract_fixture():
    """AC 2: all 4 NOT and 48 binary rows; the S1 §4.8 transcription equals contracts/fixtures/k3_truth_table.json."""
    nots = [c for c in CASES if c["id"].startswith("K3-NOT-")]
    assert len(nots) == len(K3["not"]) == 4
    for a, expect in K3["not"].items():
        assert BY_ID[f"K3-NOT-{a}"]["expect"] == {"truth": expect}
    binary = [c for c in CASES if c["id"].startswith("K3-BIN-")]
    assert len(binary) == 3 * len(K3["binary"]) == 48
    for row in K3["binary"]:
        for op in ("and", "or", "implies"):
            assert BY_ID[f"K3-BIN-{op}-{row['a']}{row['b']}"]["expect"] == {"truth": row[op]}


def test_quantifier_and_result_mapping_rows_of_the_fixture_are_covered():
    q = K3["quantifiers"]
    assert BY_ID["QF-forall-empty"]["expect"]["truth"] == q["forall_empty_known"]
    assert BY_ID["QF-exists-empty"]["expect"]["truth"] == q["exists_empty_known"]
    assert BY_ID["QF-forall-undetermined"]["expect"]["truth"] == q["membership_undetermined"]
    assert BY_ID["QF-count-undefined-role"]["expect"]["truth"] == q["count_over_undefined_role"]
    rm = K3["result_mapping"]
    cover = {"applicability_F": ("TC-05-V5", "NOT_APPLICABLE"),
             "applicability_U_on_unknown_BLOCK": ("RM-appl-U-block", "UNKNOWN"),
             "applicability_U_on_unknown_ACTIVATE": ("TC-10-V3", None),
             "expression_T": ("TC-05-V1", "PASS"), "expression_F": ("TC-05-V2", "FAIL"),
             "expression_U": ("TC-05-V3", "UNKNOWN"), "expression_E": ("TC-05-V4", "ERROR"),
             "margin_zero": ("TC-03-V1b", "PASS")}
    assert set(cover) == set(rm)
    for key, (cid, state) in cover.items():
        if state is not None:
            assert rm[key] == state and BY_ID[cid]["expect"]["state"] == state
    assert BY_ID["TC-10-V3"]["constraint"]["on_unknown"] == "ACTIVATE"
    assert BY_ID["TC-03-V1b"]["expect"]["margin"] == 0


def test_tc_vectors_follow_cp_26_as_amended_by_s1_48():
    """AC 3: 12 TCs x V1-V6 (72) + V7 for TC-01,02,03,04,05,08,11,12 (8) + 14 interlocks = 94."""
    for n in range(1, 13):
        for v in range(1, 7):
            assert f"TC-{n:02d}-V{v}" in BY_ID
    v7 = sorted(c["id"] for c in CASES if c["id"].endswith("-V7") and c["id"].startswith("TC-"))
    assert v7 == [f"TC-{n:02d}-V7" for n in (1, 2, 3, 4, 5, 8, 11, 12)]
    assert len([c for c in CASES if c["id"].startswith("IL-")]) == 14
    tc05 = {BY_ID[f"TC-05-V{v}"]["expect"]["state"] for v in range(1, 6)}
    assert tc05 == {"PASS", "FAIL", "UNKNOWN", "ERROR", "NOT_APPLICABLE"}
    for n in range(1, 13):
        assert BY_ID[f"TC-{n:02d}-V6"]["expect"]["state"] == "REJECTED"


def test_fixture_structures_are_labelled_fixture():
    fx = json.loads((CORPUS / "fixtures.json").read_text(encoding="utf-8"))
    for name, f in fx.items():
        assert f["label"].startswith("FIXTURE"), name
    for c in CASES:
        if "structure" in c:
            assert c["structure"] in fx, c["id"]


def test_sha256sums_match_and_the_generator_is_reproducible(tmp_path):
    for line in (CORPUS / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, rel = line.split("  ")
        assert hashlib.sha256((CORPUS / rel).read_bytes()).hexdigest() == digest, rel
    shutil.copy(CORPUS / "build_corpus.py", tmp_path / "build_corpus.py")
    run = subprocess.run([sys.executable, "-I", str(tmp_path / "build_corpus.py")], capture_output=True, text=True,
                         check=False)
    assert run.returncode == 0, run.stderr
    assert (tmp_path / "SHA256SUMS").read_bytes() == (CORPUS / "SHA256SUMS").read_bytes()


def test_oracle_imports_nothing_from_peep_or_the_candidates():
    """S1 §4.8 oracle independence: no PEEP code, no candidate, no unit library."""
    src = (CORPUS / "build_corpus.py").read_text(encoding="utf-8")
    for banned in ("import peep", "from peep", "spikes.gd01.engine", "spikes.gd01.common", "spikes.gd01.harness",
                   "from .", "pint", "celpy", "import cel"):
        assert banned not in src, banned
