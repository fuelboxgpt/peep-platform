"""Tenant- and role-scoped transactions on PostgreSQL (psycopg 3).

Every unit of work runs in one top-level transaction that first sets the module role and the
tenant with transaction scope (``SET LOCAL``), so neither leaks to the next use of a pooled
connection (Part V.3 "How the tenant is set"; S1 §7.2 module write boundaries).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

import psycopg
from psycopg.pq import TransactionStatus

from peep.shared.errors import PortError

#: Roles the application login role (peep_app) may switch to. The release role is not one of
#: them: SYSTEM packages are written by the release process with its own login (V.3 rule 2).
MODULE_ROLES = frozenset({"peep_wp2", "peep_wp3", "peep_wp4a", "peep_wp5", "peep_wp6", "peep_wp10", "peep_ws",
                          "peep_identity", "peep_ai", "peep_integ",    # peep_integ: MOD-16 (S6-INTEG, 0032)
                          "peep_bom",                                   # peep_bom: S6-BOM (0038)
                          "peep_sch"})                       # S6-SCH: MOD-09 electrical design (migration 0042)
RELEASE_ROLE = "peep_release"
_CODE = re.compile(r"^([A-Z][A-Z0-9_]+): (.*)$", re.DOTALL)

#: Constraint name → stable error code for database-native violations (PR-CL-11a-021).
CONSTRAINT_CODES = {
    "ux_one_draft_per_variant": "REVISION_CONFLICT",
    "package_version_tenant_id_package_id_version_key": "PACKAGE_IMMUTABLE",
    "topology_revision_variant_id_semver_key": "PACKAGE_IMMUTABLE",         # PR-CL-11b-012
    "topology_definition_tenant_id_key_key": "PACKAGE_IMMUTABLE",
    "topology_variant_definition_id_variant_key_key": "PACKAGE_IMMUTABLE",
    "port_binding_endpoint_port_once": "BINDING_EXISTS",                     # CX-CL-11c-D-004
    "port_binding_port_a_id_key": "BINDING_EXISTS",
    "port_binding_port_b_id_key": "BINDING_EXISTS",
    "port_binding_port_a_id_port_b_id_key": "BINDING_EXISTS",
    # S6-SCH (MOD-09, migration 0042)
    "symbol_instance_pin_map_fkey": "PIN_MAP_MISMATCH",                       # I.3 FK to comp.pin_map
    "symbol_instance_refdes_unit_key": "REFDES_CONFLICT",
    "net_member_pkey": "PIN_ALREADY_CONNECTED",                              # a pin is on at most one net (T-1 mirror)
    "net_class_rules_check": "REQ_SCHEMA_INVALID",                           # S6-SCH: rules 16 levels, 64 KiB
    "electrical_design_design_revision_id_name_key": "RESOURCE_EXISTS",
    "electrical_design_design_revision_id_assembly_ref_key": "RESOURCE_EXISTS",
    "net_electrical_design_id_name_key": "RESOURCE_EXISTS",
    "net_class_electrical_design_id_name_key": "RESOURCE_EXISTS",
    "power_domain_electrical_design_id_name_key": "RESOURCE_EXISTS",
    "hier_block_def_electrical_design_id_name_key": "RESOURCE_EXISTS",
    "hier_block_inst_electrical_design_id_instance_path_key": "RESOURCE_EXISTS",
    "isolation_boundary_electrical_design_id_group_a_group_b_key": "RESOURCE_EXISTS",
    "no_connect_pkey": "RESOURCE_EXISTS",
    "pin_map_pkey": "RESOURCE_EXISTS",
    "footprint_tenant_id_component_revision_id_footprint_ref_key": "RESOURCE_EXISTS",
}


@contextmanager
def unit_of_work(conn: psycopg.Connection, role: str, tenant_id: UUID | None,
                 *, _allowed: frozenset[str] = MODULE_ROLES) -> Iterator[psycopg.Connection]:
    """Open a transaction as ``role`` for ``tenant_id``; commit on success, roll back on error.

    The connection must be idle: nested use would become a savepoint, and SET LOCAL would then
    outlive the block (PR-CL-11a-007). Trigger errors (SQLSTATE P0001, ``CODE: text``) and
    mapped constraint violations are re-raised as ``PortError``.
    """
    if role not in _allowed:
        raise ValueError(f"unknown module role {role!r}")
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("unit_of_work needs an idle connection (no open transaction)")
    try:
        with conn.transaction():
            conn.execute(f'SET LOCAL ROLE "{role}"')
            conn.execute("SELECT set_config('peep.tenant_id', %s, true)", (str(tenant_id) if tenant_id else "",))
            yield conn
    except psycopg.errors.RaiseException as exc:
        raise to_port_error(exc) from exc
    except psycopg.errors.IntegrityError as exc:
        name = exc.diag.constraint_name
        if name in CONSTRAINT_CODES:
            raise PortError(CONSTRAINT_CODES[name], exc.diag.message_primary or str(exc)) from exc
        raise


@contextmanager
def as_module(c: psycopg.Connection, role: str) -> Iterator[psycopg.Connection]:
    """Call another module's port inside the caller's open transaction, under that module's role (S1 §7.2).

    The caller's role is restored afterwards unless the transaction failed (then it rolls back anyway, and a further
    statement would hide the original error: N-39). Use only to call the owning module's own functions.
    """
    if role not in MODULE_ROLES:
        raise ValueError(f"unknown module role {role!r}")
    back = c.execute("SELECT current_user").fetchone()[0]
    c.execute(f'SET LOCAL ROLE "{role}"')
    try:
        yield c
    finally:
        if c.info.transaction_status != TransactionStatus.INERROR:
            c.execute(f'SET LOCAL ROLE "{back}"')


@contextmanager
def scratch_unit_of_work(conn: psycopg.Connection, role: str) -> Iterator[psycopg.Connection]:
    """A savepoint inside an open scratch transaction, as ``role`` (CL-11e R-08, verification replay only).

    The caller owns the outer transaction, has set the tenant in it, and always rolls it back
    (``conn.transaction(force_rollback=True)``). ``SET LOCAL`` inside a released savepoint lasts until the end of the
    outer transaction, so the role does outlive each block (PR-S1-015); every block sets its own role first, and the
    rollback discards everything, so no role leaks past the scratch transaction. Errors map as in ``unit_of_work``.
    """
    if role not in MODULE_ROLES:
        raise ValueError(f"unknown module role {role!r}")
    if conn.info.transaction_status != TransactionStatus.INTRANS:
        raise RuntimeError("scratch_unit_of_work needs an open scratch transaction")
    try:
        with conn.transaction():
            conn.execute(f'SET LOCAL ROLE "{role}"')
            yield conn
    except psycopg.errors.RaiseException as exc:
        raise to_port_error(exc) from exc
    except psycopg.errors.IntegrityError as exc:
        name = exc.diag.constraint_name
        if name in CONSTRAINT_CODES:
            raise PortError(CONSTRAINT_CODES[name], exc.diag.message_primary or str(exc)) from exc
        raise


@contextmanager
def release_unit_of_work(conn: psycopg.Connection) -> Iterator[psycopg.Connection]:
    """Unit of work for the release process (SYSTEM packages), on its own login connection."""
    with unit_of_work(conn, RELEASE_ROLE, None, _allowed=frozenset({RELEASE_ROLE})) as c:
        yield c


def to_port_error(exc: psycopg.Error) -> PortError:
    msg = exc.diag.message_primary or str(exc)
    m = _CODE.match(msg)
    if m:
        return PortError(m.group(1), m.group(2))
    return PortError("INTERNAL_ERROR", msg)
