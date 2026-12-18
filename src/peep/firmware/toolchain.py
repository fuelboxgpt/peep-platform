"""MM-10.09 toolchain registry: ``fw.toolchain`` (Rev 3.0 J.11; task S7-CAT, ADR-114).

A toolchain is identified by name (the compiler), version, target and the hash of its ordered flag list: the flags of a
compiler are order-sensitive, so the hash is taken over the list as given, not over a sorted copy (and a changed flag
is a new toolchain, never an update: rows are insert-only). Registering the same toolchain again returns the stored
row (ALREADY_REGISTERED). Role ``peep_wp10`` (MOD-10); registration is a service call and ``python -m
peep.firmware.toolchain --file X``, not an API route (like every knowledge record, N-110); the API reads.

Link to lockfile section E (OD-06, DR-062): a toolchain that runs in a container carries the image digest in the same
form as section E's ``container_image_digest``. ``runtime_link`` compares the two for one design revision and says
MATCH, MISMATCH, NOT_APPLICABLE (the toolchain names no digest) or UNKNOWN (the revision has no section E or no digest
in it); it never reports a match it cannot show. Builds that use this are S7-BUILD.
"""

from __future__ import annotations

import json
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import psycopg

from peep.db.session import unit_of_work
from peep.shared.actors import Actor, ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

LICENCE_STATUS = ("UNKNOWN", "LICENSED", "OPEN_SOURCE", "EVALUATION", "RESTRICTED")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_TEXT_LIMITS = {"name": 100, "version": 100, "target": 100, "linker": 200, "sdk_version": 100}
MAX_FLAGS = 500
_COLUMNS = ("id, name, version, target, flags, flags_hash, linker, sdk_version, analyzer_versions, container_image_digest, "
            "licence_status, fixture, registered_at")


def flags_hash(flags: list[str]) -> str:
    """SHA-256 of the canonical JSON of the ordered flag list."""
    return sha256_hex(list(flags))


@dataclass(frozen=True)
class Toolchain:
    toolchain_id: uuid.UUID
    name: str
    version: str
    target: str
    flags: list[str]
    flags_hash: str
    linker: str | None
    sdk_version: str | None
    analyzer_versions: dict[str, str]
    container_image_digest: str | None
    licence_status: str
    fixture: bool
    registered_at: datetime


@dataclass(frozen=True)
class Registered:
    toolchain: Toolchain
    action: str                       # REGISTERED | ALREADY_REGISTERED


def untranslatable(x: Any, path: str = "$") -> list[tuple[str, str]]:
    """Every text in ``x`` that PostgreSQL cannot store (NUL or an unpaired surrogate), as (path, reason) (LS-12)."""
    if isinstance(x, str):
        bad = "\x00" in x or any(0xD800 <= ord(ch) <= 0xDFFF for ch in x)
        return [(path, "contains a character that cannot be stored (NUL or an unpaired surrogate)")] if bad else []
    if isinstance(x, dict):
        return [p for k, v in x.items() for p in untranslatable(k, f"{path}.<key>") + untranslatable(v, f"{path}.{k}")]
    if isinstance(x, list):
        return [p for i, v in enumerate(x) for p in untranslatable(v, f"{path}[{i}]")]
    return []


def _problems(spec: Any) -> list[tuple[str, str]]:
    """Every problem of a toolchain document (the form of ``register``'s ``spec``); empty: it may be registered."""
    if not isinstance(spec, dict):
        return [("$", "a toolchain is a JSON object")]
    out: list[tuple[str, str]] = []
    allowed = {"name", "version", "target", "flags", "linker", "sdk_version", "analyzer_versions",
               "container_image_digest", "licence_status", "fixture"}
    for k in sorted(set(spec) - allowed):
        out.append((f"$.{k}", "unknown field"))
    for k, limit in _TEXT_LIMITS.items():
        v = spec.get(k)
        if v is None and k in ("linker", "sdk_version"):
            continue
        if not isinstance(v, str) or not 1 <= len(v) <= limit:
            out.append((f"$.{k}", f"text of 1 to {limit} characters"))
    flags = spec.get("flags")
    if not isinstance(flags, list) or len(flags) > MAX_FLAGS or not all(isinstance(f, str) and 1 <= len(f) <= 500 for f in flags):
        out.append(("$.flags", f"a list of at most {MAX_FLAGS} texts of 1 to 500 characters"))
    av = spec.get("analyzer_versions", {})
    if not isinstance(av, dict) or not all(isinstance(k, str) and isinstance(v, str) and k and v for k, v in av.items()):
        out.append(("$.analyzer_versions", "an object of analyzer name to version text"))
    d = spec.get("container_image_digest")
    if d is not None and not (isinstance(d, str) and _DIGEST.match(d)):
        out.append(("$.container_image_digest", "sha256:<64 hex digits>, as in lockfile section E"))
    if spec.get("licence_status") not in LICENCE_STATUS:
        out.append(("$.licence_status", f"one of {', '.join(LICENCE_STATUS)} (UNKNOWN is stated, never assumed)"))
    if not isinstance(spec.get("fixture"), bool):
        out.append(("$.fixture", "true for test data, false for a real toolchain (stated, never assumed)"))
    return out + untranslatable(spec)


def runtime_link(toolchain_digest: str | None, section_e: dict[str, Any] | None) -> str:
    """MATCH | MISMATCH | NOT_APPLICABLE | UNKNOWN: the toolchain's image digest against a revision's section E."""
    if toolchain_digest is None:
        return "NOT_APPLICABLE"
    pinned = (section_e or {}).get("container_image_digest")
    if not pinned:
        return "UNKNOWN"
    return "MATCH" if pinned == toolchain_digest else "MISMATCH"


def _row(r) -> Toolchain:
    return Toolchain(r[0], r[1], r[2], r[3], list(r[4]), r[5].strip(), r[6], r[7], dict(r[8]), r[9], r[10], r[11], r[12])


class ToolchainRegistryImpl:
    def __init__(self, conn: psycopg.Connection, tenant_id: uuid.UUID):
        self.conn = conn
        self.tenant = tenant_id

    def register(self, ctx: CallContext, spec: dict[str, Any], *, registered_by: uuid.UUID) -> Registered:
        """Timeout: 5 s. Errors: TOOLCHAIN_INVALID is PACKAGE_SCHEMA_INVALID here (with every problem in details),
        DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("register_toolchain")
        found = _problems(spec)
        if found:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"{len(found)} problem(s) in the toolchain", details={"problems": found})
        digest = flags_hash(spec["flags"])
        with unit_of_work(self.conn, "peep_wp10", self.tenant) as c:
            row = c.execute(
                "INSERT INTO fw.toolchain (tenant_id, id, name, version, target, flags, flags_hash, linker, sdk_version, "
                "analyzer_versions, container_image_digest, licence_status, fixture, registered_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (tenant_id, name, version, target, flags_hash) DO NOTHING "
                f"RETURNING {_COLUMNS}",
                (self.tenant, uuid.uuid4(), spec["name"], spec["version"], spec["target"], json.dumps(spec["flags"]), digest,
                 spec.get("linker"), spec.get("sdk_version"), json.dumps(spec.get("analyzer_versions", {})),
                 spec.get("container_image_digest"), spec["licence_status"], spec["fixture"], registered_by)).fetchone()
            action = "REGISTERED"
            if row is None:
                # the same identity is stored: the other attributes must be the same too, or this is a conflicting claim
                row = c.execute(f"SELECT {_COLUMNS} FROM fw.toolchain WHERE tenant_id = %s AND name = %s AND version = %s "
                                "AND target = %s AND flags_hash = %s",
                                (self.tenant, spec["name"], spec["version"], spec["target"], digest)).fetchone()
                action = "ALREADY_REGISTERED"
        tc = _row(row)
        if action == "ALREADY_REGISTERED":
            same = (tc.linker, tc.sdk_version, tc.analyzer_versions, tc.container_image_digest, tc.licence_status, tc.fixture) == (
                spec.get("linker"), spec.get("sdk_version"), spec.get("analyzer_versions", {}),
                spec.get("container_image_digest"), spec["licence_status"], spec["fixture"])
            if not same:
                raise PortError("PACKAGE_IMMUTABLE", f"toolchain {spec['name']} {spec['version']} ({spec['target']}) with these "
                                "flags is registered with other attributes; a changed toolchain needs a new version or flags")
        return Registered(tc, action)

    def list_toolchains(self, ctx: CallContext) -> list[Toolchain]:
        """Timeout: 5 s. Errors: DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("list_toolchains")
        with unit_of_work(self.conn, "peep_wp10", self.tenant) as c:
            rows = c.execute(f"SELECT {_COLUMNS} FROM fw.toolchain ORDER BY name, version, target, flags_hash").fetchall()
        return [_row(r) for r in rows]

    def section_e(self, ctx: CallContext, revision: uuid.UUID) -> dict[str, Any] | None:
        """Section E of a design revision of this tenant, or None when it has none. Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("toolchain_section_e")
        from peep.revision import runtime

        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            if not c.execute("SELECT 1 FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone():
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            return runtime.stored(c, revision)


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings

    if "--file" not in argv:
        print("usage: python -m peep.firmware.toolchain --file toolchain.json", file=sys.stderr)
        return 2
    spec = json.loads(Path(argv[argv.index("--file") + 1]).read_text(encoding="utf-8"))
    settings = Settings.from_env()
    try:
        with psycopg.connect(settings.database_dsn) as conn:
            r = ToolchainRegistryImpl(conn, settings.identity.tenant_id).register(
                CallContext(actor=Actor(settings.identity.user_id, ActorKind.USER)), spec, registered_by=settings.identity.user_id)
            print(f"{r.action:<19} {r.toolchain.name} {r.toolchain.version} {r.toolchain.target}", flush=True)
    except PortError as e:
        print(f"toolchain NOT registered: {e.code}: {e.message} {(e.details or {}).get('problems', '')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
