"""MOD-14 revision lifecycle, copy, freeze and lockfile verification (S1 §4.6, §4.9, §6.3, §7.2 I-1) — task CL-11e.

WP2 owns ``wp2.design_revision``, the lockfile tables, ``wp2.freeze_evaluation``/``freeze_check`` and
``wp2.revision_transition``. Everything about WP3 and WP4A data goes through those modules' ports
(``peep.parameters.revision_port``, ``peep.design_model.revision_port``, the structure service), called inside WP2's
transaction under the owner's role (S1 §6.3 "in one SERIALIZABLE transaction"; module rule of CLAUDE.md; PR-S1-004).

Requirement IDs refer to tasks/CL-11e/TASK_PACKET.md and tasks/S1/DECISIONS.md.
"""

from __future__ import annotations

import dataclasses
import json
import random
import time
import uuid
from typing import Any
from uuid import UUID

import psycopg
from psycopg.pq import TransactionStatus
from psycopg.types.json import Jsonb

from peep.analysis import revision_port as wp5_port
from peep.analysis import runs as wp5_runs
from peep.bom import revision_port as bom_port
from peep.db.copying import copy_registry, copy_table
from peep.db.session import as_module, unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.knowledge.shipped import is_fixture
from peep.parameters import revision_port as wp3_port
from peep.revision import content as content_mod
from peep.revision import evidence as wp2_evidence
from peep.revision import lockfile
from peep.revision import milestones as milestones_mod
from peep.revision.audit import record_rejected_frozen_write  # noqa: F401  (re-exported, TR-5)
from peep.revision.ports import (
    FreezeClass,
    FreezeEvaluation,
    PinnedPackage,
    PreconditionResult,
    ReplayReport,
    RevisionInfo,
    RevisionState,
    VerificationReport,
)
from peep.revision.state_port import claim_edit
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import DesignRevisionId, VariantId

ASSESSMENT_BASIS = "no WP5 evaluation in S1 (Rev 1.1 §6.2; S1 §4.9)"
#: run assessment -> freeze assessment (S1 §4.9 values), only for a current run (S2-RUN-b, S2RB-N-09)
_FREEZE_ASSESSMENT = {"FEASIBLE": "PASS", "INFEASIBLE": "FAIL", "INCOMPLETE": "UNKNOWN"}


def _freeze_assessment(run) -> tuple[str, str]:
    """(assessment, basis) of a freeze evaluation from the revision's latest calculation run."""
    if run is None:
        return "UNKNOWN", "no calculation run for this revision (S2-RUN-b)"
    if not run.current:
        return "UNKNOWN", (f"latest run {run.id} is stale (inputs or plan changed since the run, or a result of it is "
                           "stale: S4-FIX, OI-152)")
    if run.assessment is None:
        return "UNKNOWN", f"latest run {run.id} {run.status} without an assessment"
    basis = f"run {run.id} assessment {run.assessment} (current)"
    rules = (run.coverage or {}).get("unevaluated_hard_rules") or []
    if rules:                                    # PR-S2ST-002: the freeze result says what the verdict covers
        basis += "; covers allocated rules only, not evaluated: " + ", ".join(rules)
    return _FREEZE_ASSESSMENT[run.assessment], basis

#: WP2's own revision-scoped content tables copied by create_draft(parent=…) (S1 §6.3); WP3 and WP4A copy theirs.
WP2_COPY_TABLES: tuple[tuple[str, str], ...] = (
    ("wp2.lockfile_package_pin", "package_version_id"),
    ("wp2.lockfile_topology_pin", "stage_path"),
    ("wp2.lockfile_component_pin", "assignment_path"),      # section D (S3-COMP)
)
COPY_ATTEMPTS = 6
COPY_BACKOFF_S = 0.05


def _copy_backoff(attempt: int) -> None:
    """Wait before the next try of the SERIALIZABLE child-draft copy (PH-05-STAGE-R2-FIX1 N-01, owner 2026-12-18: fix
    the copy that gave up while other writes of the same tenant updated its audit chain head). Exponential with jitter
    (0.5-1.5 x 50 ms x 2^attempt), so concurrent writers do not collide again in step; at most about 2.3 s in all."""
    time.sleep(COPY_BACKOFF_S * (2 ** attempt) * random.uniform(0.5, 1.5))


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
    def _note(text: str | None, op: str, field: str) -> None:
        if not text or not text.strip():                          # PR-S1-013: a catalogued code, not a raw CHECK error
            raise PortError("TRANSITION_NOTE_REQUIRED", f"{op} needs a non-blank {field}")

    @staticmethod
    def _expect(state: str, allowed: str, op: str) -> None:
        if state != allowed:
            raise PortError("ILLEGAL_TRANSITION", f"{op} needs a {allowed} revision (state {state})")

    # ------------------------------------------------------------------ reads (NEW N-111, N-112; UI-01a)
    _INFO = ("SELECT r.id, r.variant_id, r.parent_revision_id, r.state, r.freeze_class, r.version, r.created_at, "
             "r.created_by, r.frozen_at, r.rejected_at, r.content_hash, r.lockfile_hash FROM wp2.design_revision r ")

    def _info(self, c, row: tuple) -> RevisionInfo:
        pins = c.execute("SELECT p.package_id, p.version, coalesce(p.content->>'label', '') FROM wp2.lockfile_package_pin l "
                         "JOIN wp2.package_version p ON p.id = l.package_version_id WHERE l.design_revision_id = %s "
                         "ORDER BY p.package_id, p.version", (row[0],)).fetchall()
        packages = tuple(PinnedPackage(x[0], x[1], x[2], is_fixture(x[2])) for x in pins)
        return RevisionInfo(DesignRevisionId(row[0]), VariantId(row[1]), DesignRevisionId(row[2]) if row[2] else None,
                            RevisionState(row[3]), FreezeClass(row[4]) if row[4] else None, row[5], row[6], row[7], row[8],
                            row[9], row[10].strip() if row[10] else None, row[11].strip() if row[11] else None, packages,
                            any(x.fixture for x in packages))

    def get_revision(self, ctx: CallContext, revision: DesignRevisionId) -> RevisionInfo:
        """One revision with its state, edit-check version, pinned packages and FIXTURE flag (N-112, N-116).

        Timeout: 5 s. Errors: REVISION_NOT_FOUND (also for another tenant's revision: row-level security).
        """
        ctx.with_budget(5).check("get_revision")
        with self._uow() as c:
            row = c.execute(self._INFO + "WHERE r.id = %s", (revision,)).fetchone()
            if not row:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            return self._info(c, row)

    def list_revisions(self, ctx: CallContext, variant: VariantId) -> list[RevisionInfo]:
        """The variant's revisions, newest first by creation time, ties by id (N-111). An unknown variant gives an empty
        list here; the API checks the variant through the workspace port first. Timeout: 5 s."""
        ctx.with_budget(5).check("list_revisions")
        with self._uow() as c:
            rows = c.execute(self._INFO + "WHERE r.variant_id = %s ORDER BY r.created_at DESC, r.id", (variant,)).fetchall()
            return [self._info(c, r) for r in rows]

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
            for attempt in range(COPY_ATTEMPTS):                              # PR-S1-013: retry serialization conflicts
                try:
                    with self._uow() as c:
                        state = self._lock(c, parent, "SHARE")[0]
                        if state not in ("FROZEN", "SUPERSEDED"):
                            raise PortError("ILLEGAL_TRANSITION",
                                            f"a draft copies a FROZEN or SUPERSEDED parent (state {state})")
                        c.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, parent_revision_id, created_by) "
                                  "VALUES (%s,%s,%s,%s,%s)", (self.tenant, rid, variant, parent, ctx.actor.id))
                        self._copy(c, ctx, parent, rid)
                        self._audit(c, ctx, "CREATE_DRAFT", rid)
                    break
                except psycopg.errors.SerializationFailure as e:
                    if attempt == COPY_ATTEMPTS - 1:
                        raise PortError("REVISION_CONFLICT", "the copy met concurrent changes and was rolled back") from e
                    _copy_backoff(attempt)
        finally:
            self.conn.isolation_level = old_iso
        return DesignRevisionId(rid)

    def _copy(self, c, ctx: CallContext, source: UUID, target: UUID) -> None:
        """S1 §6.3 steps 2–5 through the owners' ports (PR-S1-004): id map, registry rows, rows, verification."""
        with as_module(c, "peep_wp3"):
            derived, adopted = wp3_port.blocked_copy_counts(c, source)
        if derived:
            raise PortError("COPY_VERIFICATION_FAILED", f"{derived} DERIVED value(s) point to a run of the parent; "
                            "how to copy them is open (S1 Q-18)")
        if adopted:
            raise PortError("COPY_VERIFICATION_FAILED", f"{adopted} adopted value(s) reference a proposal, a RECORD row "
                            "that a copy does not carry (S1 §6.3 step 4; owner decision N-81: refused in S1)")
        old_ids = [r[0] for r in c.execute(
            "SELECT e.id FROM platform.entity e JOIN platform.entity_kind k ON k.kind = e.kind "
            "WHERE e.design_revision_id = %s AND k.mutability_class = 'CONTENT'", (source,)).fetchall()]
        with as_module(c, "peep_wp4a"):
            old_ids += wp4a_port.own_row_ids(c, source)
        from peep.schematic import revision_port as sch_port
        with as_module(c, "peep_sch"):                                # S6-SCH: MOD-09 rows with their own ids
            old_ids += sch_port.own_row_ids(c, source)
        with as_module(c, "peep_bom"):                              # S6-BOM: registry-less rows with their own ids
            old_ids += bom_port.own_row_ids(c, source)
        # Order-preserving map: the i-th smallest old id gets the i-th smallest new id, so ordering constraints between
        # ids (port_binding CHECK port_a_id < port_b_id) hold in the copy without rewriting rows (N-83).
        id_map: dict[UUID, UUID] = dict(zip(sorted(old_ids), sorted(uuid.uuid4() for _ in old_ids), strict=True))
        id_map[source] = target
        with as_module(c, "peep_wp4a"):
            wp4a_port.copy_rows(c, self.tenant, source, target, id_map)
        ctx.check("create_draft")
        for table, order in WP2_COPY_TABLES:                          # WP2's own tables: lockfile sections A, B and D
            copy_table(c, table, order, source, target, id_map)
        copy_registry(c, self.tenant, source, target, id_map, "WP2")  # WP2's CONTENT: requirements (S2-RUN-a)
        copy_table(c, "req.requirement", "id", source, target, id_map)
        with as_module(c, "peep_wp3"):
            wp3_port.copy_rows(c, self.tenant, source, target, id_map)
        with as_module(c, "peep_wp5"):                                # WP5's analysis plan (S2-METH)
            wp5_port.copy_rows(c, self.tenant, source, target, id_map)
        copy_table(c, "wp2.lockfile_method_pin", "binding_key", source, target, id_map)   # section C, after WP5's rows
        with as_module(c, "peep_sch"):                                # S6-SCH: electrical designs (I.11), after WP4A
            sch_port.copy_rows(c, self.tenant, source, target, id_map)
        with as_module(c, "peep_bom"):                                # S6-BOM (H.1): the BOM is content of the revision
            bom_port.copy_rows(c, self.tenant, source, target, id_map)
        # PH-05 (review FND-001 b; ADR-092 §2.2, §2.5): MOD-14's rows after every module's registry rows — SEooC
        # assumptions of use, work-product tags, authors (INHERITED), trace links with their suspect marks
        from peep.revision import trace, vmodel
        # A-32: a child that is no longer a SEooC keeps the parent's assumptions of use as records flagged for review
        seooc = c.execute("SELECT platform.revision_asil_level(%s,%s)", (self.tenant, target)).fetchone()[0] == "SEooC"
        copy_table(c, "wp2.assumption_of_use", "key", source, target, id_map,
                   rewrite=lambda col, v: (v or not seooc) if col == "flagged_for_review" else v)
        vmodel.copy_rows(c, source, target, id_map)
        trace.copy_rows(c, self.tenant, source, target, id_map)
        ctx.check("create_draft")
        self._verify_copy(c, source, target)

    @staticmethod
    def _verify_copy(c, source: UUID, target: UUID) -> None:
        """Step 5: equal path sets, unchanged instantiated_structure_hash, and equal content by path or key."""
        with as_module(c, "peep_wp4a"):
            ps, pt = wp4a_port.path_sets(c, source), wp4a_port.path_sets(c, target)
            for what in ps:
                if ps[what] != pt[what]:
                    raise PortError("COPY_VERIFICATION_FAILED", f"{what} paths differ: {sorted(ps[what] ^ pt[what])[:5]}")
            hs, ht = wp4a_port.instantiated_hashes(c, source), wp4a_port.instantiated_hashes(c, target)
        for st in sorted(set(hs) | set(ht)):
            if hs.get(st) != ht.get(st):
                raise PortError("COPY_VERIFICATION_FAILED", f"instantiated_structure_hash of {st} changed in the copy")
        if content_mod.serialise(c, source, copied_to=target) != content_mod.serialise(c, target):
            raise PortError("COPY_VERIFICATION_FAILED", "the copy's content by path or key differs from the parent's")

    # ------------------------------------------------------------------ R-02 lifecycle transitions
    def submit(self, ctx: CallContext, revision: DesignRevisionId) -> RevisionState:
        """DRAFT → IN_REVIEW. The lockfile header is generated first, while the revision is still DRAFT (N-75)."""
        ctx.with_budget(10).check("submit")
        with self._uow() as c:
            state, author = self._lock(c, revision)[:2]
            self._expect(state, "DRAFT", "submit")
            self._gc06(ctx, author, None)
            claim_edit(c, revision, ctx.expected_version)         # N-115
            doc = lockfile.write_header(c, self.tenant, revision)
            self._transition(c, ctx, revision, "DRAFT", "IN_REVIEW")
            c.execute("UPDATE wp2.design_revision SET state = 'IN_REVIEW' WHERE id = %s", (revision,))
            self._audit(c, ctx, "SUBMIT", revision, after=doc["header"]["lockfile_hash"])
        return RevisionState.IN_REVIEW

    def return_to_draft(self, ctx: CallContext, revision: DesignRevisionId, comments: str) -> RevisionState:
        """IN_REVIEW → DRAFT. The header is removed: the next submit regenerates it (N-75)."""
        ctx.with_budget(10).check("return_to_draft")
        self._note(comments, "return_to_draft", "comments")
        with self._uow() as c:
            self._expect(self._lock(c, revision)[0], "IN_REVIEW", "return_to_draft")
            claim_edit(c, revision, ctx.expected_version)         # N-115
            self._transition(c, ctx, revision, "IN_REVIEW", "DRAFT", comments)
            c.execute("UPDATE wp2.design_revision SET state = 'DRAFT' WHERE id = %s", (revision,))
            c.execute("DELETE FROM wp2.lockfile WHERE design_revision_id = %s", (revision,))
            self._audit(c, ctx, "RETURN", revision)
        return RevisionState.DRAFT

    def reject(self, ctx: CallContext, revision: DesignRevisionId, reason: str) -> RevisionState:
        ctx.with_budget(10).check("reject")
        self._note(reason, "reject", "reason")
        with self._uow() as c:
            self._expect(self._lock(c, revision)[0], "IN_REVIEW", "reject")
            claim_edit(c, revision, ctx.expected_version)         # N-115
            self._transition(c, ctx, revision, "IN_REVIEW", "REJECTED", reason)    # before the state change (N-77)
            c.execute("UPDATE wp2.design_revision SET state = 'REJECTED', rejected_at = now() WHERE id = %s", (revision,))
            self._audit(c, ctx, "REJECT", revision)
        return RevisionState.REJECTED

    # ------------------------------------------------------------------ N-14 lock-stage milestones (S2-ST)
    def record_milestone(self, ctx: CallContext, revision: DesignRevisionId, lock_stage: str) -> None:
        """S1 §7.2 I-1 ``record_milestone(rev, lock_stage)``: precondition DRAFT; effect "Milestone row; values locked
        at or before it need a change request"; error LOCK_STAGE_PASSED. Here LOCK_STAGE_PASSED means the milestone, or
        a later one, is already recorded on this revision (a milestone is passed once). An AI actor cannot record one."""
        ctx.with_budget(10).check("record_milestone")
        if lock_stage not in milestones_mod.ORDER:
            raise PortError("REQ_SCHEMA_INVALID", f"lock_stage must be one of {list(milestones_mod.ORDER)}")
        if ctx.actor.kind.value == "AI":
            raise PortError("STATUS_NOT_PERMITTED", "an AI actor cannot record a milestone")
        with self._uow() as c:
            state = self._lock(c, revision)[0]
            if state in ("FROZEN", "SUPERSEDED"):
                raise PortError("REVISION_FROZEN", f"revision {revision} is {state}")
            if state != "DRAFT":
                raise PortError("REVISION_NOT_EDITABLE", f"a milestone is recorded on a DRAFT (state {state})")
            done = milestones_mod.passed(c, revision)
            if milestones_mod.locked(lock_stage, done):
                raise PortError("LOCK_STAGE_PASSED", f"milestone {done} is already recorded on revision {revision}; "
                                f"{lock_stage} is at or before it",
                                details={"definition": f"milestone {lock_stage}", "lock_stage": done, "milestone": done})
            claim_edit(c, revision, ctx.expected_version)         # N-115: it changes what may be edited
            c.execute("INSERT INTO wp2.revision_milestone (tenant_id, design_revision_id, lock_stage, actor_id) "
                      "VALUES (%s,%s,%s,%s)", (self.tenant, revision, lock_stage, ctx.actor.id))
            self._audit(c, ctx, f"MILESTONE:{lock_stage}", revision)

    def list_milestones(self, ctx: CallContext, revision: DesignRevisionId) -> list[tuple[str, UUID, Any]]:
        """(lock stage, actor, recorded at) of every milestone of the revision, in AIB §8.2 order.
        Errors: REVISION_NOT_FOUND."""
        ctx.with_budget(5).check("list_milestones")
        with self._uow() as c:
            if not c.execute("SELECT 1 FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone():
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            rows = c.execute("SELECT lock_stage, actor_id, recorded_at FROM wp2.revision_milestone "
                             "WHERE design_revision_id = %s", (revision,)).fetchall()
        return sorted((tuple(r) for r in rows), key=lambda r: milestones_mod.ORDER.index(r[0]))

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
            self._gc06(ctx, author, freeze_class)                 # before any stored result is returned (PR-S1-006)
            prior = c.execute("SELECT id, freeze_class FROM wp2.freeze_evaluation WHERE design_revision_id = %s "
                              "AND idempotency_key = %s", (revision, idempotency_key)).fetchone()
            if prior:
                if prior[1] != freeze_class.value:
                    raise PortError("IDEMPOTENCY_KEY_REUSED", f"key {idempotency_key} was used for a {prior[1]} freeze")
                stored = self._stored_evaluation(c, prior[0])
                if stored.passed:
                    return stored
                refusal = self._refusal(prior[0], [(p, True) for p in stored.preconditions], blocking_of=self._blocking(c, prior[0]))
            else:
                self._expect(state, "IN_REVIEW", "request_freeze")
                # N-115: compare only here; the version rises below only if the freeze passes (owner answer 2026-12-08).
                # A replay above returns without a version check.
                claim_edit(c, revision, ctx.expected_version, raise_version=False)
                eid, refusal = self._evaluate_and_store(c, ctx, revision, freeze_class, idempotency_key)
                result = self._stored_evaluation(c, eid)
        if refusal:                         # the evaluation is stored either way (I-1); a replay raises the same refusal
            raise refusal
        return result

    def release_check(self, ctx: CallContext, revision: DesignRevisionId) -> tuple[bool, list[PreconditionResult]]:
        """RELEASE conditions P1–P9 of an IN_REVIEW revision, evaluated exactly as a RELEASE freeze would but without
        the approver check, without freezing and without storing anything (S2REL-N-10). In single-user mode a RELEASE
        freeze waits for a second person (GC-06, OD-TEN-4 / V.4); this shows the owner what it would check."""
        ctx = ctx.with_budget(120)
        ctx.check("release_check")
        with self._uow() as c:
            self._expect(self._lock(c, revision, "SHARE")[0], "IN_REVIEW", "release_check")
            checks, _ = self._evaluate(c, ctx, revision, FreezeClass.RELEASE)
        return all(ch.passed for ch, _ in checks), [ch for ch, _ in checks]

    def _evaluate_and_store(self, c, ctx: CallContext, revision: UUID, freeze_class: FreezeClass,
                            idempotency_key: str) -> tuple[UUID, PortError | None]:
        checks, lf_hash = self._evaluate(c, ctx, revision, freeze_class)
        passed = all(ch.passed for ch, blocking in checks if blocking)
        with as_module(c, "peep_wp5"):
            run = wp5_runs.latest_run(c, revision)
        assessment, basis = _freeze_assessment(run)
        c_hash = content_mod.content_hash(c, revision, lf_hash) if passed and lf_hash else None
        eid = uuid.uuid4()
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'FREEZE_EVALUATION',true,'RECORD',%s)", (self.tenant, eid, revision))
        c.execute("INSERT INTO wp2.freeze_evaluation (tenant_id, id, design_revision_id, freeze_class, passed, actor_id, "
                  "idempotency_key, assessment, assessment_basis, content_hash, lockfile_hash, run_id, run_current) "
                  "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (self.tenant, eid, revision, freeze_class.value, passed, ctx.actor.id, idempotency_key,
                   assessment, basis, c_hash, lf_hash if passed else None, run.id if run else None,
                   run.current if run else None))
        for ch, blocking in checks:
            c.execute("INSERT INTO wp2.freeze_check (tenant_id, design_revision_id, freeze_evaluation_id, precondition, "
                      "passed, blocking, findings) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (self.tenant, revision, eid, ch.precondition, ch.passed, blocking, Jsonb(list(ch.findings))))
        if passed:
            with as_module(c, "peep_wp5"):                # PR-S3IMP-002: a frozen revision keeps no staleness cache
                wp5_port.drop_stale_cache(c, revision)
            claim_edit(c, revision, None)                 # before the state change: TR-4 freezes the row once FROZEN
            self._transition(c, ctx, revision, "IN_REVIEW", "FROZEN")
            c.execute("UPDATE wp2.design_revision SET state = 'FROZEN', freeze_class = %s, frozen_at = now(), "
                      "lockfile_hash = %s, content_hash = %s WHERE id = %s", (freeze_class.value, lf_hash, c_hash, revision))
            self._audit(c, ctx, f"FREEZE_{freeze_class.value}", revision, before=lf_hash, after=c_hash)
        else:
            self._audit(c, ctx, "FREEZE_REFUSED", revision)
            return eid, self._refusal(eid, checks)
        return eid, None

    @staticmethod
    def _refusal(eid: UUID, checks, blocking_of: dict[str, bool] | None = None) -> PortError:
        failed = [ch for ch, blocking in checks if (blocking_of.get(ch.precondition, True) if blocking_of else blocking)
                  and not ch.passed]
        code = "STRUCTURE_HASH_MISMATCH" if any(ch.precondition == "P2" for ch in failed) else "FREEZE_POLICY_UNMET"
        return PortError(code, "freeze refused: " + "; ".join(
            f"{ch.precondition}: {', '.join(ch.findings[:3])}" for ch in failed),
            details={"freeze_evaluation_id": str(eid), "failed": [ch.precondition for ch in failed]})

    @staticmethod
    def _blocking(c, eid: UUID) -> dict[str, bool]:
        return dict(c.execute("SELECT precondition, blocking FROM wp2.freeze_check WHERE freeze_evaluation_id = %s",
                              (eid,)).fetchall())

    @staticmethod
    def _stored_evaluation(c, eid: UUID) -> FreezeEvaluation:
        ev = c.execute("SELECT design_revision_id, freeze_class, passed, content_hash, lockfile_hash, assessment, "
                       "assessment_basis, run_id, run_current FROM wp2.freeze_evaluation WHERE id = %s", (eid,)).fetchone()
        rows = c.execute("SELECT precondition, passed, findings FROM wp2.freeze_check WHERE freeze_evaluation_id = %s "
                         "ORDER BY precondition", (eid,)).fetchall()
        pre = tuple(PreconditionResult(p, ok, tuple(f if isinstance(f, str) else json.dumps(f, sort_keys=True)
                                                    for f in findings)) for p, ok, findings in rows)
        return FreezeEvaluation(ev[0], FreezeClass(ev[1]), ev[2], pre, ev[3] and ev[3].strip(), ev[4] and ev[4].strip(),
                                ev[5], ev[6], ev[7], ev[8])

    def _evaluate(self, c, ctx: CallContext, revision: UUID, freeze_class: FreezeClass
                  ) -> tuple[list[tuple[PreconditionResult, bool]], str | None]:
        """AIB Rev 1.1 §6.3: WORKING — P1–P5 blocking, P6 and P7 reported; RELEASE — P1–P9 blocking (S2-REL, DR-062).

        P1 for RELEASE also needs section E (DR-062 item 1) and PUBLISHED methods (DR-056, S2M-N-05). P8 and P9 cannot
        pass in S2: no waiver model, no WP10 verification plan (S2REL-N-06)."""
        release = freeze_class == FreezeClass.RELEASE
        p1, lf_hash = self._p1(c, revision)
        p1 = self._p1_plan(c, revision, p1)
        if release:
            p1 = self._p1_release(c, revision, p1)
            # PH-05 WT-1 (ADR-089 §4): in Mode B a suspect link, a missing accepted review or a missing independent
            # approval blocks the RELEASE freeze. Reported under P1 (the precondition set P1–P9 is fixed by migration
            # 0001); Mode A adds nothing.
            from peep.revision import vmodel
            gate = [f"MODE_B_GATE: {b}" for b in vmodel.release_blockers(c, self.tenant, revision)]
            if gate:
                p1 = PreconditionResult("P1", False, tuple(p1.findings) + tuple(gate))
        ctx.check("request_freeze")
        out = [(p1, True), (self._p2(c, revision), True)]
        with as_module(c, "peep_wp4a"):
            stored_sys, fresh_sys = wp4a_port.system_report(c, revision)
            open_findings = wp4a_port.open_findings(c, revision)
        with as_module(c, "peep_wp3"):
            p4 = wp3_port.p4_findings(c, revision)
            p5 = wp3_port.p5_items(c, revision)
        out.append((self._p3(stored_sys, fresh_sys), True))
        out.append((PreconditionResult("P4", not p4, tuple(p4)), True))
        with as_module(c, "peep_wp5"):                               # S2-RUN-b: the freeze names the latest run
            run = wp5_runs.latest_run(c, revision)
            p7 = self._p7(c, revision, run)
            soft = wp5_runs.soft_failures(c, run.id) if run else []
        run_line = run.line() if run else "RUN: no calculation run for this revision"
        # what the verdict covers is said on every freeze result (PR-S2ST-002, D-2 option b)
        cov_line = wp5_runs.coverage_line(run.coverage) if run else None
        # S6-SCH: XG-1 (P_traceability, freeze PROTOTYPE): reported for a WORKING freeze, blocking for RELEASE under P1
        # (the precondition set P1–P9 is fixed; S6SCH-N-07)
        from peep.schematic import revision_port as sch_port
        with as_module(c, "peep_sch"):
            xg1_ok, xg1 = sch_port.xg1_findings(c, revision)
        if release and not xg1_ok:
            out[0] = (PreconditionResult("P1", False, tuple(out[0][0].findings) + tuple(xg1)), True)
        out.append((PreconditionResult("P5", True, tuple(p5 + open_findings + [run_line]
                                                         + ([cov_line] if cov_line else [])
                                                         + self._unapproved_components(c, revision)
                                                         + ([] if xg1_ok else xg1))), True))
        # P6: unconnected required terminals (CV-02) and, by GC-08, unbound required ports (PORT_UNBOUND, N-90);
        # reported for a WORKING freeze, blocking for RELEASE
        p6 = [f"{f[0]} {f[2]}" for f in fresh_sys if f[0] in ("CV-02", "PORT_UNBOUND")]
        out.append((PreconditionResult("P6", not p6, tuple(p6)), release))
        out.append((p7, release))                                    # P7 reported for WORKING (N-02), blocking for RELEASE
        if release:
            out.append((self._p8(run, soft), True))
            out.append((self._p9(c, run), True))
        return out, lf_hash

    @staticmethod
    def _p1_release(c, revision: UUID, p1: PreconditionResult) -> PreconditionResult:
        """RELEASE adds to P1: section E present (DR-062 item 1) and every resolved method PUBLISHED (DR-056)."""
        from peep.revision import runtime
        f: list[str] = []
        if runtime.stored(c, revision) is None:
            f.append("lockfile section E (runtime pins) is missing: the revision was submitted before DR-062; return it "
                     "to draft and submit again")
        with as_module(c, "peep_wp5"):
            f += wp5_port.unpublished_methods(c, revision)
        f += RevisionServiceImpl._unapproved_components(c, revision)     # H.3 (S3-COMP)
        if not f:
            return p1
        return PreconditionResult("P1", False, tuple(p1.findings) + tuple(f))

    @staticmethod
    def _p7(c, revision: UUID, run) -> PreconditionResult:
        """No required calculation result is stale (AIB §6.3 P7): the latest run exists, its inputs and plan are the
        revision's (S2-RUN-b), and its runtime equals section E when E is present (Rev 3.0 E; S2REL-N-04, -05). Call as
        ``peep_wp5``."""
        from peep.revision import runtime
        if run is None:
            return PreconditionResult("P7", False, ("no calculation run for this revision: its results do not exist",))
        f = [] if run.current else wp5_runs.stale_list(c, revision, run.id)
        with as_module(c, "peep_wp2"):
            pinned = runtime.stored(c, revision)
        if pinned is not None:
            manifest = dict(wp5_runs.run_manifests(c, revision)).get(run.id, {})
            f += [f"STALE: run {run.id} ran on a different runtime than section E: {d}"
                  for d in runtime.run_runtime_differences(manifest, pinned)]
        if f:
            return PreconditionResult("P7", False, tuple(f))
        return PreconditionResult("P7", True, (f"run {run.id} is current",))

    @staticmethod
    def _p8(run, soft: list[str]) -> PreconditionResult:
        """Assessment FEASIBLE and not stale; SOFT failures need approved waivers (AIB §6.3 P8). No waiver model exists
        in S2, so any SOFT failure blocks (S2REL-N-06)."""
        f: list[str] = []
        if run is None:
            f.append("no assessment: no calculation run")
        else:
            if run.assessment != "FEASIBLE":
                f.append(f"assessment is {run.assessment or 'missing'} (run {run.id}), not FEASIBLE")
            if not run.current:
                f.append(f"assessment of run {run.id} is stale")
            f += [f"{x}: needs an approved waiver; waivers are not available yet (later stage)" for x in soft]
        cov = wp5_runs.coverage_line(run.coverage) if run else None
        if f:
            return PreconditionResult("P8", False, tuple(f) + ((cov,) if cov else ()))
        return PreconditionResult("P8", True, (f"assessment FEASIBLE and current (run {run.id})",) + ((cov,) if cov else ()))

    @staticmethod
    def _p9(c, run) -> PreconditionResult:
        """Required verification evidence present per the applicable WP10 plan (AIB §6.3 P9). No verification plan
        model exists before the verification stage, so P9 cannot pass in S2; the evidence present is listed
        (S2REL-N-06)."""
        f = [("no verification plan model yet (WP10 verification plans come in a later stage): the required "
              "verification evidence cannot be determined, so a RELEASE freeze cannot pass P9 in S2")]
        if run is not None:
            ev = wp2_evidence.evidence_of(c, run.id)
            if ev is not None:
                f.append(f"evidence present: {ev.evidence_type} {ev.id} of run {run.id}, fidelity {ev.fidelity}, "
                         f"status {ev.status}")
        return PreconditionResult("P9", False, tuple(f))

    def _p1(self, c, revision: UUID) -> tuple[PreconditionResult, str | None]:
        f: list[str] = []
        doc = lockfile.stored_document(c, revision)
        if doc is None:
            return PreconditionResult("P1", False, ("lockfile header missing (submit generates it)",)), None
        stored = doc["header"]["lockfile_hash"]
        if lockfile.lockfile_hash(doc["header"], lockfile.body(doc)) != stored:
            f.append("lockfile_hash differs from a recomputation of the stored sections")
        schema = doc["header"]["lockfile_schema"]
        if ("E" in doc) != (schema in lockfile.WITH_E):          # DR-062: E exactly in 0.2 and 0.3 (ADR-092)
            f.append(f"section E is {'present' if 'E' in doc else 'absent'} in a {schema} lockfile")
        # ADR-092 §2.1: a 0.3 pin equals the revision's own values; a lockfile without a pin is accepted only while the
        # revision's profile is still UNKNOWN (A-21, A-29): once it is known — from draft creation, or set by an APPROVER
        # after the submit — the revision is re-submitted so the lockfile carries the pin
        own = lockfile.own_profile(c, revision)
        if schema == lockfile.LOCKFILE_SCHEMA:
            pin = (doc["header"].get("compliance_profile"), doc["header"].get("asil_level"))
            if pin != own:
                f.append(f"the lockfile pin {pin[0]} / {pin[1]} differs from the revision's profile {own[0]} / {own[1]}")
        elif schema == lockfile.UNPINNED_SCHEMA and own[0] is not None:
            f.append(f"a {schema} lockfile carries no compliance pin, but the revision's profile is known ({own[0]}); "
                     f"return and re-submit it so the lockfile is {lockfile.LOCKFILE_SCHEMA} with the pin (A-29)")
        if not doc["A"]:
            f.append("section A is empty")
        pinned_ids = set()
        for pid, pkg, ver, pin_h, pkg_h in c.execute(
                "SELECT p.id, p.package_id, p.version, l.content_hash, p.content_hash FROM wp2.lockfile_package_pin l "
                "JOIN wp2.package_version p ON p.id = l.package_version_id WHERE l.design_revision_id = %s", (revision,)).fetchall():
            pinned_ids.add(pid)
            if pin_h != pkg_h:
                f.append(f"A pin {pkg}@{ver} content_hash differs from the published package")
        missing = lockfile.referenced_packages(c, revision) - pinned_ids
        for pkg, ver in c.execute("SELECT package_id, version FROM wp2.package_version WHERE id = ANY(%s) ORDER BY 1, 2",
                                  (sorted(missing),)).fetchall():
            f.append(f"knowledge reference {pkg}@{ver} is not pinned in section A")
        with as_module(c, "peep_wp4a"):
            current = wp4a_port.instantiated_hashes(c, revision)
        pinned = {b["stage_path"]: b for b in doc["B"]}
        for st in sorted(set(current) ^ set(pinned)):
            f.append(f"stage {st} {'has no B entry' if st in current else 'in B is not instantiated'}")
        for st in sorted(set(current) & set(pinned)):
            if current[st] != pinned[st]["instantiated_structure_hash"]:
                f.append(f"B {st}: instantiated_structure_hash differs from the stored structure")
        # C per GC-01 (APPROVED): S1 has no analysis plan, so no binding is required and C is empty.
        f += self._section_d_findings(c, revision)                  # D: the assignments, with their content (S3-COMP)
        return PreconditionResult("P1", not f, tuple(f)), stored

    @staticmethod
    def _section_d_findings(c, revision: UUID) -> list[str]:
        """Section D equals the component assignments (path, component revision, multiplicity) and each pinned content
        hash equals the one recomputed from the library rows (I-10; S3-COMP, DR-066). Call as ``peep_wp2``."""
        from peep.components import ports as comp_port
        pins = {p: (rid, n, h) for p, rid, n, h in lockfile.component_pins(c, revision)}
        with as_module(c, "peep_wp4a"):
            have = {a.path: (a.component_revision_id, a.multiplicity) for a in wp4a_port.assignments(c, revision)}
        f = []
        for path in sorted(set(pins) | set(have)):
            if path not in pins:
                f.append(f"section D has no pin for the component assignment at {path}")
            elif path not in have:
                f.append(f"section D pins {path}, which has no component assignment")
            elif pins[path][:2] != have[path]:
                f.append(f"section D pin of {path} differs from its component assignment")
        with as_module(c, "peep_wp6"):
            for path, (rid, _, h) in sorted(pins.items()):
                now = comp_port.recomputed_hash(c, rid)
                if now is None:
                    f.append(f"section D {path}: pinned component revision {rid} no longer exists (content hash "
                             f"{h[:12]}…)")
                elif now != h:
                    f.append(f"section D {path}: the component revision's content no longer gives the pinned content "
                             f"hash ({h[:12]}…, recomputed {now[:12]}…)")
        return f

    @staticmethod
    def _unapproved_components(c, revision: UUID) -> list[str]:
        """Pinned component revisions that are not APPROVED_FOR_DESIGN (H.3: only those may be assigned in a design
        intended for RELEASE freeze; in DRAFT and WORKING they are allowed and flagged)."""
        from peep.components import ports as comp_port
        out = []
        pins = lockfile.component_pins(c, revision)
        with as_module(c, "peep_wp4a"):
            roles = {a.path: a.component_role for a in wp4a_port.assignments(c, revision)}
        with as_module(c, "peep_wp6"):
            for path, rid, _, _ in pins:
                p = comp_port.pinnable(c, rid)
                if p.approval != "APPROVED_FOR_DESIGN":
                    # S3-MAG (PR-S3MAG-005, RC-109): a candidate core of the G-10 core search is a catalogue entry, not a
                    # product part; the finding says so
                    out.append(f"COMPONENT NOT APPROVED_FOR_DESIGN: {p.reference} at {path}"
                               + (" (FIXTURE data)" if p.fixture else "")
                               + (" — candidate core of the output-inductor core search (role CORE_CANDIDATE, a "
                                  "catalogue entry of the design procedure, not a product part; RC-109)"
                                  if roles.get(path) == "CORE_CANDIDATE" else ""))
        return out

    @staticmethod
    def _p1_plan(c, revision: UUID, p1: PreconditionResult) -> PreconditionResult:
        """P1 also needs every analysis of the plan resolved and section C equal to the resolutions (GC-01, D.11.1;
        S2M-N-07): an unresolved analysis is METHOD_BINDING_UNRESOLVED."""
        with as_module(c, "peep_wp5"):
            findings = wp5_port.plan_findings(c, revision)
            blocking, notes = wp5_port.allocation_findings(c, revision)  # S2-RUN-a: stale or invalid allocations
            findings += blocking
            resolved = wp5_port.resolutions(c, revision)
        pins = lockfile.method_pins(c, revision)
        if pins != resolved:
            findings.append(f"lockfile section C differs from the method resolutions of the plan: "
                            f"{sorted(set(pins.items()) ^ set(resolved.items()))[:3]}")
        if not findings:
            # UNKNOWN requirement inputs are shown in the freeze result without failing P1 (PR-S2RUNA-010)
            return p1 if not notes else PreconditionResult("P1", p1.passed, tuple(p1.findings) + tuple(notes))
        return PreconditionResult("P1", False, tuple(p1.findings if not p1.passed else ()) + tuple(findings)
                                  + tuple(notes))

    @staticmethod
    def _p2(c, revision: UUID) -> PreconditionResult:
        from peep.knowledge.loader import package_hashes, required_contents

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
            required, _ = required_contents(c, pkg)
            tops = package_hashes(pkg, required)[2]
            if tops.get((key, variant), (None,))[0] != rev_h.strip():
                f.append(f"{st}: structure_hash differs from a recomputation of the published package")
        return PreconditionResult("P2", not f, tuple(f))

    @staticmethod
    def _p3(stored: list[tuple], fresh: list[tuple]) -> PreconditionResult:
        """The system-scope structural validation report (all stages) is stored and current (N-76). bind_ports,
        declare_not_connected and validate_structure refresh it; instantiate does not, so a caller runs
        validate_structure before submitting (PR-S1-016; documented on I-8)."""
        if stored == fresh:
            return PreconditionResult("P3", True, tuple(f"{x[0]} {x[1]} {x[2]}" for x in stored))
        return PreconditionResult("P3", False, (("stored system validation report is missing or stale; run "
                                                f"validate_structure before submit ({len(stored)} stored, {len(fresh)} now)"),))

    # ------------------------------------------------------------------ R-07 lockfile read and R-08 verification
    def get_lockfile(self, ctx: CallContext, revision: DesignRevisionId) -> dict[str, Any]:
        ctx.with_budget(5).check("get_lockfile")
        with self._uow() as c:
            doc = lockfile.stored_document(c, revision)
        if doc is None:
            raise PortError("PATH_NOT_FOUND", f"revision {revision} has no lockfile header")
        return doc

    def verify_lockfile(self, ctx: CallContext, revision: DesignRevisionId) -> VerificationReport:
        """Recompute every hash; compare the stored structure and, once frozen, the content hash; re-instantiate the
        structure from the pinned knowledge in a rolled-back scratch revision (Rev 1.1 §7.2, T1-35; PR-S1-007, -008)."""
        ctx = ctx.with_budget(120)
        ctx.check("verify_lockfile")
        mism: list[str] = []
        with self._uow() as c:
            row = c.execute("SELECT lockfile_hash, content_hash, product_id FROM wp2.design_revision r "
                            "JOIN ws.product_variant v ON v.variant_id = r.variant_id WHERE r.id = %s", (revision,)).fetchone()
            if not row:
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            doc = lockfile.stored_document(c, revision)
            if doc is None:
                raise PortError("LOCKFILE_INTEGRITY_FAILURE", f"revision {revision} has no lockfile header")
            recomputed = lockfile.lockfile_hash(doc["header"], lockfile.body(doc))
            lf_ok = recomputed == doc["header"]["lockfile_hash"] and (row[0] is None or row[0].strip() == recomputed)
            if not lf_ok:
                mism.append("lockfile_hash differs from a recomputation")
            pkg_ok = True
            from peep.knowledge.loader import package_hashes, required_contents
            for pkg_id, ver, pin_h, content in c.execute(
                    "SELECT p.package_id, p.version, l.content_hash, p.content FROM wp2.lockfile_package_pin l "
                    "JOIN wp2.package_version p ON p.id = l.package_version_id WHERE l.design_revision_id = %s ORDER BY 1, 2",
                    (revision,)).fetchall():
                required, _ = required_contents(c, content)
                if package_hashes(content, required)[0] != pin_h.strip():
                    pkg_ok = False
                    mism.append(f"package {pkg_id}@{ver}: content_hash differs from a recomputation")
            pins = {bk: (mv, h) for bk, mv, h in c.execute(
                "SELECT binding_key, method_version_id, method_hash FROM wp2.lockfile_method_pin "
                "WHERE design_revision_id = %s", (revision,)).fetchall()}
            with as_module(c, "peep_wp5"):                        # section C: method hashes and resolutions (PR-S2REL-001)
                method_find = wp5_port.method_pin_findings(c, revision, pins)
            mism.extend(method_find)
            comp_find = [m for m in self._section_d_findings(c, revision) if "content" in m]   # D (S3-COMP)
            mism.extend(comp_find)
            p2 = self._p2(c, revision)
            struct_ok = not doc["B"] or p2.passed
            if not struct_ok:
                mism.extend(p2.findings)
            with as_module(c, "peep_wp4a"):                    # the stored structure still matches section B
                current = wp4a_port.instantiated_hashes(c, revision, [b["stage_path"] for b in doc["B"]])
            for b in doc["B"]:
                if current[b["stage_path"]] != b["instantiated_structure_hash"]:
                    struct_ok = False
                    mism.append(f"{b['stage_path']}: the stored structure no longer gives the pinned instantiated_structure_hash")
            content_ok = True
            if row[1] is not None:                              # frozen: the content hash is a fixed fact (PR-S1-007)
                content_ok = content_mod.content_hash(c, revision, row[0].strip()) == row[1].strip()
                if not content_ok:
                    mism.append("content_hash differs from a recomputation of the stored content")
            with as_module(c, "peep_wp3"):                      # S3-ENV (DR-071): generated points regenerate
                gen_find = wp3_port.generation_findings(c, revision)
            if gen_find:
                content_ok = False
                mism.extend(f"GENERATED_POINTS: {m}" for m in gen_find)
            ctx.check("verify_lockfile")
        replay = self._replay_hashes(ctx, revision, row[2])
        if "__error__" in replay:
            mism.append(f"re-instantiation failed: {replay['__error__']}")
        for b in doc["B"]:
            got = replay.get(b["stage_path"])
            if got != b["instantiated_structure_hash"]:
                struct_ok = False
                mism.append(f"{b['stage_path']}: re-instantiation gives instantiated_structure_hash {got}")
        return VerificationReport(revision, lf_ok, pkg_ok, struct_ok, tuple(mism), content_ok, not method_find,
                                  not comp_find)

    # ------------------------------------------------------------------ S2-REL replay with integrity verification
    _REPLAY = ("SELECT id, design_revision_id, outcome, lockfile_hash, integrity, runtime, runs, created_at "
               "FROM wp2.replay_report ")

    @staticmethod
    def _replay_info(r: tuple) -> ReplayReport:
        return ReplayReport(r[0], DesignRevisionId(r[1]), r[2], r[3] and r[3].strip(), r[4], r[5], tuple(r[6]), r[7])

    def get_replay(self, ctx: CallContext, report: UUID) -> ReplayReport:
        ctx.with_budget(5).check("get_replay")
        with self._uow() as c:
            r = c.execute(self._REPLAY + "WHERE id = %s", (report,)).fetchone()
        if r is None:
            raise PortError("RESOURCE_NOT_FOUND", f"replay report {report} not found")
        return self._replay_info(r)

    def list_replays(self, ctx: CallContext, revision: DesignRevisionId) -> list[ReplayReport]:
        ctx.with_budget(5).check("list_replays")
        with self._uow() as c:
            # a missing or another tenant's revision is REVISION_NOT_FOUND, as on every revision route (PR-S2ST-009)
            if not c.execute("SELECT 1 FROM wp2.design_revision WHERE id = %s", (revision,)).fetchone():
                raise PortError("REVISION_NOT_FOUND", f"design revision {revision} not found")
            return [self._replay_info(r) for r in c.execute(
                self._REPLAY + "WHERE design_revision_id = %s ORDER BY created_at DESC, id", (revision,)).fetchall()]

    def replay(self, ctx: CallContext, revision: DesignRevisionId) -> ReplayReport:
        """AIB Rev 1.1 §7.2: verify every pin before the replay (item 3), then re-run every calculation run of the
        frozen revision with the pinned versions and compare the outputs (item 4; S1 T2-13…T2-16). DR-058 allows replay
        on a FROZEN revision; this replay writes no run rows, only its report (S2REL-N-09; the difference from Rev 3.0's
        ``calculation_run.replay_of`` and N I-12 is RC-083). DR-062 item 2: on a runtime that differs from section E
        the replay still runs and lists every difference."""
        from peep.revision import runtime

        ctx = ctx.with_budget(300)
        ctx.check("replay")
        with self._uow() as c:
            row = self._lock(c, revision, "SHARE")
            if row[0] not in ("FROZEN", "SUPERSEDED"):
                raise PortError("ILLEGAL_TRANSITION", f"replay needs a FROZEN or SUPERSEDED revision (state {row[0]})")
            q = c.execute("SELECT code, created_at FROM wp2.replay_quarantine WHERE design_revision_id = %s "
                          "ORDER BY created_at LIMIT 1", (revision,)).fetchone()
        if q:
            raise PortError("LOCKFILE_INTEGRITY_FAILURE", f"revision {revision} is quarantined for replay since "
                            f"{q[1].isoformat()} ({q[0]}); replay refused",
                            details={"revision": str(revision), "quarantined": q[0]})
        lf_hash = row[3] and row[3].strip()
        try:
            ver = self.verify_lockfile(ctx, revision)
        except PortError as e:                  # e.g. the header row is gone: same quarantine path (PR-S2REL-002)
            if e.code not in ("LOCKFILE_INTEGRITY_FAILURE", "STRUCTURE_HASH_MISMATCH"):
                raise
            ver = None
            # the verification stopped: the failed part is false, the parts it never reached are null (PR-S2REL-015)
            integrity = {"lockfile_hash_ok": None, "package_hashes_ok": None, "structure_hashes_ok": None,
                         "content_hash_ok": None, "method_hashes_ok": None, "component_hashes_ok": None,
                         "stored_results_ok": None,
                         # one item per path, as for the other tamper cases, and no doubled code prefix (PR-S3COMP-022)
                         "mismatches": list(e.details.get("mismatches") or [str(e)]), "stopped": e.code}
            integrity["structure_hashes_ok" if e.code == "STRUCTURE_HASH_MISMATCH" else "lockfile_hash_ok"] = False
        if ver is not None:
            integrity = {"lockfile_hash_ok": ver.lockfile_hash_ok, "package_hashes_ok": ver.package_hashes_ok,
                         "structure_hashes_ok": ver.structure_hashes_ok, "content_hash_ok": ver.content_hash_ok,
                         "method_hashes_ok": ver.method_hashes_ok, "component_hashes_ok": ver.component_hashes_ok,
                         "stored_results_ok": None,
                         "mismatches": list(ver.mismatches)}
        with self._uow() as c:
            pinned = runtime.stored(c, revision)
        now = runtime.current()
        diffs, info = runtime.compare(pinned, now) if pinned else ([], [])
        rt = {"pinned": pinned, "now": now, "differences": diffs, "information": info,
              "note": None if pinned else "no runtime pins (frozen before OD-06)"}
        ok = all(integrity[k] for k in ("lockfile_hash_ok", "package_hashes_ok", "structure_hashes_ok", "content_hash_ok",
                                        "method_hashes_ok", "component_hashes_ok"))
        if not ok:
            # the structure finding is the more specific one (S1 T2-15: an altered structure hash is STRUCTURE_HASH_MISMATCH)
            code = "STRUCTURE_HASH_MISMATCH" if integrity["structure_hashes_ok"] is False else "LOCKFILE_INTEGRITY_FAILURE"
            with self._uow() as c:
                raise_it = self._quarantine(c, ctx, revision, code, lf_hash, integrity, rt, [])
            raise raise_it
        ctx.check("replay")
        with self._uow() as c:
            named = c.execute("SELECT run_id, run_current, assessment FROM wp2.freeze_evaluation "
                              "WHERE design_revision_id = %s AND passed", (revision,)).fetchone()
            runs = []
            # the re-runs happen in a savepoint that is rolled back (packet §3; PR-S2REL-011): nothing of them survives
            with c.transaction(force_rollback=True), as_module(c, "peep_wp5"):
                for run_id, manifest in wp5_runs.run_manifests(c, revision):
                    ctx.check("replay")
                    rep = wp5_runs.replay_run(c, revision, run_id)
                    rep["runtime_differences"] = runtime.run_runtime_differences(manifest, now, "now")
                    rep["named_by_freeze"] = bool(named and named[0] == run_id)
                    runs.append(rep)
            # stored results or evidence that do not give their run's output hash are an integrity failure of the
            # frozen revision: same quarantine and security audit event as a lockfile mismatch (PR-S2ST-004)
            bad = [d for r in runs if r["result"] == "INTEGRITY_FAILURE" for d in r["differences"]]
            frozen_with = self._freeze_run_findings(c, named)     # PR-S2ST-016
            for r in runs:
                if frozen_with and r["named_by_freeze"] and r["result"] != "INTEGRITY_FAILURE":
                    r.update(result="INTEGRITY_FAILURE", stored_results_ok=False, replay_output_hash=None)
                    r["differences"] = list(r["differences"]) + frozen_with
            bad += frozen_with
            integrity["stored_results_ok"] = not bad
            raise_it = None
            if bad:
                integrity["mismatches"] = list(integrity["mismatches"]) + bad
                raise_it = self._quarantine(c, ctx, revision, "LOCKFILE_INTEGRITY_FAILURE", lf_hash, integrity, rt, runs)
            else:
                outcome = self._replay_outcome([r["result"] for r in runs])
                rid = self._store_replay(c, ctx, revision, outcome, lf_hash, integrity, rt, runs)
                r = c.execute(self._REPLAY + "WHERE id = %s", (rid,)).fetchone()
        if raise_it is not None:
            raise raise_it
        return self._replay_info(r)

    @staticmethod
    def _freeze_run_findings(c, named) -> list[str]:
        """The passed freeze evaluation and the run it names must still agree (PR-S2ST-016): the freeze recorded
        PASS, FAIL or UNKNOWN from that run's assessment when the run was current, and UNKNOWN otherwise
        (``_freeze_assessment``). A run that now stores another assessment, or none (for example after its status was
        set to FAILED and its records removed), was changed after the freeze."""
        if not named or named[0] is None:
            return []
        run_id, current, recorded = named
        stored = wp2_evidence.assessment_of(c, run_id)
        expected = _FREEZE_ASSESSMENT.get(stored[0], "UNKNOWN") if current and stored else "UNKNOWN"
        if recorded == expected:
            return []
        now = "assessment " + stored[0] if stored else "no assessment"
        return [(f"run {run_id}: the freeze recorded assessment {recorded} from this run, but the run now stores "
                 f"{now} (the run's records were changed after the freeze)")]

    def _quarantine(self, c, ctx: CallContext, revision: UUID, code: str, lf_hash: str | None,
                    integrity: dict[str, Any], rt: dict[str, Any], runs: list[dict[str, Any]]) -> PortError:
        """Store the INTEGRITY_FAILURE report, quarantine the revision for replay and write the security audit event
        (AIB §7.2 item 3; S1 T2-14, T2-15). Returns the error to raise after the transaction has committed."""
        rid = self._store_replay(c, ctx, revision, "INTEGRITY_FAILURE", lf_hash, integrity, rt, runs)
        c.execute("INSERT INTO wp2.replay_quarantine (tenant_id, design_revision_id, replay_report_id, code, "
                  "mismatches) VALUES (%s,%s,%s,%s,%s)",
                  (self.tenant, revision, rid, code, Jsonb(integrity["mismatches"])))
        self._audit(c, ctx, f"SECURITY:{code}", revision, before=lf_hash)
        return PortError(code, f"revision {revision} failed integrity verification; quarantined for replay: "
                         + "; ".join(integrity["mismatches"][:3]),
                         details={"revision": str(revision), "replay_report_id": str(rid),
                                  "mismatches": integrity["mismatches"]})

    @staticmethod
    def _replay_outcome(results: list[str]) -> str:
        """Every run counts (AIB §7.2 item 4): a run that could not be compared (PLAN_NOT_IN_FROZEN_CONTENT,
        NO_STORED_OUTPUT) makes an otherwise reproduced replay PARTLY_REPLAYED, never plain REPRODUCED (PR-S2REL-003)."""
        if not results:
            return "NOTHING_TO_REPLAY"
        if "NOT_REPRODUCED" in results:
            return "NOT_REPRODUCED"
        if any(r in ("PLAN_NOT_IN_FROZEN_CONTENT", "NO_STORED_OUTPUT") for r in results):
            return "PARTLY_REPLAYED"
        if any(r not in ("REPRODUCED", "REPRODUCED_WITHIN_TOLERANCE") for r in results):
            return "NOT_REPRODUCED"                  # a result this function does not know never counts as reproduced
        return "REPRODUCED_WITHIN_TOLERANCE" if "REPRODUCED_WITHIN_TOLERANCE" in results else "REPRODUCED"

    def _store_replay(self, c, ctx: CallContext, revision: UUID, outcome: str, lf_hash: str | None,
                      integrity: dict[str, Any], rt: dict[str, Any], runs: list[dict[str, Any]]) -> UUID:
        rid = uuid.uuid4()
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'REPLAY_REPORT',true,'RECORD',%s)", (self.tenant, rid, revision))
        c.execute("INSERT INTO wp2.replay_report (tenant_id, id, design_revision_id, outcome, lockfile_hash, integrity, "
                  "runtime, runs, actor_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (self.tenant, rid, revision, outcome, lf_hash, Jsonb(integrity), Jsonb(rt), Jsonb(runs), ctx.actor.id))
        self._audit(c, ctx, f"REPLAY:{outcome}", revision, before=lf_hash)
        return rid

    def _replay_hashes(self, ctx: CallContext, revision: UUID, product: UUID) -> dict[str, str | None]:
        """Re-instantiate every stage from its pinned topology revision and re-apply every binding in a scratch revision,
        then roll everything back. The net names do not depend on the binding order (N-88), so the order is irrelevant."""
        from peep.design_model.structure import StructureServiceImpl
        from peep.shared.ids import EntityKind, EntityRef

        conn = self.conn
        with unit_of_work(conn, "peep_wp2", self.tenant) as c, as_module(c, "peep_wp4a"):
            plan = wp4a_port.replay_plan(c, revision)
        if plan is None:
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
            ctx = dataclasses.replace(ctx, expected_version=None)   # the replay's own scratch revision: no If-Match (PR-UI01A-008)
            key, pkg_ref, type_id = plan["sys"]
            try:
                svc.create_system_root(ctx, scratch_rev, key, pkg_ref, _pinned_object_type_id=type_id)
                for path, topo, topo_id, cfg in plan["stages"]:
                    svc.instantiate(ctx, scratch_rev, path, topo, cfg, f"verify:{path}", _pinned_topology_revision_id=topo_id)
                for a, b in plan["pairs"]:
                    ra, rb = svc.resolve_path(ctx, scratch_rev, a), svc.resolve_path(ctx, scratch_rev, b)
                    svc.bind_ports(ctx, scratch_rev, EntityRef(ra.id, EntityKind.PORT_INSTANCE, scratch_rev),
                                   EntityRef(rb.id, EntityKind.PORT_INSTANCE, scratch_rev))
                conn.execute('SET LOCAL ROLE "peep_wp4a"')
                out.update(wp4a_port.instantiated_hashes(conn, scratch_rev, [p for p, *_ in plan["stages"]]))
            except PortError as e:
                for path, *_ in plan["stages"]:
                    out.setdefault(path, None)
                out["__error__"] = str(e)                   # str(e) is "CODE: message" (PR-S3COMP-022 sweep)
        return out


# ---------------------------------------------------------------------- WP2's port for a selection scratch scope (S3-SEL)
SCRATCH_VARIANT_PREFIX = "SCRATCH-SEL-"


def scratch_copy(c, tenant: UUID, ctx: CallContext, source: UUID) -> UUID:
    """A scratch DRAFT revision holding a copy of the DRAFT revision ``source`` (H.5 ``candidate_draft``; S3-SEL, DR-072
    item 1), in a scratch variant of the same product (the variant allows one DRAFT). Call as ``peep_wp2`` inside the
    selection service's transaction, which is always rolled back (``conn.transaction(force_rollback=True)``): the
    scratch variant, revision and everything written to them never commit, so no scratch result can reach the design,
    its freeze, its release check or replay. The copy is the S1 §6.3 copy through the owners' ports, verified (equal
    paths, structure hashes and content by path or key); DERIVED or adopted values refuse it as for a child draft."""
    if c.info.transaction_status != TransactionStatus.INTRANS:
        raise RuntimeError("scratch_copy needs the selection service's open scratch transaction")
    row = c.execute("SELECT r.state, v.product_id FROM wp2.design_revision r JOIN ws.product_variant v "
                    "ON v.variant_id = r.variant_id WHERE r.id = %s", (source,)).fetchone()
    if row is None:
        raise PortError("REVISION_NOT_FOUND", f"design revision {source} not found")
    if row[0] != "DRAFT":
        raise PortError("REVISION_FROZEN" if row[0] in ("FROZEN", "SUPERSEDED") else "REVISION_NOT_EDITABLE",
                        f"a selection evaluates candidates against a DRAFT revision (state {row[0]})")
    variant, target = uuid.uuid4(), uuid.uuid4()
    with as_module(c, "peep_ws"):
        c.execute("INSERT INTO ws.product_variant (tenant_id, variant_id, product_id, variant_code) VALUES (%s,%s,%s,%s)",
                  (tenant, variant, row[1], f"{SCRATCH_VARIANT_PREFIX}{variant.hex[:12].upper()}"))
    c.execute("INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s)",
              (tenant, target, variant, ctx.actor.id))
    RevisionServiceImpl(c, tenant)._copy(c, ctx, source, target)
    return target
