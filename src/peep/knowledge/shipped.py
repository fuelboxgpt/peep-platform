"""Publish the knowledge packages shipped with PEEP into a local install (task PKG-01).

Owner decisions of 2026-12-07 (``tasks/PKG-01/DECISIONS.md``): "Install step loads them" — the installer publishes the
packages shipped with PEEP and a command-line tool reloads them after updates; "Load them, clearly marked FIXTURE" — the
only packages that exist are the S1 packages, partly FIXTURE, and each keeps its label; and "Start, but show a warning"
— when a shipped package cannot be loaded, PEEP starts with the packages that did load, and the health check and the
package list say that the shipped set is incomplete.

Run after an update (inside the app container)::

    python -m peep.knowledge.shipped            # publishes what is new, leaves published versions untouched

Rules (published packages are immutable, S1 R-03): a package version already published with the same content hash is
left alone (ALREADY_PUBLISHED); the same version with different content is refused (PACKAGE_IMMUTABLE) — a changed
package needs a new version. Packages are published in dependency order (``requires``); a package whose dependency was
not loaded in this run is not published either (DEPENDENCY_NOT_LOADED), so it is never published against older content.
Files that cannot be used are reported (``read_directory``). Every problem is returned; none stops the other packages.
"""

from __future__ import annotations

import re
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psycopg

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file, publish_package
from peep.shared.canonical import sha256_hex
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[3]
#: id@version as written in a shipped file name (package id and SemVer patterns of wp2.package_version)
FILE_REF = re.compile(r"^([a-z][a-z0-9_]*(?:\.[a-z0-9_*]+)*)@((?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))$")
SHIPPED_DIR = ROOT / "packages" / "fixtures"     # the S1 packages (partly FIXTURE, labelled per package)


def is_fixture(label: str | None) -> bool:
    """True when a package label says that (part of) its content is FIXTURE test data (any letter case)."""
    return "fixture" in (label or "").lower()


@dataclass(frozen=True)
class ShippedResult:
    package: str
    version: str
    action: str          # PUBLISHED | ALREADY_PUBLISHED
    fixture: bool


@dataclass(frozen=True)
class ShippedProblem:
    file: str            # file name in the shipped directory
    package: str | None  # "id@version" when the file could be read
    code: str            # NO_SHIPPED_PACKAGES | FILE_UNREADABLE | DUPLICATE_VERSION | DEPENDENCY_ORDER | DEPENDENCY_NOT_LOADED | NOT_LOADED | a PortError code
    message: str


@dataclass(frozen=True)
class ShippedRun:
    results: list[ShippedResult] = field(default_factory=list)
    problems: list[ShippedProblem] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return not self.problems


def _ref(pkg: dict[str, Any]) -> str:
    return f"{pkg['package']}@{pkg['version']}"


def _message(e: PortError) -> str:
    problems = (e.details or {}).get("problems")
    return f"{e.message}: {problems}" if problems else e.message


def _name_ref(f: Path) -> str | None:
    """The id@version a file name claims (``vocab.porttypes@1.1.0.json``), used when its content cannot be read."""
    m = FILE_REF.match(f.name.removesuffix(".json"))
    return f"{m.group(1)}@{m.group(2)}" if m else None


def read_directory(directory: Path) -> tuple[list[tuple[str, dict[str, Any]]], list[ShippedProblem]]:
    """Every ``*@*.json`` file as (file name, package). Reported as problems, never raised: a missing or empty directory
    (NO_SHIPPED_PACKAGES), a file that cannot be read or has no package/version strings, or whose content is not
    canonical JSON so it cannot be hashed (FILE_UNREADABLE), and two files with the same id@version (DUPLICATE_VERSION:
    none of them is used)."""
    files = sorted(Path(directory).glob("*@*.json")) if Path(directory).is_dir() else []
    if not files:
        return [], [ShippedProblem(str(directory), None, "NO_SHIPPED_PACKAGES",
                                   "the shipped package directory is missing or holds no package files")]
    good: list[tuple[str, dict[str, Any]]] = []
    problems: list[ShippedProblem] = []
    for f in files:
        try:
            pkg = load_file(f)
        except (OSError, ValueError) as e:
            problems.append(ShippedProblem(f.name, _name_ref(f), "FILE_UNREADABLE", f"{type(e).__name__}: {e}"))
            continue
        if not isinstance(pkg, dict) or not isinstance(pkg.get("package"), str) or not isinstance(pkg.get("version"), str):
            problems.append(ShippedProblem(f.name, _name_ref(f), "FILE_UNREADABLE", "no 'package' and 'version' strings"))
            continue
        try:
            sha256_hex(pkg)                              # the content hash every later step compares (canonical JSON)
        except ValueError as e:
            problems.append(ShippedProblem(f.name, _ref(pkg), "FILE_UNREADABLE",
                                           f"content cannot be hashed: {type(e).__name__}: {e}"))
            continue
        good.append((f.name, pkg))
    names: dict[str, list[str]] = {}
    for name, pkg in good:
        names.setdefault(_ref(pkg), []).append(name)
    dup = {ref for ref, n in names.items() if len(n) > 1}
    for name, pkg in good:
        if _ref(pkg) in dup:
            problems.append(ShippedProblem(name, _ref(pkg), "DUPLICATE_VERSION",
                                           f"{_ref(pkg)} is shipped in {len(names[_ref(pkg)])} files "
                                           f"({', '.join(names[_ref(pkg)])}); none of them is loaded"))
    return [(n, p) for n, p in good if _ref(p) not in dup], problems


def _ordered(packages: list[tuple[str, dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    """Dependency order: each package after the packages it ``requires`` (stable by reference otherwise)."""
    by_ref = {_ref(p): (name, p) for name, p in packages}
    done: list[str] = []

    def visit(ref: str, path: tuple[str, ...]) -> None:
        if ref in done:
            return
        if ref in path:
            raise PortError("PACKAGE_SCHEMA_INVALID", f"dependency cycle through {ref}")
        for r in by_ref[ref][1].get("requires") or []:
            dep = f"{r['package_id']}@{r['version']}"
            if dep in by_ref:
                visit(dep, (*path, ref))
        done.append(ref)

    for ref in sorted(by_ref):
        visit(ref, ())
    return [by_ref[r] for r in done]


def _published_hash(c: psycopg.Connection, tenant_id: uuid.UUID, pkg: dict[str, Any]) -> str | None:
    row = c.execute("SELECT content_hash FROM wp2.package_version WHERE tenant_id=%s AND package_id=%s AND version=%s",
                    (tenant_id, pkg["package"], pkg["version"])).fetchone()
    return row[0] if row else None


def publish_shipped(conn: psycopg.Connection, *, tenant_id: uuid.UUID, publisher: uuid.UUID,
                    directory: Path = SHIPPED_DIR,
                    report: Callable[[ShippedResult | ShippedProblem], None] | None = None) -> ShippedRun:
    """Publish the shipped packages for the tenant; one transaction per package. ``report`` is called as each package
    is decided (after its transaction), so a log shows progress even if a later package fails."""
    run = ShippedRun()

    def note(item: ShippedResult | ShippedProblem) -> None:
        (run.results if isinstance(item, ShippedResult) else run.problems).append(item)
        if report:
            report(item)

    packages, unreadable = read_directory(directory)
    for p in unreadable:
        note(p)
    # a rejected file with a known id@version counts as failed, so its dependants are never published against an
    # older copy of it that may already be in the database (PR-PKG01-017)
    failed: set[str] = {p.package for p in unreadable if p.package}
    # a damaged file whose name gives no id@version could be any package: then a package that requires something not
    # among the readable shipped files is withheld, since that requirement may be the damaged one (PR-PKG01-021)
    unidentified = any(p.package is None and p.code == "FILE_UNREADABLE" for p in unreadable)
    readable = {_ref(p) for _, p in packages}
    try:
        ordered = _ordered(packages)
    except (PortError, KeyError, TypeError) as e:                   # a cycle, or a malformed ``requires`` entry
        note(ShippedProblem("", None, "DEPENDENCY_ORDER", e.message if isinstance(e, PortError) else
                            f"malformed 'requires': {type(e).__name__}: {e}"))
        return run
    for name, pkg in ordered:
        ref = _ref(pkg)
        reqs = [f"{r['package_id']}@{r['version']}" for r in pkg.get("requires") or []]
        missing = [r for r in reqs if r in failed or (unidentified and r not in readable)]
        try:
            with unit_of_work(conn, "peep_wp2", tenant_id) as u:
                stored = _published_hash(u, tenant_id, pkg)
                if missing:
                    if stored != sha256_hex(pkg):
                        failed.add(ref)
                        note(ShippedProblem(name, ref, "DEPENDENCY_NOT_LOADED", f"not checked or published: requires "
                                                                                 f"{', '.join(missing)}, which was not loaded"))
                        continue
                    action = "ALREADY_PUBLISHED"     # already published with this content: nothing to do (015)
                elif stored is None:
                    publish_package(u, pkg, publisher=publisher, tenant_id=tenant_id)
                    action = "PUBLISHED"
                elif stored == sha256_hex(pkg):                     # the content_hash rule of publish_package
                    action = "ALREADY_PUBLISHED"
                else:
                    raise PortError("PACKAGE_IMMUTABLE", f"{ref} is published with other content; a changed package "
                                                         "needs a new version")
        except PortError as e:
            failed.add(ref)
            note(ShippedProblem(name, ref, e.code, _message(e)))
            continue
        except Exception as e:  # noqa: BLE001 — owner rule "Start, but show a warning": report, keep loading the others
            if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
                conn.rollback()
            failed.add(ref)
            note(ShippedProblem(name, ref, "LOAD_ERROR", f"{type(e).__name__}: {e}"))
            continue
        note(ShippedResult(pkg["package"], pkg["version"], action, is_fixture(pkg.get("label"))))
    return run


def shipped_status(conn: psycopg.Connection, tenant_id: uuid.UUID, directory: Path = SHIPPED_DIR) -> list[ShippedProblem]:
    """What is missing now: every shipped package that is not published for the tenant with the same content.

    Read-only; the caller holds a ``peep_wp2`` unit of work. An empty list means the shipped set is complete.
    """
    packages, problems = read_directory(directory)
    for name, pkg in packages:
        stored = _published_hash(conn, tenant_id, pkg)
        if stored is None:
            problems.append(ShippedProblem(name, _ref(pkg), "NOT_LOADED", "not published in this install"))
        elif stored != sha256_hex(pkg):
            problems.append(ShippedProblem(name, _ref(pkg), "PACKAGE_IMMUTABLE",
                                           "published with other content; a changed package needs a new version"))
    return problems


def line(item: ShippedResult | ShippedProblem) -> str:
    if isinstance(item, ShippedResult):
        return f"{item.action:<18} {item.package}@{item.version}{'   (contains FIXTURE content)' if item.fixture else ''}"
    return f"NOT LOADED         {item.package or item.file or '(directory)'} — {item.code}: {item.message}"


def main(argv: list[str]) -> int:
    from peep.api.settings import Settings

    directory = Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else SHIPPED_DIR
    settings = Settings.from_env()
    with psycopg.connect(settings.database_dsn) as conn:
        run = publish_shipped(conn, tenant_id=settings.identity.tenant_id, publisher=settings.identity.user_id,
                              directory=directory, report=lambda i: print(line(i), flush=True))
    if not run.complete:
        print(f"shipped packages INCOMPLETE: {len(run.problems)} not loaded", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
