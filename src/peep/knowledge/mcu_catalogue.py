"""MM-04.09 MCU/DSP capability catalogue: MCU_CATALOGUE knowledge packages (Rev 3.0 J.2; task S7-CAT, ADR-114).

One package is one MCU family as data: devices with their silicon revisions and errata, package pins and pin
functions, peripherals with capabilities validated per type, clock tree, memory regions and the interconnect (timer to
ADC trigger, comparator to break). The file format is ``contracts/schemas/domain/mcu_catalogue.schema.json``; files live
in ``packages/mcu/``. Nothing here states a vendor value: the loader only checks and stores what a file says, and
every fact is either labelled FIXTURE or names its source (document, revision, section). A value that is not given is
UNKNOWN and is never defaulted (CLAUDE.md).

Publication writes one row of ``wp2.package_version`` (package_type ``MCU_CATALOGUE``, no projection and no
dependencies), as standard packages do (``peep.knowledge.standards``), so the content hash is the same ``sha256_hex`` of
the canonical file (keys sorted, so the order of keys in the file does not change it). The read side is
``peep.firmware.catalogue``. Pinning a catalogue version in lockfile section A is not built here (S7-ALLOC, OI-273);
``resolve`` in the read side gives the ``package_version_id`` such a pin would take.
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
from peep.shared.canonical import CanonicalJsonError, sha256_hex
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[3]
MCU_DIR = ROOT / "packages" / "mcu"
SCHEMA_ID = "https://peep.local/contracts/schemas/domain/mcu_catalogue.schema.json"
PACKAGE_TYPE = "MCU_CATALOGUE"
#: Statuses a FIXTURE row may carry: test data is never verified, characterised or approved (S3-COMP rule, RC-095).
FIXTURE_STATUSES = frozenset({"UNPARSED", "EXTRACTED", "REVIEW_REQUIRED"})


# ---------------------------------------------------------------------------------------------- validation
def schema_errors(pkg: Any) -> list[tuple[str, str]]:
    return [(_path(e.absolute_path), e.message) for e in _validator(SCHEMA_ID).iter_errors(pkg)]


def _walk_provenance(node: Any, path: str, out: list[tuple[str, str]]) -> None:
    """A FIXTURE provenance never claims a status that needs a human check against a source."""
    if isinstance(node, dict):
        if node.get("label") == "FIXTURE" and node.get("status") not in FIXTURE_STATUSES:
            allowed = ", ".join(sorted(FIXTURE_STATUSES))
            out.append((path, f"FIXTURE data cannot have status {node.get('status')}; allowed: {allowed}"))
        for k, v in node.items():
            _walk_provenance(v, f"{path}.{k}", out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk_provenance(v, f"{path}[{i}]", out)


def semantic_errors(pkg: dict[str, Any]) -> list[tuple[str, str]]:
    """What the schema cannot say: keys are unique, every reference resolves inside the device, the package id names
    the family, and FIXTURE rows do not claim a verified status."""
    out: list[tuple[str, str]] = []

    def dup(items: list[str], path: str, what: str) -> None:
        seen: set[str] = set()
        for i, k in enumerate(items):
            if k in seen:
                out.append((f"{path}[{i}]", f"duplicate {what} {k}"))
            seen.add(k)

    if pkg["package"] != f"mcu.{pkg['family']['key']}":
        out.append(("$.package", f"package id {pkg['package']} must be mcu.{pkg['family']['key']} (the family key)"))
    dup([d["device_key"] for d in pkg["devices"]], "$.devices", "device_key")
    for di, d in enumerate(pkg["devices"]):
        dp = f"$.devices[{di}]"
        periph = [p["key"] for p in d["peripherals"]]
        dup(periph, dp + ".peripherals", "peripheral key")
        known = set(periph)
        dup([r["revision"] for r in d["silicon_revisions"]], dp + ".silicon_revisions", "silicon revision")
        errata: list[str] = []
        for ri, r in enumerate(d["silicon_revisions"]):
            dup([e["id"] for e in r["errata"]], f"{dp}.silicon_revisions[{ri}].errata", "erratum id")
            for ei, e in enumerate(r["errata"]):
                errata.append(e["id"])
                if e["peripheral"] != "*" and e["peripheral"] not in known:
                    out.append((f"{dp}.silicon_revisions[{ri}].errata[{ei}].peripheral",
                                f"unknown peripheral {e['peripheral']} (an instance key of the device, or * for the whole device)"))
        dup(errata, dp + ".silicon_revisions", "erratum id across revisions")
        dup([p["package_key"] for p in d["package_options"]], dp + ".package_options", "package_key")
        for pi, po in enumerate(d["package_options"]):
            dup([p["pin_id"] for p in po["pins"]], f"{dp}.package_options[{pi}].pins", "pin_id")
            for xi, pin in enumerate(po["pins"]):
                for fi, fn in enumerate(pin["functions"]):
                    if fn["peripheral"] not in known:
                        out.append((f"{dp}.package_options[{pi}].pins[{xi}].functions[{fi}].peripheral",
                                    f"unknown peripheral {fn['peripheral']}"))
        ct = d["clock_tree"]
        dup([x["key"] for x in ct["sources"] + ct["plls"] + ct["domains"]], dp + ".clock_tree", "clock key")
        for ci, dom in enumerate(ct["domains"]):
            for pk in dom["peripherals"]:
                if pk not in known:
                    out.append((f"{dp}.clock_tree.domains[{ci}].peripherals", f"unknown peripheral {pk}"))
        dup([m["key"] for m in d["memory"]], dp + ".memory", "memory key")
        for ii, route in enumerate(d["interconnect"]):
            for end in ("from", "to"):
                if route[end] not in known:
                    out.append((f"{dp}.interconnect[{ii}].{end}", f"unknown peripheral {route[end]}"))
    _walk_provenance(pkg, "$", out)
    return out


def problems(pkg: Any) -> list[tuple[str, str]]:
    """Every schema problem, or (schema-valid) every semantic problem; empty: the package may be published."""
    if not isinstance(pkg, dict):
        return [("$", "a catalogue package is a JSON object")]
    from peep.firmware.toolchain import untranslatable

    found = untranslatable(pkg) or schema_errors(pkg) or semantic_errors(pkg)
    if found:
        return found
    try:                                      # a number the canonical form refuses (NaN, infinity, beyond 2**53) is a problem
        content_hash(pkg)
    except CanonicalJsonError as e:
        return [("$", f"not representable as canonical JSON: {e}")]
    return []


def content_hash(pkg: dict[str, Any]) -> str:
    """SHA-256 of the canonical JSON of the whole file (sorted keys: key order in the file never changes it, LS-03)."""
    return sha256_hex(pkg)


# ---------------------------------------------------------------------------------------------- publication
@dataclass(frozen=True)
class PublishedCatalogue:
    package_version_id: uuid.UUID
    package_id: str
    version: str
    content_hash: str
    action: str                      # PUBLISHED | ALREADY_PUBLISHED


def publish_catalogue(conn: psycopg.Connection, pkg: dict[str, Any], *, publisher: uuid.UUID,
                      tenant_id: uuid.UUID) -> PublishedCatalogue:
    """Check and publish ``pkg`` as a TENANT package inside the caller's open ``peep_wp2`` unit of work.

    Publishing the same content again is a no-op (ALREADY_PUBLISHED), whatever the order of keys. Raises PortError
    PACKAGE_SCHEMA_INVALID with every problem in ``details['problems']``, or PACKAGE_IMMUTABLE when the version is
    published with other content.
    """
    caller = conn.execute("SELECT current_user").fetchone()[0]
    if caller != "peep_wp2":
        raise PortError("FORBIDDEN", f"publishing a TENANT package needs role peep_wp2, not {caller}")
    found = problems(pkg)
    if found:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(found)} problem(s) in the MCU catalogue package",
                        details={"problems": found})
    digest = content_hash(pkg)
    def stored() -> PublishedCatalogue | None:
        row = conn.execute("SELECT id, content_hash FROM wp2.package_version WHERE tenant_id = %s AND package_id = %s "
                           "AND version = %s", (tenant_id, pkg["package"], pkg["version"])).fetchone()
        if not row:
            return None
        if row[1].strip() != digest:
            raise PortError("PACKAGE_IMMUTABLE", f"{pkg['package']}@{pkg['version']} is published with other content; "
                                                 "a changed package needs a new version")
        return PublishedCatalogue(row[0], pkg["package"], pkg["version"], digest, "ALREADY_PUBLISHED")

    if (done := stored()) is not None:
        return done
    pv = uuid.uuid4()
    # a second caller publishing the same version at the same moment waits for the first, gets no row back from the
    # insert and then reads the stored one: ALREADY_PUBLISHED for the same content, never a raw unique violation (LS-13)
    inserted = conn.execute(
        "INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, declared_change_class, "
        "content, content_hash, structure_hash, published_by) VALUES (%s,'TENANT',%s,%s,%s,%s,%s,%s,%s,NULL,%s) "
        "ON CONFLICT (tenant_id, package_id, version) DO NOTHING RETURNING id",
        (pv, tenant_id, pkg["package"], pkg["version"], PACKAGE_TYPE, pkg["change_class"], json.dumps(pkg), digest,
         publisher)).fetchone()
    if inserted is None:
        again = stored()
        assert again is not None, "the insert saw a row that the next read does not"
        return again
    return PublishedCatalogue(pv, pkg["package"], pkg["version"], digest, "PUBLISHED")


def shipped_files(directory: Path = MCU_DIR) -> list[Path]:
    """The catalogue files of an install, e.g. ``mcu.st_stm32g4@1.0.0.json``."""
    return sorted(Path(directory).glob("mcu.*.json")) if Path(directory).is_dir() else []


def publish_shipped_catalogues(conn: psycopg.Connection, *, tenant_id: uuid.UUID, publisher: uuid.UUID,
                               directory: Path = MCU_DIR) -> list[PublishedCatalogue]:
    """Publish every file of ``directory`` for the tenant, one transaction per file. Raises on the first file that
    cannot be read or published (the files before it stay published); an empty directory is PACKAGE_SCHEMA_INVALID."""
    files = shipped_files(directory)
    if not files:
        raise PortError("PACKAGE_SCHEMA_INVALID", f"no MCU catalogue files in {directory}")
    out = []
    for f in files:
        try:
            pkg = load_file(f)
        except (OSError, ValueError) as e:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"{f.name} cannot be read: {type(e).__name__}: {e}") from e
        with unit_of_work(conn, "peep_wp2", tenant_id) as u:
            out.append(publish_catalogue(u, pkg, publisher=publisher, tenant_id=tenant_id))
    return out


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings

    directory = Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else MCU_DIR
    settings = Settings.from_env()
    try:
        with psycopg.connect(settings.database_dsn) as conn:
            for p in publish_shipped_catalogues(conn, tenant_id=settings.identity.tenant_id,
                                                publisher=settings.identity.user_id, directory=directory):
                print(f"{p.action:<18} {p.package_id}@{p.version}", flush=True)
    except PortError as e:
        print(f"MCU catalogue INCOMPLETE: {e.code}: {e.message} {(e.details or {}).get('problems', '')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
