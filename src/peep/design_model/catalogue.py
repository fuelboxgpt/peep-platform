"""Read-only catalogue of the topologies and system-root types a tenant can instantiate (NEW N-120, task UI-01b).

Owner answer of 2026-12-08 (tasks/UI-01/DECISIONS.md): "New read-only topology list from the loaded packages" — built
only from the packages' own content; whatever a package does not define stays UNKNOWN, nothing is invented.

For each published topology revision: its reference text (``key/variant@revision``, as ``POST /stages`` takes it), the
root object type, the index domains its object tree uses (with the package's default values, or none), and the
configuration options (``config.<name>``) that the tree's applicability expressions read, each with the literal values
those expressions compare it against. Those values are what the package names; they are not a complete list of
allowed values (the expressions decide applicability, the options themselves have no declared value set in S1).

System-root candidates: COMPOSITE object types that are neither the root of a topology nor the child of any slot
(GC-02: ``sys.product_root``). No package declares root types yet, so this rule is PEEP's inference; owner accepted it
until packages mark root types (2026-12-08, PR-UI01B-008). A package visible both as a tenant copy and as a SYSTEM copy
is listed once, from the tenant copy, which is the one instantiation uses (N-30). Runs as ``peep_wp4a``, which owns the knowledge tables; row-level security limits the
rows to the tenant's own and SYSTEM packages.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import psycopg

from peep.db.session import unit_of_work
from peep.design_model.knowledge_view import Knowledge
from peep.knowledge.shipped import is_fixture
from peep.shared.context import CallContext


@dataclass(frozen=True)
class IndexDomainInfo:
    key: str
    default_values: list[str] | None   # None: the package gives no default, the user must supply the values


@dataclass(frozen=True)
class ConfigOptionInfo:
    name: str                          # used as configuration key, without the "config." prefix
    values_named: list[str]            # literals the package's expressions compare it against (may be incomplete)


@dataclass(frozen=True)
class TopologyInfo:
    ref: str                           # "<key>/<variant>@<semver>", e.g. "conv.example/variant@1.2.0"
    key: str
    variant: str
    revision: str
    conversion_function: str
    family: str
    level_count: int | None
    isolation: str
    power_flow_capability: str
    root_type: str
    package_ref: str                   # package_id@version
    label: str
    fixture: bool
    index_domains: list[IndexDomainInfo]
    config_options: list[ConfigOptionInfo]


@dataclass(frozen=True)
class RootTypeInfo:
    key: str
    package_ref: str
    label: str
    fixture: bool
    index_domains: list[IndexDomainInfo]


def _config_refs(ast: Any, out: dict[str, set[str]]) -> None:
    """Collect ``config.<name>`` parameters read by an applicability AST and the enum/string literals beside them."""
    if isinstance(ast, list):
        for x in ast:
            _config_refs(x, out)
        return
    if not isinstance(ast, dict):
        return
    args = ast.get("args")
    if isinstance(args, list):
        names = [a["param"][len("config."):] for a in args if isinstance(a, dict) and isinstance(a.get("param"), str)
                 and a["param"].startswith("config.")]
        lits = [a.get("enum", a.get("string")) for a in args if isinstance(a, dict)
                and isinstance(a.get("enum", a.get("string")), str)]
        for n in names:
            out.setdefault(n, set()).update(lits)
    param = ast.get("param")
    if isinstance(param, str) and param.startswith("config."):
        out.setdefault(param[len("config."):], set())
    for v in ast.values():
        if isinstance(v, (dict, list)):
            _config_refs(v, out)


class TopologyCatalogueImpl:
    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    @staticmethod
    def _domains(c, k: Knowledge) -> list[IndexDomainInfo]:
        needed: set[str] = set()
        for t in k.types.values():
            needed |= {s.index_domain for s in t.slots} | {x.index_domain for x in t.terminals}
            needed |= {p.index_domain for p in t.ports} | {n.index_domain for n in t.nets}
        needed.discard(None)
        out = []
        for key in sorted(needed):                         # same lookup as instantiation (StructureServiceImpl._domains)
            row = c.execute("SELECT default_values FROM wp4a.index_domain WHERE key = %s AND default_values IS NOT NULL "
                            "ORDER BY (tenant_id IS NULL) LIMIT 1", (key,)).fetchone()
            vals = row[0] if row and isinstance(row[0], list) else None
            out.append(IndexDomainInfo(key, vals))
        return out

    @staticmethod
    def _options(k: Knowledge) -> list[ConfigOptionInfo]:
        refs: dict[str, set[str]] = {}
        for t in k.types.values():
            for s in t.slots:
                _config_refs(s.applicability, refs)
            for n in t.nets:
                _config_refs(n.applicability, refs)
        return [ConfigOptionInfo(name, sorted(vals)) for name, vals in sorted(refs.items())]

    def list_topologies(self, ctx: CallContext) -> list[TopologyInfo]:
        """Published topology revisions, by reference. Timeout: 10 s."""
        ctx.with_budget(10).check("list_topologies")
        with unit_of_work(self.conn, "peep_wp4a", self.tenant) as c:
            rows = c.execute(
                "SELECT d.key, v.variant_key, tr.semver, d.conversion_function, d.family, d.level_count, d.isolation, "
                "d.power_flow_capability, o.key, o.id, p.package_id, p.version, coalesce(p.content->>'label', '') "
                "FROM wp4a.topology_revision tr JOIN wp4a.topology_variant v ON v.id = tr.variant_id "
                "JOIN wp4a.topology_definition d ON d.id = v.definition_id JOIN wp4a.object_type o ON o.id = tr.root_object_type_id "
                "JOIN wp2.package_version p ON p.id = tr.package_version_id WHERE tr.state = 'PUBLISHED' "
                "ORDER BY d.key, v.variant_key, tr.semver, (tr.tenant_id IS NULL)").fetchall()
            out, seen = [], set()
            for r in rows:
                ref = f"{r[0]}/{r[1]}@{r[2]}"
                if ref in seen:            # a tenant copy and a SYSTEM copy: the tenant's first, as instantiation (N-30)
                    continue
                seen.add(ref)
                k = Knowledge()
                k.load_types(c, {r[9]})
                out.append(TopologyInfo(f"{r[0]}/{r[1]}@{r[2]}", r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8],
                                        f"{r[10]}@{r[11]}", r[12], is_fixture(r[12]), self._domains(c, k), self._options(k)))
        return out

    def list_root_types(self, ctx: CallContext) -> list[RootTypeInfo]:
        """System-root candidates (see module docstring). Timeout: 5 s."""
        ctx.with_budget(5).check("list_root_types")
        with unit_of_work(self.conn, "peep_wp4a", self.tenant) as c:
            rows = c.execute(
                "SELECT o.id, o.key, p.package_id, p.version, coalesce(p.content->>'label', '') FROM wp4a.object_type o "
                "JOIN wp2.package_version p ON p.id = o.package_version_id WHERE o.kind = 'COMPOSITE' "
                "AND NOT EXISTS (SELECT 1 FROM wp4a.topology_revision tr WHERE tr.root_object_type_id = o.id) "
                # S4-TOPO (owner answer of 2026-12-13, option 1): a slot child by key in any package version, so a
                # newer package's copy of a cell type (topo.cells 1.5.0 cell.halfbridge) is not offered as a root
                "AND NOT EXISTS (SELECT 1 FROM wp4a.slot_def s JOIN wp4a.object_type c ON c.id = s.child_type_id "
                "WHERE c.key = o.key) "
                "ORDER BY o.key, p.package_id, p.version, (o.tenant_id IS NULL)").fetchall()
            out, seen = [], set()
            for r in rows:
                if (r[1], r[2], r[3]) in seen:      # tenant copy first, as create_system_root resolves it
                    continue
                seen.add((r[1], r[2], r[3]))
                k = Knowledge()
                k.load_types(c, {r[0]})
                out.append(RootTypeInfo(r[1], f"{r[2]}@{r[3]}", r[4], is_fixture(r[4]), self._domains(c, k)))
        return out
