"""Publish the knowledge packages shipped with PEEP into a local install (task PKG-01).

Owner decisions of 2026-12-07 (``tasks/PKG-01/DECISIONS.md``): "Install step loads them" — the installer publishes the
packages shipped with PEEP and a command-line tool reloads them after updates; and "Load them, clearly marked FIXTURE"
— the only packages that exist are the S1 packages, partly FIXTURE, and each keeps its label.

Run after an update (inside the app container)::

    python -m peep.knowledge.shipped            # publishes what is new, leaves published versions untouched

Rules (published packages are immutable, S1 R-03): a package version already published with the same content hash is
left alone (ALREADY_PUBLISHED); the same version with different content is refused with PACKAGE_IMMUTABLE — a changed
package needs a new version. Packages are published in dependency order (``requires``).
"""

from __future__ import annotations

import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file, package_hashes, publish_package, required_contents
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[3]
SHIPPED_DIR = ROOT / "packages" / "fixtures"     # the S1 packages (partly FIXTURE, labelled per package)


def is_fixture(pkg: dict[str, Any]) -> bool:
    """True when the package's own label says that (part of) its content is FIXTURE test data."""
    return "FIXTURE" in str(pkg.get("label", ""))


@dataclass(frozen=True)
class ShippedResult:
    package: str
    version: str
    action: str          # PUBLISHED | ALREADY_PUBLISHED
    fixture: bool


def _ordered(packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dependency order: each package after the packages it ``requires`` (stable by file name otherwise)."""
    by_ref = {f"{p['package']}@{p['version']}": p for p in packages}
    done: list[str] = []

    def visit(ref: str, path: tuple[str, ...]) -> None:
        if ref in done:
            return
        if ref in path:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"dependency cycle through {ref}")
        for r in by_ref[ref].get("requires") or []:
            dep = f"{r['package_id']}@{r['version']}"
            if dep in by_ref:
                visit(dep, (*path, ref))
        done.append(ref)

    for ref in sorted(by_ref):
        visit(ref, ())
    return [by_ref[r] for r in done]


def publish_shipped(conn: psycopg.Connection, *, tenant_id: uuid.UUID, publisher: uuid.UUID,
                    directory: Path = SHIPPED_DIR) -> list[ShippedResult]:
    """Publish every ``*@*.json`` package in ``directory`` for the tenant; one transaction per package."""
    packages = [load_file(f) for f in sorted(Path(directory).glob("*@*.json"))]
    results: list[ShippedResult] = []
    for pkg in _ordered(packages):
        with unit_of_work(conn, "peep_wp2", tenant_id) as u:
            row = u.execute("SELECT content_hash FROM wp2.package_version WHERE tenant_id=%s AND package_id=%s "
                            "AND version=%s", (tenant_id, pkg["package"], pkg["version"])).fetchone()
            if row is not None:
                required, _ = required_contents(u, pkg)
                new_hash = package_hashes(pkg, required)[0]
                if row[0] != new_hash:
                    raise PortError("PACKAGE_IMMUTABLE",
                                    f"{pkg['package']}@{pkg['version']} is published with other content; "
                                    "a changed package needs a new version")
                results.append(ShippedResult(pkg["package"], pkg["version"], "ALREADY_PUBLISHED", is_fixture(pkg)))
                continue
            publish_package(u, pkg, publisher=publisher, tenant_id=tenant_id)
            results.append(ShippedResult(pkg["package"], pkg["version"], "PUBLISHED", is_fixture(pkg)))
    return results


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings

    directory = Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else SHIPPED_DIR
    settings = Settings.from_env()
    with psycopg.connect(settings.database_dsn) as conn:
        results = publish_shipped(conn, tenant_id=settings.identity.tenant_id, publisher=settings.identity.user_id,
                                  directory=directory)
    for r in results:
        print(f"{r.action:<18} {r.package}@{r.version}{'   (contains FIXTURE content)' if r.fixture else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
