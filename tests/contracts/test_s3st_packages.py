"""S3-ST (stage-review fixes): methods.magnetics 1.1.0 (PR-S3ST-002, OI-140 a) and topo.inverters 2.13.0 / inv.vsi2l/3w
1.13.0 (owner question Q-2: the HARD flux-limit rule), and the load check of ``derived_inputs`` (PR-S3THERM-012).
No database."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

from peep.knowledge.loader import load_file, schema_errors, semantic_errors

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"


def _builder():
    spec = importlib.util.spec_from_file_location("b", ROOT / "tools" / "packages" / "build_s3st_packages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _required(pkg):
    return {f"{r['package_id']}@{r['version']}": load_file(FIX / f"{r['package_id']}@{r['version']}.json")
            for r in pkg.get("requires") or []}


def test_the_builder_reproduces_the_committed_files():
    mod = _builder()
    assert mod.methods_magnetics() == json.loads((FIX / "methods.magnetics@1.1.0.json").read_text(encoding="utf-8"))
    assert mod.topo_inverters() == json.loads((FIX / "topo.inverters@2.13.0.json").read_text(encoding="utf-8"))


def test_the_envelope_method_1_1_0_is_1_0_0_with_the_marker_and_the_same_frozen_kernel():
    old = {m["method"]: m for m in load_file(FIX / "methods.magnetics@1.0.0.json")["methods"]}
    (new,) = load_file(FIX / "methods.magnetics@1.1.0.json")["methods"]
    base = old["mag.core_choice_envelope"]
    assert new["context_scope"] == "ENVELOPE" and "context_scope" not in base
    assert new["implementation"] == base["implementation"] and new["test_vectors"] == base["test_vectors"]
    assert {k: v for k, v in new.items() if k not in ("version", "context_scope", "assumptions")} == \
        {k: v for k, v in base.items() if k not in ("version", "assumptions")}
    assert not any("context_scope" in m for m in old.values())                 # 1.0.0 is not edited (DR-055)


def test_the_new_packages_pass_the_schema_and_the_semantic_checks():
    for name in ("methods.magnetics@1.1.0", "topo.inverters@2.13.0"):
        pkg = load_file(FIX / f"{name}.json")
        assert schema_errors(pkg) == [], name
        assert semantic_errors(pkg, _required(pkg)) == [], name


def test_a_context_scope_outside_its_enumeration_is_refused_by_the_schema():
    pkg = load_file(FIX / "methods.magnetics@1.1.0.json")
    pkg["methods"][0]["context_scope"] = "ALL_POINTS"
    assert schema_errors(pkg)


def test_topology_1_13_0_is_1_12_0_plus_the_hard_flux_limit_at_the_output_inductor():
    old, new = load_file(FIX / "topo.inverters@2.12.0.json"), load_file(FIX / "topo.inverters@2.13.0.json")
    to, tn = old["topologies"][0], new["topologies"][0]
    assert tn["revision"] == "1.13.0" and new["version"] == "2.13.0"
    assert tn["constraints"][:-1] == to["constraints"]
    rule = tn["constraints"][-1]
    assert (rule["key"], rule["severity"], rule["comparator"], rule["context_mode"]) == (
        "mag.flux_limit", "HARD", "LE", "EACH_CONTEXT")
    assert rule["lhs"] == {"param": "pos.inductor.b_pk", "bind": "self"}
    assert rule["rhs"] == {"param": "inv.vsi2l.stage.l_f_b_max", "bind": "stage"}
    assert rule["scope_selector"]["filter"] == {"role": "OUTPUT_INDUCTOR", "within": "stage"}
    assert rule["derived_inputs"] == ["pos.inductor.b_pk"]
    assert {k: v for k, v in tn.items() if k not in ("revision", "constraints")} == \
        {k: v for k, v in to.items() if k not in ("revision", "constraints")}
    assert new["object_types"] == old["object_types"]


def test_a_derived_input_that_the_rule_does_not_read_refuses_the_package():
    """PR-S3THERM-012: a misspelt ``derived_inputs`` entry would silently switch the N-09 guard off (an entered T_j
    would be evaluated again). Every entry must be a parameter the rule reads; the shipped rules pass."""
    pkg = copy.deepcopy(load_file(FIX / "topo.inverters@2.12.0.json"))
    req = _required(pkg)
    assert semantic_errors(pkg, req) == []
    rule = next(c for c in pkg["topologies"][0]["constraints"] if c["key"] == "thermal.tj_limit_t")
    rule["derived_inputs"] = ["pos.switch.tj_typo"]
    errs = semantic_errors(pkg, req)
    at = pkg["topologies"][0]["constraints"].index(rule)
    assert [p for p, _ in errs] == [f"$.topologies[0].constraints[{at}].derived_inputs[0]"]
    assert "pos.switch.tj_typo is not a parameter that rule thermal.tj_limit_t reads" in errs[0][1]
