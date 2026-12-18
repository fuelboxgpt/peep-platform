"""MOD-04 knowledge package type SYMBOL_LIBRARY: library symbols of MM-09.02 (task S6-SCH; Rev 3.0 I.1 "symbol
libraries (knowledge)", I.2 SymbolDefinition).

A symbol library is versioned, hash-pinned data like every knowledge package: one row of ``wp2.package_version``
(package_type ``SYMBOL_LIBRARY``, no projection). The file format is ``contracts/schemas/domain/symbol_library.schema.json``;
files live in ``packages/symbols/``. Only FIXTURE symbols ship in this task: no manufacturer pinout is invented
(CLAUDE.md). A symbol instance names its definition ``package@version:SYMBOL``; ``symbol_definition`` resolves that
reference for the tenant (its own package hides a SYSTEM package of the same id and version, as for standards).
"""

from __future__ import annotations

import json
import re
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
SYMBOLS_DIR = ROOT / "packages" / "symbols"
SCHEMA_ID = "https://peep.local/contracts/schemas/domain/symbol_library.schema.json"
PACKAGE_TYPE = "SYMBOL_LIBRARY"
SYMBOL_REF = re.compile(r"^([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*)@((?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)):"
                        r"([A-Z][A-Z0-9_]{0,63})$")


# ---------------------------------------------------------------------------------------------- validation
def schema_errors(pkg: Any) -> list[tuple[str, str]]:
    return [(_path(e.absolute_path), e.message) for e in _validator(SCHEMA_ID).iter_errors(pkg)]


def semantic_errors(pkg: dict[str, Any]) -> list[tuple[str, str]]:
    """What the schema cannot say: symbol keys unique; pin numbers unique per symbol; a pin's unit within the symbol's
    units; a topology terminal realised by at most one pin of a symbol."""
    out: list[tuple[str, str]] = []
    keys: set[str] = set()
    for i, s in enumerate(pkg["symbols"]):
        if s["key"] in keys:
            out.append((f"$.symbols[{i}].key", f"duplicate symbol key {s['key']}"))
        keys.add(s["key"])
        numbers: set[str] = set()
        terminals: set[str] = set()
        for j, p in enumerate(s["pins"]):
            if p["number"] in numbers:
                out.append((f"$.symbols[{i}].pins[{j}].number", f"duplicate pin number {p['number']} in {s['key']}"))
            numbers.add(p["number"])
            if p.get("unit", 1) > s.get("units", 1):
                out.append((f"$.symbols[{i}].pins[{j}].unit", f"unit {p.get('unit')} > units {s.get('units', 1)}"))
            if "terminal" in p:
                if p["terminal"] in terminals:
                    out.append((f"$.symbols[{i}].pins[{j}].terminal",
                                f"terminal {p['terminal']} realised by two pins of {s['key']}"))
                terminals.add(p["terminal"])
    return out


def problems(pkg: Any) -> list[tuple[str, str]]:
    """Every schema problem, or (schema-valid) every semantic problem; empty: the package may be published."""
    return schema_errors(pkg) or semantic_errors(pkg)


# ---------------------------------------------------------------------------------------------- publication
@dataclass(frozen=True)
class PublishedLibrary:
    package_version_id: uuid.UUID
    package_id: str
    version: str
    content_hash: str
    action: str                      # PUBLISHED | ALREADY_PUBLISHED


def publish_symbol_library(conn: psycopg.Connection, pkg: dict[str, Any], *, publisher: uuid.UUID,
                           tenant_id: uuid.UUID) -> PublishedLibrary:
    """Check and publish ``pkg`` as a TENANT package inside the caller's open ``peep_wp2`` unit of work. The same
    content again is a no-op (ALREADY_PUBLISHED). Errors: PACKAGE_SCHEMA_INVALID (every problem in
    ``details['problems']``), PACKAGE_IMMUTABLE (the version is published with other content), FORBIDDEN."""
    caller = conn.execute("SELECT current_user").fetchone()[0]
    if caller != "peep_wp2":
        raise PortError("FORBIDDEN", f"publishing a TENANT package needs role peep_wp2, not {caller}")
    found = problems(pkg)
    if found:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(found)} problem(s) in the symbol library",
                        details={"problems": found})
    content_hash = sha256_hex(pkg)
    row = conn.execute("SELECT id, content_hash FROM wp2.package_version WHERE tenant_id = %s AND package_id = %s "
                       "AND version = %s", (tenant_id, pkg["package"], pkg["version"])).fetchone()
    if row:
        if row[1].strip() != content_hash:
            raise PortError("PACKAGE_IMMUTABLE", f"{pkg['package']}@{pkg['version']} is published with other content; "
                                                 "a changed library needs a new version")
        return PublishedLibrary(row[0], pkg["package"], pkg["version"], content_hash, "ALREADY_PUBLISHED")
    pv = uuid.uuid4()
    conn.execute(
        "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, declared_change_class, "
        "content, content_hash, structure_hash, published_by) VALUES (%s,'TENANT',%s,%s,%s,%s,%s,%s,%s,NULL,%s)",
        (pv, tenant_id, pkg["package"], pkg["version"], PACKAGE_TYPE, pkg["change_class"], json.dumps(pkg), content_hash,
         publisher))
    return PublishedLibrary(pv, pkg["package"], pkg["version"], content_hash, "PUBLISHED")


def publish_shipped_libraries(conn: psycopg.Connection, *, tenant_id: uuid.UUID, publisher: uuid.UUID,
                              directory: Path = SYMBOLS_DIR) -> list[PublishedLibrary]:
    """Publish every file of ``directory`` for the tenant, one transaction per file."""
    files = sorted(Path(directory).glob("*.json")) if Path(directory).is_dir() else []
    if not files:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"no symbol library files in {directory}")
    out = []
    for f in files:
        try:
            pkg = load_file(f)
        except (OSError, ValueError) as e:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"{f.name} cannot be read: {type(e).__name__}: {e}") from e
        with unit_of_work(conn, "peep_wp2", tenant_id) as u:
            out.append(publish_symbol_library(u, pkg, publisher=publisher, tenant_id=tenant_id))
    return out


# ---------------------------------------------------------------------------------------------- reads
@dataclass(frozen=True)
class SymbolPin:
    number: str
    name: str
    electrical_type: str
    functional_role: str | None
    terminal: str | None
    unit: int


@dataclass(frozen=True)
class SymbolDefinition:
    ref: str                          # package@version:SYMBOL
    package_version_id: uuid.UUID
    key: str
    refdes_prefix: str
    units: int
    fixture: bool
    pins: tuple[SymbolPin, ...]

    def pins_of_unit(self, unit: int) -> tuple[SymbolPin, ...]:
        return tuple(p for p in self.pins if p.unit == unit)


def parse_ref(ref: str) -> tuple[str, str, str]:
    m = SYMBOL_REF.match(ref or "")
    if not m:
        raise PortError("REQ_SCHEMA_INVALID", f"symbol reference {ref!r} is not package@x.y.z:SYMBOL",
                        details={"field": "symbol_ref"})
    return m.group(1), m.group(2), m.group(3)


def symbol_definition(c, ref: str) -> SymbolDefinition:
    """The symbol definition a reference names, from the SYMBOL_LIBRARY packages the tenant sees. Call as
    ``peep_wp2`` (WP2 owns ``wp2.package_version``). Errors: REQ_SCHEMA_INVALID, RESOURCE_NOT_FOUND."""
    package, version, key = parse_ref(ref)
    row = c.execute("SELECT id, content FROM wp2.package_version WHERE package_type = %s AND package_id = %s "
                    "AND version = %s ORDER BY (tenant_id IS NULL) LIMIT 1", (PACKAGE_TYPE, package, version)).fetchone()
    if row is None:
        raise PortError("RESOURCE_NOT_FOUND", f"symbol library {package}@{version} is not loaded",
                        details={"kind": "symbol library", "id": f"{package}@{version}"})
    sym = next((s for s in row[1]["symbols"] if s["key"] == key), None)
    if sym is None:
        raise PortError("RESOURCE_NOT_FOUND", f"symbol {key} is not in {package}@{version}",
                        details={"kind": "symbol", "id": ref})
    pins = tuple(SymbolPin(p["number"], p["name"], p["electrical_type"], p.get("functional_role"), p.get("terminal"),
                           p.get("unit", 1)) for p in sym["pins"])
    return SymbolDefinition(ref, row[0], key, sym["refdes_prefix"], sym.get("units", 1), bool(row[1]["fixture"]), pins)


@dataclass(frozen=True)
class LibrarySummary:
    package_version_id: uuid.UUID
    package_id: str
    version: str
    fixture: bool
    symbols: tuple[str, ...]
    content_hash: str


class SymbolLibraryCatalogueImpl:
    """Read-only view of the SYMBOL_LIBRARY packages a tenant can use (its own and SYSTEM ones; row-level security)."""

    def __init__(self, conn: psycopg.Connection, tenant_id: uuid.UUID):
        self.conn = conn
        self.tenant = tenant_id

    def list_libraries(self, ctx: CallContext) -> list[LibrarySummary]:
        """Timeout: 5 s. Errors: DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("list_symbol_libraries")
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            rows = c.execute("SELECT DISTINCT ON (package_id, version) id, package_id, version, content, content_hash "
                             "FROM wp2.package_version WHERE package_type = %s "
                             "ORDER BY package_id, version, (tenant_id IS NULL)", (PACKAGE_TYPE,)).fetchall()
        return [LibrarySummary(r[0], r[1], r[2], bool(r[3]["fixture"]), tuple(s["key"] for s in r[3]["symbols"]),
                               r[4].strip()) for r in rows]

    def get_symbol(self, ctx: CallContext, ref: str) -> SymbolDefinition:
        """Timeout: 5 s. Errors: REQ_SCHEMA_INVALID, RESOURCE_NOT_FOUND, DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("get_symbol")
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            return symbol_definition(c, ref)


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings

    directory = Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else SYMBOLS_DIR
    settings = Settings.from_env()
    try:
        with psycopg.connect(settings.database_dsn) as conn:
            for p in publish_shipped_libraries(conn, tenant_id=settings.identity.tenant_id,
                                               publisher=settings.identity.user_id, directory=directory):
                print(f"{p.action:<18} {p.package_id}@{p.version}", flush=True)
    except PortError as e:
        print(f"symbol libraries INCOMPLETE: {e.code}: {e.message} {(e.details or {}).get('problems', '')}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
