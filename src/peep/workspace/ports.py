"""MOD-02 workspace port: projects, products and product variants (Rev 3.0 C MOD-02, M.3) — task CL-07b.

The workspace module owns ``ws.project``, ``ws.product`` and ``ws.product_variant`` (migration 0001). Other modules and
the REST API use this port, never the tables (CLAUDE.md module rule). Every operation takes a ``CallContext`` and
documents its default ``Timeout:``. One call is one transaction; a call that raises writes nothing (S1 §7.1).

The tenant comes from the session (Part V.3); a row of another tenant is invisible (RLS) and reported as
RESOURCE_NOT_FOUND, never as a different error that would reveal it exists (N.3 "unguessable IDs are not
authorisation").
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from peep.shared.context import CallContext


@dataclass(frozen=True)
class Project:
    id: UUID
    organisation_id: UUID
    project_code: str
    name: str


@dataclass(frozen=True)
class Product:
    id: UUID
    project_id: UUID
    product_code: str
    name: str


@dataclass(frozen=True)
class Variant:
    """A product variant and the compliance profile that governs its revisions (ADR-089 §4; asil_level ADR-090)."""

    id: UUID
    product_id: UUID
    variant_code: str
    compliance_profile: str = "GENERAL_PE"
    asil_level: str | None = None
    profile_decision_ref: str | None = None


COMPLIANCE_PROFILES = ("GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE")
ASIL_LEVELS = ("QM", "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "SEooC")


class WorkspaceService(Protocol):
    """MOD-02 (N.2 rows ``POST /projects``, ``POST /products``, ``POST /products/{id}/variants``)."""

    def create_project(self, ctx: CallContext, organisation_id: UUID, project_code: str, name: str) -> Project:
        """New project of the session tenant's organisation. Timeout: 5 s.
        Errors: REQ_SCHEMA_INVALID, RESOURCE_NOT_FOUND, RESOURCE_EXISTS, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def get_project(self, ctx: CallContext, project_id: UUID) -> Project:
        """Timeout: 5 s.
        Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def list_projects(self, ctx: CallContext) -> Sequence[Project]:
        """All projects of the tenant, ordered by project code. Timeout: 5 s.
        Errors: DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def create_product(self, ctx: CallContext, project_id: UUID, product_code: str, name: str) -> Product:
        """Timeout: 5 s.
        Errors: REQ_SCHEMA_INVALID, RESOURCE_NOT_FOUND, RESOURCE_EXISTS, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def get_product(self, ctx: CallContext, product_id: UUID) -> Product:
        """Timeout: 5 s.
        Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def list_products(self, ctx: CallContext, project_id: UUID | None = None) -> Sequence[Product]:
        """Products of the tenant (of one project when given), ordered by product code. Timeout: 5 s.
        Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def create_variant(self, ctx: CallContext, product_id: UUID, variant_code: str,
                       compliance_profile: str = "GENERAL_PE", asil_level: str | None = None) -> Variant:
        """New variant; GENERAL_PE (no ASIL level) unless stated. Mode B needs an ASIL level, Mode A has none.
        Timeout: 5 s.
        Errors: REQ_SCHEMA_INVALID, RESOURCE_NOT_FOUND, RESOURCE_EXISTS, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def set_compliance_profile(self, ctx: CallContext, variant_id: UUID, compliance_profile: str,
                               asil_level: str | None, decision_ref: str | None = None) -> Variant:
        """Change the variant's profile (affects revisions created afterwards, ADR-089 §4). Mode B → Mode A needs a
        new owner decision record ``decision_ref`` (``ADR-nnn`` / ``DR-nnn``). Audited. Timeout: 5 s.
        Errors: REQ_SCHEMA_INVALID, RESOURCE_NOT_FOUND, COMPLIANCE_PROFILE_CHANGE_REFUSED, DEADLINE_EXCEEDED,
        OPERATION_CANCELLED
        """
        ...

    def get_variant(self, ctx: CallContext, variant_id: UUID) -> Variant:
        """Timeout: 5 s.
        Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def list_variants(self, ctx: CallContext, product_id: UUID) -> Sequence[Variant]:
        """Variants of one product, ordered by variant code. Timeout: 5 s.
        Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...
