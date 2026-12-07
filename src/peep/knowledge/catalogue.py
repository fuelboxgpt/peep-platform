"""Read-only list of the knowledge packages a tenant can use (NEW N-110, task PKG-01).

Backs ``GET /api/v1/packages``. Each entry carries ``fixture``: true when the package's own ``label`` says that (part
of) its content is FIXTURE test data (owner decision "Load them, clearly marked FIXTURE", tasks/PKG-01/DECISIONS.md).
The label text itself is returned too, so the reader sees which parts are FIXTURE. ``shipped_problems`` says which
shipped packages are not loaded (owner decision "Start, but show a warning"). Runs as ``peep_wp2``; row-level security
limits the rows to the tenant's own packages and SYSTEM packages.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.knowledge import shipped
from peep.knowledge.shipped import ShippedProblem, is_fixture
from peep.shared.context import CallContext


@dataclass(frozen=True)
class PackageSummary:
    package_version_id: UUID
    package_id: str
    version: str
    package_type: str
    scope: str                 # SYSTEM | TENANT
    content_hash: str
    label: str
    fixture: bool
    published_at: datetime


class PackageCatalogueImpl:
    def __init__(self, conn: psycopg.Connection, tenant_id: UUID, shipped_dir: Path | None = None):
        self.conn = conn
        self.tenant = tenant_id
        self.shipped_dir = shipped_dir

    def list_packages(self, ctx: CallContext) -> list[PackageSummary]:
        """Timeout: 5 s. Errors: DEADLINE_EXCEEDED, OPERATION_CANCELLED."""
        ctx.with_budget(5).check("list_packages")
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            rows = c.execute("SELECT id, package_id, version, package_type, scope, content_hash, "
                             "coalesce(content->>'label', ''), published_at "
                             "FROM wp2.package_version ORDER BY package_id, version, id").fetchall()
        return [PackageSummary(r[0], r[1], r[2], r[3], r[4], r[5], r[6], is_fixture(r[6]), r[7]) for r in rows]

    def shipped_problems(self) -> list[ShippedProblem]:
        """Shipped packages not loaded for this tenant (empty: complete). Timeout: 5 s. No CallContext: also used by
        the health probe, which runs without a session."""
        with unit_of_work(self.conn, "peep_wp2", self.tenant) as c:
            return shipped.shipped_status(c, self.tenant, self.shipped_dir or shipped.SHIPPED_DIR)
