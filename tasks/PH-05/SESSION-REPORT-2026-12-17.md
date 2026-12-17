# PH-05 coordination session report, 2026-12-16 to 2026-12-17

Written for the owner. Times are IST. PR open/merge times come from GitHub (measured). Cycle times per step are
estimates from the session (marked "est."); the session kept no stopwatch.

## 1. What was done, in order

| When (IST) | What | Why it took the time it took |
|---|---|---|
| 12-16 ~18:00 | PH-05 wave built: WP-05-001 core (PR 90), WP-05-002 standards (PR 85), WP-05-003 UI (PR 83), WT-4 dashboard (PR 87), amendment A1 (PR 84) opened between 17:58 and 01:14 | Five builders worked in parallel; none could merge before an independent review. |
| 12-16 evening to 12-17 03:00 | Round-1 reviews: all five came back REWORK_REQUIRED | Reviewers plant their own defects and probe; each review est. 35-45 min. |
| 12-16 20:04 | PR 85 (standards) merged after 3 review rounds | Round 2 and 3 each needed a fix round (est. 35 min) and a CI run (est. 20 min). |
| 12-16 22:01 | PR 87 (dashboard) merged after 3 rounds | Same loop; two fix rounds. |
| 12-16 23:31 | PR 84 (amendment A1) merged after 3 rounds | Hand-resolved a merge conflict with dev; round 2 found a Major (UNKNOWN lockfile rule) needing owner answers A-21..A-24. |
| 12-16 22:00-22:45 | PR 92 records merged | Side task run in parallel. |
| 12-17 01:14 to 17:27 | PR 90 (WP-05-001 core) merged after 3 review rounds plus a fourth, review-less, fix round | Largest package. Each round found real defects (below). A builder then sat for ~3 hours on a wide local test run that never finished (see section 3). Owner answers needed between rounds. |
| 12-17 17:58 (12-16) to 17:28 | PR 83 (UI) merged | Blocked until A1 merged, then needed its own fix rounds; merged after PR 90 as planned. |
| 12-17 18:23 | PR 94 records merged (D-6/D-7, HANDOFF) | CI run est. 20 min. |
| 12-17 ~18:25 | Stage review round 1 started, stopped by the owner after ~1 hour | No review file written. Not done. |

Total from first PR to last task merge: about 40 hours of wall time over two days, of which the owner-visible
"active" work was a small part; most was waiting.

## 2. Where the time went (est.)

1. **CI**: a full-suite run is about 20 minutes. Every push to a PR restarts it, including a push that only adds a
   review file. About 15 CI runs happened.
2. **Reviews**: 13 independent reviews at est. 35-60 minutes each, about 10-11 hours in total, run mostly one after
   another per task.
3. **Fix rounds**: about 10 at est. 35 minutes to 3 hours each. WP-05-001 round 2 and 3 were the longest.
4. **Owner questions**: each round needed answers before the next could start; the answers waited for the owner.
5. **Dependency chain**: A1, then WP-05-001, then WP-05-003 (UI needs the core's routes): these could not overlap.
6. **Coordinator mistakes**: A1's fix round was already pushed and I missed it at first, so the PR sat conflicted;
   I resolved the conflict by hand, which cost one more CI run. I also re-ran CI twice for review-file pushes.
7. **A stuck builder**: the WP-05-001 builder ran a wide local test set (tests/db, tests/api, tests/contracts,
   tests/golden) on a Windows machine where the full suite is impractical; it never finished and held the branch
   for about 3 hours before I noticed the files had not changed since 13:07. I should have checked its file
   timestamps after the first hour.

## 3. Findings of the reviews (all rounds)

- **WP-05-002 standards**: R1 REWORK, R2 REWORK, R3 PASS. Open Minors: FND-016 (one-line CI image check), FND-017
  (reword the `source_ref`).
- **WT-4 dashboard**: R1 REWORK (wave-ID mapping), R2 REWORK (six findings), R3 PASS with two Minor findings open.
- **A1 (ADR-092)**: R1 REWORK (seven findings), R2 REWORK (1 Major: no lockfile rule for UNKNOWN profile; 4 Minor),
  R3 PASS with five Minor open.
- **WP-05-001 core**: R1 REWORK (FND-001..013), R2 REWORK (FND-014 Blocker: suspect-link re-trace could be bypassed
  by deleting the supporting requirement; FND-015: ASIL could be lowered after review; FND-016: non-person accounts
  could sign; FND-017: CI shard failure from shared database), R3 REWORK (FND-022 Major: "the changer" only the newest
  change's user; FND-023: AUTHOR check missing on system-root; FND-024: test gaps; FND-025: ASIL guard missing for
  delete+insert; FND-026: owner-answer rows with extra wording). The R3 fixes were merged without a fourth full review
  by owner answer A-39, CI green. Planted defects S12 and S18 still have no tests.
- **WP-05-003 UI**: R1 REWORK, R2 REWORK (FND-011: seven planted defects survived the UI tests; FND-012: stale
  traceability; FND-013: UNKNOWN designs), fix round 3 killed all 12 plants; merged without a third review by owner answer.
  The R1 review file for WP-05-003 (`REV-WP-05-003-UI-R1.md`) is not on `dev/PH-05` under that name; it was written
  as REV-WT-3-R1 on the task branch.

## 4. Decisions

- **Owner answers** A-01..A-40 and D-6, D-7 are in `tasks/PH-05/OWNER-ANSWERS-R1.md`. The ones this session added:
  A-21 UNKNOWN revision gets lockfile 0.2 without pin; A-22 only people count toward "two or more"; A-23 Mode A on an
  UNKNOWN revision of a Mode B variant needs a decision reference; A-24 Mode B writes need AUTHOR; A-25 only an
  APPROVER lowers an ASIL and a change reopens review; A-26 reviewer/approver/safety manager must be people in Mode B;
  A-27 re-trace rule also in the database; A-28 keep `wp2.revision_profile_set`; A-29 pre-0029 revision re-submits
  for a 0.3 lockfile; A-30 all Mode B content writes need AUTHOR; A-31 administrator adds only own-tenant accounts;
  A-32 SEooC child drafts allowed and copy the assumptions of use; A-33 builder proposals confirmed (`account_kind`,
  install command, review-time AUTHOR check dropped); A-34 gate codes confirmed, 14 content kinds without producers keep
  Mode B release blocked; A-35 `decision_ref` form check only; A-36/A-40 rows cut to the owner's words; A-37 changer =
  everyone since last confirmation; A-38 A-30 covers every module; A-39 fix FND-022..025 then merge;
  D-6 UNKNOWN designs get Mode B forms; D-7 add the missing UI cases.
- **Merge rule used**: coordinator merged task PRs into `dev/PH-05` after PASS (or an owner answer to merge) and green
  CI; the owner merges `dev/PH-05` into `main`.
- **Still PROPOSED, waiting for the owner**: N-03, N-06, N-10, N-11, N-13..N-24 (WP-05-001), N-10..N-15 (WP-05-003).
- **Unanswered**: D-12 (which S5 items belong to PH-05); WP ID for WT-4; fix-branch naming rule; whether a read route
  for a design's compliance record (UI Q-3) and `account_kind` on `MembershipOut` (Q-4) are wanted; who installs
  standards (`GET /standards` is empty until `python -m peep.knowledge.standards` runs).

## 5. Why the dashboard and the reviews look messy

- The dashboard (`tools/dashboard/status.py`) maps work to wave IDs (WT-1..WT-4, S5); the tasks were also known by
  WP IDs (WP-05-001..003), review round numbers, and PR numbers. Three naming schemes ran side by side, and fix
  branches had no naming rule. D-12 and "WP ID for WT-4" are still open, so the dashboard shows WT-1, WT-2, WT-3 at
  100% but cannot say whether PH-05 itself is closed.
- Review files sit in per-task folders under two names (`REV-WT-3-R1` vs `REV-WP-05-003-UI-R2`), some are on the
  task branch, some on `dev/PH-05`. A reader cannot see "which rounds happened" in one place.
- Only the stage review is missing; the dashboard cannot show it because it has not run.

## 6. How to avoid this going forward

1. **One ID per task**, fixed before the build starts, used for the branch, the folder, the PR title, the review files
   and the dashboard. Decide D-12 and the fix-branch naming rule first.
2. **Settle the contract first.** A1 was a late amendment that blocked the chain. Review the contract before any builder
   starts, so the core and the UI build against a stable one.
3. **Owner answers in one batch per round**, with a recommended option; do not let a builder wait on a single answer.
4. **Review the weak spots first**: ask the reviewer for the planted-defect survivors and the Blockers first, so a round
   ends with fewer Minors that need another round.
5. **Do not push review files onto a PR whose CI is already green**; carry them in the records PR instead. Each push
   costs 20 minutes.
6. **Run only the task's own tests locally**; the wide run belongs in CI. Check a background builder's file timestamps
   after one hour, not three.
7. **Use more parallel builders per round** only for tasks with no shared files; the chain A1 -> core -> UI is
   serial by nature.
8. **Allow review PASS with open Minors** by default and track them in one list; two of the six rounds here only
   existed for Minor findings.
9. **Keep worktrees to what is active.** About 25 worktrees accumulated; remove one when its PR merges.
