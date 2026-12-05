"""MOD-14 revision lifecycle, copy, freeze and lockfile verification (S1 §4.6, §4.9, §6.3, §7.2 I-1) — task CL-11e.

WP2 owns ``wp2.design_revision``, the lockfile tables, ``wp2.freeze_evaluation``/``freeze_check`` and
``wp2.revision_transition``. The copy writes other modules' tables only after switching to the owning module role in
the same transaction (S1 §6.3 "in one SERIALIZABLE transaction"; S1 §7.2 module write boundaries). Checks that belong
to WP4A (structural validation, instantiated hashes, re-instantiation) are called as WP4A functions under the WP4A role.

Requirement IDs refer to tasks/CL-11e/TASK_PACKET.md.
"""

from __future__ import annotations

import json
import uuid
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from peep.db.session import unit_of_work
from peep.revision import content as content_mod
from peep.revision import lockfile
from peep.revision.audit import record_rejected_frozen_write  # noqa: F401  (re-exported, TR-5)
from peep.revision.ports import (
    FreezeClass,
    FreezeEvaluation,
    PreconditionResult,
    RevisionState,
    VerificationReport,
)
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import DesignRevisionId, VariantId

ASSESSMENT_BASIS = "no WP5 evaluation in S1 (Rev 1.1 §6.2; S1 §4.9)"
JSONB_OID = 3802

#: Tables copied by create_draft(parent=…), in insert order, with the owning role (S1 §6.3 step 3).
#: ``order`` keeps immediate foreign keys satisfied (parents before children).
COPY_PLAN: tuple[tuple[str, str, str], ...] = (
    ("wp4a.design_object", "peep_wp4a", "length(path), path"),
    ("wp4a.port_instance", "peep_wp4a", "path"),
    ("wp4a.port_instance_terminal", "peep_wp4a", "port_instance_id, member_role"),
    ("wp4a.net_instance", "peep_wp4a", "net_path"),
    ("wp4a.net_membership", "peep_wp4a", "design_object_id, terminal_def_id, terminal_index"),
    ("wp4a.net_alias", "peep_wp4a", "alias_path"),
    ("wp4a.port_binding", "peep_wp4a", "id"),
    ("wp4a.port_binding_endpoint", "peep_wp4a", "port_instance_id"),
    ("wp4a.terminal_nc_declaration", "peep_wp4a", "id"),
    ("wp4a.structure_finding", "peep_wp4a", "id"),
    ("wp4a.structure_operation", "peep_wp4a", "idempotency_key"),
    ("wp2.lockfile_package_pin", "peep_wp2", "package_version_id"),
    ("wp2.lockfile_topology_pin", "peep_wp2", "stage_path"),
    ("wp3.operating_envelope", "peep_wp3", "key"),
    ("wp3.operating_context", "peep_wp3", "key"),
    ("wp3.parameter_instance", "peep_wp3", "id"),
)
#: Registry-less content tables with their own ``id`` primary key: new ids in the copy (envelopes are registered since
#: CX-CL-11d-D-001, so their ids come from the registry).
OWN_ID_TABLES = ("wp4a.structure_finding",)
ROLE_OF_WP = {"WP2": "peep_wp2", "WP3": "peep_wp3", "WP4A": "peep_wp4a", "WP5": "peep_wp5"}


@contextmanager
def _as(c, role: str, back: str = "peep_wp2"):
    """Switch to another module's role inside the open transaction, then switch back (unless the transaction failed)."""
    c.execute(f'SET LOCAL ROLE "{role}"')
    try:
        yield c
    finally:
        if c.info.transaction_status != psycopg.pq.TransactionStatus.INERROR:
            c.execute(f'SET LOCAL ROLE "{back}"')


class RevisionServiceImpl:
    """Implements ``peep.revision.ports.RevisionService`` for one session (connection + tenant)."""

    def __init__(self, conn: psycopg.Connection, tenant_id: UUID):
        self.conn = conn
        self.tenant = tenant_id

    def _uow(self):
        return unit_of_work(self.conn, "peep_wp2", self.tenant)

    # ------------------------------------------------------------------ helpers
    def _audit(self, c, ctx: CallContext, action: str, revision: UUID, before: str | None = None,
               after: str | None = None) -> None:
        c.execute("INSERT INTO platform.audit_event (tenant_id, actor_id, actor_kind, action, object_kind, object_id, "
                  "before_hash, after_hash, correlation_id, chain_seq, row_hash) VALUES (%s,%s,%s,%s,'DESIGN_REVISION',%s,%s,%s,%s,0,'')",
                  (self.tenant, ctx.actor.id, ctx.actor.kind.value, action, revision, before, after, ctx.correlation_id))

    @staticmethod
    def _lock(c, revision: UUID, mode: str = "UPDATE") -> tuple:
        row = c.execute(f"SELECT state, created_by, variant_id, lockfile_hash, content_hash, freeze_class "
                        f"FROM wp2.design_revision WHERE id = %s FOR {mode}", (revision,)).fetchone()
        if not row:
            raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
        return row

    def _transition(self, c, ctx: CallContext, revision: UUID, frm: str, to: str, note: str | None = None) -> None:
        c.execute("INSERT INTO wp2.revision_transition (tenant_id, id, design_revision_id, from_state, to_state, note, actor_id) "
                  "VALUES (%s,%s,%s,%s,%s,%s,%s)", (self.tenant, uuid.uuid4(), revision, frm, to, note, ctx.actor.id))

    @staticmethod
    def _gc06(ctx: CallContext, author: UUID, freeze_class: FreezeClass | None) -> None:
        """GC-06 (APPROVED): the author alone submits and freezes a WORKING revision; a RELEASE freeze needs an approver
        who is not the author (CX-CL-11e-D-002). ``freeze_class`` None means submit."""
        if freeze_class == FreezeClass.RELEASE:
            if author == ctx.actor.id:
                raise PortError("APPROVAL_POLICY_VIOLATION", "a RELEASE freeze needs an approver other than the author (GC-06)")
        elif author != ctx.actor.id:
            what = "submits" if freeze_class is None else "freezes a WORKING revision"
            raise PortError("APPROVAL_POLICY_VIOLATION", f"only the author {what} (GC-06)")

    @staticmethod
    def _expect(state: str, allowed: str, op: str) -> None:
        if state != allowed:
            raise PortError("ILLEGAL_TRANSITION", f"{op} needs a {allowed} revision (state {state})")

    # ------------------------------------------------------------------ R-01 create_draft and R-06 copy
    def create_draft(self, ctx: CallContext, variant: VariantId, parent: DesignRevisionId | None = None) -> DesignRevisionId:
        ctx = ctx.with_budget(60)
        ctx.check("create_draft")
        rid = uuid.uuid4()
        if parent is None:
            with self._uow() as c:
                c.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s)",
                          (self.tenant, rid, variant, ctx.actor.id))
                self._audit(c, ctx, "CREATE_DRAFT", rid)
            return DesignRevisionId(rid)
        old_iso = self.conn.isolation_level
        self.conn.isolation_level = psycopg.IsolationLevel.SERIALIZABLE        # S1 §6.3: one SERIALIZABLE transaction
        try:
            with self._uow() as c:
                state = self._lock(c, parent, "SHARE")[0]
                if state not in ("FROZEN", "SUPERSEDED"):
                    raise PortError("ILLEGAL_TRANSITION", f"a draft copies a FROZEN or SUPERSEDED parent (state {state})")
                c.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, parent_revision_id, created_by) "
                          "VALUES (%s,%s,%s,%s,%s)", (self.tenant, rid, variant, parent, ctx.actor.id))
                self._copy(c, ctx, parent, rid)
                self._audit(c, ctx, "CREATE_DRAFT", rid)
        finally:
            self.conn.isolation_level = old_iso
        return DesignRevisionId(rid)

    def _copy(self, c, ctx: CallContext, source: UUID, target: UUID) -> None:
        """S1 §6.3 steps 2–5: id map, registry rows, subtype and registry-less rows, verification."""
        blocked = c.execute("SELECT count(*) FILTER (WHERE derivation_run_id IS NOT NULL), "
                            "count(*) FILTER (WHERE adopted_from IS NOT NULL) FROM wp3.parameter_instance "
                            "WHERE design_revision_id = %s", (source,)).fetchone()
        if blocked[0]:
            raise PortError("COPY_VERIFICATION_FAILED", f"{blocked[0]} DERIVED value(s) point to a run of the parent; "
                            "how to copy them is open (S1 Q-18)")
        if blocked[1]:
            raise PortError("COPY_VERIFICATION_FAILED", f"{blocked[1]} adopted value(s) reference a proposal, a RECORD row "
                            "that a copy does not carry (S1 §6.3 step 4); open item N-81")
        entities = c.execute(
            "SELECT e.id, e.kind, k.owner_wp FROM platform.entity e JOIN platform.entity_kind k ON k.kind = e.kind "
            "WHERE e.design_revision_id = %s AND k.mutability_class = 'CONTENT' ORDER BY e.id", (source,)).fetchall()
        old_ids = [e[0] for e in entities]
        for table in OWN_ID_TABLES:
            old_ids += [r[0] for r in c.execute(f"SELECT id FROM {table} WHERE design_revision_id = %s", (source,)).fetchall()]
        # Order-preserving map: the i-th smallest old id gets the i-th smallest new id, so ordering constraints between
        # ids (port_binding CHECK port_a_id < port_b_id) hold in the copy without rewriting rows (N-83).
        id_map: dict[UUID, UUID] = dict(zip(sorted(old_ids), sorted(uuid.uuid4() for _ in old_ids), strict=True))
        id_map[source] = target

        by_owner: dict[str, list[tuple[UUID, str]]] = {}
        for eid, kind, owner in entities:
            by_owner.setdefault(owner, []).append((eid, kind))
        for owner, rows in sorted(by_owner.items()):
            with _as(c, ROLE_OF_WP[owner]):
                for eid, kind in rows:
                    c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                              "design_revision_id) VALUES (%s,%s,%s,true,'CONTENT',%s)", (self.tenant, id_map[eid], kind, target))
        ctx.check("create_draft")
        for table, role, order in COPY_PLAN:
            with _as(c, role):
                self._copy_table(c, table, order, source, target, id_map)
        ctx.check("create_draft")
        self._verify_copy(c, source, target)

    @staticmethod
    def _copy_table(c, table: str, order: str, source: UUID, target: UUID, id_map: dict[UUID, UUID]) -> None:
        cur = c.execute(f"SELECT * FROM {table} WHERE design_revision_id = %s ORDER BY {order}", (source,))
        cols = [d.name for d in cur.description]
        jsonb = {d.name for d in cur.description if d.type_code == JSONB_OID}
        rows = cur.fetchall()
        if not rows:
            return
        sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})"
        for row in rows:
            vals = []
            for name, v in zip(cols, row, strict=True):
                if isinstance(v, UUID) and name != "tenant_id":
                    v = id_map.get(v, v)                 # revision-scoped references remap; knowledge references stay
                if table == "wp4a.structure_operation" and name == "result":
                    v = {**v, "revision": str(target)}
                if name in jsonb and v is not None:
                    v = Jsonb(v)
                vals.append(v)
            c.execute(sql, vals)

    @staticmethod
    def _verify_copy(c, source: UUID, target: UUID) -> None:
        """Step 5: equal path sets, unchanged instantiated_structure_hash, and equal content by path or key."""
        from peep.design_model.structure import instantiated_hash

        with _as(c, "peep_wp4a"):
            for table, col in (("wp4a.design_object", "path"), ("wp4a.port_instance", "path"),
                               ("wp4a.net_instance", "net_path")):
                a, b = ({r[0] for r in c.execute(f"SELECT {col} FROM {table} WHERE design_revision_id = %s", (r,)).fetchall()}
                        for r in (source, target))
                if a != b:
                    raise PortError("COPY_VERIFICATION_FAILED", f"{table} paths differ: {sorted(a ^ b)[:5]}")
            stages = [r[0] for r in c.execute("SELECT stage_path FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s "
                                              "ORDER BY stage_path", (source,)).fetchall()]
            for st in stages:
                hs, ht = instantiated_hash(c, source, st), instantiated_hash(c, target, st)
                if hs != ht:
                    raise PortError("COPY_VERIFICATION_FAILED", f"instantiated_structure_hash of {st} changed in the copy")
        if content_mod.serialise(c, source) != content_mod.serialise(c, target):
            raise PortError("COPY_VERIFICATION_FAILED", "the copy's content by path or key differs from the parent's")

    # ------------------------------------------------------------------ R-02 lifecycle transitions
    def submit(self, ctx: CallContext, revision: DesignRevisionId) -> RevisionState:
        """DRAFT → IN_REVIEW. The lockfile header is generated first, while the revision is still DRAFT (N-75)."""
        ctx.with_budget(10).check("submit")
        with self._uow() as c:
            state, author = self._lock(c, revision)[:2]
            self._expect(state, "DRAFT", "submit")
            self._gc06(ctx, author, None)
            doc = lockfile.write_header(c, self.tenant, revision)
            self._transition(c, ctx, revision, "DRAFT", "IN_REVIEW")
            c.execute("UPDATE wp2.design_revision SET state = 'IN_REVIEW' WHERE id = %s", (revision,))
            self._audit(c, ctx, "SUBMIT", revision, after=doc["header"]["lockfile_hash"])
        return RevisionState.IN_REVIEW

    def return_to_draft(self, ctx: CallContext, revision: DesignRevisionId, comments: str) -> RevisionState:
        """IN_REVIEW → DRAFT. The header is removed: the next submit regenerates it (N-75)."""
        ctx.with_budget(10).check("return_to_draft")
        with self._uow() as c:
            self._expect(self._lock(c, revision)[0], "IN_REVIEW", "return_to_draft")
            self._transition(c, ctx, revision, "IN_REVIEW", "DRAFT", comments)
            c.execute("UPDATE wp2.design_revision SET state = 'DRAFT' WHERE id = %s", (revision,))
            c.execute("DELETE FROM wp2.lockfile WHERE design_revision_id = %s", (revision,))
            self._audit(c, ctx, "RETURN", revision)
        return RevisionState.DRAFT

    def reject(self, ctx: CallContext, revision: DesignRevisionId, reason: str) -> RevisionState:
        ctx.with_budget(10).check("reject")
        with self._uow() as c:
            self._expect(self._lock(c, revision)[0], "IN_REVIEW", "reject")
            self._transition(c, ctx, revision, "IN_REVIEW", "REJECTED", reason)    # before the state change (N-77)
            c.execute("UPDATE wp2.design_revision SET state = 'REJECTED', rejected_at = now() WHERE id = %s", (revision,))
            self._audit(c, ctx, "REJECT", revision)
        return RevisionState.REJECTED

    # ------------------------------------------------------------------ R-05 freeze
    def request_freeze(self, ctx: CallContext, revision: DesignRevisionId, freeze_class: FreezeClass,
                       idempotency_key: str) -> FreezeEvaluation:
        ctx = ctx.with_budget(120)
        ctx.check("request_freeze")
        freeze_class = FreezeClass(freeze_class)
        refusal: PortError | None = None
        with self._uow() as c:
            # Lock first, then look up the key: a concurrent retry with the same key waits here and then finds the
            # stored evaluation instead of meeting a FROZEN revision (CX-CL-11e-D-003).
            state, author = self._lock(c, revision)[:2]
            prior = c.execute("SELECT id, freeze_class FROM wp2.freeze_evaluation WHERE design_revision_id = %s "
                              "AND idempotency_key = %s", (revision, idempotency_key)).fetchone()
            if prior:
                if prior[1] != freeze_class.value:
                    raise PortError("IDEMPOTENCY_KEY_REUSED", f"key {idempotency_key} was used for a {prior[1]} freeze")
                return self._stored_evaluation(c, prior[0])
            self._expect(state, "IN_REVIEW", "request_freeze")
            self._gc06(ctx, author, freeze_class)
            checks, lf_hash = self._evaluate(c, ctx, revision, freeze_class)
            passed = all(ch.passed for ch, blocking in checks if blocking)
            c_hash = content_mod.content_hash(c, revision, lf_hash) if passed and lf_hash else None
            eid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                      "VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)", (self.tenant, eid, revision))
            c.execute("INSERT INTO wp2.freeze_evaluation (tenant_id, id, design_revision_id, freeze_class, passed, actor_id, "
                      "idempotency_key, assessment, assessment_basis, content_hash, lockfile_hash) "
                      "VALUES (%s,%s,%s,%s,%s,%s,%s,'UNKNOWN',%s,%s,%s)",
                      (self.tenant, eid, revision, freeze_class.value, passed, ctx.actor.id, idempotency_key,
                       ASSESSMENT_BASIS, c_hash, lf_hash if passed else None))
            for ch, blocking in checks:
                c.execute("INSERT INTO wp2.freeze_check (tenant_id, design_revision_id, freeze_evaluation_id, precondition, "
                          "passed, blocking, findings) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                          (self.tenant, revision, eid, ch.precondition, ch.passed, blocking, Jsonb(list(ch.findings))))
            if passed:
                self._transition(c, ctx, revision, "IN_REVIEW", "FROZEN")
                c.execute("UPDATE wp2.design_revision SET state = 'FROZEN', freeze_class = %s, frozen_at = now(), "
                          "lockfile_hash = %s, content_hash = %s WHERE id = %s", (freeze_class.value, lf_hash, c_hash, revision))
                self._audit(c, ctx, f"FREEZE_{freeze_class.value}", revision, before=lf_hash, after=c_hash)
            else:
                self._audit(c, ctx, "FREEZE_REFUSED", revision)
                failed = [ch for ch, blocking in checks if blocking and not ch.passed]
                code = "STRUCTURE_HASH_MISMATCH" if any(ch.precondition == "P2" for ch in failed) else "FREEZE_POLICY_UNMET"
                refusal = PortError(code, "freeze refused: " + "; ".join(
                    f"{ch.precondition}: {', '.join(ch.findings[:3])}" for ch in failed),
                    details={"freeze_evaluation_id": str(eid), "failed": [ch.precondition for ch in failed]})
            result = self._stored_evaluation(c, eid)
        if refusal:                                    # the evaluation is stored either way (I-1); raise after commit
            raise refusal
        return result

    @staticmethod
    def _stored_evaluation(c, eid: UUID) -> FreezeEvaluation:
        ev = c.execute("SELECT design_revision_id, freeze_class, passed, content_hash, lockfile_hash FROM wp2.freeze_evaluation "
                       "WHERE id = %s", (eid,)).fetchone()
        rows = c.execute("SELECT precondition, passed, findings FROM wp2.freeze_check WHERE freeze_evaluation_id = %s "
                         "ORDER BY precondition", (eid,)).fetchall()
        pre = tuple(PreconditionResult(p, ok, tuple(f if isinstance(f, str) else json.dumps(f, sort_keys=True)
                                                    for f in findings)) for p, ok, findings in rows)
        return FreezeEvaluation(ev[0], FreezeClass(ev[1]), ev[2], pre, ev[3] and ev[3].strip(), ev[4] and ev[4].strip())

    def _evaluate(self, c, ctx: CallContext, revision: UUID, freeze_class: FreezeClass
                  ) -> tuple[list[tuple[PreconditionResult, bool]], str | None]:
        """S1 §4.9: P1–P5 blocking and P6 reported for WORKING; RELEASE adds P7–P9 (not defined in S1, N-78)."""
        p1, lf_hash = self._p1(c, revision)
        ctx.check("request_freeze")
        out = [(p1, True), (self._p2(c, revision), True)]
        sys_findings = self._fresh_sys_findings(c, revision)
        out.append((self._p3(c, revision, sys_findings), True))
        out.append((self._p4(c, revision), True))
        out.append((self._p5(c, revision), True))
        cv02 = [f"{f[0]} {f[2]}" for f in sys_findings if f[0] == "CV-02"]
        if freeze_class == FreezeClass.WORKING:
            out.append((PreconditionResult("P6", not cv02, tuple(cv02)), False))
        else:
            out.append((PreconditionResult("P6", not cv02, tuple(cv02)), True))
            for p in ("P7", "P8", "P9"):
                out.append((PreconditionResult(p, False, (f"{p} is not defined in S1 (RELEASE freeze arrives with S3+; N-78)",)),
                            True))
        return out, lf_hash

    def _p1(self, c, revision: UUID) -> tuple[PreconditionResult, str | None]:
        from peep.design_model.structure import instantiated_hash

        f: list[str] = []
        doc = lockfile.stored_document(c, revision)
        if doc is None:
            return PreconditionResult("P1", False, ("lockfile header missing (submit generates it)",)), None
        stored = doc["header"]["lockfile_hash"]
        if lockfile.lockfile_hash(doc["header"], {k: doc[k] for k in ("A", "B", "C", "D")}) != stored:
            f.append("lockfile_hash differs from a recomputation of the stored sections")
        if not doc["A"]:
            f.append("section A is empty")
        for pkg, ver, pin_h, pkg_h in c.execute(
                "SELECT p.package_id, p.version, l.content_hash, p.content_hash FROM wp2.lockfile_package_pin l "
                "JOIN wp2.package_version p ON p.id = l.package_version_id WHERE l.design_revision_id = %s", (revision,)).fetchall():
            if pin_h != pkg_h:
                f.append(f"A pin {pkg}@{ver} content_hash differs from the published package")
        for pkg, ver in c.execute(
                "WITH refs(id) AS (SELECT t.package_version_id FROM wp4a.design_object o JOIN wp4a.object_type t "
                "ON t.id = o.object_type_id WHERE o.design_revision_id = %(r)s UNION SELECT d.package_version_id "
                "FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
                "WHERE p.design_revision_id = %(r)s) SELECT p.package_id, p.version FROM refs JOIN wp2.package_version p "
                "ON p.id = refs.id WHERE NOT EXISTS (SELECT 1 FROM wp2.lockfile_package_pin l WHERE l.design_revision_id = %(r)s "
                "AND l.package_version_id = refs.id) ORDER BY 1, 2", {"r": revision}).fetchall():
            f.append(f"knowledge reference {pkg}@{ver} is not pinned in section A")
        stages = {r[0] for r in c.execute("SELECT path FROM wp4a.design_object WHERE design_revision_id = %s "
                                          "AND topology_revision_id IS NOT NULL", (revision,)).fetchall()}
        pinned = {b["stage_path"]: b for b in doc["B"]}
        for st in sorted(stages ^ set(pinned)):
            f.append(f"stage {st} {'has no B entry' if st in stages else 'in B is not instantiated'}")
        with _as(c, "peep_wp4a"):
            for st in sorted(stages & set(pinned)):
                if instantiated_hash(c, revision, st) != pinned[st]["instantiated_structure_hash"]:
                    f.append(f"B {st}: instantiated_structure_hash differs from the stored structure")
        # C per GC-01 (APPROVED): S1 has no analysis plan, so no binding is required and C is empty. D: no assignments.
        return PreconditionResult("P1", not f, tuple(f)), stored

    @staticmethod
    def _p2(c, revision: UUID) -> PreconditionResult:
        from peep.knowledge.loader import _required_contents, package_hashes

        f: list[str] = []
        pins = c.execute(
            "SELECT t.stage_path, t.structure_hash, r.structure_hash, r.state, d.key, v.variant_key, p.content "
            "FROM wp2.lockfile_topology_pin t JOIN wp4a.topology_revision r ON r.id = t.topology_revision_id "
            "JOIN wp4a.topology_variant v ON v.id = r.variant_id JOIN wp4a.topology_definition d ON d.id = v.definition_id "
            "JOIN wp2.package_version p ON p.id = t.package_version_id WHERE t.design_revision_id = %s ORDER BY t.stage_path",
            (revision,)).fetchall()
        if not pins:
            f.append("no instantiated stage pins a topology revision")
        for st, pin_h, rev_h, state, key, variant, pkg in pins:
            if state != "PUBLISHED":
                f.append(f"{st}: topology revision is {state}, not PUBLISHED")
            if pin_h != rev_h:
                f.append(f"{st}: pinned structure_hash differs from the topology revision's")
            required, _ = _required_contents(c, pkg)
            tops = package_hashes(pkg, required)[2]
            if tops.get((key, variant), (None,))[0] != rev_h.strip():
                f.append(f"{st}: structure_hash differs from a recomputation of the published package")
        return PreconditionResult("P2", not f, tuple(f))

    @staticmethod
    def _fresh_sys_findings(c, revision: UUID) -> list[tuple[str, str, str | None, str]]:
        from peep.design_model.validation import run_checks

        with _as(c, "peep_wp4a"):
            return sorted((x.code, x.severity, x.element_path, x.message) for x in run_checks(c, revision, "sys"))

    @staticmethod
    def _p3(c, revision: UUID, fresh: list[tuple]) -> PreconditionResult:
        """The system-scope structural validation report (all stages) is stored and current (N-76)."""
        stored = sorted(tuple(r) for r in c.execute(
            "SELECT code, severity, element_path, message FROM wp4a.structure_finding WHERE design_revision_id = %s "
            "AND run_scope = 'sys'", (revision,)).fetchall())
        if stored == fresh:
            return PreconditionResult("P3", True, tuple(f"{x[0]} {x[1]} {x[2]}" for x in stored))
        return PreconditionResult("P3", False, (("stored system validation report is missing or stale; run "
                                                f"validate_structure before submit ({len(stored)} stored, {len(fresh)} now)"),))

    @staticmethod
    def _p4(c, revision: UUID) -> PreconditionResult:
        f = []
        for path_id, dkey, status, form, enum_val, forms, enums in c.execute(
                "SELECT p.bindable_id, d.key, p.epistemic_status, p.value_form, p.enum_val, d.value_forms, d.enum_values "
                "FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d ON d.id = p.definition_version_id "
                "WHERE p.design_revision_id = %s AND p.configurability = 'SELECTABLE' AND p.lock_stage <> 'NONE' "
                "ORDER BY d.key", (revision,)).fetchall():
            if status == "UNKNOWN":
                f.append(f"{dkey} on {path_id}: SELECTABLE option is UNKNOWN")
            elif form not in (forms or []):
                f.append(f"{dkey} on {path_id}: value form {form} not permitted")
            elif form == "ENUM" and enum_val not in (enums or []):
                f.append(f"{dkey} on {path_id}: {enum_val!r} is not a permitted value")
        return PreconditionResult("P4", not f, tuple(f))

    @staticmethod
    def _p5(c, revision: UUID) -> PreconditionResult:
        """The list of ASSUMED and UNKNOWN instances and open findings is generated and stored (in this check's row)."""
        items = [f"{st} {dkey} @ {ctx_key}" for st, dkey, ctx_key in c.execute(
            "SELECT p.epistemic_status, d.key, oc.key FROM wp3.parameter_instance p JOIN wp3.parameter_definition_version d "
            "ON d.id = p.definition_version_id JOIN wp3.operating_context oc ON oc.id = p.context_id "
            "WHERE p.design_revision_id = %s AND p.epistemic_status IN ('ASSUMED','UNKNOWN') ORDER BY 1, 2, 3",
            (revision,)).fetchall()]
        items += [f"finding {code} {sev} {path or ''} [{scope}]" for scope, code, sev, path in c.execute(
            "SELECT run_scope, code, severity, element_path FROM wp4a.structure_finding WHERE design_revision_id = %s "
            "AND severity IN ('ERROR','WARNING') ORDER BY 1, 2, 4", (revision,)).fetchall()]
        return PreconditionResult("P5", True, tuple(items))

    # ------------------------------------------------------------------ R-07 lockfile read and R-08 verification
    def get_lockfile(self, ctx: CallContext, revision: DesignRevisionId) -> dict[str, Any]:
        ctx.with_budget(5).check("get_lockfile")
        with self._uow() as c:
            doc = lockfile.stored_document(c, revision)
        if doc is None:
            raise PortError("PATH_NOT_FOUND", f"revision {revision} has no lockfile header")
        return doc

    def verify_lockfile(self, ctx: CallContext, revision: DesignRevisionId) -> VerificationReport:
        """Recompute every hash; re-instantiate the structure in a rolled-back scratch revision (Rev 1.1 §7.2, T1-35)."""
        ctx = ctx.with_budget(120)
        ctx.check("verify_lockfile")
        mism: list[str] = []
        with self._uow() as c:
            row = c.execute("SELECT lockfile_hash, state FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone()
            if not row:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            doc = lockfile.stored_document(c, revision)
            if doc is None:
                raise PortError("LOCKFILE_INTEGRITY_FAILURE", f"revision {revision} has no lockfile header")
            recomputed = lockfile.lockfile_hash(doc["header"], {k: doc[k] for k in ("A", "B", "C", "D")})
            lf_ok = recomputed == doc["header"]["lockfile_hash"] and (row[0] is None or row[0].strip() == recomputed)
            if not lf_ok:
                mism.append("lockfile_hash differs from a recomputation")
            pkg_ok = True
            from peep.knowledge.loader import _required_contents, package_hashes
            for pkg_id, ver, pin_h, content in c.execute(
                    "SELECT p.package_id, p.version, l.content_hash, p.content FROM wp2.lockfile_package_pin l "
                    "JOIN wp2.package_version p ON p.id = l.package_version_id WHERE l.design_revision_id = %s ORDER BY 1, 2",
                    (revision,)).fetchall():
                required, _ = _required_contents(c, content)
                if package_hashes(content, required)[0] != pin_h.strip():
                    pkg_ok = False
                    mism.append(f"package {pkg_id}@{ver}: content_hash differs from a recomputation")
            p2 = self._p2(c, revision)
            if doc["B"] and not p2.passed:
                mism.extend(p2.findings)
            ctx.check("verify_lockfile")
        replay = self._replay_hashes(ctx, revision)
        if "__error__" in replay:
            mism.append(f"re-instantiation failed: {replay['__error__']}")
        struct_ok = (not doc["B"] or p2.passed)
        for b in doc["B"]:
            got = replay.get(b["stage_path"])
            if got != b["instantiated_structure_hash"]:
                struct_ok = False
                mism.append(f"{b['stage_path']}: re-instantiation gives instantiated_structure_hash {got}")
        return VerificationReport(revision, lf_ok, pkg_ok, struct_ok, tuple(mism))

    def _replay_hashes(self, ctx: CallContext, revision: UUID) -> dict[str, str | None]:
        """Re-instantiate every stage and re-apply every binding in a scratch revision, then roll everything back.

        Bindings are replayed in the order of their smaller port path (N-80).
        """
        from peep.design_model.structure import StructureServiceImpl, instantiated_hash
        from peep.shared.ids import EntityKind, EntityRef

        conn = self.conn
        with unit_of_work(conn, "peep_wp2", self.tenant) as c:
            sys_row = c.execute(
                "SELECT t.key, p.package_id || '@' || p.version FROM wp4a.design_object o JOIN wp4a.object_type t "
                "ON t.id = o.object_type_id JOIN wp2.package_version p ON p.id = t.package_version_id "
                "WHERE o.design_revision_id = %s AND o.path = 'sys'", (revision,)).fetchone()
            stages = c.execute(
                "SELECT o.path, d.key || '/' || v.variant_key || '@' || r.semver, o.configuration FROM wp4a.design_object o "
                "JOIN wp4a.topology_revision r ON r.id = o.topology_revision_id JOIN wp4a.topology_variant v ON v.id = r.variant_id "
                "JOIN wp4a.topology_definition d ON d.id = v.definition_id WHERE o.design_revision_id = %s ORDER BY o.path",
                (revision,)).fetchall()
            pairs = sorted(tuple(sorted((a, b))) for a, b in c.execute(
                "SELECT pa.path, pb.path FROM wp4a.port_binding x JOIN wp4a.port_instance pa ON pa.id = x.port_a_id "
                "JOIN wp4a.port_instance pb ON pb.id = x.port_b_id WHERE x.design_revision_id = %s", (revision,)).fetchall())
            product = c.execute("SELECT v.product_id FROM wp2.design_revision r JOIN ws.product_variant v "
                                "ON v.variant_id = r.variant_id WHERE r.id = %s", (revision,)).fetchone()[0]
        if not sys_row:
            return {}
        out: dict[str, str | None] = {}
        with conn.transaction(force_rollback=True):            # nothing of the replay survives (R-08)
            conn.execute("SELECT set_config('peep.tenant_id', %s, true)", (str(self.tenant),))
            scratch_var, scratch_rev = uuid.uuid4(), uuid.uuid4()
            conn.execute('SET LOCAL ROLE "peep_ws"')
            conn.execute("INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code) VALUES (%s,%s,%s,%s)",
                         (self.tenant, scratch_var, product, f"VERIFY-{scratch_var.hex[:12].upper()}"))
            conn.execute('SET LOCAL ROLE "peep_wp2"')
            conn.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s)",
                         (self.tenant, scratch_rev, scratch_var, ctx.actor.id))
            svc = StructureServiceImpl(conn, self.tenant, scratch=True)
            try:
                svc.create_system_root(ctx, scratch_rev, sys_row[0], sys_row[1])
                for path, topo, cfg in stages:
                    svc.instantiate(ctx, scratch_rev, path, topo, cfg, f"verify:{path}")
                for a, b in pairs:
                    ra, rb = svc.resolve_path(ctx, scratch_rev, a), svc.resolve_path(ctx, scratch_rev, b)
                    svc.bind_ports(ctx, scratch_rev, EntityRef(ra.id, EntityKind.PORT_INSTANCE, scratch_rev),
                                   EntityRef(rb.id, EntityKind.PORT_INSTANCE, scratch_rev))
                conn.execute('SET LOCAL ROLE "peep_wp4a"')
                for path, _, _ in stages:
                    out[path] = instantiated_hash(conn, scratch_rev, path)
            except PortError as e:
                for path, _, _ in stages:
                    out.setdefault(path, None)
                out["__error__"] = f"{e.code}: {e}"
        return out

