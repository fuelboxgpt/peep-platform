"""S6-INTEG through HTTP and the services against PostgreSQL (tasks/S6-INTEG/TASK_BRIEF.md; ADR-096).

Known bug types KB-1 … KB-7 (shared tests, written first), the sandbox worker (no network, time limit), the
capability matcher, the manual-import validator, the tool registry and the tool-execution record. FIXTURE data only:
test files built here, and a FIXTURE adapter whose "tool" is a function of this file.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import threading
import time
import uuid
import zipfile

import psycopg
import pytest
from fastapi.testclient import TestClient

from peep.db.session import as_module, unit_of_work
from peep.integration import ports as integ_ports
from peep.integration.jobs import ToolExecutionServiceImpl
from peep.integration.manual_import import ManualImportServiceImpl
from peep.integration.matcher import Requirement, match, satisfies
from peep.integration.pipeline import UploadServiceImpl
from peep.integration.registry import ToolRegistryImpl
from peep.integration.sdk import (
    CapabilityManifest,
    ExecResult,
    ImportOperation,
    Limits,
    OutputFile,
    Scanner,
    ToolAdapter,
    ToolInstallation,
    register_adapter,
    register_operation,
    unregister_adapter,
)
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

from . import s6integ_parsers as hostile
from .api_support import BASE_URL, Stack, problem

pytestmark = pytest.mark.db

ERC = {"$schema": "https://schemas.kicad.org/erc.v1.json", "coordinate_units": "mm", "kicad_version": "8.0.4",
       "source": "fixture_power_stage.kicad_sch",
       "sheets": [{"path": "/", "violations": [{"type": "pin_not_connected", "severity": "error",
                                                "description": "FIXTURE violation"}]}]}   # FIXTURE report
SCH = b'(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")\n  (paper "A4")\n)\n'


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6], publish=False)


@pytest.fixture
def other(database):
    return Stack(database, uuid.uuid4().hex[:6], publish=False)


def ctx_of(s: Stack) -> CallContext:
    return CallContext(actor=Actor(s.identity.user_id, ActorKind.USER))


def zip_bytes(members: list[tuple[str, bytes]], symlink: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in members:
            z.writestr(name, body)
        if symlink:
            info = zipfile.ZipInfo(symlink)
            info.external_attr = (0o120777 << 16)
            z.writestr(info, "/etc/passwd")
    return buf.getvalue()


def post(s: Stack, operation: str, name: str, data: bytes, key: str | None = None, client: TestClient | None = None):
    return (client or s.client).post("/api/v1/uploads", data={"operation": operation},
                                     files={"file": (name, data, "application/octet-stream")},
                                     headers={"Idempotency-Key": key or uuid.uuid4().hex})


def accepted(s: Stack, upload_id: str) -> integ_ports.AcceptedFile:
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_integ", s.tenant) as u, as_module(u, "peep_integ"):
        return integ_ports.accepted_upload(u, s.tenant, uuid.UUID(upload_id), "kicad.erc_report")


def rows(s: Stack, sql: str, params=()):
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_integ", s.tenant) as u:
        return u.execute(sql, params).fetchall()


# ===================================================================================== KB-1 … KB-7 (shared tests)
@pytest.mark.parametrize("member", ["../../evil.txt", "/abs/evil.txt", "a/../../evil.txt", "a\\..\\evil.txt",
                                    "SYMLINK"])
def test_archive_with_traversal_entry_is_quarantined(stack, member, tmp_path):
    """KB-1 (LS-19): a path-traversal, absolute, backslash or symlink member is refused, quarantined, never written."""
    target = tmp_path / "evil.txt"
    name = member if member != "SYMLINK" else None
    data = zip_bytes([("ok/readme.txt", b"FIXTURE")] + ([(name, b"pwned")] if name else []),
                     symlink="link" if member == "SYMLINK" else None)
    before = set(os.listdir(tempfile.gettempdir()))
    with pytest.MonkeyPatch.context() as mp:
        mp.chdir(tmp_path)                                                       # a relative write would land here
        r = post(stack, "kicad.project_archive", "project.zip", data)
    body = problem(r, 422, "UPLOAD_ARCHIVE_UNSAFE")
    uid = body["details"]["upload_id"]
    got = stack.call("GET", f"/uploads/{uid}", 200)
    assert got["status"] == "REJECTED" and got["reason_code"] == "UPLOAD_ARCHIVE_UNSAFE" and got["artifact_id"] is None
    assert not target.exists() and not (tmp_path.parent / "evil.txt").exists()
    assert not [f for f in set(os.listdir(tempfile.gettempdir())) - before if f.startswith("peep-")]
    assert rows(stack, "SELECT count(*) FROM integ.upload WHERE id = %s AND artifact_id IS NULL", (uid,)) == [(1,)]


def test_renamed_file_type_is_refused(stack):
    """KB-2 (LS-12): a ZIP named .kicad_sch is refused by content with the type code; the real schematic passes."""
    r = post(stack, "kicad.schematic", "power_stage.kicad_sch", zip_bytes([("a.txt", b"x")]))
    body = problem(r, 415, "UPLOAD_TYPE_REFUSED")
    assert body["details"]["detected_type"] == "ZIP"
    r = post(stack, "kicad.erc_report", "erc.json", SCH)                         # a schematic named .json
    assert problem(r, 415, "UPLOAD_TYPE_REFUSED")["details"]["detected_type"] == "KICAD_SCH"
    ok = post(stack, "kicad.schematic", "renamed.txt", SCH)                         # the name never decides
    assert ok.status_code == 201, ok.text
    assert ok.json()["detected_type"] == "KICAD_SCH" and ok.json()["parsed"]["version"] == "20231120"


def test_archive_over_expanded_limit_is_refused(stack):
    """KB-3 (LS-20): declared and real expanded size over the limit are refused before full expansion, in time."""
    op = register_operation(ImportOperation(
        name="fixture.small_zip", allowed_types=frozenset({"ZIP"}), parser="peep.integration.parsers:zip_listing",
        limits=Limits(max_bytes=4 << 20, max_expanded_bytes=1 << 20, max_entries=50, wall_s=20)))
    bomb = zip_bytes([("zeros.bin", b"\0" * (64 << 20))])                          # 64 MiB of zeros, ~64 KiB packed
    assert len(bomb) < 200 << 10
    t0 = time.monotonic()
    body = problem(post(stack, op.name, "bomb.zip", bomb), 413, "UPLOAD_ARCHIVE_LIMIT")
    assert time.monotonic() - t0 < op.limits.wall_s
    assert "expanded size" in body["detail"]
    many = zip_bytes([(f"f{i}.bin", b"\0" * (100 << 10)) for i in range(11)])     # 1.1 MiB in 11 members
    assert "expanded size" in problem(post(stack, op.name, "many.zip", many), 413, "UPLOAD_ARCHIVE_LIMIT")["detail"]
    entries = zip_bytes([(f"e{i}", b"") for i in range(51)])
    assert "members" in problem(post(stack, op.name, "entries.zip", entries), 413, "UPLOAD_ARCHIVE_LIMIT")["detail"]
    nested = zip_bytes([("inner.zip", zip_bytes([("a", b"x")]))])
    assert "nest" in problem(post(stack, op.name, "nested.zip", nested), 413, "UPLOAD_ARCHIVE_LIMIT")["detail"]
    at = zip_bytes([("exact.bin", b"\0" * (1 << 20))])                             # exactly at the limit: accepted
    assert post(stack, op.name, "at.zip", at).status_code == 201
    liar = declared_size(zip_bytes([("small.bin", b"\0" * 1000)]), 2 << 20)        # declares 2 MiB, holds 1000 B
    assert "expanded size" in problem(post(stack, op.name, "liar.zip", liar), 413, "UPLOAD_ARCHIVE_LIMIT")["detail"]


def declared_size(data: bytes, size: int) -> bytes:
    """Rewrite the declared uncompressed size of the only member (local header and central directory)."""
    b = bytearray(data)
    loc, cen = b.find(b"PK\x03\x04"), b.find(b"PK\x01\x02")
    b[loc + 22:loc + 26] = size.to_bytes(4, "little")
    b[cen + 24:cen + 28] = size.to_bytes(4, "little")
    return bytes(b)


def test_second_tenant_cannot_read_upload_or_execution(stack, other):
    """KB-4 (LS-04): tenant 2 gets 404 for tenant 1's upload and tool execution, and sees none of its rows."""
    up = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                    files={"file": ("erc.json", json.dumps(ERC).encode())}, headers={"Idempotency-Key": "k1"})
    x, _ = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant).submit(
        ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1.0"), [], {}, "x1")
    problem(other.client.get(f"/api/v1/uploads/{up['id']}"), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.get(f"/api/v1/tool-executions/{x.id}"), 404, "RESOURCE_NOT_FOUND")
    assert stack.call("GET", f"/tool-executions/{x.id}", 200)["id"] == str(x.id)
    assert other.call("GET", "/uploads", 200)["items"] == []
    assert rows(other, "SELECT count(*) FROM integ.upload") == [(0,)]
    assert rows(other, "SELECT count(*) FROM integ.tool_execution") == [(0,)]
    with psycopg.connect(other.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_integ", other.tenant) as u:
        integ_ports.accepted_upload(u, other.tenant, uuid.UUID(up["id"]), "kicad.erc_report")
    assert e.value.code == "RESOURCE_NOT_FOUND"
    with psycopg.connect(other.dsn) as c, pytest.raises(psycopg.errors.InsufficientPrivilege), \
            unit_of_work(c, "peep_integ", other.tenant) as u:               # the row of another tenant cannot be
        u.execute("INSERT INTO integ.upload (tenant_id, id, operation, filename, sha256, size_bytes, detected_type, "
                  "status, reason_code, scan_status, sandbox, idempotency_key, request_hash, uploaded_by, "
                  "correlation_id) VALUES (%s,%s,'a.b','f',%s,1,'JSON','REJECTED','UPLOAD_EMPTY','NOT_RUN','{}',"
                  "'k',%s,%s,%s)", (stack.tenant, uuid.uuid4(), "0" * 64, "0" * 64, uuid.uuid4(), uuid.uuid4()))


def test_same_idempotency_key_twice_gives_one_artefact(stack):
    """KB-5 (LS-13): two concurrent POSTs with one key give one row and the same id; a third is a 200 replay; the
    key with other bytes is IDEMPOTENCY_KEY_REUSED."""
    data = json.dumps(ERC).encode()
    second = TestClient(stack.app, base_url=BASE_URL)
    second.cookies.update(stack.client.cookies)
    out: list = [None, None]
    barrier = threading.Barrier(2)

    def go(i, client):
        barrier.wait()
        out[i] = post(stack, "kicad.erc_report", "erc.json", data, key="same-key", client=client)

    ts = [threading.Thread(target=go, args=(0, stack.client)), threading.Thread(target=go, args=(1, second))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sorted(r.status_code for r in out) in ([200, 201], [201, 201]), [r.text for r in out]
    assert out[0].json()["id"] == out[1].json()["id"]
    assert rows(stack, "SELECT count(*) FROM integ.upload WHERE idempotency_key = 'same-key'") == [(1,)]
    again = post(stack, "kicad.erc_report", "erc.json", data, key="same-key")
    assert again.status_code == 200 and again.json()["id"] == out[0].json()["id"]
    other_body = dict(ERC, kicad_version="8.0.5")
    problem(post(stack, "kicad.erc_report", "erc.json", json.dumps(other_body).encode(), key="same-key"), 422,
            "IDEMPOTENCY_KEY_REUSED")
    problem(post(stack, "kicad.erc_report", "other-name.json", data, key="same-key"), 422, "IDEMPOTENCY_KEY_REUSED")
    r = stack.client.post("/api/v1/uploads", data={"operation": "kicad.erc_report"}, files={"file": ("e.json", data)})
    problem(r, 422, "REQ_SCHEMA_INVALID")                                          # no Idempotency-Key


def test_artefact_hash_is_bytes_only(stack):
    """KB-6 (LS-03): the same bytes under two names have the same SHA-256 and the same artefact; one byte more does
    not; the stored artefact holds exactly the received bytes."""
    data = json.dumps(ERC).encode()
    a = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"}, files={"file": ("a.json", data)},
                   headers={"Idempotency-Key": "a"})
    b = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                   files={"file": ("dir/other-name.erc", data)}, headers={"Idempotency-Key": "b"})
    c = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                   files={"file": ("a.json", data + b"\n")}, headers={"Idempotency-Key": "c"})
    assert a["sha256"] == b["sha256"] == hashlib.sha256(data).hexdigest()
    assert a["artifact_id"] == b["artifact_id"] and a["id"] != b["id"] and b["filename"] == "other-name.erc"
    assert c["sha256"] != a["sha256"] and c["artifact_id"] != a["artifact_id"]
    with psycopg.connect(stack.dsn) as conn, unit_of_work(conn, "peep_integ", stack.tenant) as u, \
            as_module(u, "peep_integ"):
        f = integ_ports.accepted_upload(u, stack.tenant, uuid.UUID(a["id"]), "kicad.erc_report")
    assert f.content == data and f.sha256 == a["sha256"] and f.parsed["kicad_version"] == "8.0.4"


def test_no_scanner_is_recorded_not_passed(stack):
    """KB-7 (LS-10): without a scanner the upload says SCAN_NOT_CONFIGURED (never CLEAN); with a FIXTURE scanner
    CLEAN names its engine, and INFECTED is refused and quarantined."""
    up = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                    files={"file": ("erc.json", json.dumps(ERC).encode())}, headers={"Idempotency-Key": "s1"})
    got = stack.call("GET", f"/uploads/{up['id']}", 200)
    assert got["scan_status"] == "SCAN_NOT_CONFIGURED" and got["scan_engine"] is None and got["status"] == "ACCEPTED"
    assert accepted(stack, up["id"]).scan_status == "SCAN_NOT_CONFIGURED"     # carried through the port (PR-004)

    class Fixture(Scanner):                                                       # FIXTURE scanner
        def scan(self, data):
            return "fixture-engine", b"EICAR" not in data

    stack.app.state.integration_scanner = Fixture()
    try:
        clean = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                           files={"file": ("erc.json", json.dumps(dict(ERC, source="b")).encode())},
                           headers={"Idempotency-Key": "s2"})
        assert clean["scan_status"] == "CLEAN" and clean["scan_engine"] == "fixture-engine"
        f = accepted(stack, clean["id"])
        assert (f.scan_status, f.scan_engine) == ("CLEAN", "fixture-engine")
        bad = post(stack, "kicad.erc_report", "erc.json", json.dumps(dict(ERC, source="EICAR")).encode())
        uid = problem(bad, 422, "UPLOAD_MALWARE_DETECTED")["details"]["upload_id"]
        assert stack.call("GET", f"/uploads/{uid}", 200)["scan_status"] == "INFECTED"
    finally:
        stack.app.state.integration_scanner = None
    with psycopg.connect(stack.dsn) as c, pytest.raises(psycopg.errors.CheckViolation), \
            unit_of_work(c, "peep_integ", stack.tenant) as u:                  # the database refuses "clean, no engine"
        u.execute("INSERT INTO integ.upload (tenant_id, id, operation, filename, sha256, size_bytes, detected_type, "
                  "status, reason_code, scan_status, sandbox, idempotency_key, request_hash, uploaded_by, "
                  "correlation_id) VALUES (%s,%s,'a.b','f',%s,1,'JSON','REJECTED','UPLOAD_EMPTY','CLEAN','{}',"
                  "'k-clean',%s,%s,%s)", (stack.tenant, uuid.uuid4(), "0" * 64, "0" * 64, uuid.uuid4(), uuid.uuid4()))


# ===================================================================================== sandbox worker (done-when 2)
register_operation(ImportOperation(name="fixture.net_parser", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:open_socket"))
register_operation(ImportOperation(name="fixture.net_swallow", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:open_socket_and_hide"))
register_operation(ImportOperation(name="fixture.loop_parser", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:spin",
                                   limits=Limits(cpu_s=60, wall_s=2.0)))
register_operation(ImportOperation(name="fixture.cpu_parser", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:spin",
                                   limits=Limits(cpu_s=1, wall_s=30.0)))
register_operation(ImportOperation(name="fixture.write_parser", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:write_file"))
register_operation(ImportOperation(name="fixture.big_output", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:big_output",
                                   limits=Limits(max_output_bytes=1 << 20)))
register_operation(ImportOperation(name="fixture.flood_stdout", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:flood_stdout",
                                   limits=Limits(max_output_bytes=1 << 20)))
register_operation(ImportOperation(name="fixture.big_summary", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:big_summary"))


def test_sandbox_worker_has_no_network(stack):
    for op in ("fixture.net_parser", "fixture.net_swallow"):
        body = problem(post(stack, op, "x.json", b"{}"), 422, "SANDBOX_POLICY_VIOLATION")
        got = stack.call("GET", f"/uploads/{body['details']['upload_id']}", 200)
        assert got["sandbox"]["network"] in ("GUARD", "NAMESPACE+GUARD")
        assert got["sandbox"]["seccomp"] is False and got["sandbox"]["read_only_root"] is False


def test_sandbox_worker_is_killed_at_its_time_limit(stack):
    t0 = time.monotonic()
    body = problem(post(stack, "fixture.loop_parser", "x.json", b"{}"), 422, "SANDBOX_LIMIT_EXCEEDED")
    assert time.monotonic() - t0 < 15 and "2.0 s" in body["detail"]
    body = problem(post(stack, "fixture.cpu_parser", "x.json", b"{}"), 422, "SANDBOX_LIMIT_EXCEEDED")
    assert "CPU" in body["detail"] or "killed" in body["detail"]


def test_sandbox_worker_cannot_write_files_or_flood_its_output(stack, tmp_path):
    marker = os.path.join(tempfile.gettempdir(), f"peep-s6integ-written-{uuid.uuid4().hex}.txt")
    r = post(stack, "fixture.write_parser", "x.json", json.dumps({"path": marker}).encode())
    problem(r, 422, "SANDBOX_POLICY_VIOLATION")
    assert not os.path.exists(marker)
    problem(post(stack, "fixture.flood_stdout", "x.json", b"{}"), 422, "SANDBOX_LIMIT_EXCEEDED")   # parent's cap
    problem(post(stack, "fixture.big_summary", "x.json", b"{}"), 422, "SANDBOX_LIMIT_EXCEEDED")    # 64 KiB summary
    big = post(stack, "fixture.big_output", "x.json", b"{}")       # 4 MiB result: accepted, not sent to the API
    assert big.status_code == 201, big.text
    assert big.json()["sandbox"]["result_returned"] is False


# ===================================================================================== probes P1, P2 (and the edges)
def test_p1_missing_or_empty_file_and_unknown_operation(stack):
    uid = problem(post(stack, "kicad.erc_report", "erc.json", b""), 422, "UPLOAD_EMPTY")["details"]["upload_id"]
    assert stack.call("GET", f"/uploads/{uid}", 200)["scan_status"] == "NOT_RUN"
    problem(stack.client.post("/api/v1/uploads", data={"operation": "kicad.erc_report"},
                              headers={"Idempotency-Key": "nofile"}), 422, "REQ_SCHEMA_INVALID")
    problem(post(stack, "no.such_op", "a.json", b"{}"), 422, "REQ_SCHEMA_INVALID")
    problem(stack.client.post("/api/v1/uploads", json={"operation": "kicad.erc_report"},
                              headers={"Idempotency-Key": "json"}), 422, "REQ_SCHEMA_INVALID")
    problem(post(stack, "kicad.erc_report", "dir/..", b"{}"), 422, "REQ_SCHEMA_INVALID")      # no usable name


def test_p2_size_limits_at_just_over_and_far_over(stack):
    op = register_operation(ImportOperation(name="fixture.tiny_json", allowed_types=frozenset({"JSON"}),
                                            parser="peep.integration.parsers:json_document",
                                            limits=Limits(max_bytes=100)))
    at = b"[" + b"0," * 48 + b"0]"
    assert len(at) == 99 and post(stack, op.name, "a.json", at + b" ").status_code == 201        # exactly 100
    problem(post(stack, op.name, "b.json", at + b"  "), 413, "UPLOAD_TOO_LARGE")              # 101
    from peep.integration.sdk import MAX_UPLOAD_BYTES
    far = stack.client.post("/api/v1/uploads", content=b"x" * 10,
                            headers={"Idempotency-Key": "far", "Content-Type": "multipart/form-data; boundary=b",
                                     "Content-Length": str(MAX_UPLOAD_BYTES * 2)})
    problem(far, 413, "UPLOAD_TOO_LARGE")
    assert rows(stack, "SELECT count(*) FROM integ.upload WHERE idempotency_key = 'far'") == [(0,)]


def test_parse_and_schema_refusals_are_coded(stack):
    problem(post(stack, "kicad.erc_report", "a.json", b'{"a": NaN}'), 422, "UPLOAD_PARSE_FAILED")
    problem(post(stack, "kicad.erc_report", "a.json", b'{"a": 1'), 422, "UPLOAD_PARSE_FAILED")
    body = problem(post(stack, "kicad.erc_report", "a.json", json.dumps({"sheets": []}).encode()), 422,
                   "UPLOAD_SCHEMA_INVALID")
    assert "kicad_version" in body["detail"]
    problem(post(stack, "kicad.schematic", "a.kicad_sch", b"(kicad_sch (version 1)"), 422, "UPLOAD_PARSE_FAILED")
    problem(post(stack, "kicad.erc_report", "a.json", b"\xff\xfe{}"), 415, "UPLOAD_TYPE_REFUSED")


def test_rejected_bytes_stay_in_write_only_quarantine(stack, database):
    bad = zip_bytes([("../x", b"q")])
    uid = problem(post(stack, "kicad.project_archive", "p.zip", bad), 422, "UPLOAD_ARCHIVE_UNSAFE")["details"]["upload_id"]
    with psycopg.connect(stack.dsn) as c, pytest.raises(psycopg.errors.InsufficientPrivilege), \
            unit_of_work(c, "peep_integ", stack.tenant) as u:
        u.execute("SELECT content FROM integ.quarantine_blob")
    with psycopg.connect(database) as su:                                             # forensics (superuser here)
        assert su.execute("SELECT content FROM integ.quarantine_blob WHERE upload_id = %s", (uid,)).fetchone()[0] == bad
    with psycopg.connect(stack.dsn) as c, pytest.raises(psycopg.errors.InsufficientPrivilege), \
            unit_of_work(c, "peep_integ", stack.tenant) as u:
        u.execute("UPDATE integ.upload SET status = 'ACCEPTED' WHERE id = %s", (uid,))
    with psycopg.connect(database) as su, pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"):
        su.execute("UPDATE integ.upload SET reason = 'x' WHERE id = %s", (uid,))
    with psycopg.connect(stack.dsn) as c, unit_of_work(c, "peep_integ", stack.tenant) as u, \
            pytest.raises(PortError) as e:
        integ_ports.accepted_upload(u, stack.tenant, uuid.UUID(uid), "kicad.project_archive")
    assert e.value.code == "UPLOAD_NOT_ACCEPTED"


def test_rejected_upload_replays_its_refusal(stack):
    bad = zip_bytes([("/etc/x", b"q")])
    a = problem(post(stack, "kicad.project_archive", "p.zip", bad, key="rej"), 422, "UPLOAD_ARCHIVE_UNSAFE")
    b = problem(post(stack, "kicad.project_archive", "p.zip", bad, key="rej"), 422, "UPLOAD_ARCHIVE_UNSAFE")
    assert a["details"]["upload_id"] == b["details"]["upload_id"]
    assert rows(stack, "SELECT count(*) FROM integ.upload WHERE idempotency_key = 'rej'") == [(1,)]


def test_uploads_list_is_paged(stack):
    for i in range(3):
        stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                   files={"file": ("e.json", json.dumps(dict(ERC, source=str(i))).encode())},
                   headers={"Idempotency-Key": f"l{i}"})
    p1 = stack.call("GET", "/uploads?limit=2", 200)
    p2 = stack.call("GET", f"/uploads?limit=2&cursor={p1['next_cursor']}", 200)
    assert len(p1["items"]) == 2 and len(p2["items"]) == 1 and p2["next_cursor"] is None
    assert len({x["id"] for x in p1["items"] + p2["items"]}) == 3


# ===================================================================================== registry, matcher, executions
def run_fixture_tool(job):                                                      # the FIXTURE "tool"
    doc = {"inputs": {i.name: i.sha256 for i in job.inputs}, "parameters": dict(job.parameters)}
    return ExecResult((OutputFile("result.json", json.dumps(doc).encode(), "fixture.tool_output"),),
                      licence_status="NOT_REQUIRED")


register_operation(ImportOperation(name="fixture.tool_output", allowed_types=frozenset({"JSON"}),
                                   parser="peep.integration.parsers:json_document"))


class FixtureAdapter(ToolAdapter):
    def __init__(self, version="1.0.0", tool_range=">=1.0,<2", installed="1.4", ops=None, behaviour=None,
                 hook=None):
        self.manifest = CapabilityManifest(
            adapter_key="fixture-adapter", adapter_version=version, tool_key="fixture-tool", tool_name="FIXTURE tool",
            licence_model="OPEN_SOURCE", tool_version_range=tool_range,
            operations=ops or {"fixture.run": ("layout",)}, fixture=True)
        self.installed = installed
        self.behaviour = behaviour
        self.hook = hook

    def discover(self):
        return ToolInstallation(self.installed, "NOT_REQUIRED" if self.installed else "UNKNOWN")

    def execute(self, job, workdir):
        if self.behaviour == "crash":
            raise RuntimeError("FIXTURE crash")
        if self.behaviour == "bad-output":
            return ExecResult((OutputFile("r.json", b"not json", "fixture.tool_output"),))
        if self.behaviour == "long-name":                                  # 205-character output name (PR-005)
            return ExecResult((OutputFile("n" * 200 + ".json", b"{}", "fixture.tool_output"),))
        if self.behaviour == "two-files":                                  # one key per output (PR-014, M09)
            return ExecResult((OutputFile("a.json", b'{"a": 1}', "fixture.tool_output"),
                               OutputFile("b.json", b'{"b": 2}', "fixture.tool_output")))
        if self.hook:
            self.hook(job)
        return run_fixture_tool(job)


@pytest.fixture
def fixture_adapter():
    made = []

    def make(**kw):
        a = FixtureAdapter(**kw)
        register_adapter(a)
        made.append(a)
        return a
    yield make
    for a in made:
        unregister_adapter(a.manifest.adapter_key, a.manifest.adapter_version)


def test_tool_registry_records_licence_status_and_capabilities(stack, other, fixture_adapter):
    fixture_adapter()
    tools = stack.call("POST", "/tools:discover", 200)
    t = next(x for x in tools["items"] if x["key"] == "fixture-tool")
    assert t["install_status"] == "AVAILABLE" and t["installed_version"] == "1.4" and t["fixture"] is True
    assert t["licence_status"] == "NOT_REQUIRED" and t["licence_observed_at"] is not None
    assert t["adapters"][0]["operations"] == {"fixture.run": ["layout"]}
    assert {"kicad.erc_report", "manual_import.package"} <= {o["name"] for o in tools["operations"]}
    assert stack.call("GET", "/tools", 200)["items"] == tools["items"]
    assert other.call("GET", "/tools", 200)["items"] == []                         # tenant 2 sees none
    unregister_adapter("fixture-adapter", "1.0.0")
    fixture_adapter(installed=None)                                                 # tool gone: UNAVAILABLE, UNKNOWN
    t = next(x for x in stack.call("POST", "/tools:discover", 200)["items"] if x["key"] == "fixture-tool")
    assert t["install_status"] == "UNAVAILABLE" and t["installed_version"] is None and t["licence_status"] == "UNKNOWN"
    assert t["licence_observed_at"] is None                                         # UNKNOWN is never "observed"
    x, _ = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant).submit(
        ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1"), [], {}, "unavailable")
    assert x.state == "BLOCKED" and x.reason_code == "BLOCKED_TOOL_UNAVAILABLE"      # registered, not installed
    unregister_adapter("fixture-adapter", "1.0.0")
    fixture_adapter(ops={"fixture.run": (), "fixture.other": ()})                  # same version, other manifest
    problem(stack.client.post("/api/v1/tools:discover"), 409, "ADAPTER_MANIFEST_CHANGED")


def test_capability_matcher_refuses_out_of_range_adapter(stack, fixture_adapter):
    """Done-when 3: an installed tool outside the template's range, or an adapter outside its range, is
    ADAPTER_CAPABILITY_MISSING; an unknown operation too; a tool not installed is BLOCKED_TOOL_UNAVAILABLE."""
    fixture_adapter()
    fixture_adapter(version="2.0.0", tool_range=">=1.4,<3")
    fixture_adapter(version="3.0.0", tool_range=">=5")                       # supports no installed version
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    with psycopg.connect(stack.dsn) as c, unit_of_work(c, "peep_integ", stack.tenant) as u:
        m = match(u, Requirement("fixture.run", "fixture-tool", ">=1.0,<2"))
        assert (m.adapter_version, m.tool_version, m.lossy_fields) == ("2.0.0", "1.4", ("layout",))
        assert match(u, Requirement("fixture.run", "fixture-tool", ">=1.0", "<2")).adapter_version == "1.0.0"
        for req in (Requirement("fixture.run", "fixture-tool", ">=1.5"),                 # installed 1.4 outside
                    Requirement("fixture.run", "fixture-tool", ">=1.0", ">=3.0"),        # no adapter in range
                    Requirement("fixture.export", "fixture-tool", ">=1.0")):              # not declared
            with pytest.raises(PortError) as e:
                match(u, req)
            assert e.value.code == "ADAPTER_CAPABILITY_MISSING" and e.value.details["operation"] == req.operation
        with pytest.raises(PortError) as e:
            match(u, Requirement("fixture.run", "fixture-tool", "about 1.4"))
        assert e.value.code == "REQ_SCHEMA_INVALID"
    svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
    x, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1.5"), [], {}, "cap-1")
    assert x.state == "REJECTED" and x.reason_code == "ADAPTER_CAPABILITY_MISSING"
    assert [e.state for e in x.events] == ["QUEUED", "VALIDATING", "REJECTED"]
    y, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "no-such-tool", ">=1"), [], {}, "cap-2")
    assert y.state == "BLOCKED" and y.reason_code == "BLOCKED_TOOL_UNAVAILABLE"


@pytest.mark.parametrize("version,rng,ok", [("1.4", ">=1.4", True), ("1.3.9", ">=1.4", False), ("2", "<2", False),
                                            ("1.99", "<2", True), ("8.0.4", ">=8.0,<9", True), ("9.0", ">=8.0,<9", False),
                                            ("1.0", "==1", True), ("1.0.1", "!=1.0.1", False)])
def test_version_ranges_at_the_edges(version, rng, ok):
    assert satisfies(version, rng) is ok


def test_tool_execution_runs_locally_and_outputs_pass_q5(stack, fixture_adapter):
    fixture_adapter()
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    up = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                    files={"file": ("erc.json", json.dumps(ERC).encode())}, headers={"Idempotency-Key": "in"})
    svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
    req = Requirement("fixture.run", "fixture-tool", ">=1.0,<2")
    x, created = svc.submit(ctx_of(stack), req, [{"name": "erc", "upload_id": up["id"]}], {"step": 1}, "run-1")
    assert created and x.state == "READY"
    again, created = svc.submit(ctx_of(stack), req, [{"name": "erc", "upload_id": up["id"]}], {"step": 1}, "run-1")
    assert not created and again.id == x.id
    with pytest.raises(PortError) as e:
        svc.submit(ctx_of(stack), req, [{"name": "erc", "upload_id": up["id"]}], {"step": 2}, "run-1")
    assert e.value.code == "IDEMPOTENCY_KEY_REUSED"
    done = svc.run(ctx_of(stack), x.id)
    assert [e.state for e in done.events] == ["QUEUED", "VALIDATING", "READY", "RUNNING", "COMPLETED"]
    out = done.events[-1].outputs[0]
    got = stack.call("GET", f"/uploads/{out['upload_id']}", 200)
    assert got["status"] == "ACCEPTED" and got["operation"] == "fixture.tool_output"
    assert done.events[-1].licence_status == "NOT_REQUIRED"
    with pytest.raises(PortError) as e:
        svc.run(ctx_of(stack), x.id)                                              # a finished execution does not rerun
    assert e.value.code == "TOOL_EXECUTION_STATE_INVALID"
    api = stack.call("GET", f"/tool-executions/{x.id}", 200)
    assert api["state"] == "COMPLETED" and api["events"][-1]["outputs"][0]["sha256"] == got["sha256"]
    bad, _ = svc.submit(ctx_of(stack), req, [{"name": "x", "upload_id": str(uuid.uuid4())}], {}, "run-2")
    assert bad.state == "REJECTED" and bad.reason_code == "TOOL_EXECUTION_INPUT_INVALID"


@pytest.mark.parametrize("behaviour,code", [("crash", "TOOL_EXECUTION_FAILED"), ("bad-output", "UPLOAD_TYPE_REFUSED")])
def test_tool_execution_failures_are_recorded(stack, fixture_adapter, behaviour, code):
    fixture_adapter(behaviour=behaviour)
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
    x, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1"), [], {}, f"f-{behaviour}")
    done = svc.run(ctx_of(stack), x.id)
    assert done.state == "FAILED" and done.reason_code == code


def test_execution_events_follow_n6_in_the_database(stack, fixture_adapter):
    svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
    x, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "absent-tool", ">=1"), [], {}, "n6")
    assert x.state == "BLOCKED"
    fixture_adapter()
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    ready, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1"), [], {}, "n6-ready")
    assert ready.state == "READY" and ready.events[-1].seq == 3
    for xid, seq, state in [(x.id, 5, "RUNNING"), (x.id, 4, "COMPLETED"), (x.id, 5, "READY"),
                            (ready.id, 4, "COMPLETED"),            # READY → COMPLETED skips RUNNING (N.6)
                            (ready.id, 6, "RUNNING"),              # a gap in the sequence
                            (ready.id, 3, "RUNNING")]:             # a second event at one position
        with psycopg.connect(stack.dsn) as c, pytest.raises(PortError) as e, \
                unit_of_work(c, "peep_integ", stack.tenant) as u:
            u.execute("INSERT INTO integ.tool_execution_event (tenant_id, execution_id, seq, state, outputs) "
                      "VALUES (%s,%s,%s,%s,%s)", (stack.tenant, xid, seq, state, "[]" if state == "COMPLETED" else None))
        assert e.value.code == "TOOL_EXECUTION_STATE_INVALID", (xid, seq, state, e.value)
    with pytest.raises(PortError) as e:
        svc.cancel(ctx_of(stack), x.id)                                   # BLOCKED is final (A-82, N-01)
    assert e.value.code == "TOOL_EXECUTION_STATE_INVALID"
    gone = svc.cancel(ctx_of(stack), ready.id)                             # READY -> CANCELLED (A-82)
    assert [e.state for e in gone.events] == ["QUEUED", "VALIDATING", "READY", "CANCELLED"]
    with pytest.raises(PortError) as e:
        svc.cancel(ctx_of(stack), ready.id)                                # CANCELLED is final
    assert e.value.code == "TOOL_EXECUTION_STATE_INVALID"
    # A-82: CANCELLED also from QUEUED and VALIDATING (database graph; the service decides those at once)
    for path, ok in [(["QUEUED", "CANCELLED"], True), (["QUEUED", "VALIDATING", "CANCELLED"], True),
                     (["QUEUED", "VALIDATING", "READY", "BLOCKED", "CANCELLED"], False),
                     (["QUEUED", "VALIDATING", "REJECTED", "CANCELLED"], False)]:
        xid = uuid.uuid4()
        with psycopg.connect(stack.dsn) as c, unit_of_work(c, "peep_integ", stack.tenant) as u:
            u.execute("INSERT INTO integ.tool_execution (tenant_id, id, operation, requirement, inputs, parameters, "
                      "parameters_hash, idempotency_key, request_hash, requested_by, correlation_id) "
                      "VALUES (%s,%s,'fixture.run','{}','[]','{}',%s,%s,%s,%s,%s)",
                      (stack.tenant, xid, "0" * 64, f"graph-{xid}", "0" * 64, uuid.uuid4(), uuid.uuid4()))
        err = None
        for seq, state in enumerate(path, 1):
            code = {"BLOCKED": "BLOCKED_TOOL_UNAVAILABLE", "REJECTED": "TOOL_EXECUTION_INPUT_INVALID"}.get(state)
            try:
                with psycopg.connect(stack.dsn) as c, unit_of_work(c, "peep_integ", stack.tenant) as u:
                    u.execute("INSERT INTO integ.tool_execution_event (tenant_id, execution_id, seq, state, "
                              "reason_code) VALUES (%s,%s,%s,%s,%s)", (stack.tenant, xid, seq, state, code))
            except PortError as e:
                err = (state, e.code)
        assert (err is None) is ok, (path, err)
        assert ok or err == ("CANCELLED", "TOOL_EXECUTION_STATE_INVALID")


# ===================================================================================== manual import (done-when 4)
def manual_zip(pid, files, tool_version="2.1", declared=None, tool_key="fixture-sim"):
    manifest = {"input_package_id": str(pid), "operation": "fixture.sim_run",
                "tool": {"key": tool_key, "version": tool_version},
                "attestation": "FIXTURE: run by hand on the test PC", "files": declared or {}}
    return zip_bytes([("manifest.json", json.dumps(manifest).encode())] + list(files.items()))


def test_manual_import_missing_expected_file_is_rejected(stack):
    pkg = ManualImportServiceImpl(psycopg.connect(stack.dsn), stack.tenant).create_input_package(
        ctx_of(stack), "fixture.sim_run", "fixture-sim", ">=2.0,<3", ["results.csv", "log.txt"])
    full = {"results.csv": b"t,v\n0,1\n", "log.txt": b"FIXTURE log"}
    body = problem(post(stack, "manual_import.package", "out.zip", manual_zip(pkg.id, {"results.csv": full["results.csv"]})),
                   422, "MANUAL_IMPORT_FILE_MISSING")
    assert "log.txt" in body["detail"]
    assert stack.call("GET", f"/uploads/{body['details']['upload_id']}", 200)["status"] == "REJECTED"
    problem(post(stack, "manual_import.package", "out.zip", manual_zip(pkg.id, full, tool_version="3.0")), 422,
            "MANUAL_IMPORT_INVALID")
    problem(post(stack, "manual_import.package", "out.zip", manual_zip(pkg.id, full, tool_key="other")), 422,
            "MANUAL_IMPORT_INVALID")
    problem(post(stack, "manual_import.package", "out.zip", manual_zip(uuid.uuid4(), full)), 422,
            "MANUAL_IMPORT_INVALID")
    problem(post(stack, "manual_import.package", "out.zip",
                 manual_zip(pkg.id, full, declared={"log.txt": "0" * 64})), 422,
            "MANUAL_IMPORT_HASH_MISMATCH")                                         # the engineer's error (PR-008)
    problem(post(stack, "manual_import.package", "out.zip", zip_bytes(list(full.items()))), 422,
            "MANUAL_IMPORT_FILE_MISSING")                                          # no manifest.json
    ok = stack.call("POST", "/uploads", 201, data={"operation": "manual_import.package"},
                    files={"file": ("out.zip", manual_zip(pkg.id, full, declared={
                        "log.txt": hashlib.sha256(full["log.txt"]).hexdigest()}))},
                    headers={"Idempotency-Key": "mi-ok"})
    assert ok["status"] == "ACCEPTED" and ok["manual_package_id"] == str(pkg.id) and ok["parsed"]["files"] == 2


def test_manual_import_package_of_another_tenant_is_unknown(stack, other):
    pkg = ManualImportServiceImpl(psycopg.connect(stack.dsn), stack.tenant).create_input_package(
        ctx_of(stack), "fixture.sim_run", "fixture-sim", ">=2.0,<3", ["results.csv"])
    problem(post(other, "manual_import.package", "out.zip", manual_zip(pkg.id, {"results.csv": b"x"})), 422,
            "MANUAL_IMPORT_INVALID")


def test_two_callers_submit_and_run_one_execution(stack, fixture_adapter):
    """LS-13: two concurrent submissions with one key make one execution; two concurrent runs run it once."""
    fixture_adapter()
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    req = Requirement("fixture.run", "fixture-tool", ">=1.0,<2")
    barrier, got, errors = threading.Barrier(2), [], []

    def submit():
        svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
        barrier.wait()
        got.append(svc.submit(ctx_of(stack), req, [], {"n": 1}, "two-callers")[0].id)

    ts = [threading.Thread(target=submit) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(set(got)) == 1
    assert rows(stack, "SELECT count(*) FROM integ.tool_execution WHERE idempotency_key = 'two-callers'") == [(1,)]
    barrier = threading.Barrier(2)

    def run():
        svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
        barrier.wait()
        try:
            got.append(svc.run(ctx_of(stack), got[0]).state)
        except PortError as e:
            errors.append(e.code)

    ts = [threading.Thread(target=run) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert errors == ["TOOL_EXECUTION_STATE_INVALID"] and got[-1] == "COMPLETED"
    states = rows(stack, "SELECT state FROM integ.tool_execution_event WHERE execution_id = %s ORDER BY seq", (got[0],))
    assert [s for (s,) in states] == ["QUEUED", "VALIDATING", "READY", "RUNNING", "COMPLETED"]


# ===================================================================================== fix round 1 (REV-S6-INTEG-R1)
def erc_with_violations(n: int, item: str = "{}") -> bytes:
    """An ERC-shaped FIXTURE report with ``n`` copies of one violation object (``{}`` fails the schema)."""
    head = b'{"kicad_version": "8.0.4", "sheets": [{"violations": ['
    return head + b",".join([item.encode()] * n) + b"]}]}"


def test_hostile_schema_errors_are_checked_in_the_sandbox_bounded(stack):
    """PR-S6-INTEG-001 / LS-23: a 3 MB ERC-shaped file with a million schema errors is refused with
    UPLOAD_SCHEMA_INVALID in bounded time, and the API process does not walk it (Python allocation peak in this
    process stays far below the size of the error list; the old in-process check took 1.4 GB for a fifth of this)."""
    import tracemalloc
    data = erc_with_violations(1_000_000)
    assert 2_900_000 < len(data) < 16 << 20                                    # under the operation's 16 MiB limit
    t0 = time.monotonic()                                                       # 1: answer and time, untraced
    body = problem(post(stack, "kicad.erc_report", "erc.json", data), 422, "UPLOAD_SCHEMA_INVALID")
    elapsed = time.monotonic() - t0
    assert "sheets/0/violations/0" in body["detail"] and "more" in body["detail"]
    assert elapsed < 30, elapsed                                                 # wall limit 20 s + spawn
    tracemalloc.start()                                                         # 2: allocation peak of the API
    try:
        problem(post(stack, "kicad.erc_report", "erc2.json", data + b" "), 422, "UPLOAD_SCHEMA_INVALID")
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 64 << 20, f"API process allocated {peak >> 20} MiB for a {len(data) >> 20} MiB upload"
    got = stack.call("GET", f"/uploads/{body['details']['upload_id']}", 200)
    assert got["sandbox"]["run"] is True and got["sandbox"]["result_returned"] is False


def test_large_valid_result_is_not_sent_to_the_api_process(stack):
    """PR-S6-INTEG-001: a valid ERC whose parsed result is over the 1 MiB reply cap is accepted with its summary;
    the result stays in the worker (the bytes are stored); an operation with a validator refuses such a result."""
    data = erc_with_violations(60_000, '{"type": "pin_not_connected", "severity": "error"}')
    assert len(data) > 2 << 20
    up = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"}, files={"file": ("e.json", data)},
                    headers={"Idempotency-Key": "big-valid"})
    assert up["parsed"]["violations"] == {"error": 60_000} and up["sandbox"]["result_returned"] is False
    info, _ = UploadServiceImpl(psycopg.connect(stack.dsn), stack.tenant).upload(
        ctx_of(stack), "kicad.erc_report", "e2.json", data + b" ", "big-valid-2")
    assert info.result is None and info.parsed["violations"] == {"error": 60_000}
    small, _ = UploadServiceImpl(psycopg.connect(stack.dsn), stack.tenant).upload(
        ctx_of(stack), "kicad.erc_report", "e3.json", json.dumps(ERC).encode(), "small-result")
    assert small.result == ERC and small.sandbox["result_returned"] is True
    problem(post(stack, "fixture.validated_json", "v.json", data), 422, "SANDBOX_LIMIT_EXCEEDED")
    assert post(stack, "fixture.validated_json", "v.json", b'{"a": 1}').status_code == 201
    long = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},       # PR-011: labels capped
                      files={"file": ("l.json", json.dumps(dict(ERC, source="s" * 5000, kicad_version="v" * 5000))
                                      .encode())}, headers={"Idempotency-Key": "long-labels"})
    assert len(long["parsed"]["source"]) == 200 and len(long["parsed"]["kicad_version"]) == 200


register_operation(ImportOperation(name="fixture.validated_json", allowed_types=frozenset({"JSON"}),
                                   parser="peep.integration.parsers:json_document",
                                   validator=lambda conn, tenant, result: None))
register_operation(ImportOperation(name="fixture.refuse_with", allowed_types=frozenset({"JSON"}),
                                   parser=f"{hostile.__name__}:refuse_with"))


@pytest.mark.parametrize("code,expected", [("UPLOAD_NOT_A_CATALOGUED_CODE", "UPLOAD_PARSE_FAILED"),
                                           ("SANDBOX_WHATEVER", "UPLOAD_PARSE_FAILED"),
                                           ("AUTH_FORBIDDEN", "UPLOAD_PARSE_FAILED"),
                                           ("ARTIFACT_HASH_MISMATCH", "UPLOAD_PARSE_FAILED"),
                                           ("not a code at all", "UPLOAD_PARSE_FAILED"),
                                           ("UPLOAD_ARCHIVE_UNSAFE", "UPLOAD_ARCHIVE_UNSAFE"),
                                           ("MANUAL_IMPORT_INVALID", "MANUAL_IMPORT_INVALID")])
def test_parser_code_outside_the_catalogue_is_parse_failed(stack, code, expected):
    """PR-S6-INTEG-002 (LS-12): a parser's code is used only if it is a catalogued REQUEST code of the upload
    families; anything else is UPLOAD_PARSE_FAILED with the original code in the reason — never a 500."""
    r = post(stack, "fixture.refuse_with", "x.json", json.dumps({"code": code}).encode())
    assert r.status_code != 500, r.text
    body = problem(r, 422, expected)
    got = stack.call("GET", f"/uploads/{body['details']['upload_id']}", 200)
    assert got["reason_code"] == expected
    if expected != code:
        assert code in got["reason"]


def test_losing_racer_leaves_no_artefact(stack, database, monkeypatch):
    """PR-S6-INTEG-003 (LS-13): two callers, one key, different bytes; both pass the key check before either records.
    One upload row, one new artefact; the loser answers IDEMPOTENCY_KEY_REUSED."""
    from peep.integration import pipeline
    real, gate = pipeline.UploadServiceImpl._decide, threading.Barrier(2, timeout=60)

    def decide_then_wait(self, op, data):
        d = real(self, op, data)
        gate.wait()                                       # both requests have passed _by_key and decided
        return d
    monkeypatch.setattr(pipeline.UploadServiceImpl, "_decide", decide_then_wait)

    def artefacts():
        with psycopg.connect(database) as su:
            return su.execute("SELECT count(*) FROM wp2.artifact WHERE tenant_id = %s", (stack.tenant,)).fetchone()[0]
    before, out = artefacts(), [None, None]
    second = TestClient(stack.app, base_url=BASE_URL)
    second.cookies.update(stack.client.cookies)

    def go(i, client):
        out[i] = post(stack, "kicad.erc_report", "erc.json", json.dumps(dict(ERC, source=f"r{i}")).encode(),
                      key="race", client=client)
    ts = [threading.Thread(target=go, args=(0, stack.client)), threading.Thread(target=go, args=(1, second))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sorted(r.status_code for r in out) == [201, 422], [r.text for r in out]
    loser = next(r for r in out if r.status_code == 422)
    assert loser.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert rows(stack, "SELECT count(*) FROM integ.upload WHERE idempotency_key = 'race'") == [(1,)]
    assert artefacts() - before == 1


def test_tool_output_with_a_long_name_is_recorded(stack, fixture_adapter):
    """PR-S6-INTEG-005: the output's Idempotency-Key hashes the name, so a 205-character name completes."""
    fixture_adapter(behaviour="long-name")
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
    x, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1"), [], {}, "long-name")
    done = svc.run(ctx_of(stack), x.id)
    assert done.state == "COMPLETED", (done.reason_code, done.events[-1].reason)
    assert done.events[-1].outputs[0]["name"] == "n" * 200 + ".json"


def test_cancel_while_running_stands(stack, fixture_adapter):
    """PR-S6-INTEG-006 (m20): a cancel recorded while the adapter runs is the final state; no COMPLETED after it."""
    def cancel_myself(job):
        ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant).cancel(ctx_of(stack), uuid.UUID(job.execution_id))
    fixture_adapter(hook=cancel_myself)
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
    x, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1"), [], {}, "cancel-running")
    done = svc.run(ctx_of(stack), x.id)
    assert [e.state for e in done.events] == ["QUEUED", "VALIDATING", "READY", "RUNNING", "CANCELLED"]


def test_failing_scanner_refuses_the_file(stack):
    """PR-S6-INTEG-006 (m15, N-05): a scanner that raises refuses the file (fail closed), never a pass."""
    class Broken(Scanner):                                                        # FIXTURE scanner
        def scan(self, data):
            raise TimeoutError("FIXTURE engine timeout")

    stack.app.state.integration_scanner = Broken()
    try:
        body = problem(post(stack, "kicad.erc_report", "erc.json", json.dumps(ERC).encode()), 422,
                       "UPLOAD_SCAN_FAILED")
    finally:
        stack.app.state.integration_scanner = None
    got = stack.call("GET", f"/uploads/{body['details']['upload_id']}", 200)
    assert got["status"] == "REJECTED" and got["scan_status"] != "CLEAN" and got["artifact_id"] is None


def encrypted(data: bytes) -> bytes:
    """Set the 'encrypted' flag of the only member (local header and central directory)."""
    b = bytearray(data)
    loc, cen = b.find(b"PK\x03\x04"), b.find(b"PK\x01\x02")
    b[loc + 6] |= 0x1
    b[cen + 8] |= 0x1
    return bytes(b)


def test_encrypted_duplicate_and_deep_members_are_refused(stack):
    """PR-S6-INTEG-006 (m16, m17, m21; N-06): encrypted or duplicate members are unsafe; a member deeper than 32
    directory levels is over the limit, exactly 32 is accepted."""
    import warnings
    body = problem(post(stack, "kicad.project_archive", "e.zip", encrypted(zip_bytes([("a.txt", b"x")]))), 422,
                   "UPLOAD_ARCHIVE_UNSAFE")
    assert "encrypted" in body["detail"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                                            # zipfile warns on the duplicate
        dup = zip_bytes([("a.txt", b"x"), ("a.txt", b"y")])
    assert "duplicate" in problem(post(stack, "kicad.project_archive", "d.zip", dup), 422,
                                  "UPLOAD_ARCHIVE_UNSAFE")["detail"]
    deep = zip_bytes([("/".join(["d"] * 33), b"x")])
    assert "deeper" in problem(post(stack, "kicad.project_archive", "p.zip", deep), 413,
                               "UPLOAD_ARCHIVE_LIMIT")["detail"]
    assert post(stack, "kicad.project_archive", "q.zip", zip_bytes([("/".join(["d"] * 32), b"x")])).status_code == 201


def test_body_without_content_length_is_capped(stack):
    """PR-S6-INTEG-006 (m18): a chunked body (no Content-Length) over the upload cap is refused while streaming."""
    from peep.integration.sdk import MAX_UPLOAD_BYTES

    def body():
        yield b"--b\r\nContent-Disposition: form-data; name=\"file\"; filename=\"x.json\"\r\n\r\n"
        chunk = b"x" * (1 << 20)
        for _ in range((MAX_UPLOAD_BYTES >> 20) + 2):
            yield chunk
    r = stack.client.post("/api/v1/uploads", content=body(),
                          headers={"Idempotency-Key": "chunked", "Content-Type": "multipart/form-data; boundary=b"})
    assert r.request.headers.get("transfer-encoding") == "chunked" and "content-length" not in r.request.headers
    problem(r, 413, "UPLOAD_TOO_LARGE")
    assert rows(stack, "SELECT count(*) FROM integ.upload WHERE idempotency_key = 'chunked'") == [(0,)]


# ===================================================================================== fix round 2 (REV-S6-INTEG-R2)
def test_tool_returning_two_files_records_both(stack, fixture_adapter):
    """PR-S6-INTEG-014 (M09): every returned file has its own Idempotency-Key, so two outputs give two uploads."""
    fixture_adapter(behaviour="two-files")
    ToolRegistryImpl(psycopg.connect(stack.dsn), stack.tenant).discover(ctx_of(stack))
    svc = ToolExecutionServiceImpl(psycopg.connect(stack.dsn), stack.tenant)
    x, _ = svc.submit(ctx_of(stack), Requirement("fixture.run", "fixture-tool", ">=1"), [], {}, "two-files")
    done = svc.run(ctx_of(stack), x.id)
    assert done.state == "COMPLETED", (done.reason_code, done.events[-1].reason)
    outs = done.events[-1].outputs
    assert [o["name"] for o in outs] == ["a.json", "b.json"] and outs[0]["upload_id"] != outs[1]["upload_id"]
    assert outs[0]["sha256"] == hashlib.sha256(b'{"a": 1}').hexdigest()


def test_erc_summary_keeps_50_severity_names_of_200_characters(stack):
    """PR-S6-INTEG-014 (M11, M12): 80 distinct 300-character severities give 50 names cut at 200 plus "(other)"."""
    doc = {"kicad_version": "8.0.4", "sheets": [{"violations": [
        {"type": "t", "severity": f"{i:03d}" + "s" * 297} for i in range(80)]}]}
    up = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"},
                    files={"file": ("sev.json", json.dumps(doc).encode())}, headers={"Idempotency-Key": "sev"})
    sev = up["parsed"]["violations"]
    assert len(sev) == 51 and sev["(other)"] == 30
    assert max(len(k) for k in sev) == 200 and sum(sev.values()) == 80


def test_consumer_reads_content_only_through_the_sandbox(stack):
    """PR-S6-INTEG-015: ports.parse_sandboxed re-runs a parser in the worker on an accepted upload and returns a
    bounded result; the operation's own parser on a large file is refused, a projection parser is not."""
    data = erc_with_violations(60_000, '{"type": "pin_not_connected", "severity": "error"}')
    up = stack.call("POST", "/uploads", 201, data={"operation": "kicad.erc_report"}, files={"file": ("e.json", data)},
                    headers={"Idempotency-Key": "consumer"})
    assert up["sandbox"]["result_returned"] is False
    f = accepted(stack, up["id"])
    out = integ_ports.parse_sandboxed(f, parser=f"{hostile.__name__}:erc_error_count")
    assert out["result"] == {"errors": 60_000}
    with pytest.raises(PortError) as e:                                   # the full result is over the 1 MiB cap
        integ_ports.parse_sandboxed(f)
    assert e.value.code == "SANDBOX_LIMIT_EXCEEDED"
    full = integ_ports.parse_sandboxed(f, limits=Limits(max_bytes=16 << 20, max_output_bytes=8 << 20))
    assert len(full["result"]["sheets"][0]["violations"]) == 60_000 and full["summary"]["violations"] == {"error": 60_000}
    with pytest.raises(PortError) as e:                                   # the schema check runs there too
        integ_ports.parse_sandboxed(f, parser=f"{hostile.__name__}:erc_error_count",
                                    schema={"type": "object", "required": ["warnings"]})
    assert e.value.code == "UPLOAD_SCHEMA_INVALID"
    with pytest.raises(PortError) as e:                                   # the sandbox limits hold there too
        integ_ports.parse_sandboxed(f, parser=f"{hostile.__name__}:open_socket")
    assert e.value.code == "SANDBOX_POLICY_VIOLATION"
    with pytest.raises(PortError) as e:                                   # an uncatalogued parser code (PR-002)
        integ_ports.parse_sandboxed(f, parser=f"{hostile.__name__}:refuse_uncatalogued")
    assert e.value.code == "UPLOAD_PARSE_FAILED" and "UPLOAD_NOT_A_CATALOGUED_CODE" in e.value.message


def test_manual_import_package_at_its_entry_limit_fits_its_reply_cap(stack):
    """PR-S6-INTEG-016: 1999 files with 226-character names, every hash declared, are accepted (reviewer's case);
    a package whose listing is over the operation's 4 MiB reply cap is refused with a message saying what to reduce."""
    pkg = ManualImportServiceImpl(psycopg.connect(stack.dsn), stack.tenant).create_input_package(
        ctx_of(stack), "fixture.sim_run", "fixture-sim", ">=2.0,<3", ["results.csv"])

    def package(name_len):
        files = {"results.csv": b"t,v\n0,1\n"}
        files.update({f"{i:04d}_" + "x" * (name_len - 5): b"FIXTURE" for i in range(1998)})
        return manual_zip(pkg.id, files, declared={n: hashlib.sha256(b).hexdigest() for n, b in files.items()})
    ok = post(stack, "manual_import.package", "out.zip", package(226))
    assert ok.status_code == 201, ok.text[:300]
    assert ok.json()["parsed"]["files"] == 1999
    body = problem(post(stack, "manual_import.package", "big.zip", package(1200)), 422, "SANDBOX_LIMIT_EXCEEDED")
    assert "fewer files or shorter file names" in body["detail"]
