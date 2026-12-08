# S2-REL — result, round 1 (author self-check)

| Field | Value |
|---|---|
| Branch | `task/S2-REL` (from main after #31) |
| Commits | 99fac7b (decisions, packet), 66d398f (section E, P7–P9, replay), 8afe1e0 (switching, screens, OI-067), this report |
| Packet | `TASK_PACKET.md` rev 0.1, APPROVED (DR-062, one PR) |
| Tests | 2,268 passed + 267 skipped locally (`pytest -q`, PostgreSQL 16); UI: 30 unit tests (5 new); Playwright flow extended (runs in CI) |
| CI | jobs `test`, `ui`, `stack`, `e2e` — see the PR checks |

## 1. What was built (plain words)

1. **Software receipt in the lockfile (section E).** Every revision submitted from now on records the evaluator, unit
   library, instantiation engine, planner, Python and numeric package versions. The receipt is part of the lockfile
   hash, so changing it is detected. Revisions submitted earlier stay valid without it.
2. **RELEASE freeze conditions.** P7 (no stale results) is now checked for every freeze: reported for WORKING,
   blocking for RELEASE. RELEASE also checks P8 (feasible, current assessment; SOFT failures need waivers) and P9
   (verification evidence). P1 for RELEASE also needs section E and PUBLISHED methods. In S2 a RELEASE freeze is
   always refused, at least by P9, because the verification plans and waivers come in later stages.
3. **RELEASE check without freezing.** With one local user a RELEASE freeze can never be approved (approver ≠ author).
   A read-only check shows the owner all nine conditions with reasons; nothing is stored.
4. **Replay.** A frozen revision is first verified (lockfile, packages, structure, content, section E). Then every
   calculation run is re-run with the pinned methods and its outputs compared with the stored hash or the method's
   tolerance. A newer software version is listed, never hidden. A failed check quarantines the revision for replay
   and writes a security audit event.
5. **Switch-state checks.** The half-bridge rules are evaluated by the production evaluator: both switches on breaks
   the interlock; P→Z→N and N→Z→P are legal; a direct P↔N jump is not.
6. **Screens.** "Check RELEASE conditions" (plain names for P1–P9), P6/P7 shown as reported for WORKING, and a Replay
   panel with outcome, integrity lines, software differences and each run.
7. **OI-067 checked** against AIB §11 (the EWO source repository attached read-only this session): DERIVED matches;
   DIRECT differs in mechanism (recorded as RC-082, question S2REL-N-12).

## 2. Requirements vs sources (packet §3, §4)

| Packet item / test | Source | Where | Test |
|---|---|---|---|
| Section E written at submit, hashed, verified | AIB §7.1, §7.2; DR-062 item 1 | `revision/runtime.py`, `revision/lockfile.py` `write_header`, `stored_document`, `body`; service `_p1` | `test_revision::test_r03…`, `test_s2meth_api::test_lockfile_hash_covers_section_c`, `test_s2rel_api::test_tampered_section_e_fails_integrity` |
| E absent for earlier revisions, still valid | DR-062 item 1 | `lockfile.body`, `_p1` schema/E consistency | `test_a_lockfile_without_section_e_stays_valid_for_working_and_is_refused_for_release` |
| Container digest information only | DR-062 item 1 | `runtime.current`, `runtime.compare` | `test_replay_on_a_different_runtime_runs_and_reports_every_difference` |
| RELEASE: P1 + E + PUBLISHED methods | DR-062; DR-056 (S2M-N-05) | `_p1_release`, `wp5 revision_port.unpublished_methods` | XS2 test (P1 finding "is DRAFT") |
| P7 reported for WORKING, blocking for RELEASE | AIB §6.3; S1 T2-12 (N-02) | `_p7`, `runs.stale_list`; migration 0013 `expected_preconditions` | `test_n02_…`, `test_no_run_fails_p7_and_p8_for_release`, `test_baseline` P7 cases |
| P8, P9 | AIB §6.3 | `_p8`, `_p9`, `runs.soft_failures` | `test_p8_soft_failures_need_waivers_and_p9_never_passes_in_s2`, XS2 test |
| GC-06 approver ≠ author kept | GC-06 | `_gc06` unchanged | `test_revision::test_r05_release_freeze_needs_another_approver_and_p7_p9` |
| Replay, identical output hashes (P-25) | AIB §7.2 item 4; S1 T2-13 | `service.replay`, `runs.replay_run` | XS2 test, `test_a_stale_run_is_replayed_from_its_evidence` |
| Tolerance comparison | AIB §7.2 item 4 | `runs.replay_run`, `_within` | `test_a_difference_within_the_method_tolerance…`, `test_a_changed_output_is_not_reproduced` |
| Runtime difference: run and report | DR-062 item 2 | `runtime.compare`, `run_runtime_differences` | `test_replay_on_a_different_runtime…` |
| N-03 tampered package hash | S1 T2-14 | `service.replay` integrity branch | `test_n03_tampered_package_hash_refuses_replay_quarantines_and_audits` |
| N-04 altered structure hash | S1 T2-15 | same | `test_n04_altered_structure_hash_is_a_structure_mismatch_and_quarantines` |
| N-10 newer method published | S1 T2-16 | replay uses section C resolutions; resolve on FROZEN refused; new draft adopts | `test_n10_a_newer_method_is_not_used_by_replay_and_only_a_new_draft_adopts_it` |
| T2-23 interlock and transitions | S1 T2-23; AIB §17.5; WP4A §12.2 | `analysis/switching.py`, `design_model/revision_port.switching_cells` | `test_s2rel_switching.py` (10 tests) |
| XS2 chain through the API | S_roadmap S2 exit | — | `test_xs2_requirement_run_evidence_working_freeze_release_refusal_replay` |
| API + screens | packet §3 | routes `revisions.py`, `runs.py`; `ui/src/design/Lifecycle.tsx`, `Replay.tsx` | `test_api_contract`, `design.test.tsx` (5 new), Playwright `design.spec.ts` |
| OI-067 | DR-057 item 2; AIB §11 | RC-082; OI-067 row | registers in sync tests |

## 3. Self-check (5 points)

1. **Requirements vs sources.** Every packet row above is traced to AIB Rev 1.1 / S1 Rev 0.2 text read in this
   session (EWO repo PDFs). Not built, as the packet says: successful RELEASE freeze, release records (S9), waivers,
   WP10 plans, replay across a real runtime upgrade in CI (S5). Not in the packet and not built: a switching screen
   (API only, S2REL-N-11).
2. **Claims vs code, line by line.** Checked each statement of §1 and §4 against the code: E is written in the same
   transaction as the header (`write_header`), the hashed E is the stored E (same dict); `return_to_draft` deletes the
   header and E cascades (test); the copy does not copy E (test); the replay writes no run row (test counts runs);
   quarantine and audit are committed before the error is raised (separate unit of work; N-03 test reads them).
3. **Tests through the real public path.** All behaviour tests go through HTTP against PostgreSQL as `peep_app`; the
   RELEASE freeze by a second person calls the service directly because the API has one local user (stated in the
   test). Tampering uses the superuser with the guarding trigger disabled only for the statement.
4. **Owner decisions word for word.** DR-062 item 1 (pin versions now; container ID information only), item 2
   (replay on newer software runs and reports), item 3 (one PR) — `DECISIONS.md` copies the card text.
5. **Defect classes swept codebase-wide.** (a) Every lockfile-hash recomputation now uses `lockfile.body` (2 sites in
   the service; the run's `lockfile_hash` deliberately stays over A–D, S2RB-N-11). (b) Every place listing the WORKING
   preconditions (DB function, test helper, revision/API tests, UI text) moved from P1–P6 to P1–P7; the dashboard's
   history lines for finished tasks keep P1–P6 as they were. (c) Every new table has tenant RLS, the tenant trigger,
   the mutability trigger and grants only to WP2 (+ read for integrity); a role test denies WP3, WP4A, WP5 and AI.

## 4. My proposals (need your OK) — S2REL-N-01…14

| ID | Topic | What I did |
|---|---|---|
| S2REL-N-01 | Section E shape | Fields `evaluator` ("peep-evaluator 1.0.0"), `unit_library` ("pint x.y.z", as the run manifest names it), `instantiation_engine`, `planner`, `python`, `numeric_stack` {numpy, pint, scipy}; optional `container_image_digest`. Lockfile schema `peep-lockfile/0.2` exactly when E is present; 0.1 = before DR-062. E is covered by the lockfile hash (and so by the content hash), not added to the content serialisation (a copy has no E until its own submit) |
| S2REL-N-02 | Version numbers | New constants `INSTANTIATION_ENGINE_VERSION = "1.0.0"` (structure service) and `PLANNER_VERSION = "1.0.0"` (analysis plan); raised whenever the same knowledge could give a different result |
| S2REL-N-03 | Container digest | Read from `PEEP_IMAGE_DIGEST` when it is a `sha256:` digest; absent otherwise. The S2 Docker stack does not set it yet, so it is absent everywhere today |
| S2REL-N-04 | Runtime staleness | A run made on software different from section E makes P7 fail (Rev 3.0 E: "current iff … runtime pins equal"). The freeze assessment value keeps the S2-RUN-b rule (S2RB-N-09) |
| S2REL-N-05 | P7 rule | No run → not met; stale run → every changed input binding (by context) and a plan change listed; WORKING records it as reported (DB function changed in 0013; evaluations stored earlier keep P1–P6) |
| S2REL-N-06 | P8 and P9 | P8: assessment FEASIBLE and current; any SOFT FAIL blocks ("needs an approved waiver; waivers are not available yet"); PREFERENCE failures do not block. P9: never met in S2 ("no verification plan model yet"), lists the evidence present. RELEASE P1 also needs E and PUBLISHED methods |
| S2REL-N-07 | Quarantine | Permanent in S2 (lifting it is a later decision); a replay of a quarantined revision is refused with LOCKFILE_INTEGRITY_FAILURE and stores no report; audit action `SECURITY:<code>`; a structure failure is reported as STRUCTURE_HASH_MISMATCH, any other as LOCKFILE_INTEGRITY_FAILURE (no new error codes) |
| S2REL-N-08 | Replay inputs | Frozen content when it gives the run's input snapshot hash, otherwise the inputs stored in the run's evidence (checked against the same hash). A run whose plan is not the frozen plan is listed as PLAN_NOT_IN_FROZEN_CONTENT and does not change the outcome; no replayable run → NOTHING_TO_REPLAY |
| S2REL-N-09 | Comparison | Same output hash → REPRODUCED; else each method output within its method's `numerical_policy.tolerance` (|a−b| ≤ max(abs, rel·max(|a|,|b|))) with the same status, and identical rule results, codes, governing points and assessment → REPRODUCED_WITHIN_TOLERANCE; else NOT_REPRODUCED. Margins are not compared on their own (they follow from the outputs). A replay writes only its report (DR-058: no run rows on FROZEN) |
| S2REL-N-10 | RELEASE check route | `GET /revisions/{id}/release-check` (IN_REVIEW only): P1–P9 exactly as a RELEASE freeze would evaluate them, without the approver check, nothing stored — so the owner can see the reasons in single-user mode (GC-06, OD-TEN-4) |
| S2REL-N-11 | Switching rules | State: all interlocks true = satisfied, false = violated, UNKNOWN/error never satisfied; PROHIBITED must violate, VALID/TRANSITIONAL must satisfy (else reported). Sequence: each step needs a declared transition, gate operations applied one by one with the interlocks checked after each, ending at the target gates. API `GET /revisions/{id}/switching?sequence=P,Z,N`; no screen in S2 |
| S2REL-N-12 | **OI-067 result** (question) | AIB §11.2 DIRECT writes the requirement value into a WP3 parameter (status SPECIFIED, provenance REQUIREMENT); PEEP S2 binds it inside the run instead (same results; the parameter grid does not show it). Options: keep as built until the write-back decision (S1 Q-18) — recommended — or write DIRECT values into WP3 now. Recorded as RC-082 |
| S2REL-N-13 | Replay routes | `POST /revisions/{id}:replay` (no If-Match, no Idempotency-Key: every call stores a new report), `GET /revisions/{id}/replays`, `GET /replays/{id}` |
| S2REL-N-14 | Tables (migration 0013) | `wp2.lockfile_runtime_pin` (M_data columns + `python_version`, `container_image_digest`); `wp2.replay_report` (RECORD, entity kind REPLAY_REPORT owned by WP2); `wp2.replay_quarantine` (registry-less RECORD) |

## 5. Discrepancies recorded (not resolved silently)

- M_data `wp2.lockfile_runtime_pin` has no Python or container columns; added (S2REL-N-14, DR-062 item 1).
- S1 §7.2 lists `replay(rev) → ReplayReport` on the WP5↔WP2 interface; built as a WP2 revision operation that calls
  WP5's port for the re-runs, because WP2 owns integrity, quarantine and the audit (module rule).
- AIB §11.2 DIRECT vs PEEP S2 (RC-082, S2REL-N-12).

## 6. Not in this PR

Successful RELEASE freeze (waivers, WP10 plans), release records (S9), lifting a quarantine, a switching screen,
asynchronous runs, write-back of run values (S1 Q-18), OI-063…066 and the carry-overs in handoff §5.2 (S2 stage review),
replay across a real software upgrade in CI (S5).
