# PH-05-CONTRACT — result (contract lock for the PH-05 worktrees)

Branch `task/PH-05-CONTRACT` from `main` `caedc5e` (PR #74 merged). Owner request 2026-12-16. Decision record ADR-090
(PROPOSED). Stage plan `tasks/PH-05/STAGE_PLAN.md`. Model: Opus (database, RBAC, state machines — ADR-089 §5).

## 1. What was built

| Item | Files |
|---|---|
| Profile + ASIL level on the variant; Mode B → A needs a new decision ref (trigger); membership roles CHECK; package type `STANDARD`; read helpers `platform.has_role`, `platform.revision_profile` | `migrations/sql/0026_ph05_profile_rbac.sql` + wrapper |
| `wp2.trace_link`, `wp2.trace_item_change`, `wp2.trace_link_confirmation`, `wp2.work_product_tag`; guard, mark-suspect, confirm-check and confirm-apply triggers; RLS, TRUNCATE guards, grants | `migrations/sql/0027_ph05_trace_suspect.sql` + wrapper |
| `wp2.review`, `wp2.review_item`, `wp2.approval_record`; round, verdict (deferred), I3 and approval triggers | `migrations/sql/0028_ph05_review_i3.sql` + wrapper |
| Variant API: profile fields on create/read; `PUT /variants/{id}/compliance-profile` (built, audited) | `src/peep/workspace/ports.py`, `service.py`; `src/peep/api/models.py`, `routes/workspace.py` |
| Locked bodies and 501 routes for WT-1 and WT-2 | `src/peep/api/models_ph05.py`, `routes/compliance.py`, `routes/standards.py`, `app.py` |
| Contracts | `contracts/openapi/peep-api.v1.json` (regenerated), `contracts/errors/error_codes.json` (+6 codes), `contracts/schemas/domain/standard_package.schema.json` (+ examples), `lockfile.schema.json` (`STANDARD`) |
| Tests | `tests/db/test_ph05_contract.py` (24), `tests/db/test_ph05_api.py` (10), `tests/contracts/test_migration_heads.py` (head 0028) |
| Records | ADR-090 file and register row (generated files rebuilt), this file, stage plan, handoff |

## 2. Discrepancies recorded (not resolved silently)

- **D-1 Profile placement.** The request said "workspace/project entities"; ADR-089 §4 (APPROVED) puts the profile on
  `ws.product_variant` and rejected a per-project profile. Built on the variant (ADR-090 item 1, owner Q-1).
- **D-2 SEooC.** ADR-089 §4 has `asil` per safety requirement plus a separate `seooc = true`; the request lists SEooC as
  an `asil_level` value. Built as a variant-level value; per-requirement ASIL is on `wp2.work_product_tag.asil`
  (QM…ASIL_D) (ADR-090 item 1, owner Q-2).
- **D-3 Stored suspect flag vs P.2 ST-1.** ST-1 forbids a stored staleness flag on RECORD rows; `is_suspect` is stored
  on CONTENT trace links as ADR-089 §4 states. ST-1 unchanged.
- **D-4 `membership.roles` existed** (0001, `text[]`, no value set, written by no service). Constrained, not added.
  The migration stops with `MIGRATION_DATA_INVALID` if a database already holds other role names.
- **D-5 Migration numbers.** The request said "0020+"; 0020–0025 are taken, so the lock is 0026–0028.

## 3. Builder notes (PROPOSED)

- PH05C-N-01: suspect marking is direct (links whose source is the changed item), not transitive (owner Q-3).
- PH05C-N-02: trace links and tags reference entities of the same revision with `ON DELETE CASCADE`; records
  (change, confirmation, review, approval) hold unvalidated subject ids so a DRAFT item can still be deleted.
- PH05C-N-03: in Mode A an approval without a review round is `SELF_APPROVED` or `REJECTED`; with a round, an
  author's own approval must say `SELF_APPROVED` (RK-17).
- PH05C-N-04: user ids in the new tables are foreign keys to `platform.user_account` (older tables leave actor ids
  unvalidated); the I3 rules need real users.
- PH05C-N-05: 501 `NOT_IMPLEMENTED` stubs sit on `main` until WT-1 / WT-2 merge (owner Q-4).

## 4. Checks (2026-12-16, Windows, PostgreSQL 16 throwaway container on port 5592)

- `ruff check src tests migrations tools`: clean. `python -m peep.api.openapi --check`: up to date.
- Targeted run (owner instruction: targeted tests only, full suite to Linux CI): see §5.

## 5. Test results

- `pytest -n 4 tests/db/test_ph05_contract.py tests/db/test_ph05_api.py tests/db/test_baseline.py
  tests/db/test_knowledge.py tests/contracts tests/golden`: **1220 passed, 1 skipped, 2 failed** — the two failures are
  the known Windows-only `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging`
  `[None]`, `[2]` (owner-accepted, PH-05-GOV DECISIONS §3).
- After renaming the review models (an OpenAPI name clash with the existing `FindingOut` / `ReviewIn`): PH-05 DB and
  API tests, schemas, registers, code sweep, migration head: **305 passed**.
- Earlier run including `tests/db/test_api.py` (before the `STANDARD` package type and the rename): 281 passed, 1
  failed (missing schema examples, since added).
- OpenAPI checked semantically against `main`: no path or schema removed or changed except `VariantIn` / `VariantOut`
  (added fields); 12 paths and 29 schemas added.

**The full suite was not run locally** (owner instruction for
this task: targeted tests here, full suite on Linux CI on the pull request; DR-087 exception as for PH-05-GOV).

## 6. Not done

- No independent review of this branch yet (DR-061 / ADR-089: `peep-i3-reviewer`, fresh session).
- WT-1 work listed in the stage plan: lockfile pin of the profile at freeze, copying links and tags into a child draft,
  change producers, the Mode B RELEASE gate, the route bodies.
