"""PH-05-STAGE-R1-FIX1 without a database: K4 contract half (stage review R1 FND-011) — ``asil_basis`` is not reported
while the design's ASIL level is UNKNOWN (UNKNOWN is never defaulted), in the code the board and the tag route call and
in the contract text of both bodies that carry it. The API half is in ``tests/db/test_ph05_stage_r1_fix1.py``."""

import json

import pytest

from peep.api import models_ph05 as m
from peep.api.openapi import render
from peep.revision.vmodel import asil_basis

OPENAPI = render()


@pytest.mark.parametrize("asil", ["QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D"])
def test_k4_asil_basis_follows_a_known_profile_only(asil):
    mode_b = "AUTOMOTIVE_ISO26262_ASPICE"
    assert asil_basis(asil, None, None) is None                 # profile and level UNKNOWN: neither ASSIGNED nor ASSUMED
    assert asil_basis(asil, "SEooC", mode_b) == "ASSUMED"
    for level in ("QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D"):
        assert asil_basis(asil, level, mode_b) == "ASSIGNED"
    assert asil_basis(asil, None, "GENERAL_PE") == "ASSIGNED"   # Mode A has no ASIL level; the tag's ASIL is its own
    assert asil_basis(None, "ASIL_D", mode_b) is None and asil_basis(None, None, None) is None


def test_k4_the_contract_text_says_null_while_the_level_is_unknown():
    text = m.WorkProductTagOut.model_fields["asil_basis"].description
    assert "UNKNOWN" in text and "None" in text, text
    doc = json.loads(OPENAPI) if isinstance(OPENAPI, str) else OPENAPI
    schema = doc["components"]["schemas"]["WorkProductTagOut"]["properties"]["asil_basis"]
    assert "profile and ASIL level are UNKNOWN" in schema["description"], schema


def test_the_second_person_of_the_browser_test_is_published_on_loopback_only_and_runs_only_in_ci():
    """FND-001 set-up (N-01): the CI-only override that starts the second FIXTURE person publishes on 127.0.0.1 only (V.4,
    V.6), uses the install's own image and tenant, and the stack job runs it before the browser test."""
    from pathlib import Path

    import yaml

    from .test_api_contract import publish_violations

    root = Path(__file__).resolve().parents[2]
    doc = yaml.safe_load((root / "tools/ci/e2e-second-person.compose.yml").read_text(encoding="utf-8"))
    assert publish_violations(doc) == []
    app2 = doc["services"]["app2"]
    assert (app2["image"], app2["ports"]) == ("peep-app:local", ["127.0.0.1:8081:8080"])
    assert app2["environment"]["PEEP_TENANT_ID"].startswith("${PEEP_TENANT_ID")
    assert app2["environment"]["PEEP_LOCAL_USER"].startswith("FIXTURE")
    ci = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    setup = ci.index("tools/ci/e2e-second-person.compose.yml up -d --wait app2")
    assert ci.index("install roles --roles AUTHOR,REVIEWER,SAFETY_MANAGER,APPROVER,ADMINISTRATOR") < setup
    assert setup < ci.index("npx playwright test")
    assert app2["environment"]["PEEP_LOCAL_USER_ID"] in ci[setup:]              # recorded as a PERSON after it starts
    assert not list(root.glob("docker-compose*.y*ml"))[1:], "the override stays out of the files compose loads by default"


# ------------------------------------------------------------------ task review r2 PR-007 (owner answer (a), 2026-12-18)
def test_pr007_the_sign_off_roles_the_release_gate_needs():
    """The one rule behind the gate's NO_INDEPENDENT_APPROVAL / NO_SAFETY_APPROVAL lines and
    ``ApprovalOut.needed_for_release``: an APPROVER on every subject the gate covers, a SAFETY_MANAGER as well on ASIL
    A–D; nothing where the gate does not apply (FIXTURE ids)."""
    import uuid

    from peep.revision.vmodel import Tag, _needed, sign_off_roles

    assert sign_off_roles("QM") == ("APPROVER",) and sign_off_roles(None) == ("APPROVER",)
    for asil in ("ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D"):
        assert sign_off_roles(asil) == ("APPROVER", "SAFETY_MANAGER"), asil
    req, qm, tagged = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    tags = [Tag(tagged, "DESIGN_OBJECT", "V-DESIGN", None, None, "ASIL_A"), Tag(qm, "REQUIREMENT_REVISION", "V-REQ",
                                                                                None, None, "QM")]
    assert _needed(False, tags, [req, qm]) == {}
    assert _needed(True, tags, [req, qm]) == {req: ("APPROVER",), qm: ("APPROVER",),
                                              tagged: ("APPROVER", "SAFETY_MANAGER")}


def test_pr007_approval_out_requires_needed_for_release():
    doc = json.loads(OPENAPI) if isinstance(OPENAPI, str) else OPENAPI
    schema = doc["components"]["schemas"]["ApprovalOut"]
    assert {"counts_now", "needed_for_release"} <= set(schema["required"])
    assert schema["properties"]["needed_for_release"]["type"] == "boolean"
    assert "revision_mode_b" not in schema["properties"]["needed_for_release"]["description"]   # plain words, no SQL
