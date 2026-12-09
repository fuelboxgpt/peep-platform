"""MOD-05 design model ports: structure (WP4A, I-2/I-5/I-8) and parameters (WP3).

Protocols only (CL-07). Paths follow ``peep.shared.paths``; typed refs follow
``peep.shared.ids``. Every operation takes a ``CallContext`` (``peep.shared.context``) and
documents its default ``Timeout:``.

Transaction rule (S1 §7.1): one call is one transaction, and a call that raises writes
nothing. ``instantiate`` with an undetermined structure does not raise: it returns
``outcome=UNDETERMINED`` and persists only the finding (CX-CL-07-D-004, RESULT N-13).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any, Protocol

from peep.shared.context import CallContext
from peep.shared.ids import BindableRef, ContextRef, DesignRevisionId, EntityRef, TopologyRevisionRef


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str                       # ERROR | WARNING | INFO
    element_path: str | None = None
    message: str = ""


class InstantiationOutcome(str, Enum):
    INSTANTIATED = "INSTANTIATED"
    UNDETERMINED = "UNDETERMINED"


@dataclass(frozen=True)
class StagePort:
    """One stage-owned port of a ``StageInstance`` (schema ``ports`` item; PR-S1-010a)."""

    path: str
    port_type: str
    members: tuple[str, ...]


@dataclass(frozen=True)
class StageInstance:
    """As ``contracts/schemas/domain/stage_instance.schema.json``."""

    revision: DesignRevisionId
    stage_path: str
    topology_revision: TopologyRevisionRef
    outcome: InstantiationOutcome
    structure_hash: str
    instantiated_structure_hash: str | None   # None when UNDETERMINED
    counts: dict[str, int]
    findings: tuple[Finding, ...]
    ports: tuple[StagePort, ...] = ()       # stage-owned ports with their member terminals (PR-S1-010a)


@dataclass(frozen=True)
class ValidationReport:
    revision: DesignRevisionId
    findings: tuple[Finding, ...]


class StructureService(Protocol):
    """I-8 (WP4A ↔ WP2)."""

    def instantiate(self, ctx: CallContext, revision: DesignRevisionId, stage_slot_path: str,
                    topology: TopologyRevisionRef, configuration: dict[str, Any],
                    idempotency_key: str) -> StageInstance:
        """Create objects, ports, nets, memberships, registry rows and the lockfile B pin.

        Outcome INSTANTIATED: all of these rows are written, plus any CV findings.
        Outcome UNDETERMINED (a configuration value an applicability rule or index domain
        needs is missing, S1 §4.2): no structural, registry or lockfile rows are written;
        one STRUCTURE_UNDETERMINED finding per undetermined element is persisted and
        returned, and the counts are zero. A later instantiate with complete configuration
        replaces those findings. Never guesses a value (WP4A §16.5).

        Timeout: 60 s.
        Errors: REVISION_FROZEN, REVISION_NOT_EDITABLE, IDX_UNRESOLVED, PATH_SYNTAX,
        IDEMPOTENCY_KEY_REUSED, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def bind_ports(self, ctx: CallContext, revision: DesignRevisionId, a: EntityRef, b: EntityRef) -> EntityRef:
        """Bind two ports; union-find net unification (DR-019); CV-07.

        Timeout: 30 s.
        Errors: PORT_TYPE_INCOMPATIBLE, BINDING_EXISTS, REVISION_NOT_EDITABLE, DUPLICATE_QUANTITY_BINDING,
        DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def validate_structure(self, ctx: CallContext, revision: DesignRevisionId) -> ValidationReport:
        """CV-01…CV-12 and PORT_UNBOUND (GC-08); findings are data, stored as the system-scope report. Timeout: 60 s.

        The freeze precondition P3 needs this stored report to be current (N-76). Only bind_ports and this call refresh
        it: after instantiate, declare_not_connected or other structure writes, call validate_structure before submit
        (PR-S1-016).
        Errors: PATH_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def declare_not_connected(self, ctx: CallContext, revision: DesignRevisionId, terminal_path: str,
                              reason: str) -> EntityRef:
        """One declaration per terminal, with a reason. A terminal that is already declared and an empty reason are
        refused with a catalogued code (new with task UI-02; before, the database refused them); so is a terminal that is
        a member of a net (BINDING_EXISTS). Timeout: 10 s.
        Errors: TERMINAL_NOT_FOUND, PATH_SYNTAX, RESOURCE_EXISTS, REQ_SCHEMA_INVALID, REVISION_NOT_EDITABLE,
        REVISION_FROZEN, REVISION_CONFLICT, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def list_not_connected(self, ctx: CallContext, revision: DesignRevisionId) -> list[Any]:
        """Every declaration of the revision (id, terminal path, reason, actor), sorted by path. Read only. New with
        task UI-02 (proposal S2ST-N-04, not approved). Timeout: 5 s.
        Errors: REVISION_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...


class PathResolver(Protocol):
    """I-2 (WP4A → WP3). Read only."""

    def list_bindables(self, ctx: CallContext, revision: DesignRevisionId,
                       kind: str | None = None) -> Sequence[BindableRef]:
        """Timeout: 10 s.
        Errors: BINDABLE_TYPE_MISMATCH, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def resolve_path(self, ctx: CallContext, revision: DesignRevisionId, path: str) -> BindableRef | str:
        """Return the bindable, or the canonical terminal path (terminals are virtual).

        Timeout: 5 s.
        Errors: PATH_NOT_FOUND, PATH_SYNTAX, BINDABLE_TYPE_MISMATCH, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def electrical_location(self, ctx: CallContext, bindable: BindableRef) -> Sequence[EntityRef]:
        """Nets at the bindable's location. Timeout: 5 s.
        Errors: PATH_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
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


@dataclass(frozen=True)
class ParameterWrite:
    """One item of a batch upsert (NEW, CL-07b: N.2 ``PUT /revisions/{id}/parameters``). ``bindable`` is a canonical
    path or a ``BindableRef``; ``context`` a context key or a ``ContextRef``."""

    bindable: BindableRef | str
    definition_version: str
    context: ContextRef | str
    attributes: ParameterAttributes
    value: ParameterValue | None
    override_reason: str | None = None


class ParameterService(Protocol):
    """WP3 (S1 §7.2)."""

    def set_parameter(self, ctx: CallContext, revision: DesignRevisionId, bindable: BindableRef,
                      definition_version: str, context: ContextRef, attributes: ParameterAttributes,
                      value: ParameterValue | None) -> EntityRef:
        """Upsert one instance keyed (revision, bindable, definition version, context).

        Timeout: 10 s.
        Errors: UNIT_DIMENSION_MISMATCH, CONFIGURABILITY_VIOLATION, STATUS_NOT_PERMITTED,
        DUPLICATE_QUANTITY_BINDING, BINDABLE_TYPE_MISMATCH, LOCK_STAGE_PASSED, LEGACY_KEY_NOT_IDENTITY,
        REVISION_NOT_EDITABLE, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def set_parameters(self, ctx: CallContext, revision: DesignRevisionId,
                       items: Sequence[ParameterWrite]) -> Sequence[EntityRef]:
        """Batch upsert (NEW, CL-07b; N.2 ``PUT /revisions/{id}/parameters``): every item as ``set_parameter``, all in
        one transaction. Nothing is written when any item fails; the error's ``details["index"]`` names the item.

        Timeout: 10 s plus 1 s per item.
        Errors: REQ_SCHEMA_INVALID, UNIT_DIMENSION_MISMATCH, CONFIGURABILITY_VIOLATION, STATUS_NOT_PERMITTED,
        DUPLICATE_QUANTITY_BINDING, BINDABLE_TYPE_MISMATCH, LOCK_STAGE_PASSED, LEGACY_KEY_NOT_IDENTITY,
        REVISION_NOT_EDITABLE, REVISION_FROZEN, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def create_context(self, ctx: CallContext, revision: DesignRevisionId, context_type: str, key: str,
                       variables: dict[str, Any]) -> ContextRef:
        """A badly formed key is refused as undefined; a key the revision already has is refused as existing (the
        second is new with task UI-02, review finding 012, not approved). Timeout: 10 s.
        Errors: CONTEXT_UNDEFINED, RESOURCE_EXISTS, CONTEXT_VARIABLE_NOT_OPERATING, REVISION_NOT_EDITABLE,
        DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def create_envelope(self, ctx: CallContext, revision: DesignRevisionId, key: str, variables: dict[str, Any],
                        named_points: dict[str, dict[str, Any]]) -> Sequence[ContextRef]:
        """A badly formed envelope key or point name is refused as undefined; an envelope key or a point name the
        revision already has is refused as existing; an envelope without points is refused (these three are new with
        task UI-02, review finding 012, not approved). Timeout: 30 s.
        Errors: CONTEXT_VARIABLE_NOT_OPERATING, CONTEXT_UNDEFINED, RESOURCE_EXISTS, REQ_SCHEMA_INVALID,
        REVISION_NOT_EDITABLE, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def propose(self, ctx: CallContext, revision: DesignRevisionId, target: BindableRef, definition_version: str,
                value: ParameterValue, rationale: str, citations: Sequence[str]) -> EntityRef:
        """AI actors allowed (proposal records only). Timeout: 10 s.
        Errors: STATUS_NOT_PERMITTED, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...

    def adopt(self, ctx: CallContext, proposal: EntityRef, epistemic_status: str) -> EntityRef:
        """Human actor only. Timeout: 10 s.
        Errors: STATUS_NOT_PERMITTED, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...
