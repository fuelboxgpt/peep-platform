"""MOD-04 knowledge package registry ports (S1 §7.2 I-1 publish/resolve, I-7, I-8 publication).

Protocols only (CL-07). One call is one transaction; on any error nothing is written
(S1 §7.1). Every operation takes a ``CallContext`` (actor, correlation, causation, deadline,
cancellation; ``peep.shared.context``) and documents its default ``Timeout:``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from peep.shared.context import CallContext
from peep.shared.ids import PackageVersionRef


@dataclass(frozen=True)
class PackageManifest:
    package_id: str
    version: str
    package_type: str                      # lockfile A package_type enum
    declared_change_class: str             # PATCH | MINOR | MAJOR (D.9)
    depends_on: tuple[PackageVersionRef, ...]


@dataclass(frozen=True)
class PublishedPackage:
    ref: PackageVersionRef
    content_hash: str
    structure_hash: str | None             # topology packages only (S1 §4.6)


class PackageRegistry(Protocol):
    def publish_package(self, ctx: CallContext, manifest: PackageManifest, content: dict[str, Any],
                        idempotency_key: str) -> PublishedPackage:
        """Publish an immutable package version; topology content is validated by WP4A (I-8).

        Timeout: 60 s.
        Errors: PACKAGE_IMMUTABLE, PACKAGE_SCHEMA_INVALID, CHANGE_CLASS_UNDERDECLARED,
        EXPR_DIMENSION_ERROR, EXPR_UNKNOWN_FUNCTION, IDEMPOTENCY_KEY_REUSED, DEADLINE_EXCEEDED,
        OPERATION_CANCELLED
        """
        ...

    def resolve_package(self, ctx: CallContext, package_id: str, version: str) -> PublishedPackage:
        """Timeout: 5 s.
        Errors: PATH_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED
        """
        ...
