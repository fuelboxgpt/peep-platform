"""MOD-05 design model ports: structure (WP4A, I-2/I-5/I-8) and parameters (WP3).

Protocols only (CL-07). Paths follow ``peep.shared.paths``; typed refs follow
``peep.shared.ids``. One call is one transaction; nothing is written on error (S1 §7.1).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from peep.shared.actors import Actor
from peep.shared.ids import BindableRef, ContextRef, DesignRevisionId, EntityRef, TopologyRevisionRef


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str                       # ERROR | WARNING | INFO
    element_path: str | None = None
    message: str = ""


@dataclass(frozen=True)
class StageInstance:
    """As ``contracts/schemas/domain/stage_instance.schema.json``."""

    revision: DesignRevisionId
    stage_path: str
    topology_revision: TopologyRevisionRef
    structure_hash: str
    instantiated_structure_hash: str
    counts: dict[str, int]
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class ValidationReport:
    revision: DesignRevisionId
    findings: tuple[Finding, ...]


class StructureService(Protocol):
    """I-8 (WP4A ↔ WP2)."""

    def instantiate(self, revision: DesignRevisionId, stage_slot_path: str, topology: TopologyRevisionRef,
                    configuration: dict[str, Any], actor: Actor, idempotency_key: str) -> StageInstance:
        """Create objects, ports, nets, memberships, registry rows and the lockfile B pin.

        Errors: REVISION_FROZEN, REVISION_NOT_EDITABLE, STRUCTURE_UNDETERMINED, IDX_UNRESOLVED,
        PATH_SYNTAX, IDEMPOTENCY_KEY_REUSED
        """
        ...

    def bind_ports(self, revision: DesignRevisionId, a: EntityRef, b: EntityRef, actor: Actor) -> EntityRef:
        """Bind two ports; union-find net unification (DR-019); CV-07.

        Errors: PORT_TYPE_INCOMPATIBLE, BINDING_EXISTS, REVISION_NOT_EDITABLE, DUPLICATE_QUANTITY_BINDING
        """
        ...

    def validate_structure(self, revision: DesignRevisionId) -> ValidationReport:
        """CV-01…CV-12; findings are data. Errors: PATH_NOT_FOUND"""
        ...

    def declare_not_connected(self, revision: DesignRevisionId, terminal_path: str, reason: str,
                              actor: Actor) -> EntityRef:
        """Errors: TERMINAL_NOT_FOUND, REVISION_NOT_EDITABLE"""
        ...


class PathResolver(Protocol):
    """I-2 (WP4A → WP3)."""

    def list_bindables(self, revision: DesignRevisionId, kind: str | None = None) -> Sequence[BindableRef]:
        """Errors: BINDABLE_TYPE_MISMATCH"""
        ...

    def resolve_path(self, revision: DesignRevisionId, path: str) -> BindableRef | str:
        """Return the bindable, or the canonical terminal path (terminals are virtual).

        Errors: PATH_NOT_FOUND, PATH_SYNTAX, BINDABLE_TYPE_MISMATCH
        """
        ...

    def electrical_location(self, bindable: BindableRef) -> Sequence[EntityRef]:
        """Nets at the bindable's location. Errors: PATH_NOT_FOUND"""
        ...


@dataclass(frozen=True)
class ParameterValue:
    """Value part of ``parameter_instance.schema.json``. All fields None for UNKNOWN."""

    value_form: str
    num: float | None = None
    lo: float | None = None
    hi: float | None = None
    bool_val: bool | None = None
    enum_val: str | None = None
    unit: str | None = None


@dataclass(frozen=True)
class ParameterAttributes:
    behaviour: str
    configurability: str
    lock_stage: str
    epistemic_status: str
    provenance: str
    fixed_level: str | None = None
    source_ref: str | None = None
    missing_data_reason: str | None = None


class ParameterService(Protocol):
    """WP3 (S1 §7.2)."""

    def set_parameter(self, revision: DesignRevisionId, bindable: BindableRef, definition_version: str,
                      context: ContextRef, attributes: ParameterAttributes, value: ParameterValue | None,
                      actor: Actor) -> EntityRef:
        """Upsert one instance keyed (revision, bindable, definition version, context).

        Errors: UNIT_DIMENSION_MISMATCH, CONFIGURABILITY_VIOLATION, STATUS_NOT_PERMITTED,
        DUPLICATE_QUANTITY_BINDING, BINDABLE_TYPE_MISMATCH, LOCK_STAGE_PASSED, LEGACY_KEY_NOT_IDENTITY,
        REVISION_NOT_EDITABLE
        """
        ...

    def create_context(self, revision: DesignRevisionId, context_type: str, key: str,
                       variables: dict[str, Any], actor: Actor) -> ContextRef:
        """Errors: CONTEXT_VARIABLE_NOT_OPERATING, REVISION_NOT_EDITABLE"""
        ...

    def create_envelope(self, revision: DesignRevisionId, key: str, variables: dict[str, Any],
                        named_points: dict[str, dict[str, Any]], actor: Actor) -> Sequence[ContextRef]:
        """Errors: CONTEXT_VARIABLE_NOT_OPERATING, REVISION_NOT_EDITABLE"""
        ...

    def propose(self, revision: DesignRevisionId, target: BindableRef, definition_version: str,
                value: ParameterValue, rationale: str, citations: Sequence[str], actor: Actor) -> EntityRef:
        """AI actors allowed (proposal records only). Errors: STATUS_NOT_PERMITTED"""
        ...

    def adopt(self, proposal: EntityRef, epistemic_status: str, actor: Actor) -> EntityRef:
        """Human actor only. Errors: STATUS_NOT_PERMITTED"""
        ...
