"""Typed identifiers (S1 Rev 0.2 §7.1, §6.2).

No operation accepts a bare UUID where the target kind is known. Tenancy is not part of a
reference: the provider takes the tenant from the authenticated session (Part V.3), and the
database checks it through tenant-scoped foreign keys (RC-059).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import NewType
from uuid import UUID

DesignRevisionId = NewType("DesignRevisionId", UUID)
VariantId = NewType("VariantId", UUID)
ActorId = NewType("ActorId", UUID)


class MutabilityClass(str, Enum):
    CONTENT = "CONTENT"
    RECORD = "RECORD"


class EntityKind(str, Enum):
    """S1 §6.2 kinds for S1/S2, with owner and mutability class in ``KIND_INFO``."""

    DESIGN_OBJECT = "DESIGN_OBJECT"
    PORT_INSTANCE = "PORT_INSTANCE"
    PORT_BINDING = "PORT_BINDING"
    NET_INSTANCE = "NET_INSTANCE"
    TERMINAL_NC_DECLARATION = "TERMINAL_NC_DECLARATION"
    OPERATING_ENVELOPE = "OPERATING_ENVELOPE"      # NEW (CX-CL-11d-D-001): R-08 registers envelopes
    OPERATING_CONTEXT = "OPERATING_CONTEXT"
    PARAMETER_INSTANCE = "PARAMETER_INSTANCE"
    CONSTRAINT_INSTANCE = "CONSTRAINT_INSTANCE"
    METHOD_RESOLUTION = "METHOD_RESOLUTION"
    ANALYSIS_REQUEST = "ANALYSIS_REQUEST"          # NEW (S2-METH, DR-055 item 3): one analysis of the plan
    REQUIREMENT_ALLOCATION = "REQUIREMENT_ALLOCATION"
    REQUIREMENT_REVISION = "REQUIREMENT_REVISION"
    PARAMETER_PROPOSAL = "PARAMETER_PROPOSAL"
    CONSTRAINT_RESULT = "CONSTRAINT_RESULT"
    CALCULATION_RUN = "CALCULATION_RUN"
    EVIDENCE_REFERENCE = "EVIDENCE_REFERENCE"
    FREEZE_EVALUATION = "FREEZE_EVALUATION"
    ASSESSMENT_RECORD = "ASSESSMENT_RECORD"


#: kind -> (owner work package, mutability class). S1 §6.2.
KIND_INFO: dict[EntityKind, tuple[str, MutabilityClass]] = {
    EntityKind.DESIGN_OBJECT: ("WP4A", MutabilityClass.CONTENT),
    EntityKind.PORT_INSTANCE: ("WP4A", MutabilityClass.CONTENT),
    EntityKind.PORT_BINDING: ("WP4A", MutabilityClass.CONTENT),
    EntityKind.NET_INSTANCE: ("WP4A", MutabilityClass.CONTENT),
    EntityKind.TERMINAL_NC_DECLARATION: ("WP4A", MutabilityClass.CONTENT),
    EntityKind.OPERATING_ENVELOPE: ("WP3", MutabilityClass.CONTENT),
    EntityKind.OPERATING_CONTEXT: ("WP3", MutabilityClass.CONTENT),
    EntityKind.PARAMETER_INSTANCE: ("WP3", MutabilityClass.CONTENT),
    EntityKind.CONSTRAINT_INSTANCE: ("WP5", MutabilityClass.CONTENT),
    EntityKind.METHOD_RESOLUTION: ("WP5", MutabilityClass.CONTENT),
    EntityKind.ANALYSIS_REQUEST: ("WP5", MutabilityClass.CONTENT),
    EntityKind.REQUIREMENT_ALLOCATION: ("WP5", MutabilityClass.CONTENT),
    EntityKind.REQUIREMENT_REVISION: ("WP2", MutabilityClass.CONTENT),
    EntityKind.PARAMETER_PROPOSAL: ("WP3", MutabilityClass.RECORD),
    EntityKind.CONSTRAINT_RESULT: ("WP5", MutabilityClass.RECORD),
    EntityKind.CALCULATION_RUN: ("WP5", MutabilityClass.RECORD),      # S1 §6.2 says WP2; M_data wp5 (S2RB-N-01)
    EntityKind.EVIDENCE_REFERENCE: ("WP2", MutabilityClass.RECORD),
    EntityKind.FREEZE_EVALUATION: ("WP2", MutabilityClass.RECORD),
    EntityKind.ASSESSMENT_RECORD: ("WP2", MutabilityClass.RECORD),
}

BINDABLE_KINDS = frozenset({EntityKind.DESIGN_OBJECT, EntityKind.PORT_INSTANCE, EntityKind.NET_INSTANCE})


@dataclass(frozen=True)
class EntityRef:
    """EntityRef<K> = {id, kind, revision} (S1 §7.1)."""

    id: UUID
    kind: EntityKind
    revision: DesignRevisionId


@dataclass(frozen=True)
class BindableRef(EntityRef):
    def __post_init__(self) -> None:
        if self.kind not in BINDABLE_KINDS:
            raise ValueError("BINDABLE_TYPE_MISMATCH: " + self.kind.value)


@dataclass(frozen=True)
class ContextRef(EntityRef):
    def __post_init__(self) -> None:
        if self.kind is not EntityKind.OPERATING_CONTEXT:
            raise ValueError("ContextRef must have kind OPERATING_CONTEXT")


_SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_PACKAGE_ID = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_*]+)*$")
_TOPOLOGY_REF = re.compile(r"^([a-z][a-z0-9_.]*)/([a-z0-9_]+)@((0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*))$")


@dataclass(frozen=True)
class PackageVersionRef:
    package_id: str
    semver: str

    def __post_init__(self) -> None:
        if not _PACKAGE_ID.match(self.package_id) or not _SEMVER.match(self.semver):
            raise ValueError(f"invalid package version reference {self.package_id}@{self.semver}")


@dataclass(frozen=True)
class TopologyRevisionRef:
    """``"<key>/<variant>@<semver>"``, e.g. ``conv.example/variant@1.0.0`` (S1 §7.1)."""

    text: str

    def __post_init__(self) -> None:
        if not _TOPOLOGY_REF.match(self.text):
            raise ValueError(f"invalid topology revision reference {self.text!r}")

    @property
    def key(self) -> str:
        return self.text.split("/")[0]
