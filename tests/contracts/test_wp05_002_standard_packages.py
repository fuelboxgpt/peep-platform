"""WP-05-002-STANDARDS (PH-05 WT-2): the shipped standard packages against the locked schema and the stage plan's done-when rules.

No database. The package content is not FIXTURE: ``aspice`` identifiers are copied from the published PAM 4.1,
``iso26262`` clause identifiers from the public Contents pages, and the FMEDA targets are the owner's values
(OWNER_STATED). These tests check shape and provenance, never a clause value against the standard.
"""

import copy
import re
import uuid

import pytest

from peep.knowledge import standards
from peep.knowledge.loader import load_file
from peep.shared.canonical import sha256_hex
from peep.shared.errors import PortError

from .conftest import CONTRACTS

FILES = {"iso26262": "iso26262.v2018.json", "aspice": "aspice.v4_1.json"}
EXAMPLES = CONTRACTS / "fixtures" / "examples" / "standard_package"


@pytest.fixture(scope="module")
def packages():
    return {k: load_file(standards.STANDARDS_DIR / f) for k, f in FILES.items()}


# FND-005 (REV-WP-05-002-STANDARDS-R1): the content of the shipped files is pinned. A changed clause title, clause
# reference or source_ref changes the hash and fails here; the change then needs a deliberate update of this table
# AND a new package version (a published version is immutable, PACKAGE_IMMUTABLE). Not a check against the standard.
SHIPPED_CONTENT_HASH = {
    "aspice": "b99fa3e8712d89c5eafcca1b24f6566c1c5cbba1698f2cf0da62fb17d0fcf15c",
    "iso26262": "edcb6537945854210135395eae4a299cd56b20d58321be7ebd7999273ca3b2a5",
}


@pytest.mark.parametrize("package_id", sorted(FILES))
def test_standard_shipped_package_content_is_pinned(packages, package_id):
    pkg = packages[package_id]
    assert pkg["version"] == "1.0.0", "the pinned hashes belong to version 1.0.0: a content change needs a new version"
    assert sha256_hex(pkg) == SHIPPED_CONTENT_HASH[package_id]


def test_standard_package_files_are_copied_into_the_docker_image():
    """FND-007: without this line an installed image finds no standard files and GET /standards stays empty."""
    root = standards.STANDARDS_DIR.parents[1]
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY packages/standards ./packages/standards" in dockerfile.splitlines()
    # FND-012: the build context must contain the folder, or `docker build` fails ("not found"). .dockerignore rules:
    # the last matching line wins; `packages/*` excludes, `!packages/standards` re-includes.
    verdict = None
    for line in (root / ".dockerignore").read_text(encoding="utf-8").splitlines():
        if line.strip() in ("packages", "packages/", "packages/*", "packages/standards"):
            verdict = "excluded"
        elif line.strip() == "!packages/standards":
            verdict = "included"
    assert verdict in (None, "included"), "packages/standards is excluded from the Docker build context"


def test_standard_publishing_from_an_empty_or_missing_directory_is_an_error(tmp_path):
    """FND-006: no package files is PACKAGE_SCHEMA_INVALID, never a silent success. The check comes before any
    database access, so no connection is needed."""
    for directory in (tmp_path, tmp_path / "missing"):
        with pytest.raises(PortError) as e:
            standards.publish_shipped_standards(None, tenant_id=uuid.uuid4(), publisher=uuid.uuid4(),
                                                directory=directory)
        assert e.value.code == "PACKAGE_SCHEMA_INVALID"


def test_standard_directory_holds_exactly_the_two_packages():
    assert [f.name for f in standards.shipped_files()] == sorted(FILES.values())


@pytest.mark.parametrize("package_id", sorted(FILES))
def test_standard_package_is_schema_valid_and_consistent(packages, package_id):
    pkg = packages[package_id]
    assert standards.problems(pkg) == []
    assert (pkg["package"], pkg["package_type"]) == (package_id, "STANDARD")
    assert re.fullmatch(r"[0-9a-f]{64}", sha256_hex(pkg))            # canonical JSON: hashable for the lockfile pin


@pytest.mark.parametrize("package_id", sorted(FILES))
def test_standard_package_rows_all_carry_a_source_and_no_fixture_content(packages, package_id):
    pkg = packages[package_id]
    rows = pkg["clauses"] + pkg["work_products"] + pkg["tailoring"] + pkg["fmeda_targets"]
    assert rows and all(r["source_ref"].strip() for r in rows)
    assert not any("FIXTURE" in r["source_ref"] for r in rows)
    assert pkg["licence_note"]


def test_standard_iso26262_covers_parts_2_to_6_8_and_9_only(packages):
    parts = {c["clause_id"].split(":")[0] for c in packages["iso26262"]["clauses"]}
    assert parts == {"2", "3", "4", "5", "6", "8", "9"}
    assert all(re.fullmatch(r"[2345689]:\d+(\.\d+){0,2}", c["clause_id"]) for c in packages["iso26262"]["clauses"])
    groups = {c["clause_id"].split(":")[0]: c.get("process_group") for c in packages["iso26262"]["clauses"]}
    assert groups == {"2": None, "3": None, "4": "SYS", "5": "HWE", "6": "SWE", "8": None, "9": None}


def test_standard_iso26262_fmeda_targets_are_the_owner_stated_values(packages):
    """The owner's values (OWNER-ANSWERS-R1 A-07, 2026-12-16); OWNER_STATED until checked against the licensed ISO 26262-5 text."""
    got = {f["asil"]: (f["spfm_min_pct"], f["lfm_min_pct"], f["pmhf_max_fit"], f["verification"])
           for f in packages["iso26262"]["fmeda_targets"]}
    assert got == {"ASIL_B": (90, 60, 100, "OWNER_STATED"), "ASIL_C": (97, 80, 100, "OWNER_STATED"),
                   "ASIL_D": (99, 90, 10, "OWNER_STATED")}


def test_standard_iso26262_states_nothing_it_has_no_source_for(packages):
    """Owner decision 2026-12-16 (sourced content only): no work product and no tailoring row until the licensed text
    is available; nothing claims CHECKED_AGAINST_TEXT; no SEooC column anywhere."""
    pkg = packages["iso26262"]
    assert pkg["work_products"] == [] and pkg["tailoring"] == []
    assert all(f["verification"] == "OWNER_STATED" for f in pkg["fmeda_targets"])
    assert not any("SEooC" in t["by_level"] for t in pkg["tailoring"])


def test_standard_aspice_covers_the_named_processes_and_capability_levels(packages):
    pkg = packages["aspice"]
    ids = [c["clause_id"] for c in pkg["clauses"]]
    processes = [i for i in ids if re.fullmatch(r"[A-Z]{3}\.\d+", i)]
    assert processes == ([f"SYS.{n}" for n in range(1, 6)] + [f"HWE.{n}" for n in range(1, 5)]
                         + [f"SWE.{n}" for n in range(1, 7)] + ["SUP.1", "SUP.8", "SUP.9", "SUP.10", "MAN.3"])
    for p in processes:                                             # every process has base practices BP1..BPn, no gap
        bps = [int(i.rsplit("BP", 1)[1]) for i in ids if i.startswith(p + ".BP")]
        assert bps and bps == list(range(1, len(bps) + 1)), p
        assert any(p in w["clause_refs"] for w in pkg["work_products"]), p
    assert [i for i in ids if i.startswith("CL")] == ["CL1", "CL2", "CL3"]
    assert [i for i in ids if i.startswith("PA")] == ["PA1.1", "PA2.1", "PA2.2", "PA3.1", "PA3.2"]
    assert all(any(g.startswith("GP" + pa[2:] + ".") for g in ids) for pa in ids if pa.startswith("PA"))
    assert pkg["edition"] == "4.1" and pkg["tailoring"] == [] and pkg["fmeda_targets"] == []
    groups = {c["clause_id"].split(".")[0]: c.get("process_group") for c in pkg["clauses"] if "." in c["clause_id"][:4]}
    assert (groups["SYS"], groups["HWE"], groups["SWE"], groups["SUP"], groups["MAN"]) == ("SYS", "HWE", "SWE", None, None)


def test_standard_loader_accepts_the_contract_example_and_refuses_the_invalid_ones():
    assert standards.problems(load_file(EXAMPLES / "valid" / "fixture_minimal.json")) == []
    for f in sorted((EXAMPLES / "invalid").glob("*.json")):
        assert standards.problems(load_file(f)), f.name


@pytest.mark.parametrize("change, where", [
    (lambda p: p["clauses"].append(copy.deepcopy(p["clauses"][0])), "$.clauses[1].clause_id"),
    (lambda p: p["work_products"][0]["clause_refs"].append("NO-SUCH"), "$.work_products[0].clause_refs[1]"),
    (lambda p: p["work_products"].append(copy.deepcopy(p["work_products"][0])), "$.work_products[1].work_product_id"),
    (lambda p: p["tailoring"][0].update(clause_id="NO-SUCH"), "$.tailoring[0].clause_id"),
    (lambda p: p["tailoring"].append(copy.deepcopy(p["tailoring"][0])), "$.tailoring[1]"),
    (lambda p: p["fmeda_targets"].extend(2 * [{"asil": "ASIL_D", "source_ref": "FIXTURE",
                                              "verification": "OWNER_STATED"}]), "$.fmeda_targets[1].asil"),
    (lambda p: (p.update(package="aspice"), p["fmeda_targets"].append(
        {"asil": "ASIL_D", "source_ref": "FIXTURE", "verification": "OWNER_STATED"})), "$.fmeda_targets"),
])
def test_standard_loader_refuses_what_the_schema_cannot_say(change, where):
    """FIXTURE package (the contract example) with one inconsistency each; the schema alone accepts all of them."""
    pkg = load_file(EXAMPLES / "valid" / "fixture_minimal.json")
    change(pkg)
    assert standards.schema_errors(pkg) == []
    assert where in [w for w, _ in standards.problems(pkg)]
