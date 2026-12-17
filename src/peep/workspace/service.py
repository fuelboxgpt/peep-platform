"""MOD-02 workspace service (implements ``peep.workspace.ports.WorkspaceService``) — task CL-07b.

Runs as the module role ``peep_ws`` (grants in migration 0001: SELECT/INSERT/UPDATE on ``ws.*``, SELECT on
``platform.organisation``, INSERT on ``platform.audit_event``). Each create writes one audit event in the same
transaction (Rev 3.0 N.5 / D23 "command transaction with audit").
"""

from __future__ import annotations

import re
import uuid
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.workspace.ports import ASIL_LEVELS, COMPLIANCE_PROFILES, Product, Project, Variant

_VARIANT_COLS = "variant_id, product_id, variant_code, compliance_profile, asil_level, profile_decision_ref"
_DECISION_REF = re.compile(r"^(ADR|DR)-[0-9]{3,}$")


def _profile(compliance_profile: str, asil_level: str | None) -> None:
    """Mode B carries an ASIL level, Mode A none (also a CHECK in migration 0026; checked here for a clear error)."""
    if compliance_profile not in COMPLIANCE_PROFILES:
        raise PortError("REQ_SCHEMA_INVALID", f"compliance_profile must be one of {', '.join(COMPLIANCE_PROFILES)}",
                        details={"field": "compliance_profile"})
    if asil_level is not None and asil_level not in ASIL_LEVELS:
        raise PortError("REQ_SCHEMA_INVALID", f"asil_level must be one of {', '.join(ASIL_LEVELS)}",
                        details={"field": "asil_level"})
    if (compliance_profile == "AUTOMOTIVE_ISO26262_ASPICE") != (asil_level is not None):
        raise PortError("REQ_SCHEMA_INVALID", "asil_level is given for AUTOMOTIVE_ISO26262_ASPICE and only for it",
                        details={"field": "asil_level"})


def _people(c, tenant: UUID) -> None:
    """Mode B needs two or more people (ADR-092 §2.3; OWNER-ANSWERS-R1 A-19, A-22): only members whose user account is
    recorded as PERSON count (MOD-01's helper ``platform.person_member_count``). Also a database rule (migration 0029)."""
    n = c.execute("SELECT platform.person_member_count(%s)", (tenant,)).fetchone()[0]
    if n < 2:
        raise PortError("MODE_B_NEEDS_TWO_MEMBERS", f"Mode B needs two or more people: this install has {n} member(s) "
                        "who are people. Add members before choosing AUTOMOTIVE_ISO26262_ASPICE", details={"people": n})


def _text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PortError("REQ_SCHEMA_INVALID", f"{field} must be a non-blank string", details={"field": field})
    return value.strip()


class WorkspaceServiceImpl:
    """One session: connection plus tenant (from the authenticated identity, V.3)."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_ws", self.tenant)

    def _audit(self, c, ctx: CallContext, action: str, kind: str, object_id: UUID) -> None:
        c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                  "correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,%s,%s,%s,%s,0,'')",
                  (self.tenant, ctx.actor.id, ctx.actor.kind.value, action, kind, object_id, ctx.correlation_id))

    def _insert(self, ctx: CallContext, what: str, fn):
        """Run ``fn(c)`` in one transaction; a uniqueness violation becomes RESOURCE_EXISTS (the code is taken)."""
        try:
            with self._uow() as c:
                return fn(c)
        except psycopg.errors.UniqueViolation as e:
            raise PortError("RESOURCE_EXISTS", f"a {what} with this code already exists",
                            details={"constraint": e.diag.constraint_name}) from e

    # ------------------------------------------------------------------ projects
    def create_project(self, ctx: CallContext, organisation_id: UUID, project_code: str, name: str) -> Project:
        ctx.with_budget(5).check("create_project")
        code, name = _text(project_code, "project_code"), _text(name, "name")

        def run(c):
            if not c.execute("SELECT 1 FROM platform.organisation WHERE organisation_id = %s", (organisation_id,)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"organisation {organisation_id} not found")
            pid = uuid.uuid4()
            c.execute("INSERT INTO ws.project (tenant_id, project_id, organisation_id, project_code, name) "
                      "VALUES (%s,%s,%s,%s,%s)", (self.tenant, pid, organisation_id, code, name))
            self._audit(c, ctx, "CREATE_PROJECT", "PROJECT", pid)
            return Project(pid, organisation_id, code, name)
        return self._insert(ctx, "project", run)

    def get_project(self, ctx: CallContext, project_id: UUID) -> Project:
        ctx.with_budget(5).check("get_project")
        with self._uow() as c:
            row = c.execute("SELECT project_id, organisation_id, project_code, name FROM ws.project WHERE project_id = %s",
                            (project_id,)).fetchone()
        if not row:
            raise PortError("RESOURCE_NOT_FOUND", f"project {project_id} not found")
        return Project(*row)

    def list_projects(self, ctx: CallContext) -> list[Project]:
        ctx.with_budget(5).check("list_projects")
        with self._uow() as c:
            rows = c.execute("SELECT project_id, organisation_id, project_code, name FROM ws.project "
                             "ORDER BY project_code, project_id").fetchall()
        return [Project(*r) for r in rows]

    # ------------------------------------------------------------------ products
    def create_product(self, ctx: CallContext, project_id: UUID, product_code: str, name: str) -> Product:
        ctx.with_budget(5).check("create_product")
        code, name = _text(product_code, "product_code"), _text(name, "name")

        def run(c):
            if not c.execute("SELECT 1 FROM ws.project WHERE project_id = %s", (project_id,)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"project {project_id} not found")
            pid = uuid.uuid4()
            c.execute("INSERT INTO ws.product (tenant_id, product_id, project_id, product_code, name) VALUES (%s,%s,%s,%s,%s)",
                      (self.tenant, pid, project_id, code, name))
            self._audit(c, ctx, "CREATE_PRODUCT", "PRODUCT", pid)
            return Product(pid, project_id, code, name)
        return self._insert(ctx, "product", run)

    def get_product(self, ctx: CallContext, product_id: UUID) -> Product:
        ctx.with_budget(5).check("get_product")
        with self._uow() as c:
            row = c.execute("SELECT product_id, project_id, product_code, name FROM ws.product WHERE product_id = %s",
                            (product_id,)).fetchone()
        if not row:
            raise PortError("RESOURCE_NOT_FOUND", f"product {product_id} not found")
        return Product(*row)

    def list_products(self, ctx: CallContext, project_id: UUID | None = None) -> list[Product]:
        ctx.with_budget(5).check("list_products")
        with self._uow() as c:
            if project_id is not None:
                if not c.execute("SELECT 1 FROM ws.project WHERE project_id = %s", (project_id,)).fetchone():
                    raise PortError("RESOURCE_NOT_FOUND", f"project {project_id} not found")
                rows = c.execute("SELECT product_id, project_id, product_code, name FROM ws.product WHERE project_id = %s "
                                 "ORDER BY product_code, product_id", (project_id,)).fetchall()
            else:
                rows = c.execute("SELECT product_id, project_id, product_code, name FROM ws.product "
                                 "ORDER BY product_code, product_id").fetchall()
        return [Product(*r) for r in rows]

    # ------------------------------------------------------------------ variants
    def create_variant(self, ctx: CallContext, product_id: UUID, variant_code: str,
                       compliance_profile: str = "GENERAL_PE", asil_level: str | None = None) -> Variant:
        ctx.with_budget(5).check("create_variant")
        code = _text(variant_code, "variant_code")
        _profile(compliance_profile, asil_level)

        def run(c):
            if not c.execute("SELECT 1 FROM ws.product WHERE product_id = %s", (product_id,)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"product {product_id} not found")
            if compliance_profile == "AUTOMOTIVE_ISO26262_ASPICE":
                _people(c, self.tenant)
            vid = uuid.uuid4()
            c.execute("INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code, "
                      "compliance_profile, asil_level) VALUES (%s,%s,%s,%s,%s,%s)",
                      (self.tenant, vid, product_id, code, compliance_profile, asil_level))
            self._audit(c, ctx, "CREATE_VARIANT", "PRODUCT_VARIANT", vid)
            return Variant(vid, product_id, code, compliance_profile, asil_level)
        return self._insert(ctx, "variant", run)

    def get_variant(self, ctx: CallContext, variant_id: UUID) -> Variant:
        ctx.with_budget(5).check("get_variant")
        with self._uow() as c:
            row = c.execute(f"SELECT {_VARIANT_COLS} FROM ws.product_variant WHERE variant_id = %s",
                            (variant_id,)).fetchone()
        if not row:
            raise PortError("RESOURCE_NOT_FOUND", f"variant {variant_id} not found")
        return Variant(*row)

    def list_variants(self, ctx: CallContext, product_id: UUID) -> list[Variant]:
        ctx.with_budget(5).check("list_variants")
        with self._uow() as c:
            if not c.execute("SELECT 1 FROM ws.product WHERE product_id = %s", (product_id,)).fetchone():
                raise PortError("RESOURCE_NOT_FOUND", f"product {product_id} not found")
            rows = c.execute(f"SELECT {_VARIANT_COLS} FROM ws.product_variant WHERE product_id = %s "
                             "ORDER BY variant_code, variant_id", (product_id,)).fetchall()
        return [Variant(*r) for r in rows]

    def set_compliance_profile(self, ctx: CallContext, variant_id: UUID, compliance_profile: str,
                               asil_level: str | None, decision_ref: str | None = None) -> Variant:
        ctx.with_budget(5).check("set_compliance_profile")
        _profile(compliance_profile, asil_level)
        if decision_ref is not None and not _DECISION_REF.match(decision_ref):
            raise PortError("REQ_SCHEMA_INVALID", "decision_ref must be ADR-nnn or DR-nnn", details={"field": "decision_ref"})
        with self._uow() as c:
            cur = c.execute("SELECT compliance_profile FROM ws.product_variant WHERE variant_id = %s",
                            (variant_id,)).fetchone()
            if cur and compliance_profile == "AUTOMOTIVE_ISO26262_ASPICE" and cur[0] != compliance_profile:
                _people(c, self.tenant)
            # decision_ref None keeps the stored reference; the trigger refuses Mode B -> Mode A without a new one
            row = c.execute(f"UPDATE ws.product_variant SET compliance_profile = %s, asil_level = %s, "
                            f"profile_decision_ref = coalesce(%s, profile_decision_ref) WHERE variant_id = %s "
                            f"RETURNING {_VARIANT_COLS}",
                            (compliance_profile, asil_level, decision_ref, variant_id)).fetchone()
            if not row:
                raise PortError("RESOURCE_NOT_FOUND", f"variant {variant_id} not found")
            self._audit(c, ctx, "SET_COMPLIANCE_PROFILE", "PRODUCT_VARIANT", variant_id)
        return Variant(*row)
