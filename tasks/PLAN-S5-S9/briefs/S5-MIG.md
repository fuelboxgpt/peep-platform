# S5-MIG — Legacy WP3 key register and WP13 enum migration (OD-05)

| Field | Value |
|---|---|
| Stage / stream | S5 / A |
| Branch | `task/S5-MIG` from `dev/S5` |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 1.2 d |
| Reserved | ADR-102–103 · OI-241–245 · RC-218–220 · migrations 0035–0036 |
| Brief status | BLOCKED until card A-1 is answered and the legacy data (or the FIXTURE choice) is in hand |

## Goal
Roadmap S5: "migration of the legacy WP3 catalogue and WP13 enums (CP §4)"; tests "Migration tests from the WP13
starter schema". E.13: the OD-05 legacy key register is kept as knowledge-level data with grammar-validated
path-pattern selectors; resolved typed references live in a revision-scoped import resolution table (S1 §6.6).

## Scope in (sources)
- Legacy key register as a knowledge package (type per E.13; keys such as `PE.INV.V_LL_RMS`, `PARDEF:{domain}:{name}`
  map to path-pattern selectors + definition@version; SPLIT mappings as in E.13 `config.output_frequency`).
- Import: legacy rows → revision-scoped import resolution rows; each unresolved key is reported UNRESOLVED with a code,
  never guessed. `BACKUP_T` and `PE.BAT.AUTONOMY` are not merged (E.13 table).
- WP13 enum mapping (lifecycle DRAFT/IN_REVIEW/FROZEN/SUPERSEDED/REJECTED, B.137) with a migration test from the WP13
  starter schema.
- Data: the owner's legacy export, or (card A-1 b) a FIXTURE legacy set written from the key names quoted in Rev 3.0
  only — no invented values.

## Scope out
Re-keying existing PEEP data; OD-07, OD-09; the reuse library (DR-035…037).

## Files
`src/peep/parameters/legacy*.py`, `packages/legacy/**`, `src/peep/api/routes/legacy_import.py`, migrations 0035–0036,
`tests/db/test_s5mig_*.py`, `tests/contracts/test_s5mig_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 unknown legacy key defaulted or dropped | LS-10 | `tests/db/test_s5mig_api.py::test_unmapped_key_is_reported_unresolved` | import endpoint | row UNRESOLVED with code; count in the report |
| KB-2 one global key mapped onto two inverters silently | LS-05 | `...::test_ambiguous_selector_is_refused` | import into a 2-inverter design | ambiguity code listing both paths |
| KB-3 migration breaks existing rows | LS-16 | `tests/db/test_s5mig_migration.py::test_upgrade_on_populated_db_twice` | alembic upgrade on a DB with designs in every state | rows unchanged; second run no-op |
| KB-4 import into a frozen revision | LS-14 | `...::test_import_into_frozen_revision_refused` | import endpoint | `REVISION_FROZEN` |
| KB-5 resolution table readable across tenants | LS-04 | `...::test_second_tenant_cannot_read_resolution` | GET as tenant 2 | 404 |
| KB-6 enum mapping incomplete | LS-09 | `tests/contracts/test_s5mig_enums.py::test_every_wp13_value_maps` | mapping table | every WP13 value has exactly one target |

## Probes
P1, P5 (main data upgraded), P6 (frozen, tenant, repeat import idempotent).

## Done when
1. Six shared tests pass, planted defects KILLED.
2. OD-05 row updated with the owner answer (status copied exactly, LS-06); DR file for the decision.
3. Import is idempotent (same file twice → same resolution set).
4. Report of mapped / UNRESOLVED counts on the legacy (or FIXTURE) set in RESULT.
