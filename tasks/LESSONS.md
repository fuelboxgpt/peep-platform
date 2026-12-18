# Lessons learned: recurring review findings (checklist)

Purpose: stop the defects that independent reviewers keep finding. Source: 135 review files under `tasks/*/` (CL, S1-S4, OPS, PKG, UI, WP-05, WT, stage reviews R1/R2), 757 findings.
Rule: builders self-check every item in the Checklist before hand-over; reviewers check them first and add a new type when a finding fits none.
Date: 2026-12-18. Counts are from a keyword grouping of finding text, spot-checked by hand; read them as +/- 15 %.

Severity letters: C = CRITICAL/Blocker, Ma = MAJOR, Mi = MINOR, O = OBSERVATION. IDs are `<finding id> (<task folder>)`.
58 of the 135 review files ended REWORK or REJECT; the other verdicts were ACCEPT, PASS or a human-decision stop.

## Checklist

LS-01. Prove each test can fail: plant the defect or revert the fix and watch the test go red; assert the content, not only the status code or state. And run the tests you claim.
  Count 86 (C0 Ma6 Mi55 O25). PR-PH-05-GOV-003 (PH-05-GOV), PR-PH-05-STAGE-R2-FIX1-001 (PH-05-STAGE-R2-FIX1), FND-001 (WP-05-003-UI).

LS-02. Test numeric and physical edges: units, limits, NaN/inf, sign, exact-equality tests, and "out of validity" inputs must never give FEASIBLE or PASS.
  Count 67 (C0 Ma13 Mi31 O23). PR-S2EVAL-002 (S2-EVAL), PR-S3MAG-001 (S3-MAG), PR-S3THERM-001 (S3-THERM).

LS-03. Hash and compare only stable content: include every content field, sort in a fixed order, leave out anything that changes per run, and key by revision as well as name.
  Count 57 (C1 Ma13 Mi18 O25). CX-CL-11e-D-001 (CL-11e), PR-CL-11b-005 (CL-11b), PR-S1-101 (S1).

LS-04. For every new table, grant, role and reference, check the tenant on both sides and test a second tenant (and the SYSTEM rows) trying to read or write it.
  Count 55 (C1 Ma14 Mi28 O12). PR-CL-11b-001 (CL-11b), PR-CL-11a-001 (CL-11a), PR-CL-11a-003 (CL-11a).

LS-05. Compare your work line by line with the source text (architecture part, WP4A, ADR, packet) and list every departure as a NEW item or a discrepancy.
  Count 49 (C2 Ma9 Mi27 O11). CX-CL-07-D-002 (CL-07), PR-CL-11b-007 (CL-11b), CX-CL0102-D-005 (CL-01-02).

LS-06. Copy status words (APPROVED, PROPOSED, ACCEPTED) from the register and the owner's recorded answer; never write APPROVED for what the owner has not decided, and record every owner answer in the register and a DR file.
  Count 49 (C0 Ma3 Mi28 O18). CX-CL-03-06-D-002 (CL-03-06), FND-004 (PH-05-CONTRACT-A1), PR-S1-105 (S1).

LS-07. After a change, sweep every copy of the same fact: handoff, STATUS, docstrings, comments, counts, timestamps, and generated files and PDFs.
  Count 45 (C1 Ma0 Mi20 O24). PR-CL04B-102 (CL-04b), PR-S4FIX-005 (S4-FIX), PR-PH-05-STAGE-R2-FIX1-011 (PH-05-STAGE-R2-FIX1).

LS-08. Before the commit, run ruff and the area tests (and, when you touch it, the Docker, Windows or CI path); declare new dependencies; name the tests that ran in the commit message. The pre-commit hook (`git config core.hooksPath .githooks`) runs ruff with the CI-pinned version; never bypass it (PR #106/#107 failed CI on an unchecked ruff rule, 18 Dec).
  Count 40 (C1 Ma6 Mi11 O22). PR-PKG01-001 (PKG-01), PR-S1CX-001 (S1-CX), FND-002 (WP-05-003-UI).

LS-09. Walk the packet's Done-when and acceptance list item by item and tick each against code and a test; if something is deferred, write the deferral and reason down.
  Count 34 (C3 Ma14 Mi12 O5). CX-CL-11d-D-001 (CL-11d), CX-CL-11e-D-004 (CL-11e), FND-001 (WP-05-001-CORE).

LS-10. Never default an UNKNOWN or missing value and never pick one silently; refuse it or report it with a code.
  Count 34 (C0 Ma9 Mi13 O12). PR-S3COMP-002 (S3-COMP), PR-S2RUNA-001 (S2-RUN), FND-006 (WP-05-001-CORE).

LS-11. Check each claim in RESULT and STATUS against a run before hand-over (counts, "Met", "reproduces"); state what you did not test.
  Count 33 (C1 Ma3 Mi16 O13). PR-CL-11b-017 (CL-11b), PR-GD01-001 (GD-01), CX-CL-03-06-D-001 (CL-03-06).

LS-12. Validate input at the edge (type, range, format, huge numbers) and return a catalogued error code, never a raw database or Python exception or a 500.
  Count 23 (C0 Ma2 Mi16 O5). PR-CL-11b-012 (CL-11b), PR-S2RUNA-003 (S2-RUN), PR-S3PLAN-002 (S3-PLAN).

LS-13. Make every write safe for two callers at once: row lock, advisory lock, unique constraint or ON CONFLICT, and a test with a second caller; check idempotency under retry.
  Count 21 (C0 Ma11 Mi6 O4). PR-CL-11a-004 (CL-11a), CX-CL-11e-D-003 (CL-11e), CX-CL-11c-D-004 (CL-11c).

LS-14. Enforce each safety or independence rule in the service and in the database, then try to get round it (another role, a withdrawn sign-off, an old record).
  Count 19 (C1 Ma7 Mi8 O3). FND-003 (WP-05-001-CORE), PR-CL04B-001 (CL-04b), FND-008 (WP-05-001-CORE).

LS-15. Open the screen with stale, empty, other-design and refused data, and check that what is shown matches the server's answer.
  Count 18 (C0 Ma1 Mi12 O5). PR-UI02-001 (UI-02), PR-UI02-003 (UI-02), PR-UI02-018 (UI-02).

LS-16. Run each migration on a database that already holds data (and twice); check the backfill for rows in every state.
  Count 18 (C0 Ma2 Mi12 O4). PR-PH-05-STAGE-R1-FIX1-001 (PH-05-STAGE-R1-FIX1), PR-PH-05-STAGE-R1-FIX1-006 (same), PR-PH-05-STAGE-R2-FIX1-008 (PH-05-STAGE-R2-FIX1).

LS-17. After fixing a finding, re-run the original probe and look for the neighbour case the fix leaves open or breaks.
  Count 9 (C0 Ma2 Mi5 O2). FND-001 (WT-4-DASHBOARD), FND-001 (PH-05-CONTRACT-A1), FND-007 (WT-4-DASHBOARD).

LS-18. Follow the task process: brief and task ID in the ADR-089 scheme, decision record, review filed under the agreed name and folder.
  Count 9 (C0 Ma2 Mi5 O2). FND-001 (WT-4-DASHBOARD), FND-002 (WT-4-DASHBOARD), PR-PKG01-011 (PKG-01).

LS-19. Escape or validate every value that reaches the browser, a file path or a shell command; check host and origin rules on every route.
  Count 8 (C0 Ma1 Mi3 O4). PR-PH-05-GOV-001 (PH-05-GOV), PR-UI01A-004 (UI-01), PR-CL07B-005 (CL-07b).

LS-20. State the size and time limits: no unbounded lists, a time budget with headroom, and what happens to unsaved input.
  Count 5 (C0 Ma0 Mi1 O4). PR-S3ENV-007 (S3-ENV), PR-S3SEL-010 (S3-SEL), PR-UI01B-019 (UI-01).

LS-21. Catch-all (not ranked): a rule is wrong at one edge case that fits no type above. Reviewers: when two such findings share a cause, split out a new LS item.
  Count 78 (C1 Ma5 Mi34 O38). CX-CL-11e-D-002 (CL-11e), CX-CL-11c-D-001 (CL-11c), PR-S3SEL-001 (S3).

LS-22. Read the "slowest 20 durations" list in your PR's CI log: any test over 200 s (limit 300 s) is fixed in the same PR (smaller page size, fewer repeats), never left to time out later. Example: test_ui01b_api paging test 203 → 279 s → timeout on PR #106, 18 Dec.

LS-23. Every step that touches untrusted content runs under the stated limits — parser, schema check, summary and the error path, not only the parser; consumers read uploads only through `integration.ports.parse_sandboxed`. A guard that bounds input (pre-scan, regex, validator) must itself be linear and non-recursive: test it at the size limit under a time limit. Examples: PR-S6-INTEG-001 (schema check in the API process, 3 MB file exhausted memory), PR-S6-SCH-013 (quadratic regex pre-scan), PR-S6-SCH-014 (recursive body check), 18 Dec.

LS-24. An approval or waiver names what it approves and lapses when that changes (main part, mode, role); an approval copied into a child draft counts only if it meets the child's rules; every route that grants a release exception applies the Mode B role rule; a release check re-evaluates the rule, never trusts a status column. Examples: PR-S6-BOM-002/003/019/028, 18 Dec.

LS-25. LS-12 covers every value that reaches SQL: request bodies, path and query parameters on read routes too. A new database CHECK limit is also enforced at the API with a catalogued code, or the CHECK becomes a new 500. Before hand-over run the shared sweeps `tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id` (add your path-param names) and the PH-05 upgrade test; DB tests count only when run with PEEP_TEST_DSN set. Examples: REV-S7-CAT-R2 FND-009, PR-S6-SCH-015/021/022, PR-S6-BOM-001, PR #109 CI, 18 Dec.

## Top 5 by cost

Cost = number of REWORK/REJECT review files in which the type has a MAJOR or CRITICAL finding.

1. LS-09 Done-when items not built or not tested: 13 rework reviews, 3 CRITICAL; the largest single cause of a failed round.
2. LS-13 Writes not safe under two callers: 11 rework reviews, 11 MAJOR; nearly every one forced a code change and a new concurrency test.
3. LS-03 Hash or identity depends on order or leaves out a field: 10 rework reviews; breaks freeze and replay, so it reopens frozen work.
4. LS-04 Tenant and role gaps in tables and grants: 8 rework reviews (22 rework reviews overall), including one CRITICAL.
5. LS-02 Numeric and physical edge cases (wrong FEASIBLE or PASS): 8 rework reviews; found late, by reviewer probes.

Not in the top 5 but worth noting: LS-01 appears in 32 rework reviews, almost always as a MINOR that rides along with a MAJOR; fix it to shorten later rounds.
