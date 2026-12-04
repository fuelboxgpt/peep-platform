"""MOD-04 knowledge package registry ports (S1 §7.2 I-1 publish/resolve, I-7, I-8 publication).

Protocols only (CL-07). Implementations arrive in CL-11. One call is one transaction; on
any error nothing is written (S1 §7.1).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from peep.shared.actors import Actor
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
    def publish_package(self, manifest: PackageManifest, content: dict[str, Any], actor: Actor,
                        idempotency_key: str) -> PublishedPackage:
        """Publish an immutable package version; topology content is validated by WP4A (I-8).

        Errors: PACKAGE_IMMUTABLE, PACKAGE_SCHEMA_INVALID, CHANGE_CLASS_UNDERDECLARED,
        EXPR_DIMENSION_ERROR, EXPR_UNKNOWN_FUNCTION, IDEMPOTENCY_KEY_REUSED
        """
        ...

    def resolve_package(self, package_id: str, version: str) -> PublishedPackage:
        """Errors: PATH_NOT_FOUND"""
        ...
