"""Tool executions — the job record of MM-15.01 for external tools (NEW), run locally (task S6-INTEG, ADR-096).

A domain module (S6-KICAD, S7-BUILD, S8-SIM …) asks MOD-16 to run an operation; MOD-16 executes (C_architecture
"Domain modules request jobs; MOD-16 executes"). Owner answer A-70: tools run on this PC only — no agents, no signed
job envelopes, no leases or retry wait (one local runner; OI-227).

* ``submit`` records the header (``integ.tool_execution``, idempotent on (tenant, Idempotency-Key), N.6) and walks the
  N.6 graph as far as it can decide at once: QUEUED → VALIDATING → REJECTED (bad inputs; ADAPTER_CAPABILITY_MISSING
  from the matcher) or → READY, or READY → BLOCKED with BLOCKED_TOOL_UNAVAILABLE (tool not installed / not found, or
  its adapter not loaded in this process).
* ``run`` takes a READY execution (row lock: one runner at a time), appends RUNNING, calls the adapter's ``execute``
  with the input artefacts (re-hashed on read by WP2), sends every returned file through the Q.5 pipeline under the
  operation the adapter names, and appends COMPLETED with the outputs, or FAILED with the reason code. The licence
  state the adapter observed is written on the event and the tool row (N.9).
* ``cancel`` appends CANCELLED where N.6 allows it.

Events are insert-only; the database refuses an event that does not follow the previous one (TOOL_EXECUTION_STATE_INVALID).
"""

from __future__ import annotations

import hashlib
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from peep.db.session import as_module, unit_of_work
from peep.integration import matcher as M
from peep.integration.pipeline import UploadServiceImpl
from peep.integration.registry import ToolRegistryImpl
from peep.integration.sdk import AdapterError, ExecResult, InputFile, Job, adapter
from peep.revision import evidence as wp2_evidence
from peep.shared.canonical import sha256_hex
from peep.shared.context import CallContext
from peep.shared.errors import PortError

ROLE = "peep_integ"
TERMINAL = frozenset({"COMPLETED", "FAILED", "CANCELLED", "BLOCKED", "REJECTED"})


@dataclass(frozen=True)
class EventInfo:
    seq: int
    state: str
    reason_code: str | None
    reason: str | None
    licence_status: str | None
    outputs: list[dict[str, Any]] | None
    at: Any


@dataclass(frozen=True)
class ExecutionInfo:
    id: UUID
    operation: str
    requirement: dict[str, Any]
    tool_id: UUID | None
    adapter_version_id: UUID | None
    tool_version: str | None
    inputs: list[dict[str, Any]]
    parameters_hash: str
    requested_by: UUID
    created_at: Any
    events: tuple[EventInfo, ...]
    parameters: dict[str, Any]

    @property
    def state(self) -> str:
        return self.events[-1].state

    @property
    def reason_code(self) -> str | None:
        return self.events[-1].reason_code


def output_key(execution_id: UUID, name: Any) -> str:
    """Idempotency-Key of one returned file: ``exec:<execution id>:<sha256 of the name>`` (106 characters)."""
    return f"exec:{execution_id}:{hashlib.sha256(str(name).encode('utf-8', 'surrogatepass')).hexdigest()}"


class ToolExecutionServiceImpl:
    def __init__(self, conn, tenant: UUID) -> None:
        self.conn = conn
        self.tenant = tenant

    # ------------------------------------------------------------------------------------------------ reads
    def get(self, ctx: CallContext, execution_id: UUID) -> ExecutionInfo:
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            return self._load(c, execution_id)

    def _load(self, c, execution_id: UUID) -> ExecutionInfo:
        h = c.execute("SELECT id, operation, requirement, tool_id, adapter_version_id, tool_version, inputs, "
                      "parameters_hash, requested_by, created_at, parameters FROM integ.tool_execution "
                      "WHERE id = %s AND tenant_id = %s", (execution_id, self.tenant)).fetchone()
        if h is None:
            raise PortError("RESOURCE_NOT_FOUND", f"tool execution {execution_id} not found")
        ev = c.execute("SELECT seq, state, reason_code, reason, licence_status, outputs, at "
                       "FROM integ.tool_execution_event WHERE execution_id = %s ORDER BY seq", (execution_id,)).fetchall()
        return ExecutionInfo(h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7].strip(), h[8], h[9],
                             tuple(EventInfo(*e) for e in ev), h[10])

    def _lock(self, c, execution_id: UUID) -> bool:
        """One writer of an execution's events at a time (transaction advisory lock; the header is insert-only, so
        no row lock); True when the execution is visible."""
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"integ.tool_execution:{execution_id}",))
        return c.execute("SELECT 1 FROM integ.tool_execution WHERE id = %s AND tenant_id = %s",
                         (execution_id, self.tenant)).fetchone() is not None

    @staticmethod
    def _event(c, execution_id: UUID, tenant: UUID, seq: int, state: str, code: str | None = None,
               reason: str | None = None, licence: str | None = None, outputs: list | None = None) -> None:
        c.execute("INSERT INTO integ.tool_execution_event (tenant_id, execution_id, seq, state, reason_code, reason, "
                  "licence_status, outputs) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                  (tenant, execution_id, seq, state, code, reason[:2000] if reason else None, licence,
                   Jsonb(outputs) if outputs is not None else None))

    # ------------------------------------------------------------------------------------------------ submit
    def submit(self, ctx: CallContext, requirement: M.Requirement, inputs: list[dict[str, Any]],
               parameters: dict[str, Any], idempotency_key: str) -> tuple[ExecutionInfo, bool]:
        """Record a tool execution and decide what can be decided now. ``inputs``: [{"name", "upload_id"}] of
        ACCEPTED uploads. Returns (record, created); the same key and request returns the first record."""
        if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= 200:
            raise PortError("REQ_SCHEMA_INVALID", "an Idempotency-Key of 1 to 200 characters is required",
                            details={"field": "Idempotency-Key"})
        if not isinstance(requirement, M.Requirement):
            raise PortError("REQ_SCHEMA_INVALID", "requirement is missing", details={"field": "requirement"})
        if not isinstance(inputs, list) or len(inputs) > 100 or not all(
                isinstance(i, dict) and set(i) == {"name", "upload_id"} and isinstance(i["name"], str)
                and 1 <= len(i["name"]) <= 255 for i in inputs):
            raise PortError("REQ_SCHEMA_INVALID", "inputs: at most 100 objects {name, upload_id}",
                            details={"field": "inputs"})
        if len({i["name"] for i in inputs}) != len(inputs):
            raise PortError("REQ_SCHEMA_INVALID", "input names must be unique", details={"field": "inputs"})
        requirement.check()
        if not isinstance(parameters, dict):
            raise PortError("REQ_SCHEMA_INVALID", "parameters is an object", details={"field": "parameters"})
        try:
            phash = sha256_hex(parameters)
        except (TypeError, ValueError) as e:
            raise PortError("REQ_SCHEMA_INVALID", f"parameters are not canonical JSON ({e})",
                            details={"field": "parameters"}) from None
        try:
            ups = [(i["name"], UUID(str(i["upload_id"]))) for i in inputs]
        except ValueError:
            raise PortError("REQ_SCHEMA_INVALID", "upload_id is a UUID", details={"field": "inputs"}) from None
        rhash = sha256_hex({"requirement": requirement.as_dict(), "inputs": [[n, str(u)] for n, u in ups],
                            "parameters_hash": phash})
        eid = uuid.uuid4()
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            prior = c.execute("SELECT id, request_hash FROM integ.tool_execution WHERE tenant_id = %s AND "
                              "idempotency_key = %s", (self.tenant, idempotency_key)).fetchone()
            if prior is not None:
                if prior[1].strip() != rhash:
                    raise PortError("IDEMPOTENCY_KEY_REUSED", f"Idempotency-Key {idempotency_key} was used for "
                                    "another tool execution", details={"key": idempotency_key})
                return self._load(c, prior[0]), False
            resolved, problems = [], []
            for name, up in ups:
                r = c.execute("SELECT status, artifact_id, sha256 FROM integ.upload WHERE id = %s AND tenant_id = %s",
                              (up, self.tenant)).fetchone()
                if r is None or r[0] != "ACCEPTED":
                    problems.append(f"input {name}: upload {up} is not an accepted upload of this tenant")
                else:
                    resolved.append({"name": name, "upload_id": str(up), "artifact_id": str(r[1]),
                                     "sha256": r[2].strip()})
            req_doc = requirement.as_dict()
            found, blocked, reject_code = None, None, "TOOL_EXECUTION_INPUT_INVALID"
            try:
                if not problems:
                    found = M.match(c, requirement)
                    if adapter(found.adapter_key, found.adapter_version) is None:
                        blocked = f"adapter {found.adapter_key}@{found.adapter_version} is not loaded on this PC"
            except M.ToolUnavailable as e:
                found, blocked = None, str(e)
            except PortError as e:
                if e.code != "ADAPTER_CAPABILITY_MISSING":
                    raise
                found, reject_code = None, e.code
                problems.append(e.message)
            row = c.execute(
                "INSERT INTO integ.tool_execution (tenant_id, id, operation, requirement, tool_id, adapter_version_id, "
                "tool_version, inputs, parameters, parameters_hash, idempotency_key, request_hash, requested_by, "
                "correlation_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (tenant_id, idempotency_key) DO NOTHING "
                "RETURNING id",
                (self.tenant, eid, requirement.operation, Jsonb(req_doc), found.tool_id if found else None,
                 found.adapter_version_id if found else None, found.tool_version if found else None, Jsonb(resolved),
                 Jsonb(parameters), phash, idempotency_key, rhash, ctx.actor.id, ctx.correlation_id)).fetchone()
            if row is not None:                               # else a concurrent submission with the key won
                ev = self._event
                ev(c, eid, self.tenant, 1, "QUEUED")
                ev(c, eid, self.tenant, 2, "VALIDATING")
                if problems:
                    ev(c, eid, self.tenant, 3, "REJECTED", reject_code, "; ".join(problems))
                else:
                    ev(c, eid, self.tenant, 3, "READY")
                    if blocked:
                        ev(c, eid, self.tenant, 4, "BLOCKED", "BLOCKED_TOOL_UNAVAILABLE", blocked)
                return self._load(c, eid), True
        return self.submit(ctx, requirement, inputs, parameters, idempotency_key)

    # ------------------------------------------------------------------------------------------------ run
    def run(self, ctx: CallContext, execution_id: UUID) -> ExecutionInfo:
        """Run a READY execution on this PC (A-70). Timeout: the adapter's own; outputs through Q.5."""
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            if not self._lock(c, execution_id):
                raise PortError("RESOURCE_NOT_FOUND", f"tool execution {execution_id} not found")
            info = self._load(c, execution_id)
            if info.state != "READY":
                raise PortError("TOOL_EXECUTION_STATE_INVALID", f"execution {execution_id} is {info.state}, not READY")
            seq = info.events[-1].seq
            av = c.execute("SELECT adapter_key, version FROM integ.adapter_version WHERE id = %s",
                           (info.adapter_version_id,)).fetchone()
            ad = adapter(*av) if av else None
            if ad is None:
                self._event(c, execution_id, self.tenant, seq + 1, "BLOCKED", "BLOCKED_TOOL_UNAVAILABLE",
                            "the adapter is not loaded on this PC")
                return self._load(c, execution_id)
            self._event(c, execution_id, self.tenant, seq + 1, "RUNNING")
            files = []
            with as_module(c, "peep_wp2"):
                for i in info.inputs:
                    content, sha, _ = wp2_evidence.read_artifact(c, UUID(i["artifact_id"]))
                    files.append(InputFile(i["name"], sha, content))
        job = Job(str(execution_id), info.operation, info.tool_version or "", tuple(files),
                  info.parameters)
        work = tempfile.mkdtemp(prefix="peep-tool-")
        try:
            res = ad.execute(job, work)
            if not isinstance(res, ExecResult):
                raise AdapterError("the adapter did not return an ExecResult")
            outputs = []
            uploads = UploadServiceImpl(self.conn, self.tenant)
            failed = None
            for f in res.files:
                try:                    # key: a hash of the name, so any name length fits 200 chars (PR-S6-INTEG-005)
                    up, _ = uploads.upload(ctx, f.operation, f.name, f.content, output_key(execution_id, f.name))
                    outputs.append({"name": f.name, "upload_id": str(up.id), "artifact_id": str(up.artifact_id),
                                    "sha256": up.sha256})
                except PortError as e:
                    failed = (e.code, f"output {str(f.name)[:200]}: {e.message}")
                    break
            licence = res.licence_status if res.licence_status in ("UNKNOWN", "NOT_REQUIRED", "LICENSED",
                                                                   "UNLICENSED") else "UNKNOWN"
            outcome = ("FAILED", failed[0], failed[1], licence, None) if failed else \
                ("COMPLETED", None, None, licence, outputs)
        except AdapterError as e:
            outcome = ("FAILED", e.code if e.code in ("ADAPTER_CAPABILITY_MISSING", "TOOL_EXECUTION_FAILED")
                       else "TOOL_EXECUTION_FAILED", str(e), None, None)
        except Exception as e:  # noqa: BLE001 — an adapter crash fails the execution, it never stays RUNNING
            outcome = ("FAILED", "TOOL_EXECUTION_FAILED", f"{type(e).__name__}: {str(e)[:500]}", None, None)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            self._lock(c, execution_id)
            last = self._load(c, execution_id).events[-1]
            if last.state == "CANCELLED":                      # cancelled while running: the cancel stands
                return self._load(c, execution_id)
            seq = last.seq
            state, code, reason, licence, outputs = outcome
            self._event(c, execution_id, self.tenant, seq + 1, state, code, reason, licence, outputs)
            if licence and info.tool_id:
                ToolRegistryImpl(self.conn, self.tenant).observe_licence(c, info.tool_id, licence)
            return self._load(c, execution_id)

    def cancel(self, ctx: CallContext, execution_id: UUID) -> ExecutionInfo:
        with unit_of_work(self.conn, ROLE, self.tenant) as c:
            if not self._lock(c, execution_id):
                raise PortError("RESOURCE_NOT_FOUND", f"tool execution {execution_id} not found")
            info = self._load(c, execution_id)
            if info.state in TERMINAL:
                raise PortError("TOOL_EXECUTION_STATE_INVALID", f"execution {execution_id} is {info.state}")
            self._event(c, execution_id, self.tenant, info.events[-1].seq + 1, "CANCELLED")
            return self._load(c, execution_id)
