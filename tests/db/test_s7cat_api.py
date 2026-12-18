"""S7-CAT through HTTP against PostgreSQL: the MCU catalogue (MM-10.01, package type MCU_CATALOGUE, MM-04.09) and the
toolchain registry (MM-10.09). FIXTURE data only (A-73: real rows wait for the owner's datasheets and errata).

Shared tests of the brief: KB-2 (errata per silicon revision), KB-3 (unknown revision refused, never defaulted); the
loader side of KB-4 and KB-5 is checked again through publication.
"""

import copy
import json
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.firmware.catalogue import McuCatalogueImpl
from peep.firmware.toolchain import ToolchainRegistryImpl
from peep.knowledge import mcu_catalogue as M
from peep.knowledge.loader import load_file
from peep.shared.actors import Actor, ActorKind
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

from .api_support import Stack, problem

pytestmark = pytest.mark.db

ST = M.MCU_DIR / "mcu.st_stm32g4@1.0.0.json"
TI = M.MCU_DIR / "mcu.ti_c2000_f28003x@1.0.0.json"
ST_DEV = "FIXTURE-STG4-DEVICE-1"
TI_DEV = "FIXTURE-TI28-DEVICE-1"


def publish(s: Stack):
    with psycopg.connect(s.dsn) as c:
        return M.publish_shipped_catalogues(c, tenant_id=s.tenant, publisher=s.identity.user_id)


def ctx(s: Stack) -> CallContext:
    return CallContext(actor=Actor(s.identity.user_id, ActorKind.USER))


@pytest.fixture
def stack(database):
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    assert [p.action for p in publish(s)] == ["PUBLISHED", "PUBLISHED"]
    return s


def device_url(package, device, revision=None):
    return f"/mcu-devices/{package}/1.0.0/{device}" + (f"?revision={revision}" if revision else "")


# ---------------------------------------------------------------------------------------------- the catalogue
def test_two_families_are_listed_with_their_silicon_revisions_and_the_fixture_flag(database):
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    assert s.call("GET", "/mcu-devices", 200) == {"items": [], "next_cursor": None}            # nothing loaded: empty
    publish(s)
    page = s.call("GET", "/mcu-devices", 200)
    assert [(i["package_id"], i["device_key"], i["silicon_revisions"], i["fixture"]) for i in page["items"]] == [
        ("mcu.st_stm32g4", ST_DEV, ["FIXREV-A", "FIXREV-B"], True),
        ("mcu.ti_c2000_f28003x", TI_DEV, ["FIXREV-A", "FIXREV-B"], True)]
    assert [(i["vendor"], i["family_name"]) for i in page["items"]] == [("ST", "STM32G4"), ("TI", "C2000 F28003x")]
    assert [i["content_hash"] for i in page["items"]] == [sha256_hex(load_file(ST)), sha256_hex(load_file(TI))]
    first = s.call("GET", "/mcu-devices?limit=1", 200)
    assert len(first["items"]) == 1 and first["next_cursor"]
    rest = s.call("GET", f"/mcu-devices?limit=1&cursor={first['next_cursor']}", 200)
    assert [i["package_id"] for i in rest["items"]] == ["mcu.ti_c2000_f28003x"] and rest["next_cursor"] is None
    pkgs = {p["package_id"]: p for p in s.call("GET", "/packages", 200)["items"]}
    assert pkgs["mcu.st_stm32g4"]["package_type"] == "MCU_CATALOGUE" and pkgs["mcu.st_stm32g4"]["fixture"] is True


@pytest.mark.parametrize("package, device, path", [("mcu.st_stm32g4", ST_DEV, ST), ("mcu.ti_c2000_f28003x", TI_DEV, TI)])
def test_two_silicon_revisions_differ_in_errata(stack, package, device, path):
    """KB-2: each revision answers with its own errata, as the file declares them, and with no other revision's."""
    declared = {r["revision"]: r["errata"] for r in load_file(path)["devices"][0]["silicon_revisions"]}
    got = {rev: stack.call("GET", device_url(package, device, rev), 200) for rev in declared}
    ids = {rev: [e["id"] for e in g["revision"]["errata"]] for rev, g in got.items()}
    assert ids == {rev: [e["id"] for e in errs] for rev, errs in declared.items()}
    assert ids["FIXREV-A"] != ids["FIXREV-B"] and not set(ids["FIXREV-A"]) & set(ids["FIXREV-B"])
    for rev, g in got.items():
        assert g["revision"]["revision"] == rev and g["revision"]["errata"] == declared[rev]
        assert "silicon_revisions" not in g["device"]
        assert g["silicon_revisions"] == ["FIXREV-A", "FIXREV-B"]          # the summary still lists what exists
    e = got["FIXREV-A"]["revision"]["errata"][0]
    assert {"id", "peripheral", "condition", "workaround", "severity", "prov"} <= set(e) and e["prov"]["label"] == "FIXTURE"


def test_the_device_is_returned_as_the_package_holds_it(stack):
    g = stack.call("GET", device_url("mcu.st_stm32g4", ST_DEV, "FIXREV-B"), 200)
    d = copy.deepcopy(load_file(ST)["devices"][0])
    del d["silicon_revisions"]
    assert g["device"] == d and g["fixture"] is True and g["part_number"] == "FIXTURE-PART-STG4-1"
    adc = next(p for p in g["device"]["peripherals"] if p["type"] == "ADC")
    assert adc["capabilities"]["resolution_bits"] == {"value": 7, "prov": {"label": "FIXTURE", "status": "REVIEW_REQUIRED"}}
    assert "pins" in g["device"]["package_options"][0] and g["device"]["interconnect"][0]["kind"] == "TIMER_ADC_TRIGGER"


@pytest.mark.parametrize("revision", ["FIXREV-Z", "fixrev-a", "latest", "FIXREV-A ", "A", "FIXREV-C", "*", "0"])
def test_unknown_silicon_revision_refused(stack, revision):
    """KB-3: an unknown revision is refused with the known ones named; it is never read as the latest or the first."""
    r = stack.client.get(f"/api/v1/mcu-devices/mcu.st_stm32g4/1.0.0/{ST_DEV}", params={"revision": revision})
    body = problem(r, 404, "DEVICE_REVISION_UNKNOWN")
    assert body["details"]["known_revisions"] == ["FIXREV-A", "FIXREV-B"] and body["details"]["revision"] == revision
    assert "FIXREV-A" in body["user_message"] and revision.strip() in body["user_message"]


def test_a_missing_or_empty_revision_is_a_validation_error_not_a_default(stack):
    for q in ("", "?revision=", "?revision=" + "x" * 65):
        r = stack.client.get(f"/api/v1/mcu-devices/mcu.st_stm32g4/1.0.0/{ST_DEV}{q}")
        assert r.status_code == 422 and r.json()["code"] != "", (q, r.text)


def test_unknown_package_version_or_device_is_not_found_and_tenants_are_isolated(stack, database):
    for url in ("/mcu-devices/mcu.nothing/1.0.0/D?revision=R", "/mcu-devices/mcu.st_stm32g4/9.9.9/D?revision=R",
                f"/mcu-devices/mcu.st_stm32g4/1.0.0/{TI_DEV}?revision=FIXREV-A"):
        problem(stack.client.get("/api/v1" + url), 404, "RESOURCE_NOT_FOUND")
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    assert other.call("GET", "/mcu-devices", 200)["items"] == []
    problem(other.client.get("/api/v1" + device_url("mcu.st_stm32g4", ST_DEV, "FIXREV-A")), 404, "RESOURCE_NOT_FOUND")


def test_resolve_gives_the_package_version_to_pin(stack):
    with psycopg.connect(stack.dsn) as c:
        impl = McuCatalogueImpl(c, stack.tenant)
        pv = impl.resolve(ctx(stack), "mcu.st_stm32g4", "1.0.0")
        with pytest.raises(PortError) as e:
            impl.resolve(ctx(stack), "mcu.st_stm32g4", "2.0.0")
        assert e.value.code == "RESOURCE_NOT_FOUND"
        with unit_of_work(c, "peep_wp2", stack.tenant) as u:
            assert u.execute("SELECT package_type FROM wp2.package_version WHERE id = %s", (pv,)).fetchone() == ("MCU_CATALOGUE",)


# ---------------------------------------------------------------------------------------------- publication
def _key_reversed(x):
    if isinstance(x, dict):
        return {k: _key_reversed(x[k]) for k in reversed(list(x))}
    if isinstance(x, list):
        return [_key_reversed(v) for v in x]
    return x


def test_publication_is_idempotent_immutable_checked_and_role_bound(private_database):
    """P6: the same version published again (also with other key order) is a no-op; changed content under the same
    version is PACKAGE_IMMUTABLE; an invalid file is PACKAGE_SCHEMA_INVALID with every problem; wrong role FORBIDDEN."""
    s = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    assert [p.action for p in publish(s)] == ["PUBLISHED", "PUBLISHED"]
    assert [p.action for p in publish(s)] == ["ALREADY_PUBLISHED", "ALREADY_PUBLISHED"]
    reordered = _key_reversed(load_file(ST))
    changed = copy.deepcopy(load_file(ST))
    changed["devices"][0]["silicon_revisions"][0]["errata"][0]["severity"] = "LOW"
    invalid = copy.deepcopy(load_file(ST))
    invalid["version"] = "9.0.0"
    del invalid["devices"][0]["peripherals"][1]["capabilities"]["resolution_bits"]["prov"]
    invalid["devices"][0]["peripherals"][1]["capabilities"]["bogus"] = {"value": 1, "prov": {"label": "FIXTURE", "status": "REVIEW_REQUIRED"}}
    dup = copy.deepcopy(load_file(ST))
    dup["version"] = "9.1.0"
    dup["devices"][0]["silicon_revisions"][0]["errata"][0]["peripheral"] = "NOT_A_PERIPHERAL"
    nan = copy.deepcopy(load_file(ST))
    nan["version"] = "9.2.0"
    nan["devices"][0]["peripherals"][1]["capabilities"]["max_rate_sps"] = {
        "value": float("nan"), "prov": {"label": "FIXTURE", "status": "REVIEW_REQUIRED"}}
    with psycopg.connect(s.dsn) as c:
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", s.tenant) as u:        # P2: not a raw exception
            M.publish_catalogue(u, nan, publisher=s.identity.user_id, tenant_id=s.tenant)
        assert e.value.code == "PACKAGE_SCHEMA_INVALID" and "canonical" in e.value.details["problems"][0][1]
        with unit_of_work(c, "peep_wp2", s.tenant) as u:
            again = M.publish_catalogue(u, reordered, publisher=s.identity.user_id, tenant_id=s.tenant)
        assert again.action == "ALREADY_PUBLISHED" and again.content_hash == sha256_hex(load_file(ST))       # KB-5
        for pkg, code in ((changed, "PACKAGE_IMMUTABLE"), (invalid, "PACKAGE_SCHEMA_INVALID"), (dup, "PACKAGE_SCHEMA_INVALID")):
            with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", s.tenant) as u:
                M.publish_catalogue(u, pkg, publisher=s.identity.user_id, tenant_id=s.tenant)
            assert e.value.code == code
            if code == "PACKAGE_SCHEMA_INVALID":
                assert e.value.details["problems"]
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp3", s.tenant) as u:
            M.publish_catalogue(u, load_file(ST), publisher=s.identity.user_id, tenant_id=s.tenant)
        assert e.value.code == "FORBIDDEN"
        with unit_of_work(c, "peep_wp2", s.tenant) as u:
            rows = u.execute("SELECT package_id, version, package_type, scope, structure_hash FROM wp2.package_version "
                             "ORDER BY package_id").fetchall()
    assert rows == [("mcu.st_stm32g4", "1.0.0", "MCU_CATALOGUE", "TENANT", None),
                    ("mcu.ti_c2000_f28003x", "1.0.0", "MCU_CATALOGUE", "TENANT", None)]       # nothing from the refused files


def test_a_new_version_of_a_catalogue_is_a_new_row_and_both_are_listed(private_database):
    s = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    publish(s)
    v2 = copy.deepcopy(load_file(ST))
    v2["version"] = "1.1.0"
    v2["change_class"] = "MINOR"
    v2["devices"][0]["silicon_revisions"].append({"revision": "FIXREV-C", "prov": {"label": "FIXTURE", "status": "REVIEW_REQUIRED"}, "errata": []})
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        assert M.publish_catalogue(u, v2, publisher=s.identity.user_id, tenant_id=s.tenant).action == "PUBLISHED"
    items = s.call("GET", "/mcu-devices", 200)["items"]
    assert [(i["package_id"], i["version"], i["silicon_revisions"]) for i in items] == [
        ("mcu.st_stm32g4", "1.0.0", ["FIXREV-A", "FIXREV-B"]),
        ("mcu.st_stm32g4", "1.1.0", ["FIXREV-A", "FIXREV-B", "FIXREV-C"]),
        ("mcu.ti_c2000_f28003x", "1.0.0", ["FIXREV-A", "FIXREV-B"])]
    g = s.call("GET", "/mcu-devices/mcu.st_stm32g4/1.1.0/" + ST_DEV + "?revision=FIXREV-C", 200)
    assert g["revision"]["errata"] == []                       # a revision with no erratum is stated, not defaulted
    problem(s.client.get("/api/v1/mcu-devices/mcu.st_stm32g4/1.0.0/" + ST_DEV, params={"revision": "FIXREV-C"}), 404,
            "DEVICE_REVISION_UNKNOWN")                         # the older version does not know it


def test_an_empty_directory_and_an_unreadable_file_are_refused(private_database, tmp_path):
    s = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(s.dsn) as c:
        with pytest.raises(PortError) as e:
            M.publish_shipped_catalogues(c, tenant_id=s.tenant, publisher=s.identity.user_id, directory=tmp_path)
        assert e.value.code == "PACKAGE_SCHEMA_INVALID"
        (tmp_path / "mcu.broken@1.0.0.json").write_text("{not json", encoding="utf-8")
        with pytest.raises(PortError) as e:
            M.publish_shipped_catalogues(c, tenant_id=s.tenant, publisher=s.identity.user_id, directory=tmp_path)
        assert e.value.code == "PACKAGE_SCHEMA_INVALID" and "cannot be read" in e.value.message


# ---------------------------------------------------------------------------------------------- toolchains
TC = {"name": "FIXTURE-CC", "version": "0.0.1", "target": "FIXTURE-TARGET", "flags": ["-O1", "-Wall"],
      "licence_status": "UNKNOWN", "fixture": True}
DIGEST_A, DIGEST_B = "sha256:" + "a" * 64, "sha256:" + "b" * 64


def test_toolchain_registration_is_idempotent_ordered_and_insert_only(database):
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    assert s.call("GET", "/toolchains", 200) == {"items": [], "next_cursor": None}
    with psycopg.connect(s.dsn) as c:
        reg = ToolchainRegistryImpl(c, s.tenant)
        first = reg.register(ctx(s), TC, registered_by=s.identity.user_id)
        again = reg.register(ctx(s), TC, registered_by=s.identity.user_id)
        assert (first.action, again.action) == ("REGISTERED", "ALREADY_REGISTERED")
        assert again.toolchain.toolchain_id == first.toolchain.toolchain_id
        swapped = reg.register(ctx(s), TC | {"flags": ["-Wall", "-O1"]}, registered_by=s.identity.user_id)
        assert swapped.action == "REGISTERED" and swapped.toolchain.flags_hash != first.toolchain.flags_hash   # order counts
        with pytest.raises(PortError) as e:                                                                    # same identity, other claim
            reg.register(ctx(s), TC | {"licence_status": "LICENSED"}, registered_by=s.identity.user_id)
        assert e.value.code == "PACKAGE_IMMUTABLE"
        with pytest.raises(PortError) as e:
            reg.register(ctx(s), TC | {"name": ""}, registered_by=s.identity.user_id)
        assert e.value.code == "PACKAGE_SCHEMA_INVALID" and e.value.details["problems"][0][0] == "$.name"
        full = reg.register(ctx(s), TC | {"version": "0.0.2", "linker": "FIXTURE-LD", "sdk_version": "FIXTURE-SDK",
                                          "analyzer_versions": {"FIXTURE-LINT": "1"}, "container_image_digest": DIGEST_A,
                                          "licence_status": "OPEN_SOURCE", "fixture": True}, registered_by=s.identity.user_id)
        assert full.toolchain.container_image_digest == DIGEST_A
        for stmt in ("UPDATE fw.toolchain SET version = 'x'", "DELETE FROM fw.toolchain", "TRUNCATE fw.toolchain"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(c, "peep_wp10", s.tenant) as u:   # no grant
                u.execute(stmt)
    with psycopg.connect(database) as admin:          # defence in depth: even the table owner cannot change a row
        for stmt in ("UPDATE fw.toolchain SET version = 'x'", "DELETE FROM fw.toolchain", "TRUNCATE fw.toolchain"):
            with pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"):
                admin.execute(stmt)
            admin.rollback()
    with psycopg.connect(s.dsn) as c, pytest.raises(psycopg.errors.InsufficientPrivilege), \
            unit_of_work(c, "peep_wp2", s.tenant) as u:                                     # not MOD-10
        u.execute("SELECT 1 FROM fw.toolchain")
    page = s.call("GET", "/toolchains", 200)
    assert {(t["version"], tuple(t["flags"]), t["fixture"], t["runtime_link"]) for t in page["items"]} == {
        ("0.0.1", ("-O1", "-Wall"), True, None), ("0.0.1", ("-Wall", "-O1"), True, None), ("0.0.2", ("-O1", "-Wall"), True, None)}
    assert len(page["items"]) == 3 and all(len(t["flags_hash"]) == 64 for t in page["items"])
    one = s.call("GET", "/toolchains?limit=1", 200)
    assert len(one["items"]) == 1 and one["next_cursor"]


def test_toolchains_are_tenant_isolated(database):
    a = Stack(database, uuid.uuid4().hex[:6], publish=False)
    b = Stack(database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(a.dsn) as c:
        ToolchainRegistryImpl(c, a.tenant).register(ctx(a), TC, registered_by=a.identity.user_id)
        with pytest.raises(psycopg.errors.Error), unit_of_work(c, "peep_wp10", b.tenant) as u:      # a row of another tenant
            u.execute("INSERT INTO fw.toolchain (tenant_id, id, name, version, target, flags, flags_hash, licence_status, "
                      "fixture, registered_by) VALUES (%s,%s,'n','v','t','[]',%s,'UNKNOWN',true,%s)",
                      (a.tenant, uuid.uuid4(), "0" * 64, a.identity.user_id))
    assert len(a.call("GET", "/toolchains", 200)["items"]) == 1
    assert b.call("GET", "/toolchains", 200)["items"] == []
    with psycopg.connect(b.dsn) as c:                                            # the same identity is free in another tenant
        assert ToolchainRegistryImpl(c, b.tenant).register(ctx(b), TC, registered_by=b.identity.user_id).action == "REGISTERED"


def test_toolchain_link_to_lockfile_section_e(database, monkeypatch):
    """The image digest of a toolchain against the section E pinned at submit of a revision (DR-062)."""
    from .test_s2meth_api import ready13

    monkeypatch.setenv("PEEP_IMAGE_DIGEST", DIGEST_A)
    s = Stack(database, uuid.uuid4().hex[:6])
    _, rev = ready13(s)
    with psycopg.connect(s.dsn) as c:
        reg = ToolchainRegistryImpl(c, s.tenant)
        reg.register(ctx(s), TC | {"name": "A-NO-IMAGE"}, registered_by=s.identity.user_id)
        reg.register(ctx(s), TC | {"name": "B-SAME", "container_image_digest": DIGEST_A}, registered_by=s.identity.user_id)
        reg.register(ctx(s), TC | {"name": "C-OTHER", "container_image_digest": DIGEST_B}, registered_by=s.identity.user_id)

    def links(rid):
        page = s.call("GET", f"/toolchains?revision_id={rid}", 200)
        return {t["name"]: t["runtime_link"] for t in page["items"]}

    assert links(rev) == {"A-NO-IMAGE": "NOT_APPLICABLE", "B-SAME": "UNKNOWN", "C-OTHER": "UNKNOWN"}   # DRAFT: no section E yet
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert links(rev) == {"A-NO-IMAGE": "NOT_APPLICABLE", "B-SAME": "MATCH", "C-OTHER": "MISMATCH"}
    problem(s.client.get("/api/v1/toolchains", params={"revision_id": str(uuid.uuid4())}), 404, "REVISION_NOT_FOUND")
    assert s.client.get("/api/v1/toolchains", params={"revision_id": "not-a-uuid"}).status_code == 422
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)                    # another tenant's revision is not visible
    problem(other.client.get("/api/v1/toolchains", params={"revision_id": rev}), 404, "REVISION_NOT_FOUND")


# ---------------------------------------------------------------------------------------------- migration 0045
def test_migration_0045_keeps_old_rows_adds_one_type_and_runs_twice():
    """P5/LS-16: on a database at 0031 with a STANDARD package, 0045 keeps the row, adds MCU_CATALOGUE to the CHECK
    exactly once (also when another stream has already widened it, whatever the merge order) and may run again."""
    import os

    from alembic import command
    from alembic.config import Config

    from .conftest import DSN, ROOT, _with_db, cluster_role_lock, sqlalchemy_url

    name = f"peep_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    dsn = _with_db(DSN, name)
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["PEEP_DATABASE_URL"] = sqlalchemy_url(dsn)
    sql = (ROOT / "migrations" / "sql" / "0045_s7cat_mcu_toolchain.sql").read_text(encoding="utf-8")
    t, user, pv = (uuid.uuid4() for _ in range(3))
    try:
        with cluster_role_lock():
            command.upgrade(cfg, "0031")
        with psycopg.connect(dsn) as c:
            c.execute("SET session_replication_role = replica")           # FIXTURE rows as 0031 stored them
            c.execute("ALTER TABLE wp2.package_version DROP CONSTRAINT package_version_package_type_check")
            c.execute("ALTER TABLE wp2.package_version ADD CONSTRAINT package_version_package_type_check CHECK "
                      "(package_type IN ('VOCABULARY','PARAMETER','TOPOLOGY','METHOD','RULE','COMPONENT','BLOCK','STANDARD',"
                      "'SYMBOL_LIBRARY'))")                                 # another stream's migration ran first
            c.execute("INSERT INTO platform.tenant (tenant_id, name) VALUES (%s,'FIXTURE')", (t,))
            c.execute("INSERT INTO platform.user_account (user_id, display_name, auth_mode) VALUES (%s,'f','LOCAL_SINGLE_USER')", (user,))
            c.execute("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
                      "declared_change_class, content, content_hash, published_by) VALUES (%s,'TENANT',%s,'iso26262','1.0.0',"
                      "'STANDARD','MAJOR','{}',%s,%s)", (pv, t, "c" * 64, user))
        with cluster_role_lock():
            command.upgrade(cfg, "head")
        with psycopg.connect(dsn) as c:
            assert c.execute("SELECT package_id, package_type FROM wp2.package_version").fetchall() == [("iso26262", "STANDARD")]
            def types():
                d = c.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'package_version_package_type_check'"
                              ).fetchone()[0]
                return d, c.execute("SELECT count(*) FROM pg_constraint WHERE conname = 'package_version_package_type_check'").fetchone()[0]
            d, n = types()
            assert n == 1 and d.count("MCU_CATALOGUE") == 1 and "SYMBOL_LIBRARY" in d and "STANDARD" in d and "'TOPOLOGY'" in d
            c.execute("SET session_replication_role = replica")
            for ptype in ("MCU_CATALOGUE", "SYMBOL_LIBRARY", "STANDARD"):
                c.execute("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
                          "declared_change_class, content, content_hash, published_by) VALUES (%s,'TENANT',%s,%s,'1.0.0',%s,"
                          "'MAJOR','{}',%s,%s)", (uuid.uuid4(), t, f"p.{ptype.lower()}", ptype, "d" * 64, user))
            with pytest.raises(psycopg.errors.CheckViolation):
                c.execute("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
                          "declared_change_class, content, content_hash, published_by) VALUES (%s,'TENANT',%s,'x','1.0.0',"
                          "'NOT_A_TYPE','MAJOR','{}',%s,%s)", (uuid.uuid4(), t, "e" * 64, user))
            c.rollback()
        step = sql[sql.index("DO $$"):sql.index("END $$;") + len("END $$;")]          # the package-type step alone
        with psycopg.connect(dsn, autocommit=True) as c:                    # runs again: the CHECK is unchanged
            before = c.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = "
                               "'package_version_package_type_check'").fetchone()[0]
            c.execute("SET ROLE peep_owner")
            c.execute(step)
            c.execute(step)
            c.execute("RESET ROLE")
            after = c.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = "
                              "'package_version_package_type_check'").fetchone()[0]
            assert after == before and after.count("MCU_CATALOGUE") == 1
    finally:
        with psycopg.connect(DSN, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


# ---------------------------------------------------------------------------------------------- seams (P8) and UNKNOWN (P1)
def test_a_catalogue_version_is_pinned_in_lockfile_section_a_and_the_lockfile_validates(stack):
    """P8: ``lockfile.pin_packages`` takes an MCU_CATALOGUE package like any other; the lockfile document stays valid
    against its schema and names the type and the file's content hash."""
    from peep.revision import lockfile

    from .test_api import draft
    from .test_s2meth_api import lockfile_validator

    _, rev = draft(stack)
    with psycopg.connect(stack.dsn) as c:
        pv = McuCatalogueImpl(c, stack.tenant).resolve(ctx(stack), "mcu.st_stm32g4", "1.0.0")
        with unit_of_work(c, "peep_wp2", stack.tenant) as u:
            assert lockfile.pin_packages(u, stack.tenant, uuid.UUID(rev), pv) == [pv]
    stack.call("POST", f"/revisions/{rev}:submit", 200)
    lf = stack.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert list(lockfile_validator().iter_errors(lf)) == []
    pin = next(x for x in lf["A"] if x["package_id"] == "mcu.st_stm32g4")
    assert (pin["version"], pin["package_type"], pin["content_hash"]) == ("1.0.0", "MCU_CATALOGUE", sha256_hex(load_file(ST)))
    assert pin["depends_on"] == []


def test_an_unknown_value_is_returned_as_unknown_never_as_a_default(private_database):
    """P1: a device whose part number and a capability are UNKNOWN in the package reads back as None / absent."""
    s = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    doc = copy.deepcopy(load_file(ST))
    doc["version"] = "2.0.0"
    dev = doc["devices"][0]
    dev["part_number"] = {"unknown": True, "reason": "datasheet not yet received"}
    adc = next(p for p in dev["peripherals"] if p["type"] == "ADC")
    adc["capabilities"]["resolution_bits"] = {"unknown": True}
    del adc["capabilities"]["simultaneous_pairs"]
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        M.publish_catalogue(u, doc, publisher=s.identity.user_id, tenant_id=s.tenant)
    item = s.call("GET", "/mcu-devices", 200)["items"][0]
    assert item["part_number"] is None and item["device_key"] == ST_DEV
    g = s.call("GET", f"/mcu-devices/mcu.st_stm32g4/2.0.0/{ST_DEV}?revision=FIXREV-A", 200)
    caps = next(p for p in g["device"]["peripherals"] if p["type"] == "ADC")["capabilities"]
    assert caps["resolution_bits"] == {"unknown": True} and "simultaneous_pairs" not in caps and g["part_number"] is None


# ---------------------------------------------------------------------------------------------- review round 1 (R2)
def test_a_text_the_database_cannot_store_is_a_catalogued_refusal_not_a_raw_error(private_database):
    """FND-002 / P1 / LS-12: NUL and an unpaired surrogate in any text field of a toolchain or a catalogue file."""
    s = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(s.dsn) as c:
        reg = ToolchainRegistryImpl(c, s.tenant)
        for field, value in (("flags", ["a\x00b"]), ("version", "1\x00"), ("linker", "ld\x00"), ("name", "n\ud800"),
                             ("analyzer_versions", {"k\x00": "1"}), ("sdk_version", "\x00")):
            with pytest.raises(PortError) as e:
                reg.register(ctx(s), TC | {field: value}, registered_by=s.identity.user_id)
            assert e.value.code == "PACKAGE_SCHEMA_INVALID", (field, e.value)
            assert any("cannot be stored" in why for _, why in e.value.details["problems"]), (field, e.value.details)
        assert reg.list_toolchains(ctx(s)) == []
        doc = copy.deepcopy(load_file(ST))
        doc["devices"][0]["part_number"]["value"] = "FIXTURE\x00PART"
        with pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", s.tenant) as u:
            M.publish_catalogue(u, doc, publisher=s.identity.user_id, tenant_id=s.tenant)
        assert e.value.code == "PACKAGE_SCHEMA_INVALID" and "cannot be stored" in e.value.details["problems"][0][1]


def _two_at_once(job):
    """Run ``job(i)`` for i in 0, 1 in two threads that start together; return the two results (LS-13)."""
    import threading

    out: list = [None, None]
    gate = threading.Barrier(2)

    def go(i):
        gate.wait()
        try:
            out[i] = job(i)
        except Exception as e:                                        # noqa: BLE001 - the test reports it
            out[i] = e
    ts = [threading.Thread(target=go, args=(i,)) for i in (0, 1)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return out


def test_two_callers_registering_the_same_toolchain_at_once_get_one_row(database):
    """FND-003 / P6 / LS-13."""
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)

    def job(_):
        with psycopg.connect(s.dsn) as c:
            return ToolchainRegistryImpl(c, s.tenant).register(ctx(s), TC, registered_by=s.identity.user_id)
    a, b = _two_at_once(job)
    assert not isinstance(a, Exception) and not isinstance(b, Exception), (a, b)
    assert sorted((a.action, b.action)) == ["ALREADY_REGISTERED", "REGISTERED"]
    assert a.toolchain.toolchain_id == b.toolchain.toolchain_id
    assert len(s.call("GET", "/toolchains", 200)["items"]) == 1


def test_two_callers_publishing_the_same_catalogue_at_once_get_one_row(private_database):
    """FND-003 / P6 / LS-13: one is PUBLISHED, the other ALREADY_PUBLISHED, one stored row per version (a raw unique
    violation as PACKAGE_IMMUTABLE was found here by this test and fixed)."""
    s = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    for n in range(15):                                           # several rounds: the race is not hit every time (R2 FND-010)
        pkg = copy.deepcopy(load_file(ST))
        pkg["version"] = f"1.0.{n + 5}"

        def job(_, pkg=pkg):
            with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
                return M.publish_catalogue(u, pkg, publisher=s.identity.user_id, tenant_id=s.tenant)
        a, b = _two_at_once(job)
        assert not isinstance(a, Exception) and not isinstance(b, Exception), (n, a, b)
        assert sorted((a.action, b.action)) == ["ALREADY_PUBLISHED", "PUBLISHED"], n
        assert a.package_version_id == b.package_version_id
    assert len(s.call("GET", "/mcu-devices", 200)["items"]) == 15


def test_the_tenants_own_package_hides_a_system_one_of_the_same_id_and_version(private_database):
    """FND-004 / N-30: both rows exist; list, device read and resolve answer with the tenant's, another tenant sees SYSTEM."""
    from peep.db.session import release_unit_of_work

    s = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    assert [p.action for p in publish(s)] == ["PUBLISHED", "PUBLISHED"]
    system = copy.deepcopy(load_file(ST))
    system["devices"][0]["part_number"]["value"] = "FIXTURE-SYSTEM-COPY"
    with psycopg.connect(private_database) as c, release_unit_of_work(c) as u:
        u.execute("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, "
                  "declared_change_class, content, content_hash, published_by) VALUES "
                  "(%s,'SYSTEM',NULL,'mcu.st_stm32g4','1.0.0','MCU_CATALOGUE','MAJOR',%s,%s,%s)",
                  (uuid.uuid4(), json.dumps(system), sha256_hex(system), s.identity.user_id))
    own = sha256_hex(load_file(ST))
    st = [i for i in s.call("GET", "/mcu-devices", 200)["items"] if i["package_id"] == "mcu.st_stm32g4"]
    assert len(st) == 1 and st[0]["content_hash"] == own and st[0]["part_number"] == "FIXTURE-PART-STG4-1"
    g = s.call("GET", device_url("mcu.st_stm32g4", ST_DEV, "FIXREV-A"), 200)
    assert g["content_hash"] == own and g["part_number"] == "FIXTURE-PART-STG4-1"
    with psycopg.connect(s.dsn) as c:
        pv = McuCatalogueImpl(c, s.tenant).resolve(ctx(s), "mcu.st_stm32g4", "1.0.0")
        with unit_of_work(c, "peep_wp2", s.tenant) as u:
            assert u.execute("SELECT content_hash FROM wp2.package_version WHERE id = %s", (pv,)).fetchone()[0].strip() == own
    other = Stack(private_database, uuid.uuid4().hex[:6], publish=False)
    g2 = other.call("GET", device_url("mcu.st_stm32g4", ST_DEV, "FIXREV-A"), 200)
    assert g2["content_hash"] == sha256_hex(system) and g2["part_number"] == "FIXTURE-SYSTEM-COPY"


def test_fw_toolchain_forces_row_level_security_so_that_the_owner_is_bound_too(database):
    """FND-005: FORCE ROW LEVEL SECURITY is on (it binds the table owner; peep_wp10, not the owner, is bound by ENABLE alone)."""
    with psycopg.connect(database) as admin:
        assert admin.execute("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = 'fw.toolchain'::regclass"
                             ).fetchone() == (True, True)


def test_a_nul_in_a_device_read_path_is_not_found_not_a_raw_error(private_database):
    """REV-S7-CAT-R2 FND-009 / LS-12: user text in a read route's path or query never reaches SQL as a raw DataError."""
    s = Stack(private_database, uuid.uuid4().hex[:6])
    for url in ("/mcu-devices/mcu.st%00/1.0.0/" + ST_DEV + "?revision=FIXREV-A",
                "/mcu-devices/mcu.st_stm32g4/1%000/" + ST_DEV + "?revision=FIXREV-A",
                "/mcu-devices/mcu.st_stm32g4/1.0.0/" + ST_DEV + "%00?revision=FIXREV-A",
                "/mcu-devices/mcu.st_stm32g4/1.0.0/" + ST_DEV + "?revision=FIXREV%00A"):
        body = s.call("GET", url, 404)
        assert body["code"] in ("RESOURCE_NOT_FOUND", "DEVICE_REVISION_UNKNOWN"), (url, body)
