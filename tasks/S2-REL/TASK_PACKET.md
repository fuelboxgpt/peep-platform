# S2-REL — RELEASE freeze policy, runtime pins, interlock checks, replay with integrity verification (task packet, rev 0.1)

| Field | Value |
|---|---|
| Stage | S2 (last build task) |
| Origin | S2 plan rev 0.2 §2 row 7: "RELEASE freeze policy, replay with integrity verification, interlock and transition checks; exit gate XS2"; S_roadmap S2 scope, acceptance ("replay of a frozen revision gives identical output hashes") and exit XS2 |
| Needs | S2-RUN-a (#29), S2-RUN-b (#30); GE decisions DR-058; OD-06 DR-062 |
| Author / review | Claude; independent Claude review per task; independent Claude stage review at the end of S2 (DR-061) |
| Status | APPROVED (owner, 2026-12-09, `DECISIONS.md`; DR-062) — one PR |

## 1. What it delivers (plain words)

1. Every newly submitted design revision records **which PEEP software versions** produced its numbers (lockfile
   section E).
2. A **RELEASE freeze** checks its own extra conditions (no stale results, a feasible and current assessment,
   verification evidence) and is refused with a plain reason for each one that fails. In S2 it is always refused,
   because waivers and verification plans come in later stages.
3. The evaluator checks the **switch-state rules** of the half-bridge: both switches on is forbidden; P→Z→N and N→Z→P
   are legal; a direct P↔N jump is not.
4. A frozen revision can be **replayed**: PEEP first proves nothing was tampered with, then re-runs every calculation
   run with the pinned method versions and shows whether the outputs match. Tampering quarantines the revision for
   replay and writes a security audit event.
5. One test walks the whole S2 chain through the API: requirement → allocation → run → evidence → WORKING freeze →
   RELEASE refusal → replay → match (gate XS2).

## 2. Sources

AIB Rev 1.1 §6.3 (freeze classes, P1–P9), §7.1 (lockfile sections, E fields), §7.2 (hashing, tamper detection,
deterministic replay), §17.5 (half-bridge interlock and transitions), §19 OD-06; S1 Rev 0.2 §5 steps 13–14, §8.2 tests
T2-12 (N-02), T2-13 (P-25), T2-14 (N-03), T2-15 (N-04), T2-16 (N-10), T2-23, §9.1 gate GE; CP §3.5 (freeze class
immutable; release records are separate, S9); Rev 3.0 M_data (`wp2.lockfile_runtime_pin`, `wp5.calculation_run`),
E (staleness includes runtime pins), NFR-001; DR-058 (no runs on FROZEN except replay); DR-062.

## 3. Scope (one PR)

| Item | What is built |
|---|---|
| Section E | `wp2.lockfile_runtime_pin` (M_data shape); version constants for the instantiation engine and the planner; E written at submit, included in the lockfile hash, checked by lockfile verify; lockfile schema E shape; a revision submitted before E keeps a valid A–D lockfile; container digest recorded as information when present |
| RELEASE policy | P1 for RELEASE also requires E; P7 no required result stale; P8 assessment FEASIBLE and not stale, any SOFT failure blocks (no waiver model yet); P9 not met ("no verification plan model yet, WP10"); approver ≠ author (GC-06) kept; run software record ≠ E reported |
| Interlock and transitions | the half-bridge switching states, interlock and transitions of the published topology evaluated by the production evaluator (I-6) |
| Replay | `replay(rev) → ReplayReport` (I-9): integrity verification first (lockfile hash, package hashes, structure hashes, re-instantiation, E); every calculation run of the frozen revision re-run with the pinned methods in a rolled-back scratch transaction; output hashes compared (or method tolerance); runtime differences listed (DR-062 item 2); report stored as an append-only record |
| Quarantine | integrity failure → LOCKFILE_INTEGRITY_FAILURE or STRUCTURE_HASH_MISMATCH, revision quarantined for replay, security audit event |
| API and UI | replay route and report; RELEASE freeze result with each precondition and reason; screens: Replay button and report page, RELEASE refusal reasons |
| OI-067 | DR-057 DIRECT/DERIVED meanings checked against AIB §11; differences recorded |

## 4. Tests (minimum)

N-02 (stale result: RELEASE refused listing P7; WORKING freeze succeeds and records the stale list); P-25 (replay gives
identical output hashes); N-03 (package hash tampered: LOCKFILE_INTEGRITY_FAILURE, replay refused, security audit
event); N-04 (stored structure altered: STRUCTURE_HASH_MISMATCH, quarantined); N-10 (newer method published: replay
uses the pinned version; upgrade on FROZEN rejected; only a new DRAFT adopts it); T2-23 (interlock and transitions);
section E written, hashed and verified; runtime difference reported on replay; XS2 end-to-end through the API; UI unit
tests and the Playwright workspace test extended.

## 5. Not in this task

Successful RELEASE freeze (waivers, WP10 verification plans); release records (S9); asynchronous runs; write-back of run
values (S1 Q-18); OI-063…066 and the carry-overs in handoff §5.2 (S2 stage review); replay across a real runtime upgrade
in CI (S5).
