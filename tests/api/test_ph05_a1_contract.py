"""Contract amendment A1 (ADR-092) without a database: the five new error codes, the Mode B release-blocker codes and
the revision profile body (review REV-PH-05-CONTRACT-A1-R2 FND-002, FND-004, FND-005; OWNER-ANSWERS-R1 A-21 … A-24).
Nothing raises the new codes yet (WT-1 builds them); these tests pin their name, status and the contract text that
names them, so a changed status or name fails here and not only in WT-1's tests."""

import json
import re
import typing
import uuid
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from peep.api import errors
from peep.api import models_ph05 as m
from peep.api.openapi import render

ROOT = Path(__file__).resolve().parents[2]
ADR = (ROOT / "docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md").read_text(encoding="utf-8")
#: The OpenAPI document the app serves now (the committed file equals it: test_api_contract.py and `openapi --check`).
OPENAPI = render()

#: The five codes A1 adds, with the HTTP status and owner module ADR-092 gives them.
A1_CODES = {
    "REVIEW_INDEPENDENCE_VIOLATION": (403, "MOD-15"),    # §2.2
    "REVIEW_AUTHOR_UNKNOWN": (409, "MOD-15"),            # §2.2
    "ROLE_CHANGE_REFUSED": (403, "MOD-01"),              # §2.3
    "SEOOC_ASSUMPTION_REFUSED": (409, "MOD-14"),         # §2.5
    "MODE_B_NEEDS_TWO_MEMBERS": (409, "MOD-02"),         # §2.3 (A-19, A-22)
}


@pytest.mark.parametrize("code", sorted(A1_CODES))
def test_each_new_a1_code_is_catalogued_with_its_status_and_named_by_the_contract(code):
    status, owner = A1_CODES[code]
    entry = errors.catalogue()[code]
    assert (entry["http_status"], entry["owner"], entry["surface"]) == (status, owner, "REQUEST")
    assert "ADR-092" in entry["source"]
    r = errors.problem(code, "x", uuid.uuid4())
    assert r.status_code == status and json.loads(r.body)["code"] == code
    assert re.search(rf"\b{status}\s+\**`{code}`", ADR), f"ADR-092 does not name {status} {code}"
    assert f"``{code}``" in OPENAPI, f"no served OpenAPI body or route text names {code}"


def test_no_other_catalogue_code_cites_a1():
    """The catalogue holds exactly the five A1 codes (a sixth or a renamed one fails here)."""
    cited = {c["code"] for c in json.loads((ROOT / "contracts/errors/error_codes.json").read_text(encoding="utf-8"))
             ["codes"] if "ADR-092" in c["source"]}
    assert cited == set(A1_CODES)


# ------------------------------------------------------------------ release blockers (FND-004)
def _adr_blocker_table() -> list[str]:
    section = ADR.split("### 2.4", 1)[1].split("### 2.5", 1)[0]
    return re.findall(r"^\s*\| `([A-Z_]+)` \|", section, flags=re.MULTILINE)


def test_release_blocker_codes_are_one_list():
    assert m.RELEASE_BLOCKER_CODES == typing.get_args(m.ReleaseBlockerCode)
    assert list(m.RELEASE_BLOCKER_CODES) == _adr_blocker_table()


BLOCKERS = TypeAdapter(list[m.ReleaseBlocker])


@pytest.mark.parametrize("code", typing.get_args(m.ReleaseBlockerCode))
def test_every_blocker_code_is_accepted(code):
    BLOCKERS.validate_python([f"{code}: FIXTURE item REQ-1"])


@pytest.mark.parametrize("entry", [
    "PROFILE_UNKNOWN: a\nNOT_REVIEWED: b",          # a second line hidden in one entry (R2 FND-004 b)
    "PROFILE_UNKNOWN: a\n",
    "PROFILE_UNKNOWN: a\r",
    "PROFILE_UNKNOWN: ",
    "PROFILE_UNKNOWN:",
    "profile_unknown: a",
    "MODE_B_GATE: PROFILE_UNKNOWN: a",
    "NOT_A_CODE: a",
])
def test_malformed_blocker_entries_are_refused(entry):
    with pytest.raises(ValidationError):
        BLOCKERS.validate_python([entry])


# ------------------------------------------------------------------ revision profile body (FND-002, A-23)
def test_revision_profile_body_carries_rationale_and_decision_ref():
    body = m.RevisionComplianceIn(compliance_profile="GENERAL_PE", rationale="FIXTURE", decision_ref="ADR-092")
    assert body.decision_ref == "ADR-092"
    assert m.RevisionComplianceIn(compliance_profile="AUTOMOTIVE_ISO26262_ASPICE", asil_level="ASIL_B",
                                  rationale="FIXTURE").decision_ref is None
    with pytest.raises(ValidationError):
        m.RevisionComplianceIn(compliance_profile="GENERAL_PE", rationale="FIXTURE", decision_ref="OI-001")
    with pytest.raises(ValidationError):
        m.RevisionComplianceIn(compliance_profile="GENERAL_PE")                       # rationale required
    out = m.RevisionComplianceOut.model_json_schema()
    assert {"rationale", "decision_ref", "set_by", "set_at"} <= set(out["required"])
    with pytest.raises(ValidationError):                                               # returned in the same form
        m.RevisionComplianceOut(revision_id=uuid.uuid4(), compliance_profile="GENERAL_PE", asil_level=None,
                                basis="SET_EXPLICITLY", set_by=uuid.uuid4(), set_at="2026-12-16T00:00:00Z",
                                rationale="FIXTURE", decision_ref="OI-001")


# ------------------------------------------------------------------ owner answers A-21 … A-24 are in the contract text
def _schema_description(name: str) -> str:
    return json.loads(OPENAPI)["components"]["schemas"][name].get("description", "")


@pytest.mark.parametrize("schema, needle", [
    ("RequirementIn", "without the AUTHOR role"),            # A-24
    ("AssumptionOfUseIn", "without the AUTHOR role"),        # A-24
    ("ReviewRoundIn", "without the AUTHOR role"),            # A-24
    ("VariantIn", "only members that are people count"),     # A-22, R2 FND-003 b
    ("CompliancePolicyIn", "only members that are people count"),   # A-22
    ("RevisionComplianceIn", "decision_ref"),                # A-23
])
def test_owner_answers_reach_the_openapi_bodies(schema, needle):
    assert needle in " ".join(_schema_description(schema).split())


def test_lockfile_schema_states_the_unknown_rule():
    desc = json.loads((ROOT / "contracts/schemas/domain/lockfile.schema.json").read_text(encoding="utf-8"))["description"]
    assert "profile is UNKNOWN" in desc and "peep-lockfile/0.2 lockfile, with section E and without a pin" in desc
    assert "A-21" in desc
