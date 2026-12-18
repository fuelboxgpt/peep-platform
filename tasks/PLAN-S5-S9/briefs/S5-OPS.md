# S5-OPS — Backup/restore drill and security hardening

| Field | Value |
|---|---|
| Stage / stream | S5 / B (lane B is free between S6-BOMSCH and S8-PCB) |
| Branch | `task/S5-OPS` from `dev/S5` |
| Risk / build / review | medium / `builder-light` (Sonnet) / `task-reviewer` (Opus) · 1.0 d |
| Reserved | ADR-104–105 · OI-246–250 · RC-221–223 · migration 0037 |
| Brief status | DRAFT — needs card B-1 (hardening scope / hosting) |

## Goal
NFR-007 (RPO ≤ 24 h, RTO ≤ 8 h, "proven by restore drill") with a drill report; security hardening Q.2–Q.4 in the
scope the owner picks for the local install (V.4 LOCAL_SINGLE_USER).

## Scope in (sources)
- R.6: daily base backup + WAL archiving of PostgreSQL; object store versioning; restore to a consistent point using
  artefact hashes recorded in the database; orphan objects reported, never deleted. Backups encrypted (Q.3).
- Drill script: back up, destroy the volume, restore, verify — replay a frozen revision (REPRODUCED), verify the
  audit hash chain (Q.4), compare artefact hashes; time it (RTO) and state the RPO.
- Q.4 tamper check as a scheduled/CLI job: verify `platform.audit_event` chain and report the first break.
- Card B-1 a scope: secrets never in DB/logs/lockfiles (scan test), session limits, export gate by project
  classification, OI-096 (draft run reads live component rows, not section D) and OI-151 (OPEN component revision
  locked and approved in one UPDATE) fixed; OI-050 MinIO licence recorded (owner audit).
- NFR-006: per card B-2.

## Scope out
OIDC, MFA, mTLS, KMS/HSM (multi-user deployment); Q.5 (S6-INTEG).

## Files
`tools/ops/{backup,restore,drill,audit_verify}.*`, `docs/install/BACKUP.md`, `src/peep/identity/**` hardening,
`src/peep/components/` only for OI-096/151, migration 0037, `tests/db/test_s5ops_*.py`, `tasks/S5-OPS/DRILL_REPORT.md`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 restore "works" but data is wrong | LS-11 | `tests/db/test_s5ops_drill.py::test_restore_then_replay_reproduces` (serial) | drill script on a test DB | replay REPRODUCED; artefact hashes equal; chain verifies |
| KB-2 audit chain break undetected | LS-14 | `...::test_audit_verify_reports_tampered_row` | superuser edits one audit row, run verifier | names the first broken seq |
| KB-3 secret written to logs | LS-19 | `tests/db/test_s5ops_secrets.py::test_install_key_never_logged` | sign-in flow with log capture | no key, ticket or session id in logs |
| KB-4 OI-151 one-statement approval | LS-14 | `tests/db/test_s5ops_components.py::test_open_revision_cannot_lock_and_approve_at_once` | SQL as app role | refused by the database |
| KB-5 OI-096 draft run reads live rows | LS-03 | `...::test_draft_run_reads_pinned_component_revision` | run after a component edit | run uses section D values |
| KB-6 orphan object deleted | LS-10 | `tests/db/test_s5ops_drill.py::test_orphans_reported_not_deleted` | restore with an extra object | object still present; listed |

## Probes
P4 (tamper), P5 (restore of a DB built on `main`), P6 (roles).

## Done when
1. Drill report with measured RTO/RPO, machine, commit, PASS/FAIL against NFR-007.
2. Six shared tests pass; planted defects KILLED.
3. OI-050, OI-096, OI-151, OD-R-1 updated in the register (status words from the owner answers).
