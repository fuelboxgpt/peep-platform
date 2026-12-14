# S4-FIX decisions

## Pre-build card (owner, 2026-12-14 21:01 IST: "S4-FIX: 1a 2a 3a 4a 5a 6a 7a 8a — go ahead and build S4-FIX")

Card: `tasks/S4-FIX/PREBUILD.md`. All answers (a):

| Q | Answer | Build to |
|---|---|---|
| Q1 OI-178 | (a) | `slot` key in the existing selector filter (string, comma-separated slot names, exact match on the slot name); no contract or migration change; T-type TC-04 as two rules (outer S1,S4; inner S2,S3) in new `topo.inverters` 2.19.0 (`inv.ttype3l/common_emitter` 1.1.0) in a packages-only commit |
| Q2 OI-152 | (a) | a run with any stale result is not current; a WORKING freeze no longer accepts it as current |
| Q3 OI-153 | (a) | test with definitions from `params.core` and `params.magnetics`; R11–R13 re-planted and KILLED |
| Q4 OI-156 | (a) | refuse an out-of-domain index with PATH_NOT_FOUND; stored rows untouched |
| Q5 PR-S4LOUT-006 / OI-202 | (a) | r03/r04/r06 independent, `serial` marks removed, serial count 6 → 3 |
| Q6 SG-7 | (a) | copper area by method output name `a_cu`; neutral docstrings; contract test bans `vsi2l`/`npc3l`/`ttype3l` in `src/` outside frozen kernels |
| Q7 criterion 3 | (a) | the grep excludes `src/peep/analysis/methods/kernels/`; recorded in DR-086 and S4_PLAN §6 |
| Q8 process | (a) | builder agent builds, full suite before the code commit, then an independent `task-reviewer` agent (no authoring context) before the PR |

## S4-REVIEW pre-decisions (owner, 2026-12-14 21:01 IST)

- **SR-1 (a):** S4-REVIEW also reviews each S4 task's change set independently (one report, a section per task).
- **SR-2 (a):** a separate Claude reviewer session / sub-agent per DR-061; no Codex.
- **SR-3 (a):** WP4A AT-02, AT-06, AT-17, NT-04, NT-05, NT-09, NT-10, NT-11 are mapped as "not checkable".

## End-of-task notes for the owner (S4FIX-N-xx)

(written by the builder, 2026-12-14; all PROPOSED — each needs your answer; the first option is the one built or
recommended)

| ID | What was decided while building, in plain words | Options (built / recommended first) | Impact |
|---|---|---|---|
| S4FIX-N-01 | The T-type needs two rule keys for its two TC-04 rules (one key per rule and stage). The inner positions S2, S3 use exactly the Rev 3.0 TC-04 formula, so they keep the key `TC-04`; the outer positions S1, S4 get `ttype.tc04_outer` (as the NPC clamp rule is `npc.tc04_clamp`) | (a) `TC-04` inner + `ttype.tc04_outer` outer (built); (b) `TC-04` outer + `ttype.tc04_inner` inner; (c) two new keys `ttype.tc04_outer` / `ttype.tc04_inner`, no `TC-04` on the T-type | The keys show in results, selection criteria and the verdict's coverage line. (b) or (c) means a new topology revision 1.2.0 (1.1.0 stays published) |
| S4FIX-N-02 | A slot filter that is malformed (empty, an empty or repeated name, a name with a space) or names a slot that selects nothing of the rule's role (e.g. `S9`, or `S10` when it is a diode) is refused when the rule is instantiated (ALLOCATION_TARGET_INVALID, 422); later, if the structure changes so a named slot selects nothing, the freeze reports the instances as stale (P1) | (a) refuse (built); (b) instantiate on the slots that are found, silently | (a) a rule never covers fewer positions than it names; (b) a typo in a package would drop positions from a check without any message |
| S4FIX-N-03 | Your answer Q3 said "R11–R13 re-planted and KILLED". R12 and R13 are now KILLED. R11 (the pin loop ignores the extra definitions of the allocation) **cannot be caught by any test**: the same function runs again right after the instance is stored, and that second call reads every definition the first one would have pinned, so the final pins are always the same (RESULT_r1.md, planted-bug table) | (a) accept R11 as an equivalent defect and close OI-153 (recommended); (b) in a later code task, remove the first call or its `extra` argument (it changes nothing observable); (c) keep OI-153 open | (a) no change; (b) a small code simplification outside this task's "test only" answer; (c) OI-153 stays on the S4 exit list |
| S4FIX-N-04 | The expression evaluator has its own `objects(...)` selector (`evaluator/values.py`). It does not read the new `slot` key. Today no run gives the evaluator a design structure (only the GD-01 spike tests do), and topology rules are selected by the rule-instance service, which does read it. Recorded as OI-194 | (a) record it now, add `slot` there when a rule expression selects objects over a real structure (recommended); (b) add it now | (a) nothing changes today; a future rule using `objects()` with `slot` would need it; (b) a change in the evaluator now, with no caller to test it through |
| S4FIX-N-05 | Where the OI-152 fix sits: in WP5's run port (`runs.latest_run`, which the freeze reads, and `runs.stale_list`, which writes the P7 lines), not in `revision/service.py`. The field text of `current` in the API was **not** changed: it already says "a run with a stale result is never current" (now true); its words "run level (S2, unchanged)" are now out of date, but changing them would change the OpenAPI contract file | (a) keep the API text as it is (built); (b) update the description in a later contract change | (a) no contract change; (b) one regenerated `contracts/openapi/peep-api.v1.json` |
| S4FIX-N-06 | The index check is in the shared terminal lookup, so the I-2 path resolver gives PATH_NOT_FOUND for an out-of-domain terminal too, and a terminal path with two index values (`AC[A,B]`) is refused the same way. A frozen revision answers REVISION_FROZEN first, as before | (a) as built; (b) only the NOT_CONNECTED route | (a) one consistent answer for a terminal path that does not exist |
| S4FIX-N-08 | The sweep for the KB-5 kind of defect (a test that depends on what other tests published before it) ran every DB test with a SYSTEM copy of every shipped package already in the database, as `test_ui01b_api.py` leaves it. Six more tests fail then (names in OI-195); today they pass only because of test order. Your answer Q5 named three tests, so these six are recorded, not changed. (My first KB-5 test version itself published such copies into the shared database and so made two of them fail in the full suite; it now uses a private database.) | (a) fix them in a test-maintenance task, each on its own database with the new `private_database` fixture (recommended); (b) mark them `serial`; (c) leave them | (a) no more order dependence in the DB suite; (b) a slower serial part; (c) CI can fail at random when the test order changes |
| S4FIX-N-07 | KB-6 "a_cu from another binding": no shipped design has two bindings that produce `a_cu`, so that half is tested on the function the selection service calls (`winding_check`) with FIXTURE outputs; the "another context" half is tested through the API (the S3-SEL core search) | (a) accept (built); (b) a later test with a two-inverter FIXTURE design through the API | (a) one test not through the public path (README self-check 3), said here; (b) a slow test with two stages, planned analyses and a selection |

## Owner answers to S4FIX-N-01…08 (2026-12-15 ~01:55 IST, two cards in the chat after the PR #66 merge)

All eight answered with the first option (as built / recommended):

| ID | Answer | Effect |
|---|---|---|
| S4FIX-N-01 | (a) | T-type keeps `TC-04` on the inner positions S2, S3 and `ttype.tc04_outer` on the outer S1, S4; no new topology revision |
| S4FIX-N-02 | (a) | a malformed slot list or a named slot that selects nothing is refused (ALLOCATION_TARGET_INVALID, 422); later structure changes report the instances stale |
| S4FIX-N-03 | (a) | R11 accepted as an equivalent defect (no test can observe it); **OI-153 closed**; this also settles review finding PR-S4FIX-001 (R11 wording) |
| S4FIX-N-04 | (a) | OI-194 stays open: add `slot` to the evaluator's `objects()` when a rule expression first selects objects over a bound structure |
| S4FIX-N-05 | (a) | API field text of `current` kept as is; no contract change |
| S4FIX-N-06 | (a) | the index check stays in the shared terminal lookup (one PATH_NOT_FOUND answer on every route) |
| S4FIX-N-07 | (a) | the `a_cu` other-binding half stays tested on `winding_check` directly, as recorded |
| S4FIX-N-08 | (a) | OI-195 stays open, to be fixed in a later test-maintenance task (each of the six tests on its own `private_database`) |

DR-086 stays PROPOSED until the S4 stage review (S4-REVIEW), like DR-077…082. Nothing from S4-FIX is left for the owner.

**Found after the merge (2026-12-15): OI-196.** The change-set contract test of this task also selects the PR #66 merge
commit (its body starts with "S4-FIX:") and fails in a checkout with full history; CI is shallow and skips it. Recorded
OPEN; fix (`--no-merges`) is a separate small code task.
