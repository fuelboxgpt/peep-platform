"""MOD-04 standard packages: ``iso26262`` and ``aspice`` as versioned STANDARD knowledge packages (PH-05 WT-2,
ADR-089 §4, ADR-090 item 6).

A standard package is one edition of a published standard as data: clause / process identifiers, work products,
tailoring rows and FMEDA targets, each with ``source_ref``. The file format is the locked
``contracts/schemas/domain/standard_package.schema.json``; files live in ``packages/standards/``. Nothing here states a
clause value: the loader only checks and stores what the file says (CLAUDE.md).

Publication writes one row of ``wp2.package_version`` (package_type ``STANDARD``, no projection, no dependencies), so
the content hash is the same ``sha256_hex`` of the canonical file every other package uses. ADR-089 §4 says a Mode B
design pins its standard packages in lockfile section A like any other package; ``StandardCatalogueImpl.resolve`` gives
the ``package_version_id`` that ``peep.revision.lockfile.pin_packages`` would take. **That pin is not built**: nothing at
submit or freeze calls ``resolve`` yet, so a frozen Mode B design does not name the edition of the standards it was
developed against, and a tag's ``base_practice`` is not checked against the ``aspice`` package. Recorded as open for the
next-phase package (PH-05 stage review R1 FND-004; owner answer A-55; register row OI-219). This module never writes
revision tables.
"""

from __future__ import annotations

import json
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg

from peep.db.session import unit_of_work
from peep.knowledge.loader import _path, _validator, load_file
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[3]
STANDARDS_DIR = ROOT / "packages" / "standards"
SCHEMA_ID = "https://peep.local/contracts/schemas/domain/standard_package.schema.json"
PACKAGE_TYPE = "STANDARD"
PACKAGE_IDS = ("iso26262", "aspice")


# ---------------------------------------------------------------------------------------------- validation
def schema_errors(pkg: Any) -> list[tuple[str, str]]:
    return [(_path(e.absolute_path), e.message) for e in _validator(SCHEMA_ID).iter_errors(pkg)]


def semantic_errors(pkg: dict[str, Any]) -> list[tuple[str, str]]:
    """What the schema cannot say: identifiers are unique, every reference resolves inside the package, one FMEDA
    target per ASIL, and only ``iso26262`` carries FMEDA targets (schema description of ``fmeda_targets``)."""
    out: list[tuple[str, str]] = []
    clauses: set[str] = set()
    for i, c in enumerate(pkg["clauses"]):
        if c["clause_id"] in clauses:
            out.append((f"$.clauses[{i}].clause_id", f"duplicate clause_id {c['clause_id']}"))
        clauses.add(c["clause_id"])
    seen: set[str] = set()
    for i, w in enumerate(pkg["work_products"]):
        if w["work_product_id"] in seen:
            out.append((f"$.work_products[{i}].work_product_id", f"duplicate work_product_id {w['work_product_id']}"))
        seen.add(w["work_product_id"])
        for j, ref in enumerate(w["clause_refs"]):
            if ref not in clauses:
                out.append((f"$.work_products[{i}].clause_refs[{j}]", f"unknown clause_id {ref}"))
    rows: set[tuple[str, str]] = set()
    for i, t in enumerate(pkg["tailoring"]):
        if t["clause_id"] not in clauses:
            out.append((f"$.tailoring[{i}].clause_id", f"unknown clause_id {t['clause_id']}"))
        if (t["clause_id"], t["method"]) in rows:
            out.append((f"$.tailoring[{i}]", f"duplicate tailoring row {t['clause_id']} / {t['method']}"))
        rows.add((t["clause_id"], t["method"]))
    asils: set[str] = set()
    for i, f in enumerate(pkg["fmeda_targets"]):
        if f["asil"] in asils:
            out.append((f"$.fmeda_targets[{i}].asil", f"duplicate FMEDA target for {f['asil']}"))
        asils.add(f["asil"])
    if pkg["package"] != "iso26262" and pkg["fmeda_targets"]:
        out.append(("$.fmeda_targets", "only the iso26262 package carries FMEDA targets"))
    return out


def problems(pkg: Any) -> list[tuple[str, str]]:
    """Every schema problem, or (schema-valid) every semantic problem; empty: the package may be published."""
    return schema_errors(pkg) or semantic_errors(pkg)


# ---------------------------------------------------------------------------------------------- publication
@dataclass(frozen=True)
class PublishedStandard:
    package_version_id: uuid.UUID
    package_id: str
    version: str
    content_hash: str
    action: str                      # PUBLISHED | ALREADY_PUBLISHED


def publish_standard(conn: psycopg.Connection, pkg: dict[str, Any], *, publisher: uuid.UUID,
                     tenant_id: uuid.UUID) -> PublishedStandard:
    """Check and publish ``pkg`` as a TENANT package inside the caller's open ``peep_wp2`` unit of work.

    Publishing the same content again is a no-op (ALREADY_PUBLISHED). Raises PortError PACKAGE_SCHEMA_INVALID with every
    problem in ``details['problems']``, or PACKAGE_IMMUTABLE when the version is published with other content.
    """
    caller = conn.execute("SELECT current_user").fetchone()[0]
    if caller != "peep_wp2":
        raise PortError("FORBIDDEN", f"publishing a TENANT package needs role peep_wp2, not {caller}")
    found = problems(pkg)
    if found:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(found)} problem(s) in the standard package",
                        details={"problems": found})
    content_hash = sha256_hex(pkg)
    row = conn.execute("SELECT id, content_hash FROM wp2.package_version WHERE tenant_id = %s AND package_id = %s "
                       "AND version = %s", (tenant_id, pkg["package"], pkg["version"])).fetchone()
    if row:
        if row[1].strip() != content_hash:
            raise PortError("PACKAGE_IMMUTABLE", f"{pkg['package']}@{pkg['version']} is published with other content; "
                                                 "a changed package needs a new version")
        return PublishedStandard(row[0], pkg["package"], pkg["version"], content_hash, "ALREADY_PUBLISHED")
    pv = uuid.uuid4()
    conn.execute(
        "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, declared_change_class, "
        "content, content_hash, structure_hash, published_by) VALUES (%s,'TENANT',%s,%s,%s,%s,%s,%s,%s,NULL,%s)",
        (pv, tenant_id, pkg["package"], pkg["version"], PACKAGE_TYPE, pkg["change_class"], json.dumps(pkg), content_hash,
         publisher))
    return PublishedStandard(pv, pkg["package"], pkg["version"], content_hash, "PUBLISHED")


def shipped_files(directory: Path = STANDARDS_DIR) -> list[Path]:
    """The standard package files of an install, e.g. ``iso26262.v2018.json`` (the file name carries the edition)."""
    return sorted(Path(directory).glob("*.json")) if Path(directory).is_dir() else []


def publish_shipped_standards(conn: psycopg.Connection, *, tenant_id: uuid.UUID, publisher: uuid.UUID,
                              directory: Path = STANDARDS_DIR) -> list[PublishedStandard]:
    """Publish every file of ``directory`` for the tenant, one transaction per file. Raises on the first file that
    cannot be read or published (the files before it stay published); an empty directory is PACKAGE_SCHEMA_INVALID."""
    files = shipped_files(directory)
    if not files:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"no standard package files in {directory}")
    out = []
    for f in files:
        try:
            pkg = load_file(f)
        except (OSError, ValueError) as e:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"{f.name} cannot be read: {type(e).__name__}: {e}") from e
        with unit_of_work(conn, "peep_wp2", tenant_id) as u:
            out.append(publish_standard(u, pkg, publisher=publisher, tenant_id=tenant_id))
    return out


# ---------------------------------------------------------------------------------------------- reads
@dataclass(frozen=True)
class StandardSummary:
    package_version_id: uuid.UUID
    package_id: str
    version: str
    title: str
    edition: str
    content_hash: str


@dataclass(frozen=True)
class Standard:
    summary: StandardSummary
    content: dict[str, Any]

    def work_products_of(self, clause_id: str) -> list[str]:
        return [w["work_product_id"] for w in self.content["work_products"] if clause_id in w["clause_refs"]]


class StandardCatalogueImpl:
    """Read-only view of the STANDARD packages a tenant can use (its own and SYSTEM ones; row-level security)."""

    _COLUMNS = "id, package_id, version, content->>'title', content->>'edition', content_hash"

    def __init__(self, conn: psycopg.Connection, tenant_id: uuid.UUID):
        self.conn = conn
        self.tenant = tenant_id

    @staticmethod
    def _summary(r) -> StandardSummary:
        return StandardSummary(r[0], r[1], r[2], r[3], r[4], r[5].strip())

    def list_standards(self, ctx: CallContext) -> list[StandardSummary]:
        """Timeout: 5 s. Errors: DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("list_standards")
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            # the tenant's own package hides a SYSTEM package of the same id and version (N-30)
            rows = c.execute(f"SELECT DISTINCT ON (package_id, version) {self._COLUMNS} FROM wp2.package_version "
                             "WHERE package_type = %s ORDER BY package_id, version, (tenant_id IS NULL)",
                             (PACKAGE_TYPE,)).fetchall()
        return [self._summary(r) for r in rows]

    def get_standard(self, ctx: CallContext, package_id: str, version: str) -> Standard:
        """Timeout: 5 s. Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("get_standard")
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            r = c.execute(f"SELECT {self._COLUMNS}, content FROM wp2.package_version WHERE package_type = %s "
                          "AND package_id = %s AND version = %s ORDER BY (tenant_id IS NULL) LIMIT 1",
                          (PACKAGE_TYPE, package_id, version)).fetchone()
        if not r:
            raise PortError("RESOURCE_NOT_FOUND", f"standard package {package_id}@{version} is not loaded",
                            details={"package_id": package_id, "version": version})
        return Standard(self._summary(r), r[6])

    def resolve(self, ctx: CallContext, package_id: str, version: str) -> StandardSummary:
        """The package version to pin in lockfile section A (``peep.revision.lockfile.pin_packages``).

        Timeout: 5 s. Errors: RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        return self.get_standard(ctx, package_id, version).summary


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings

    directory = Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else STANDARDS_DIR
    settings = Settings.from_env()
    try:
        with psycopg.connect(settings.database_dsn) as conn:
            for p in publish_shipped_standards(conn, tenant_id=settings.identity.tenant_id,
                                               publisher=settings.identity.user_id, directory=directory):
                print(f"{p.action:<18} {p.package_id}@{p.version}", flush=True)
    except PortError as e:
        print(f"standard packages INCOMPLETE: {e.code}: {e.message} {(e.details or {}).get('problems', '')}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
