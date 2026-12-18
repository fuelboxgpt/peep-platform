"""S7-CAT: the two MCU catalogue package files and the toolchain document (MM-04.09, MM-10.01, MM-10.09; ADR-114).

Shared tests of the brief's known bug types KB-1 (a value without provenance), KB-4 (capability JSON not validated)
and KB-5 (hash depends on key order), and the checks of the loader's semantic rules. No database. All content is FIXTURE.
"""

import copy
import json
from pathlib import Path

import pytest

from peep.firmware import toolchain
from peep.knowledge import mcu_catalogue as M
from peep.knowledge.loader import load_file

ROOT = Path(__file__).resolve().parents[2]
FILES = sorted((ROOT / "packages" / "mcu").glob("mcu.*.json"))
FAMILIES = {"mcu.st_stm32g4", "mcu.ti_c2000_f28003x"}                      # owner answer A-73 (card D-1)

#: The list-valued members whose items are rows with their own provenance (J.2 entities).
ROW_LISTS = ("devices", "package_options", "pins", "functions", "silicon_revisions", "errata", "peripherals", "memory",
             "interconnect", "safety_features", "sources", "plls", "domains")


def rows(node, path="$"):
    """Every (path, row) of the row lists of a package, depth first."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ROW_LISTS and isinstance(v, list):
                for i, r in enumerate(v):
                    if isinstance(r, dict):                  # clock domains also list peripheral keys (text)
                        yield f"{path}.{k}[{i}]", r
            yield from rows(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from rows(v, f"{path}[{i}]")


def facts(node, path="$"):
    """Every (path, fact) — a dict with a ``value`` or ``unknown`` key — of a package."""
    if isinstance(node, dict):
        if "value" in node or "unknown" in node:
            yield path, node
        else:
            for k, v in node.items():
                yield from facts(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from facts(v, f"{path}[{i}]")


def valid_prov(p) -> bool:
    return isinstance(p, dict) and (p.get("label") == "FIXTURE" or
                                    {"document", "revision", "section"} <= set(p.get("source", {})))


def pkg(i=0):
    return copy.deepcopy(load_file(FILES[i]))


def test_shipped_files_are_the_two_owner_families():
    assert {load_file(f)["package"] for f in FILES} == FAMILIES
    for f in FILES:
        doc = load_file(f)
        assert M.problems(doc) == [], f.name
        assert "FIXTURE" in doc["label"]                       # the package list flags it (shipped.is_fixture)


def test_every_fact_has_source_or_fixture_label():
    """KB-1: each fact and each row has a source reference or the FIXTURE label."""
    for f in FILES:
        doc = load_file(f)
        n_rows = n_facts = 0
        for path, r in rows(doc):
            n_rows += 1
            assert valid_prov(r.get("prov")), (f.name, path)
        for path, fact in facts(doc):
            n_facts += 1
            assert "unknown" in fact or valid_prov(fact.get("prov")), (f.name, path)
        assert n_rows > 20 and n_facts > 10, (f.name, n_rows, n_facts)       # the walk saw the content


def test_a_fact_or_row_without_provenance_is_refused_everywhere():
    """KB-1, negative side: removing the provenance of any one fact or row of a package makes the loader refuse it."""
    base = pkg()
    targets = [p for p, _ in rows(base)] + [p for p, f in facts(base) if "prov" in f]
    assert len(targets) > 30
    for path in targets:
        doc = copy.deepcopy(base)
        node = doc
        for part in path.removeprefix("$.").replace("]", "").replace("[", ".").split("."):
            node = node[int(part)] if part.isdigit() else node[part]
        del node["prov"]
        assert M.problems(doc), path


def test_every_family_has_two_silicon_revisions_with_errata_that_differ():
    for f in FILES:
        for d in load_file(f)["devices"]:
            revs = d["silicon_revisions"]
            assert len(revs) >= 2 and sum(len(r["errata"]) for r in revs) >= 1
            assert len({tuple(sorted(e["id"] for e in r["errata"])) for r in revs}) == len(revs)


@pytest.mark.parametrize("mutate, expect", [
    (lambda c: c.update(resolution_bit=c["resolution_bits"]), "resolution_bit"),                   # key the shape lacks
    (lambda c: c["resolution_bits"].update(value="eight"), "eight"),                               # wrong type
    (lambda c: c["resolution_bits"].update(value=-1), "-1"),                                       # below the minimum
    (lambda c: c.update(resolution_bits=7), "7"),                                                  # bare number, no fact
    (lambda c: c.update(resolution_bits={"value": 7}), "not valid under any"),                     # no provenance
    (lambda c: c.update(dead_time_resolution_ns=c["resolution_bits"]), "dead_time_resolution_ns"),  # another type's key
    (lambda c: c.update(channels={"unknown": True, "value": 3}), "channels"),                      # unknown with a value
])
def test_bad_capability_shape_rejected(mutate, expect):
    """KB-4: capability JSON is validated per peripheral type; the problem is reported with its path."""
    doc = pkg()
    adc = next(p for p in doc["devices"][0]["peripherals"] if p["type"] == "ADC")
    mutate(adc["capabilities"])
    found = M.problems(doc)
    assert found and any(p.startswith("$.devices[0].peripherals[") for p, _ in found), found
    assert any(expect in msg or expect in p for p, msg in found), found


def test_capabilities_are_checked_for_each_type_not_one_shape_for_all():
    doc = pkg()
    adc = next(p for p in doc["devices"][0]["peripherals"] if p["type"] == "ADC")
    adc["type"] = "ADV_TIMER"                      # the ADC keys (resolution_bits…) are not timer capabilities
    assert M.problems(doc)
    doc2 = pkg()
    next(p for p in doc2["devices"][0]["peripherals"] if p["type"] == "ADC")["type"] = "UNKNOWN_KIND"
    assert M.problems(doc2)
    doc3 = pkg()
    adc3 = next(p for p in doc3["devices"][0]["peripherals"] if p["type"] == "ADC")
    adc3["capabilities"] = {}                      # no capability stated: UNKNOWN, allowed, never defaulted
    assert M.problems(doc3) == []


def _reversed_keys(x):
    if isinstance(x, dict):
        return {k: _reversed_keys(x[k]) for k in reversed(list(x))}
    if isinstance(x, list):
        return [_reversed_keys(v) for v in x]
    return x


def test_catalogue_hash_stable_under_reorder():
    """KB-5: the same content in another key order has the same hash; changed content has another one."""
    for f in FILES:
        doc = load_file(f)
        shuffled = _reversed_keys(doc)
        assert list(shuffled) != list(doc)
        assert json.dumps(shuffled) != json.dumps(doc)
        assert M.content_hash(shuffled) == M.content_hash(doc)
        changed = copy.deepcopy(doc)
        changed["devices"][0]["silicon_revisions"][0]["errata"][0]["severity"] = "LOW" \
            if changed["devices"][0]["silicon_revisions"][0]["errata"][0]["severity"] != "LOW" else "HIGH"
        assert M.content_hash(changed) != M.content_hash(doc)
        listed = copy.deepcopy(doc)                                    # a list is content: its order counts
        listed["devices"][0]["silicon_revisions"].reverse()
        assert M.content_hash(listed) != M.content_hash(doc)
        # and the file's own hash does not depend on how it was written (spaces, indentation)
        assert M.content_hash(json.loads(json.dumps(doc, indent=None, separators=(",", ":")))) == M.content_hash(doc)


# ---------------------------------------------------------------------------------------------- semantic rules
def test_semantic_rules_each_have_a_negative_case():
    def check(mutate, text):
        doc = pkg()
        mutate(doc)
        found = M.problems(doc)
        assert found and any(text in m for _, m in found), (text, found)

    def d(c):
        return c["devices"][0]

    check(lambda c: c.update(package="mcu.other"), "must be mcu.")
    check(lambda c: c["devices"].append(copy.deepcopy(c["devices"][0])), "duplicate device_key")
    check(lambda c: d(c)["peripherals"].append(copy.deepcopy(d(c)["peripherals"][0])), "duplicate peripheral key")
    check(lambda c: d(c)["silicon_revisions"].append(copy.deepcopy(d(c)["silicon_revisions"][0])), "duplicate silicon revision")
    check(lambda c: d(c)["silicon_revisions"][1]["errata"].append(copy.deepcopy(d(c)["silicon_revisions"][0]["errata"][0])),
          "duplicate erratum id across revisions")
    check(lambda c: d(c)["silicon_revisions"][0]["errata"][0].update(peripheral="NOPE"), "unknown peripheral NOPE")
    check(lambda c: d(c)["package_options"][0]["pins"][0]["functions"][0].update(peripheral="NOPE"), "unknown peripheral NOPE")
    check(lambda c: d(c)["package_options"][0]["pins"].append(copy.deepcopy(d(c)["package_options"][0]["pins"][0])),
          "duplicate pin_id")
    check(lambda c: d(c)["interconnect"][0].update(to="NOPE"), "unknown peripheral NOPE")
    check(lambda c: d(c)["clock_tree"]["domains"][0]["peripherals"].append("NOPE"), "unknown peripheral NOPE")
    check(lambda c: d(c)["memory"].append(copy.deepcopy(d(c)["memory"][0])), "duplicate memory key")
    check(lambda c: d(c)["clock_tree"]["plls"][0].update(key=d(c)["clock_tree"]["sources"][0]["key"]), "duplicate clock key")


def test_fixture_data_never_claims_a_verified_status():
    """RC-095 / S3-COMP: test data is never verified, characterised or approved; a sourced row may be."""
    for status in ("VERIFIED_FROM_DATASHEET", "CHARACTERIZED", "APPROVED_FOR_DESIGN"):
        doc = pkg()
        doc["devices"][0]["memory"][0]["prov"]["status"] = status
        assert any("FIXTURE data cannot have status" in m for _, m in M.problems(doc)), status
    doc = pkg()
    doc["devices"][0]["memory"][0]["prov"] = {"source": {"document": "FIXTURE-DOC", "revision": "R", "section": "S"},
                                              "status": "VERIFIED_FROM_DATASHEET"}
    assert M.problems(doc) == []
    doc["devices"][0]["memory"][0]["prov"]["status"] = "NOT_A_STATUS"
    assert M.problems(doc)


@pytest.mark.parametrize("value, ok", [(0, True), (1, True), (2**53 - 1, True), (1e308, True), (0.5, True),
                                       (2**53, False), (10**30, False), (float("nan"), False), (float("inf"), False),
                                       (-1, False), (-0.0, True)])
def test_capability_numbers_at_and_beyond_the_limits(value, ok):
    """P2: counts and rates at the limits of what the canonical form can hold; never a raw exception from the hash."""
    doc = pkg()
    adc = next(p for p in doc["devices"][0]["peripherals"] if p["type"] == "ADC")
    adc["capabilities"]["max_rate_sps"] = {"value": value, "prov": {"label": "FIXTURE", "status": "REVIEW_REQUIRED"}}
    assert (M.problems(doc) == []) is ok, M.problems(doc)


def test_problems_never_raises_on_a_wrong_shape():
    for bad in (None, [], "text", 5, {}, {"package": 1}):
        assert M.problems(bad)


def test_the_family_package_id_matches_its_file_name():
    for f in FILES:
        doc = load_file(f)
        assert f.name == f"{doc['package']}@{doc['version']}.json"


# ---------------------------------------------------------------------------------------------- toolchain document
GOOD = {"name": "FIXTURE-CC", "version": "0.0.1", "target": "FIXTURE-TARGET", "flags": ["-O1", "-Wall"],
        "licence_status": "UNKNOWN", "fixture": True}


def test_toolchain_flags_hash_follows_the_order_of_the_flags():
    assert toolchain.flags_hash(["-O1", "-Wall"]) == toolchain.flags_hash(["-O1", "-Wall"])
    assert toolchain.flags_hash(["-O1", "-Wall"]) != toolchain.flags_hash(["-Wall", "-O1"])
    assert toolchain.flags_hash([]) != toolchain.flags_hash([""]) and len(toolchain.flags_hash([])) == 64


@pytest.mark.parametrize("change, path", [
    ({"name": ""}, "$.name"), ({"name": 5}, "$.name"), ({"version": "x" * 101}, "$.version"), ({"target": None}, "$.target"),
    ({"flags": "-O1"}, "$.flags"), ({"flags": [1]}, "$.flags"), ({"flags": [""]}, "$.flags"), ({"flags": ["-O"] * 501}, "$.flags"),
    ({"licence_status": "FREE"}, "$.licence_status"), ({"licence_status": None}, "$.licence_status"),
    ({"fixture": None}, "$.fixture"), ({"fixture": "yes"}, "$.fixture"),
    ({"container_image_digest": "sha256:abc"}, "$.container_image_digest"),
    ({"container_image_digest": "sha256:" + "A" * 64}, "$.container_image_digest"),
    ({"analyzer_versions": {"cppcheck": 2}}, "$.analyzer_versions"), ({"analyzer_versions": []}, "$.analyzer_versions"),
    ({"linker": ""}, "$.linker"), ({"sdk_version": 3}, "$.sdk_version"), ({"surprise": 1}, "$.surprise"),
])
def test_toolchain_document_problems(change, path):
    found = toolchain._problems(GOOD | change)
    assert path in [p for p, _ in found], found
    assert toolchain._problems(GOOD) == []


def test_toolchain_missing_fields_are_problems_not_defaults():
    for k in ("name", "version", "target", "flags", "licence_status", "fixture"):
        doc = dict(GOOD)
        del doc[k]
        assert f"$.{k}" in [p for p, _ in toolchain._problems(doc)], k
    assert toolchain._problems([]) and toolchain._problems(None)


def test_runtime_link_never_reports_a_match_it_cannot_show():
    d1, d2 = "sha256:" + "1" * 64, "sha256:" + "2" * 64
    assert toolchain.runtime_link(None, {"container_image_digest": d1}) == "NOT_APPLICABLE"
    assert toolchain.runtime_link(None, None) == "NOT_APPLICABLE"
    assert toolchain.runtime_link(d1, None) == "UNKNOWN"
    assert toolchain.runtime_link(d1, {"python": "3"}) == "UNKNOWN"
    assert toolchain.runtime_link(d1, {"container_image_digest": ""}) == "UNKNOWN"
    assert toolchain.runtime_link(d1, {"container_image_digest": d1}) == "MATCH"
    assert toolchain.runtime_link(d1, {"container_image_digest": d2}) == "MISMATCH"
