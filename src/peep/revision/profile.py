"""The compliance profile and ASIL level of a design revision (ADR-092 §2.1; OWNER-ANSWERS-R1 A-01, A-17, A-21, A-23) —
PH-05 WP-05-001-CORE.

A revision created after migration 0029 carries the variant's values from its creation (``DRAFT_CREATION``); its
lockfile pins them at submit (``peep-lockfile/0.3``) and a frozen revision reads the pin (``LOCKFILE_PIN``). A revision
created before 0029 has UNKNOWN values: they are never filled from the variant's current values. A member holding
APPROVER sets them once (``SET_EXPLICITLY``, a RECORD row of ``wp2.revision_profile_set``) with a rationale; Mode A on a
revision whose variant is or has been Mode B also needs ``decision_ref``, an owner decision record (A-23). The database
(migration 0029) applies the same rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.identity import rbac
from peep.revision import state_port as wp2
from peep.revision import trace
from peep.shared.context import CallContext
from peep.shared.errors import PortError

PROFILES = ("GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE")
ASIL_LEVELS = ("QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "SEooC")


@dataclass(frozen=True)
class RevisionCompliance:
    revision_id: UUID
    compliance_profile: str | None
    asil_level: str | None
    basis: str
    set_by: UUID | None
    set_at: datetime | None
    rationale: str | None
    decision_ref: str | None


def read(c, tenant: UUID, revision: UUID) -> RevisionCompliance:
    """The profile in force with its basis; the APPROVER's record only for basis SET_EXPLICITLY. Call as ``peep_wp2``."""
    prof = trace.revision_profile_of(c, tenant, revision)
    if prof is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
    rec = (None, None, None, None)
    if prof[2] == "SET_EXPLICITLY":
        rec = c.execute("SELECT set_by, set_at, rationale, decision_ref FROM wp2.revision_profile_set "
                        "WHERE design_revision_id = %s", (revision,)).fetchone()
    return RevisionCompliance(revision, prof[0], prof[1], prof[2], *rec)


class RevisionProfileServiceImpl:
    """Role ``peep_wp2``; one transaction per operation."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def set_unknown(self, ctx: CallContext, revision: UUID, compliance_profile: str, asil_level: str | None,
                    rationale: str, decision_ref: str | None = None) -> RevisionCompliance:
        """Set the UNKNOWN profile and ASIL level of a revision created before migration 0029, once.

        Works on DRAFT, IN_REVIEW and FROZEN revisions (a frozen lockfile is never rewritten). Timeout: 5 s. Errors:
        REQ_SCHEMA_INVALID (Mode B without, or Mode A with, an ASIL level; blank rationale), REVISION_NOT_FOUND,
        COMPLIANCE_PROFILE_CHANGE_REFUSED (not UNKNOWN; already set; GENERAL_PE without decision_ref on a revision of a
        variant that is or has been Mode B), APPROVAL_POLICY_VIOLATION (the caller does not hold APPROVER; Mode B: the
        caller is not an account recorded as a person, A-26),
        STATUS_NOT_PERMITTED (AI actor).
        """
        ctx.with_budget(5).check("put_revision_compliance")
        trace._human(ctx, "set a revision's compliance profile")
        if compliance_profile not in PROFILES or (asil_level is not None and asil_level not in ASIL_LEVELS):
            raise PortError("REQ_SCHEMA_INVALID", "unknown compliance profile or ASIL level", details={"field": "asil_level"})
        if (compliance_profile == trace.MODE_B) != (asil_level is not None):
            raise PortError("REQ_SCHEMA_INVALID", "asil_level is given for AUTOMOTIVE_ISO26262_ASPICE and only for it",
                            details={"field": "asil_level"})
        if not rationale or not rationale.strip():
            raise PortError("REQ_SCHEMA_INVALID", "setting a revision's profile needs a rationale",
                            details={"field": "rationale"})
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            if wp2.revision_state(c, revision) is None:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            current = read(c, self.tenant, revision)
            if current.basis != "UNKNOWN":
                raise PortError("COMPLIANCE_PROFILE_CHANGE_REFUSED", f"revision {revision} has the profile "
                                f"{current.compliance_profile} ({current.basis}); only an UNKNOWN profile is set, once",
                                details={"basis": current.basis})
            rbac.require_role(c, self.tenant, ctx.actor.id, ("APPROVER",), "setting an UNKNOWN revision profile (A-17)")
            ever_b = c.execute("SELECT platform.revision_variant_ever_mode_b(%s,%s)", (self.tenant, revision)).fetchone()[0]
            if ever_b or compliance_profile == trace.MODE_B:
                rbac.require_person(c, ctx.actor.id, "setting a revision's profile")                      # A-26
            if compliance_profile == "GENERAL_PE" and ever_b and decision_ref is None:
                raise PortError("COMPLIANCE_PROFILE_CHANGE_REFUSED", "GENERAL_PE on a revision of a variant that is or "
                                "has been Mode B needs decision_ref, an owner decision record (A-23; ADR-089 Q-4 a)",
                                details={"field": "decision_ref"})
            c.execute("INSERT INTO wp2.revision_profile_set (tenant_id, design_revision_id, compliance_profile, "
                      "asil_level, set_by, rationale, decision_ref) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, revision, compliance_profile, asil_level, ctx.actor.id, rationale.strip(),
                       decision_ref))
            c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                      "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,'SET_REVISION_PROFILE','DESIGN_REVISION',"
                      "%s,%s,0,'')", (self.tenant, ctx.actor.id, ctx.actor.kind.value, revision, ctx.correlation_id))
            return read(c, self.tenant, revision)
