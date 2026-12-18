# S8-VV — Test plans, readiness gate, measurement ingestion, acceptance, coverage, XG-6

| Field | Value |
|---|---|
| Stage / stream | S8 / D |
| Branch | `task/S8-VV` from `dev/S8` after S8-SIM merged |
| Risk / build / review | medium / `builder-light` (Sonnet) / `task-reviewer` (Opus) · 1.4 d |
| Reserved | ADR-122–123 · OI-291–295 · RC-248–250 · migrations 0052–0053 |
| Brief status | DRAFT — no own card question; VALIDATED needs the real measurement data |

## Goal
MOD-13 (L.8): plan, execute (record), evaluate and trace verification; one test execution traced to requirements in
the RTM (S8 acceptance); XG-6 check (verification evidence references the same hardware revision, firmware build and
BOM revision as the release scope).

## Scope in (sources)
- MM-13.01 plans, suites, case and procedure revisions; links to requirements (PH-05 trace links, not a new link
  table). MM-13.02 benches/equipment with `calibration_record`; MM-13.03 test configuration (hardware revision, BOM
  revision, firmware build hash).
- MM-13.04 readiness gate: expired calibration on a hazardous test → `TEST_READINESS_BLOCKED` (`CALIBRATION_EXPIRED`,
  T-VV-01); PEEP is never the safety system (C-9).
- MM-13.06 measurement ingestion through S6-INTEG (FIXTURE CSV); MM-13.07 acceptance with uncertainty guard band:
  straddling → INCONCLUSIVE (T-VV-03); criteria change after execution keeps the old result, re-evaluation makes a new
  one (T-VV-02); DUT firmware hash ≠ configuration → `CONFIGURATION_MISMATCH` (T-VV-04); upstream change after
  ACCEPTED → evidence STALE, release blocked (T-VV-05).
- MM-13.08 deviations; MM-13.09 coverage report (requirements without passing test listed).
- XG-6 check function used by S9-REL.

## Scope out
Execution dispatch to lab agents (MM-13.05 records manual executions only); HIL.

## Files
`src/peep/verification/**`, routes `verification.py`, migrations 0052–0053, `tests/db/test_s8vv_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 guard band edge | LS-02 | `tests/db/test_s8vv_api.py::test_uncertainty_straddling_limit_is_inconclusive` | evaluate at limit ± U | PASS / INCONCLUSIVE / FAIL as L.10 |
| KB-2 missing uncertainty treated as zero | LS-10 | `...::test_missing_uncertainty_is_inconclusive_or_refused` | evaluate | not PASS |
| KB-3 result rewritten after criteria change | LS-14 | `...::test_criteria_change_keeps_old_result` | change criteria, re-evaluate | two results, old unchanged |
| KB-4 calibration expiry off by one day | LS-02 | `...::test_calibration_expiring_today` | readiness on due date | rule as stated, tested both sides |
| KB-5 stale evidence still releasable | LS-14 | `...::test_upstream_change_stales_accepted_evidence` | change parameter, XG-6 / gate | STALE, blocked |
| KB-6 concurrent result writes | LS-13 | `...::test_two_evaluations_at_once_one_current` | parallel | one current result |
| KB-7 tenant leak on measurements | LS-04 | `...::test_second_tenant_cannot_read_measurements` | GET | 404 |

## Probes
P1, P2, P3, P6, P8 (requirement → test → result → RTM; XG-6 with S6-BOM and S7-BUILD records).

## Done when
1. T-VV-01…05 pass; RTM shows one FIXTURE execution traced to requirements.
2. Seven shared tests pass; planted defects KILLED.
3. G-07/G-08 matrix rows: status stated honestly (VALIDATED only with real data; else the gap recorded).
