"""S4-LDR (OI-155; DR-084, PROPOSED; owner answers Q1–Q3 (a) of 2026-12-13): the package loader stores a package's
object types in any file order (two-pass projection: every type's terminals first, then slots, ports, nets, states and
transitions), and a member terminal without a stored row is the typed refusal PACKAGE_SCHEMA_INVALID with a JSON path,
never a raw TypeError.

One shared test per known bug type of ``tasks/S4-LDR/TASK_BRIEF.md`` §4 (KB-1…KB-3 and KB-5…KB-8; KB-4 is in
``tests/contracts/test_s4ldr_packages.py``). Public paths: ``publish_package`` inside ``unit_of_work(conn, "peep_wp2",
tenant)``, start-up loading ``publish_shipped`` and the HTTP API (``api_support.Stack``).

FIXTURE data only: re-ordered copies of the shipped topo.inverters 2.14.0 content built here in memory, and a three-type
chain package ``fx.s4ldr.chain``; no file is added to ``packages/fixtures``. The expected projections and hashes were
recorded with the loader of ``28a630b`` (before the change) — see ``RECORDED_*`` below.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import shutil
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file, package_hashes, publish_package
from peep.knowledge.shipped import SHIPPED_DIR, publish_shipped, read_directory
from peep.shared.canonical import sha256_hex
from peep.shared.errors import PortError

from .api_support import FIX, Stack
from .conftest import assert_code

pytestmark = pytest.mark.db

INV = "topo.inverters@2.14.0"
REQS = ("vocab.porttypes@1.1.0", "topo.cells@1.4.0")
STAGE_KEY = "inv.vsi2l.stage"
TABLES = ("index_domain", "port_type", "port_type_compatibility", "object_type", "terminal_def", "slot_def", "port_def",
          "port_def_terminal", "net_def", "net_def_member", "switching_state_def", "state_transition",
          "topology_definition", "topology_variant", "topology_revision")

# Recorded with the loader of 28a630b (unchanged src/ at d7890aa) by publishing the shipped 2.14.0 file in a fresh
# tenant and reading ``snapshot`` below: row counts per table and the sha256 of the canonical natural-key snapshot.
RECORDED_214 = ({'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 4, 'net_def_member': 8, 'topology_definition': 1, 'topology_variant': 1, 'topology_revision': 1}, '111bc0463608bc8dad1f34417ab0febbe76da6abc014ae423e0a0f589a1850b6')
# Recorded the same way for every shipped package published by ``publish_shipped`` on a fresh tenant:
# {ref: (row counts per table (non-zero only), snapshot sha256, content_hash, structure_hash)}.
RECORDED_SHIPPED = {
    'methods.ac@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '42def2b72a464706fd303b8d29fcd962ae2806a2b85dbe5a244821e41906c37d', None),
    'methods.dclink@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', 'c1a7517d7e98217304a23246085af6168c26b45d902c05ec66f2954986233ffe', None),
    'methods.efficiency@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '19af52e55f96f7ebb591d9aa73802d735f00e21105bd1b46b7d0186a10c187f5', None),
    'methods.losses@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '3a14415d5288bd9d2611cb4a84ffff1e5d8a51c0e7a13b400ee79d79d79123b9', None),
    'methods.losses@1.1.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '90547a399dd7b6926b03dd192d77f51b2c69d3ed5c74d31241fa2e13dcd09560', None),
    'methods.magnetics@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '280ee5038ae84c062c312216520b6d67b99be53b8abab1d87a58c81a931c9c75', None),
    'methods.magnetics@1.1.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '65f4a20f55b6ac400982730a3041b3a451c9fea7e1d6a6eaf0fc7373185a9ada', None),
    'methods.modindex@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '8270335f0854a5209aad74a4eda210fdeb069e73f590a6abfe6a9149836191a8', None),
    'methods.modulation@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', 'eab11b875860cd8bfa4937392611f133db48d58368a13223ee479a743d70b559', None),
    'methods.rectifier@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', 'a8a17da1e4719dc83b3cb76a5f3eef8480e8901a4101da53dbaad5c0ed8a93c5', None),
    'methods.thermal@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '1bac76b3aeb195c278619c13c5c5e545e10c56b0017ee16fa6beb5ed7f0240d6', None),
    'params.core@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '5e819bc1be28e7d32a7449049a255dd529e47230a6a1cad4fcbd0c2e36ceefc7', None),
    'params.core@1.1.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '2d6b69b720e932bc7b52ca06fcf845c61e8009d6817349152e48ac4a0397b67e', None),
    'params.core@1.2.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', 'f608332215aa7b1025c07ff6e8a469f22ec726a5325c6518640bd79c04974591', None),
    'params.core@1.3.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', 'f810f9b203efeea475cfc30940845ceb4751ca60232d395f1280b05a6e0427b9', None),
    'params.core@1.4.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', 'a91a9cf4c440637df4b87e5c4539615b3ac3ad85eec1e39c07d4ce2e38a60a24', None),
    'params.core@1.5.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '8756b3693b5873231679305180fb54ea99045b763c5e9bb7f6b5476720c7fd70', None),
    'params.core@1.6.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '531b62da48c256ad39a6dd8f0ef53652147aef76bfca8a09ab8673c9520beaac', None),
    'params.magnetics@1.0.0': ({}, '573085a15afb9c6f8827058e909518994b0348acb10d252f4e17ef27c41b0536', '0e070a15f901cf180ce4b01d776fd6f3c01b0105cd047b70d69ed3aaf0b37f74', None),
    'sys.roots@1.0.0': ({'object_type': 1, 'terminal_def': 1, 'port_def': 1, 'port_def_terminal': 3}, '934f8d3e8770b297ba1bc33ce41e2e45f37d3fb0c9bf77d3641f4d43d9534db7', 'dc9898720c5dceebfa1eef504f6940ff083aa70b4f3f9cb9251b07ace7eda030', 'ba9657d13f45b5d8843f6009b03a2cab4a11c2a17d737576825d188aecba4bbd'),
    'topo.cells@1.4.0': ({'index_domain': 1, 'object_type': 3, 'terminal_def': 14, 'slot_def': 4, 'port_def': 1, 'port_def_terminal': 2, 'net_def': 7, 'net_def_member': 19, 'switching_state_def': 4, 'state_transition': 4}, '4b7cc9b22a248108e625da144dd0a49cbe25cc0071a34c121774f0bc9b8f2ac4', '27b8a3b7fd4168fadd26245d19c9b8a8a3155bba996dfa3c2772fe11e9aef34d', '8635b253250a7d07900709f0680df80465daaf54b2a10e19adda3e82b7c96088'),
    'topo.dclinks@1.0.0': ({'object_type': 2, 'terminal_def': 4, 'slot_def': 1, 'port_def': 1, 'port_def_terminal': 2, 'net_def': 2, 'net_def_member': 4, 'topology_definition': 1, 'topology_variant': 1, 'topology_revision': 1}, 'd9c979c10e558beb253534b61ce78803982d1ef77fb2e1685b64df0468b7d4c9', 'fedc9b15805a0e6fe2f80dc831adb72c43c73bd6af9b3e549da980b3bd2779f4', '582b4907d8a7c39e3e5dcc29938e69f3e4649e1d0903056a313785d15a8d766b'),
    'topo.dclinks@1.1.0': ({'object_type': 2, 'terminal_def': 4, 'slot_def': 1, 'port_def': 1, 'port_def_terminal': 2, 'net_def': 2, 'net_def_member': 4, 'topology_revision': 1}, 'f07ced70dd73fd2f6851b82f9d6f9a4b0326d712686b401bdf30419a21971d8f', 'd857e5446aa2b808dee9d0ecd75cfc4be2c0b0b8fee0f42c905c0edc2c960a5b', 'f388ce9300b5790b745034dfa428cd2d7d3f4fdd28eb0e80be5c91374a762b8e'),
    'topo.inverters@2.10.0': ({'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_definition': 1, 'topology_variant': 1, 'topology_revision': 1}, 'ce32ea209d01a6a61267db90ebf92dbc45fe7f287dc9c88866521f856f23b4bb', 'e2e31f6ab612fdc120f5979e1b8130087c9b11b08c2b47b8c8609f810d89c549', '9e08f561909ea0f6270a87a2f6d83225bf6fb79988e9b4ea23a41c2802292406'),
    'topo.inverters@2.11.0': ({'object_type': 1, 'terminal_def': 3, 'slot_def': 1, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, '6a3df464a7bd60da2c6b2dc1afe9719f6ed3f47653db18fd03082af96a074e26', '405bdaa425432d12428e1bd5907e08e1c8cda47f660355534a44fb8ded11b4c0', '9f3d1cd3941a610a0ec73e9b4a14a57f5918a90dbed7e19fddb772c6db561bf8'),
    'topo.inverters@2.12.0': ({'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, '53d399085c5336cd2454f50c1cf9794f3e0bfb020b06302773440ba3da2948be', '57f19a2fb3fecc21b23d820212fed4deda4603011240266c6eed566faee40cec', 'd188213c34a745f42291bb3a73f4fe2130992d9ac0c9140f39038fa9a8f467f7'),
    'topo.inverters@2.13.0': ({'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, '74785ccc3984337308e37a6346fec08389218075d6787f242d89ac5b338fe082', 'b0ec5319856efe5fcef64a2960eaf1781d43587111d271b689a68d9654685474', '7232c092a4dfa1e6e3b48cf6f8cc1ae28e30edac9d98d52c6a05256f02d0e21b'),
    'topo.inverters@2.14.0': ({'object_type': 3, 'terminal_def': 6, 'slot_def': 5, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 4, 'net_def_member': 8, 'topology_revision': 1}, 'a5a53573c379f627fb732ed0259473d7c2759504f86421b6252a5e20f2913f9b', '70ea589011143725454cae928de525c7729e814da1ad4c713d97207a83841159', '0f3622123b8c53d0816634df1a4dc167f5a3949375bbac38f8ac8792109a60a5'),
    'topo.inverters@2.3.0': ({'object_type': 1, 'terminal_def': 3, 'slot_def': 1, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, '831165432d934f3dddc8c5ff7d74b6d4246b9ce49b827a29af0365262e5b25ad', '55f5aa9a9b593d2fa31b2425f904cee90b76bb2c06c944dfbfb70b822b74ce18', 'd524fef6d21421a3620f82cab146244765fe67bc3300e7cb38dd4d76916afc4b'),
    'topo.inverters@2.4.0': ({'object_type': 1, 'terminal_def': 3, 'slot_def': 1, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, '097774d772d0f7b872c5d977b67af5d53de1d070ccd7a4f868e6b5de8b200131', 'bfa70eb6d96205651712732261e333f239a0882dbfc303b3ba97192c0e29096a', 'c933bc160d1b7ebe6a9a4b3bae229e417e68e432c54f64e9ce4ea23274b44ef2'),
    'topo.inverters@2.5.0': ({'object_type': 1, 'terminal_def': 3, 'slot_def': 1, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, '5d5706426b91abf9e11cfff05e05ef1e60c035a7c5ef1aec1dd97a390845942d', '6c15b357fc6f9b52af7a09b65ed47db345ebd6ecd559787503f8f69eb64641a7', '8a425f8342a961443d30c6e373a79a785893a2a8f29d69e186f4fea69aac4120'),
    'topo.inverters@2.6.0': ({'object_type': 1, 'terminal_def': 3, 'slot_def': 1, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, '1faa1877834b6c08dca138d122bea76e047f6e1f92040493e9a16ef94fc35851', '5efb2a0efc72051c6746cd49c0b6a12e2c8885983f60c3af717f739c048ddb2f', 'ddc93ae0e96312a213d27709d85bca19d2f2ad238d53985df8f1d4b87a49a06e'),
    'topo.inverters@2.7.0': ({'object_type': 1, 'terminal_def': 3, 'slot_def': 1, 'port_def': 4, 'port_def_terminal': 9, 'net_def': 3, 'net_def_member': 6, 'topology_revision': 1}, 'b6d6680cdf473898f27b3daa88108b9b03f45e8bba4ce0ba570bbd6e6373bc84', '01c41bd307d2b742a0a6d482c6e52efc8531a150318ae5b139cfdedb9266aaee', 'd858a2b2b17291e2d8b45fd14565f21646aa197ea9c6bd73fe1558be884ffe8f'),
    'vocab.porttypes@1.1.0': ({'port_type': 4, 'port_type_compatibility': 6}, '6a21612853ea0f954dc89d0c91ac164b6ddc4405e8d099600905793ad44d063d', '428ece71d6d30c4b44a83dc668cf4ad52ba5225e5bde4a1d6ed82d191d96b6a7', None),
}


# ------------------------------------------------------------------ helpers
def pkg_of(ref: str) -> dict:
    return load_file(FIX / f"{ref}.json")


def reordered(pkg: dict, keys: list[str]) -> dict:
    """FIXTURE: ``pkg`` with its object types in the order ``keys``; nothing else changes."""
    out = copy.deepcopy(pkg)
    by_key = {o["key"]: o for o in out["object_types"]}
    assert sorted(keys) == sorted(by_key)
    out["object_types"] = [by_key[k] for k in keys]
    return out


def stage_first(pkg: dict | None = None) -> dict:
    pkg = pkg or pkg_of(INV)
    keys = [o["key"] for o in pkg["object_types"]]
    return reordered(pkg, [STAGE_KEY] + [k for k in keys if k != STAGE_KEY])


def type_index(pkg: dict, key: str) -> int:
    return [o["key"] for o in pkg["object_types"]].index(key)


def new_tenant(sql) -> uuid.UUID:
    t = uuid.uuid4()
    sql("peep_identity", t, "INSERT INTO platform.tenant (tenant_id, name) VALUES (%s, %s)", (t, f"s4ldr-{t.hex[:6]}"))
    return t


def publish(conn, tenant, *packages, user=None):
    """Each package in its own unit of work as ``peep_wp2`` (the publication service); returns the Published list."""
    out = []
    for pkg in packages:
        with unit_of_work(conn, "peep_wp2", tenant) as u:
            out.append(publish_package(u, pkg, publisher=user or uuid.uuid4(), tenant_id=tenant))
    return out


def tenant_with_requirements(conn, sql, *refs: str) -> uuid.UUID:
    t = new_tenant(sql)
    publish(conn, t, *(pkg_of(r) for r in (refs or REQS)))
    return t


def _j(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), default=str)


def snapshot(database: str, pv: uuid.UUID) -> dict[str, list[str]]:
    """Every wp4a row of package version ``pv`` as a natural-key tuple (type, port type and domain references as
    ``package@version:key``, terminal / slot / net references by name; never a row id), sorted per table. Superuser
    read: the rows are compared, not the access rules."""
    with psycopg.connect(database) as c:
        ref = {}
        for table in ("object_type", "port_type", "index_domain"):
            for i, pid, ver, key in c.execute(f"SELECT x.id, p.package_id, p.version, x.key FROM wp4a.{table} x "
                                              "JOIN wp2.package_version p ON p.id = x.package_version_id").fetchall():
                ref[i] = f"{pid}@{ver}:{key}"
        term = {i: (ref[o], n) for i, o, n in c.execute("SELECT id, object_type_id, name FROM wp4a.terminal_def")}
        slot = {i: (ref[o], n) for i, o, n in c.execute("SELECT id, parent_type_id, slot_name FROM wp4a.slot_def")}
        net = {i: (ref[o], n) for i, o, n in c.execute("SELECT id, composite_type_id, name_pattern FROM wp4a.net_def")}
        port = {i: (ref[o], n) for i, o, n in c.execute("SELECT id, object_type_id, name FROM wp4a.port_def")}
        tdef = {i: k for i, k in c.execute("SELECT id, key FROM wp4a.topology_definition")}
        tvar = {i: (tdef[d], v) for i, d, v in c.execute("SELECT id, definition_id, variant_key FROM wp4a.topology_variant")}
        r = ref.get
        rows = {          # table: (columns, natural-key tuple of a row)
            "index_domain": ("key, kind, bound_to, default_values", lambda x: x),
            "port_type": ("key, members", lambda x: x),
            "port_type_compatibility": ("a_type_id, b_type_id", lambda x: (r(x[0]), r(x[1]))),
            "object_type": ("key, kind, is_switching_cell, is_isolation_barrier, content", lambda x: x),
            "terminal_def": (("object_type_id, name, nature, domain_kind, direction, required, is_boundary, index_domain_id,"
                              " reference_terminal_id, internal_tie_to_id, isolation_group"),
                             lambda x: (r(x[0]), *x[1:7], r(x[7]), term.get(x[8]), term.get(x[9]), x[10])),
            "slot_def": (("parent_type_id, slot_name, child_type_id, component_role, index_domain_id, min_count, max_count,"
                          " applicability, ordinal"), lambda x: (r(x[0]), x[1], r(x[2]), x[3], r(x[4]), *x[5:])),
            "port_def": ("object_type_id, name, port_type_id, index_domain_id, power_flow, optional",
                         lambda x: (r(x[0]), x[1], r(x[2]), r(x[3]), x[4], x[5])),
            "port_def_terminal": (("port_def_id, owner_type_id, member_role, member_slot_def_id, member_slot_index_expr,"
                                   " member_object_type_id, terminal_def_id, terminal_index_expr"),
                                  lambda x: (port[x[0]], r(x[1]), x[2], slot.get(x[3]), x[4], r(x[5]), term[x[6]], x[7])),
            "net_def": (("composite_type_id, name_pattern, index_variable, index_domain_id, domain_kind, expected_potential,"
                         " applicability"), lambda x: (r(x[0]), x[1], x[2], r(x[3]), *x[4:])),
            "net_def_member": (("net_def_id, composite_type_id, slot_def_id, slot_index_expr, member_object_type_id,"
                                " terminal_def_id, terminal_index_expr, ordinal"),
                               lambda x: (net[x[0]], r(x[1]), slot.get(x[2]), x[3], r(x[4]), term[x[5]], x[6], x[7])),
            "switching_state_def": (("cell_type_id, state_key, class, hazard, gate_vector, output_connection,"
                                     " conduction_paths"), lambda x: (r(x[0]), *x[1:])),
            "state_transition": ("cell_type_id, from_state, to_state, sequence", lambda x: (r(x[0]), *x[1:])),
            "topology_definition": ("key, conversion_function, family, level_count, isolation, power_flow_capability",
                                    lambda x: x),
            "topology_variant": ("definition_id, variant_key", lambda x: (tdef[x[0]], x[1])),
            "topology_revision": (("variant_id, semver, root_object_type_id, state, change_class, structure_hash,"
                                   " content_hash, operating_modes, constraints, method_bindings"),
                                  lambda x: (tvar[x[0]], x[1], r(x[2]), *x[3:])),
        }
        out = {}
        for table, (cols, f) in rows.items():
            out[table] = sorted(_j(f(tuple(x))) for x in c.execute(
                f"SELECT {cols} FROM wp4a.{table} WHERE package_version_id = %s", (pv,)))
    return out


def digest(snap: dict) -> tuple[dict[str, int], str]:
    """(non-zero row counts per table, sha256 of the canonical snapshot)."""
    return ({t: len(v) for t, v in snap.items() if v},
            hashlib.sha256(_j(snap).encode()).hexdigest())


def rows_of_tenant(database: str, tenant: uuid.UUID) -> dict[str, int]:
    with psycopg.connect(database) as c:
        out = {t: c.execute(f"SELECT count(*) FROM wp4a.{t} WHERE tenant_id = %s", (tenant,)).fetchone()[0]
               for t in TABLES}
        out["package_version"] = c.execute("SELECT count(*) FROM wp2.package_version WHERE tenant_id = %s",
                                           (tenant,)).fetchone()[0]
    return out


def topology_hashes_of(database: str, pv) -> list[tuple]:
    with psycopg.connect(database) as c:
        return c.execute("SELECT structure_hash, content_hash FROM wp4a.topology_revision WHERE package_version_id = %s",
                         (pv,)).fetchall()


def chain_package(order=("fx.ldr.a", "fx.ldr.b", "fx.ldr.c")) -> dict:
    """FIXTURE three-deep chain: A's net and port use B's terminals, B's net uses C's terminal; listed in ``order``."""
    types = {
        "fx.ldr.a": {"key": "fx.ldr.a", "kind": "COMPOSITE", "label": "FIXTURE",
                     "terminals": [{"name": "T", "nature": "POWER", "boundary": True}],
                     "slots": [{"name": "b", "type": "fx.ldr.b", "ordinal": 1}],
                     "ports": [{"name": "G", "type": "GATE_DRIVE", "members": {"ctrl": "b.GX", "ref": "b.GR"}}],
                     "nets": [{"name": "N1", "domain": "SWITCHING_NODE", "members": ["self.T", "b.X"]}]},
        "fx.ldr.b": {"key": "fx.ldr.b", "kind": "COMPOSITE", "label": "FIXTURE",
                     "terminals": [{"name": "X", "nature": "POWER", "boundary": True},
                                   {"name": "GX", "nature": "SIGNAL", "domain": "GATE_DRIVE", "boundary": True},
                                   {"name": "GR", "nature": "SIGNAL", "domain": "GATE_DRIVE", "boundary": True}],
                     "slots": [{"name": "c", "type": "fx.ldr.c", "ordinal": 1}],
                     "nets": [{"name": "N2", "domain": "SWITCHING_NODE", "members": ["self.X", "c.Y"]}]},
        "fx.ldr.c": {"key": "fx.ldr.c", "kind": "LEAF", "label": "FIXTURE",
                     "terminals": [{"name": "Y", "nature": "POWER", "direction": "PASSIVE"}]},
    }
    return {"package": "fx.s4ldr.chain", "version": "1.0.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
            "label": "FIXTURE S4-LDR three-deep chain (test only)",
            "requires": [{"package_id": "vocab.porttypes", "version": "1.1.0"}],
            "object_types": [copy.deepcopy(types[k]) for k in order]}


def problems_of(exc) -> list[tuple[str, str]]:
    return [tuple(p) for p in exc.value.details["problems"]]


# ================================================================== KB-1 / AC-1: any type order publishes
def test_a_package_publishes_in_either_type_order(conn, sql, database):
    shipped = pkg_of(INV)
    keys = [o["key"] for o in shipped["object_types"]]
    assert keys.index(STAGE_KEY) == len(keys) - 1                   # the shipped file lists the stage last
    for perm in itertools.permutations(keys):
        t = tenant_with_requirements(conn, sql)
        (pub,) = publish(conn, t, reordered(shipped, list(perm)))
        assert len(pub.topology_revisions) == 1, perm
        assert rows_of_tenant(database, t)["topology_revision"] == 1, perm
    # a FIXTURE three-deep chain listed outermost first (A uses B's terminals, B uses C's), and innermost first
    for order in (("fx.ldr.a", "fx.ldr.b", "fx.ldr.c"), ("fx.ldr.c", "fx.ldr.b", "fx.ldr.a")):
        t = tenant_with_requirements(conn, sql, "vocab.porttypes@1.1.0")
        (pub,) = publish(conn, t, chain_package(order))
        counts, _ = digest(snapshot(database, pub.package_version_id))
        assert counts == {"object_type": 3, "terminal_def": 5, "slot_def": 2, "port_def": 1, "port_def_terminal": 2,
                          "net_def": 2, "net_def_member": 4}, order


# ================================================================== KB-2 / AC-2: identical rows in both orders
def test_projected_rows_are_identical_in_both_orders(conn, sql, database):
    shipped, first = pkg_of(INV), stage_first()
    t1, t2 = tenant_with_requirements(conn, sql), tenant_with_requirements(conn, sql)
    (a,) = publish(conn, t1, shipped)
    (b,) = publish(conn, t2, first)
    sa, sb = snapshot(database, a.package_version_id), snapshot(database, b.package_version_id)
    for table in TABLES:
        assert sa[table] == sb[table], table
    assert digest(sa) == RECORDED_214                                # the rows the loader of 28a630b stored
    assert a.structure_hash == b.structure_hash
    assert topology_hashes_of(database, a.package_version_id) == topology_hashes_of(database, b.package_version_id)
    # content_hash differs only because the file order differs: sorting the types back gives the shipped hash
    assert a.content_hash != b.content_hash
    assert b.content_hash == sha256_hex(first)
    assert sha256_hex(reordered(first, [o["key"] for o in shipped["object_types"]])) == a.content_hash
    with psycopg.connect(database) as c:
        stored = {pv: c.execute("SELECT content FROM wp2.package_version WHERE id = %s", (pv,)).fetchone()[0]
                  for pv in (a.package_version_id, b.package_version_id)}
    assert stored[b.package_version_id] == first and stored[a.package_version_id] == shipped


# ================================================================== KB-3 / AC-4: shipped packages project as before
def test_every_shipped_package_projects_as_before(database):
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(s.dsn) as c:
        run = publish_shipped(c, tenant_id=s.tenant, publisher=s.identity.user_id)
    assert run.problems == [] and {r.action for r in run.results} == {"PUBLISHED"}
    golden = json.loads((FIX / "HASHES.json").read_text())
    got = {}
    with psycopg.connect(database) as c:
        versions = c.execute("SELECT package_id || '@' || version, id, content_hash, structure_hash "
                             "FROM wp2.package_version WHERE tenant_id = %s", (s.tenant,)).fetchall()
    for ref, pv, content_hash, structure_hash in versions:
        counts, sha = digest(snapshot(database, pv))
        got[ref] = (counts, sha, content_hash, structure_hash)
        if ref in golden:
            assert (golden[ref]["content_hash"], golden[ref]["structure_hash"]) == (content_hash, structure_hash), ref
    # every shipped file publishes; the 34 recorded from 28a630b keep their rows and hashes. Packages added after
    # S4-LDR (S4-TOPO: params.core 1.7.0, topo.cells 1.5.0, topo.dclinks 1.2.0, topo.inverters 2.15.0) have no
    # "before" and are checked by their own task's tests, so the recorded set is a subset, not the whole directory.
    assert len(got) == len(read_directory(SHIPPED_DIR)[0]) and set(RECORDED_SHIPPED) <= set(got)
    for ref, want in RECORDED_SHIPPED.items():
        assert got[ref] == tuple(want), ref


# ================================================================== KB-5 / AC-6: a frozen design replays unchanged
def test_a_frozen_design_replays_after_an_any_order_publication(database):
    from .test_s2rel_api import freeze
    from .test_s2runb_api import declare_thermal_nc, run
    from .test_s3int_api import reference

    s = Stack(database, uuid.uuid4().hex[:6])
    rev, _ = reference(s, inv="inv.vsi2l/3w@1.14.0")
    declare_thermal_nc(s, rev)
    assert s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"] is not None
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    stages = s.call("GET", f"/revisions/{rev}/stages", 200)
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    # a later publication in the same tenant: a stage-first FIXTURE copy under a test-only package id and topology key
    fx = stage_first()
    fx["package"], fx["version"] = "fx.s4ldr.inverters", "1.0.0"
    fx["label"] = "FIXTURE S4-LDR stage-first copy of topo.inverters 2.14.0 (test only)"
    fx["topologies"][0]["key"] = "fx.ldr.vsi2l"
    with psycopg.connect(s.dsn) as c:
        (pub,) = publish(c, s.tenant, fx, user=s.identity.user_id)
    assert len(pub.topology_revisions) == 1
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED", rp
    assert rp["runs"] and {r["result"] for r in rp["runs"]} == {"REPRODUCED"}
    assert s.call("GET", f"/revisions/{rev}/stages", 200) == stages              # same pinned structure and findings
    assert s.call("GET", f"/revisions/{rev}/lockfile", 200) == lf
    assert "fx.s4ldr.inverters" not in {x["package_id"] for x in lf["A"]}
    got = s.call("GET", f"/runs/{out['id']}", 200)
    assert (got["assessment"], sorted(got["assessment_reasons"])) == (out["assessment"], sorted(out["assessment_reasons"]))


# ================================================================== KB-6 / AC-7, AC-8: never a raw error
def test_a_missing_terminal_is_refused_with_a_path_never_a_type_error(conn, sql, database):
    shipped = pkg_of(INV)
    # AC-7: the package checks refuse a member naming an undefined terminal, in both orders, before any row is written
    for pkg in (shipped, stage_first()):
        si = type_index(pkg, STAGE_KEY)
        bad = copy.deepcopy(pkg)
        st = bad["object_types"][si]
        st["nets"][2]["members"][1] = "l_out.ZZ[p]"                  # MID: l_out.A[p] -> an undefined terminal
        st["ports"][2]["members"]["ctrl"] = "leg[p].GZ"              # GATE_HI: a port member case
        t = tenant_with_requirements(conn, sql)
        before = rows_of_tenant(database, t)

        class Rollback(Exception):
            pass

        # before any row is written: looked at inside the caller's unit, before its rollback (PR-S4LDR-004)
        with pytest.raises(Rollback), unit_of_work(conn, "peep_wp2", t) as u:
            with pytest.raises(PortError) as exc:
                publish_package(u, bad, publisher=uuid.uuid4(), tenant_id=t)
            assert u.execute("SELECT count(*) FROM wp2.package_version WHERE tenant_id = %s AND package_id = %s AND "
                             "version = %s", (t, bad["package"], bad["version"])).fetchone()[0] == 0
            raise Rollback
        assert_code(exc, "PACKAGE_SCHEMA_INVALID")
        got = problems_of(exc)
        assert (f"$.object_types[{si}].nets[2].members[1]", "terminal ZZ is not defined on l_out") in got
        assert (f"$.object_types[{si}].ports[2].members.ctrl", "terminal GZ is not defined on leg") in got
        assert rows_of_tenant(database, t) == before
    # AC-8 (Q2 a): the stored content of a required package is tampered (superuser) so that the checks pass, but the
    # terminal has no stored row: still PACKAGE_SCHEMA_INVALID with the member's path, never a TypeError
    for pkg in (shipped, stage_first()):
        t = tenant_with_requirements(conn, sql)
        with psycopg.connect(database) as su:
            su.execute("SET session_replication_role = replica")
            pv, content = su.execute("SELECT id, content FROM wp2.package_version WHERE tenant_id = %s AND "
                                     "package_id = 'topo.cells' AND version = '1.4.0'", (t,)).fetchone()
            (cell,) = [o for o in content["object_types"] if o["key"] == "cell.halfbridge"]
            mid = next(x for x in cell["terminals"] if x["name"] == "MID")
            ghi = next(x for x in cell["terminals"] if x["name"] == "G_HI")
            cell["terminals"] += [{**mid, "name": "ZZ"}, {**ghi, "name": "GZ"}]
            su.execute("UPDATE wp2.package_version SET content = %s WHERE id = %s", (json.dumps(content), pv))
        si = type_index(pkg, STAGE_KEY)
        for case in ("net", "port"):
            bad = copy.deepcopy(pkg)
            st = bad["object_types"][si]
            if case == "net":
                st["nets"][2]["members"].append("leg[p].ZZ")
                path = f"$.object_types[{si}].nets[2].members[2]"
            else:
                st["ports"][2]["members"]["ctrl"] = "leg[p].GZ"
                path = f"$.object_types[{si}].ports[2].members.ctrl"
            before = rows_of_tenant(database, t)
            with pytest.raises(PortError) as exc:
                publish(conn, t, bad)
            assert_code(exc, "PACKAGE_SCHEMA_INVALID")
            ((where, msg),) = problems_of(exc)
            assert where == path, (case, where)
            assert ("ZZ" if case == "net" else "GZ") in msg and "cell.halfbridge" in msg, msg
            assert rows_of_tenant(database, t) == before


# ================================================================== KB-7 / AC-9: a late refusal leaves nothing
def test_a_late_refusal_leaves_no_rows_in_either_order(conn, sql, database):
    for pkg in (pkg_of(INV), stage_first()):
        t = tenant_with_requirements(conn, sql, *REQS, "topo.inverters@2.13.0")
        clash = copy.deepcopy(pkg)
        clash["topologies"][0]["family"] = "CSI"          # identity of a published topology cannot change: refused last
        before = rows_of_tenant(database, t)

        class Rollback(Exception):
            pass

        with pytest.raises(Rollback), unit_of_work(conn, "peep_wp2", t) as u:   # the caller rolls back on a refusal
            with pytest.raises(PortError) as exc:
                publish_package(u, clash, publisher=uuid.uuid4(), tenant_id=t)
            assert_code(exc, "PACKAGE_SCHEMA_INVALID")
            assert problems_of(exc) == [("$.topologies", "identity attributes are immutable")]
            assert u.execute("SELECT current_user").fetchone()[0] == "peep_wp2"       # the caller's role is back
            raise Rollback
        assert rows_of_tenant(database, t) == before                  # nothing of the refused version is left
        with unit_of_work(conn, "peep_wp2", t) as u:                  # the next publication on the connection works
            pub = publish_package(u, pkg, publisher=uuid.uuid4(), tenant_id=t)
        after = rows_of_tenant(database, t)
        assert after["package_version"] == before["package_version"] + 1
        reused = ("topology_definition", "topology_variant")          # 2.13.0 created them in this tenant
        assert digest(snapshot(database, pub.package_version_id))[0] == {
            k: v for k, v in RECORDED_214[0].items() if k not in reused}
        with psycopg.connect(database) as c:
            assert c.execute("SELECT count(*) FROM wp2.package_version WHERE tenant_id = %s AND package_id = %s "
                             "AND version = %s", (t, "topo.inverters", "2.14.0")).fetchone()[0] == 1


# ================================================================== KB-8 / AC-10, AC-3: start-up path, same stage
def _stage_view(s, database):
    from .test_s3plan_api import design
    from .test_s4lout_api import memberships

    rev = design(s, inv="inv.vsi2l/3w@1.14.0")
    elements, cursor = [], None
    while True:                                             # every page of the element list
        page = s.call("GET", f"/revisions/{rev}/elements", 200,
                      params={"limit": 200, **({"cursor": cursor} if cursor else {})})
        elements += page["items"]
        cursor = page["next_cursor"]
        if not cursor:
            break
    objects = sorted((e["kind"], e["path"], e.get("type_key")) for e in elements)
    terms = memberships(database, rev)
    findings = sorted(_j({k: v for k, v in f.items() if k not in ("id", "element_id")})
                      for f in s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"])
    return objects, {t: sorted(n) for t, n in terms.items()}, findings


def test_start_up_loads_a_stage_first_package_and_the_stage_is_the_same(database, tmp_path):
    for f in SHIPPED_DIR.glob("*@*.json"):
        shutil.copy(f, tmp_path / f.name)
    (tmp_path / f"{INV}.json").write_text(json.dumps(stage_first(), indent=2), encoding="utf-8")
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(s.dsn) as c:
        run = publish_shipped(c, tenant_id=s.tenant, publisher=s.identity.user_id, directory=tmp_path)
    assert run.problems == [], run.problems
    assert ("topo.inverters", "2.14.0", "PUBLISHED") in {(r.package, r.version, r.action) for r in run.results}
    ref = Stack(database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(ref.dsn) as c:
        assert publish_shipped(c, tenant_id=ref.tenant, publisher=ref.identity.user_id).problems == []
    with psycopg.connect(database) as c:
        hashes = {t: c.execute("SELECT content_hash, structure_hash FROM wp2.package_version WHERE tenant_id = %s AND "
                               "package_id = 'topo.inverters' AND version = '2.14.0'", (t,)).fetchone()
                  for t in (s.tenant, ref.tenant)}
    assert hashes[s.tenant][0] == sha256_hex(stage_first()) != hashes[ref.tenant][0]     # the stage-first copy is in
    assert hashes[s.tenant][1] == hashes[ref.tenant][1]
    objects, terms, findings = _stage_view(s, database)
    objects_ref, terms_ref, findings_ref = _stage_view(ref, database)
    assert objects == objects_ref and terms == terms_ref and findings == findings_ref
    l_out = [t for t in terms if t.startswith("sys/inverter[1]/l_out.")]
    assert len(l_out) == 6 and all(len(terms[t]) == 1 for t in l_out)         # each l_out terminal in exactly one net


# ================================================================== P6 boundaries (probe, kept as tests)
def test_publication_boundaries_in_the_other_order(conn, sql, database):
    t = tenant_with_requirements(conn, sql)
    (pub,) = publish(conn, t, pkg_of(INV))
    before = rows_of_tenant(database, t)
    with pytest.raises(PortError) as exc:                  # the same version again, now stage-first: immutable
        publish(conn, t, stage_first())
    assert_code(exc, "PACKAGE_IMMUTABLE")
    assert rows_of_tenant(database, t) == before
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp4a", t) as u:      # wrong role
        publish_package(u, stage_first(), publisher=uuid.uuid4(), tenant_id=t)
    assert_code(exc, "FORBIDDEN")
    other = tenant_with_requirements(conn, sql)
    seen = sql("peep_wp4a", other, "SELECT count(*) FROM wp4a.object_type WHERE package_version_id = %s",
               (pub.package_version_id,), fetch=True)
    assert seen == [(0,)]                                   # another tenant does not see the rows
    # SYSTEM publication (peep_release) of a stage-first copy is a probe of the result report only: SYSTEM rows persist in
    # the session database and test_knowledge.py::test_r03_* fails when any SYSTEM terminal row exists (PR-S4LOUT-006)


# ================================================================== P7 hand count of the stage-first copy
def test_rows_counted_by_hand_from_the_stage_first_json(conn, sql, database):
    pkg = stage_first()
    want = {"object_type": len(pkg["object_types"]),
            "terminal_def": sum(len(o["terminals"]) for o in pkg["object_types"]),
            "slot_def": sum(len(o.get("slots", [])) for o in pkg["object_types"]),
            "port_def": sum(len(o.get("ports", [])) for o in pkg["object_types"]),
            "port_def_terminal": sum(len(p["members"]) for o in pkg["object_types"] for p in o.get("ports", [])),
            "net_def": sum(len(o.get("nets", [])) for o in pkg["object_types"]),
            "net_def_member": sum(len(n["members"]) for o in pkg["object_types"] for n in o.get("nets", [])),
            "topology_definition": 1, "topology_variant": 1, "topology_revision": 1}
    assert want == {"object_type": 3, "terminal_def": 6, "slot_def": 5, "port_def": 4, "port_def_terminal": 9,
                    "net_def": 4, "net_def_member": 8, "topology_definition": 1, "topology_variant": 1,
                    "topology_revision": 1}
    t = tenant_with_requirements(conn, sql)
    (pub,) = publish(conn, t, pkg)
    assert digest(snapshot(database, pub.package_version_id))[0] == want


def test_hashes_of_both_orders_from_the_files_alone():
    shipped, first = pkg_of(INV), stage_first()
    req = {r: pkg_of(r) for r in REQS}
    a, b = package_hashes(shipped, req), package_hashes(first, req)
    assert a[1:] == b[1:] and a[0] != b[0]
