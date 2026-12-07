"""Error catalogue integrity, port/catalogue consistency, typed ids, and golden fixtures."""

import ast
import re
import uuid
from pathlib import Path

import pytest

from peep.shared.ids import (
    BINDABLE_KINDS,
    KIND_INFO,
    BindableRef,
    EntityKind,
    MutabilityClass,
    PackageVersionRef,
    TopologyRevisionRef,
)

from .conftest import CONTRACTS, ROOT, load

CATALOGUE = load(CONTRACTS / "errors" / "error_codes.json")
CODES = {c["code"]: c for c in CATALOGUE["codes"]}
PORT_FILES = [ROOT / "src/peep" / m / "ports.py" for m in ("knowledge", "revision", "design_model", "analysis", "workspace")]


def test_catalogue_entries_are_complete_and_unique():
    assert len(CODES) == len(CATALOGUE["codes"])
    for c in CATALOGUE["codes"]:
        assert re.fullmatch(r"[A-Z][A-Z0-9_]*", c["code"]) or (c["surface"] == "FINDING" and re.fullmatch(r"CV-\d\d", c["code"]))
        assert c["retryable"] in CATALOGUE["retryable_values"]
        assert c["severity"] in CATALOGUE["severity_values"]
        assert c["surface"] in CATALOGUE["surface_values"]
        assert c["http_mapping"] in ("SRC", "NEW") and c["source"]
        assert c["user_message"].strip()
        # N.7: a request error has an HTTP status; other surfaces have none (CX-CL-07-D-002)
        if c["surface"] == "REQUEST":
            assert isinstance(c["http_status"], int) and 400 <= c["http_status"] < 600, c["code"]
        else:
            assert c["http_status"] is None, c["code"]


def _port_error_codes(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    codes: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node) or ""
            m = re.search(r"Errors:(.*)", doc, re.DOTALL)
            if m:
                codes |= set(re.findall(r"\b[A-Z][A-Z0-9_]{3,}\b", m.group(1)))
    return codes


@pytest.mark.parametrize("path", PORT_FILES, ids=lambda p: p.parent.name)
def test_port_error_codes_exist_in_catalogue(path):
    codes = _port_error_codes(path)
    assert codes, f"{path} declares no error codes"
    assert codes <= set(CODES), sorted(codes - set(CODES))


@pytest.mark.parametrize("path", PORT_FILES, ids=lambda p: p.parent.name)
def test_every_port_operation_declares_errors(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        if not any(isinstance(b, ast.Name) and b.id == "Protocol" for b in cls.bases):
            continue
        for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef)]:
            assert "Errors:" in (ast.get_docstring(fn) or ""), f"{cls.name}.{fn.name}"


def test_ports_import():
    import peep.analysis.ports
    import peep.design_model.ports
    import peep.knowledge.ports
    import peep.revision.ports  # noqa: F401


def test_entity_kinds_match_schema_and_s1_classes():
    schema = load(CONTRACTS / "schemas/common/ids.schema.json")
    assert schema["$defs"]["entity_kind"]["enum"] == [k.value for k in EntityKind]
    assert set(KIND_INFO) == set(EntityKind)
    records = {k for k, (_, m) in KIND_INFO.items() if m is MutabilityClass.RECORD}
    assert records == {EntityKind.PARAMETER_PROPOSAL, EntityKind.CONSTRAINT_RESULT, EntityKind.CALCULATION_RUN,
                       EntityKind.EVIDENCE_REFERENCE, EntityKind.FREEZE_EVALUATION, EntityKind.ASSESSMENT_RECORD}
    assert {k.value for k in BINDABLE_KINDS} == set(schema["$defs"]["bindable_kind"]["enum"])


def test_typed_refs_reject_wrong_kinds():
    r = uuid.uuid4()
    with pytest.raises(ValueError, match="BINDABLE_TYPE_MISMATCH"):
        BindableRef(uuid.uuid4(), EntityKind.OPERATING_CONTEXT, r)
    with pytest.raises(ValueError):
        TopologyRevisionRef("inv.vsi2l/3w")
    with pytest.raises(ValueError):
        PackageVersionRef("Topo.Inverters", "1.0")
    assert TopologyRevisionRef("inv.vsi2l/3w@1.0.0").key == "inv.vsi2l"


def test_k3_fixture_semantics():
    k3 = load(CONTRACTS / "fixtures/k3_truth_table.json")
    rows = {(r["a"], r["b"]): r for r in k3["binary"]}
    assert len(rows) == 16
    for (a, b), r in rows.items():
        if "E" in (a, b):
            assert r["and"] == r["or"] == r["implies"] == "E"          # E absorbs (G5)
    assert rows[("U", "F")]["and"] == "F" and rows[("U", "T")]["or"] == "T"   # OD01-N4
    assert rows[("F", "U")]["implies"] == "T" and rows[("U", "F")]["implies"] == "U"
    assert k3["result_mapping"]["margin_zero"] == "PASS"


def test_oracle_counts_are_internally_consistent(registry):
    from jsonschema import Draft202012Validator

    o = load(CONTRACTS / "fixtures/s1_inv_vsi2l_3w_oracle.json")
    c, b = o["counts"], o["breakdown"]
    assert sum(b["design_objects"].values()) == c["design_objects"] == 10
    assert sum(b["virtual_terminals"].values()) == c["virtual_terminals"] == 56
    assert len(b["power_net_members"]) == c["power_nets"] == 5
    assert 4 * 3 == c["gate_nets"]
    power = sum(b["power_net_members"].values())
    assert power + c["gate_nets"] * b["gate_nets"]["members_each"] == c["net_memberships"] == 50
    # every terminal is in exactly one net or declared not connected (CV-02, GC-05)
    assert c["virtual_terminals"] - c["terminals_in_no_net"] == c["net_memberships"]
    assert len(o["ports"]) == c["ports"] == 8
    d = o["variant_F_S1_D"]
    assert sum(d["power_net_members"].values()) - power == d["adds_memberships"] == 12
    counts_schema = {"$ref": "https://peep.local/contracts/schemas/domain/stage_instance.schema.json#/properties/counts"}
    Draft202012Validator(counts_schema, registry=registry).validate(c)


def _protocol_methods(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        if any(isinstance(b, ast.Name) and b.id == "Protocol" for b in cls.bases):
            for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef)]:
                yield cls.name, fn


@pytest.mark.parametrize("path", PORT_FILES, ids=lambda p: p.parent.name)
def test_every_port_operation_takes_call_context_and_declares_timeout(path):
    """N.4: timeout, cancellation and correlation/causation/actor on every port (CX-CL-07-D-005)."""
    for cls, fn in _protocol_methods(path):
        args = fn.args.args
        assert len(args) >= 2 and args[1].arg == "ctx", f"{cls}.{fn.name}: first parameter must be ctx"
        assert ast.unparse(args[1].annotation) == "CallContext", f"{cls}.{fn.name}"
        assert not any(a.arg == "actor" for a in args), f"{cls}.{fn.name}: actor travels in ctx"
        doc = ast.get_docstring(fn) or ""
        assert re.search(r"Timeout: \d+ s", doc), f"{cls}.{fn.name}: no Timeout"
        assert "DEADLINE_EXCEEDED" in doc, f"{cls}.{fn.name}: deadline error not declared"
        assert "OPERATION_CANCELLED" in doc, f"{cls}.{fn.name}: cancellation error not declared (CX-CL-07-D-005)"


def test_result_status_codes_are_not_raised_by_ports():
    """RESULT_STATUS / FINDING codes travel in results, never as raised port errors (D-002, D-004)."""
    not_raised = {c for c, e in CODES.items() if e["surface"] in ("RESULT_STATUS", "FINDING", "JOB_STATUS")}
    for path in PORT_FILES:
        assert not (_port_error_codes(path) & not_raised), path


def test_call_context_deadline_cancellation_and_causation():
    import time

    from peep.shared.actors import Actor, ActorKind
    from peep.shared.context import CallContext
    from peep.shared.errors import PortError

    ctx = CallContext(Actor(uuid.uuid4(), ActorKind.USER))
    ctx.check("op")                                     # no deadline, not cancelled
    child = ctx.child(causation_id=uuid.uuid4())
    assert child.correlation_id == ctx.correlation_id and child.causation_id is not None
    assert child.cancel is ctx.cancel                   # one token for the whole call tree
    late = ctx.with_budget(-1.0)
    with pytest.raises(PortError) as exc:
        late.check("op")
    assert exc.value.code == "DEADLINE_EXCEEDED"
    assert ctx.with_budget(5).with_budget(100).deadline <= time.monotonic() + 5   # caller deadline wins
    ctx.cancel.cancel()
    with pytest.raises(PortError) as exc:
        child.check("op")
    assert exc.value.code == "OPERATION_CANCELLED"
    for code in ("DEADLINE_EXCEEDED", "OPERATION_CANCELLED"):
        assert code in CODES
