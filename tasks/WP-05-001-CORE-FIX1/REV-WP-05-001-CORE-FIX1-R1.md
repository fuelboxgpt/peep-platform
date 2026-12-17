# Review — WP-05-001-CORE-FIX1 — install command grants roles on a single-user install — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (task review, Opus), no part in the authoring (DR-061); 2026-12-17 |
| Reviewed branch / commit | `task/WP-05-001-CORE-FIX1` 176ae64 (PR #97 into `dev/PH-05`), diff `417219d..176ae64` |
| Inputs read | The change set (11 files) and each changed file in full: `migrations/sql/0030_install_roles.sql`, `migrations/versions/0030_install_roles.py`, `src/peep/identity/install.py`, `src/peep/identity/rbac.py`, `docs/install/WINDOWS_DOCKER_DESKTOP.md` §3a, `tests/db/test_wp05_001_core_fix1.py`, `tests/api/test_wp05_001_core_fix1_cli.py`, `tests/contracts/test_migration_heads.py`, `tasks/WP-05-001-CORE-FIX1/{TASK_BRIEF,DECISIONS}.md`; `RESULT_r1.md` only after my own runs. Touched files: `migrations/sql/0029_ph05_a1_core.sql` §4 (the function 0030 replaces, the deferred membership check, the ownership/grants of `tr_role_change_check`); `migrations/sql/0001_platform_ws_wp2_baseline.sql:717` (grants of `peep_identity` on `platform.user_account` / `membership`, for the direct-SQL probes); `src/peep/identity/local.py` (`AUTH_MODE`, `bootstrap`, which writes `home_tenant_id`); `src/peep/api/settings.py` (`Settings.from_env`, the `PEEP_AUTH_MODE` check the command repeats); `src/peep/db/session.py` (`unit_of_work`, role and tenant setting); `tests/db/conftest.py` (DSN, migration of a fresh database); `tests/db/test_wp05_001_wt1_core.py` (the `set_roles` tests TC-PLT-501…504, 517, and fixtures `User`, `as_superuser`, `revision`); `docker-compose.yml`, `tools/install/new_env.py`, `tools/install/windows/install.ps1` (that `.env` carries `PEEP_AUTH_MODE`); `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md` lines 212–235 (grep only: the `changed_by` rule text); `CLAUDE.md`, `tasks/README.md` (probe types), `tasks/templates/REVIEW_TEMPLATE.md`. |
| Environment | Worktree `C:\PEEP\worktrees\wt-core-fix1`, `PYTHONPATH=C:/PEEP/worktrees/wt-core-fix1/src` (checked: `peep.__file__` = `C:\PEEP\worktrees\wt-core-fix1\src\peep\__init__.py`); throwaway `postgres:16` container `rev-corefix1-pg` on 127.0.0.1:55437 (never `peep-platform-db-1`). Planted defects in a `git archive 176ae64` copy in the scratchpad, one at a time, reverted after each run. |
| Verdict | **PASS with Minors** (template outcome: ACCEPT_WITH_OBSERVATIONS — no Blocker or Major; three Minor findings, one owner question) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/db/test_wp05_001_core_fix1.py tests/api/test_wp05_001_core_fix1_cli.py tests/contracts/test_migration_heads.py` | `22 passed, 1 warning in 27.47s` |
| 2 | Neighbouring area: `pytest -q tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_contract.py tests/api/test_api_contract.py tests/contracts` | `2 failed, 1378 passed, 1 skipped, 1 warning in 946.72s`. The 2 failures are `tests/contracts/test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]`: pytest-timeout on Windows ends the child run at the timeout (`assert '1 failed, 1 passed' in '+++ Timeout +++ … time.sleep(30) …'`). The file is not in the change set and does not import `peep`; environment, not this task. Full suite: CI's job (owner rule), not run here. |
| 3 | `ruff check src tests migrations tools` | `All checks passed!` |
| 4 | `python -m peep.api.openapi --check` | `openapi: up to date` (no route added, as D-01 requires) |
| 5 | register IDs: duplicates | `tests/contracts/test_registers_in_sync.py` passed inside run 2 (registers not edited) |
| 6 | migration chain, one head | `test_the_migration_chain_has_exactly_one_head` passed: head `0030`, `0030 → 0029 → 0028 …` |
| 7 | `git diff --stat 417219d..176ae64` | `migrations/sql/0029_ph05_a1_core.sql` not in the change set (0029 untouched) |
| 8 | Trigger body: `sed` of `tr_role_change_check` from 0029 and 0030, `diff` | Only three differences: `CREATE` → `CREATE OR REPLACE`; `DECLARE accounts uuid[];`; the new `ELSIF NEW.basis = 'INSTALL_ROLES' THEN … END IF;` branch (17 lines). INSTALL, MEMBER (A-03, A-31) and A-26 parts are byte-identical to 0029. `CREATE OR REPLACE` keeps the owner `peep_integrity` (SECURITY DEFINER) set by 0029. |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type (reviewer's) | Shared test caught it? |
|---|---|---|---|---|
| K1 | `…::test_the_roles_command_is_refused_when_the_tenant_has_two_accounts` | passed | M08: service `accounts != {user_id}` → `user_id not in accounts` | yes, KILLED by the K1 test |
| K2 | `…::test_the_database_refuses_install_roles_unless_the_tenant_has_exactly_one_local_account` | passed | M01: trigger auth-mode condition removed; M03: trigger `accounts IS DISTINCT FROM ARRAY[user]` → `NOT user = ANY(accounts)`; M05: changer CHECK lets INSTALL_ROLES carry a changer | yes, all three KILLED by the K2 test |
| K3 | `tests/api/test_wp05_001_core_fix1_cli.py`, `…::test_the_roles_command_is_refused_for_an_account_not_signing_in_locally` | passed | M15: `PEEP_AUTH_MODE` check off; M16: check made case-insensitive; M06: account `auth_mode` check off | yes (M15, M16 by the CLI test; M06 by the account test) |
| K4 | `…::test_the_roles_command_refuses_bad_role_sets` | passed | M12: repeated roles accepted; M17: `parse_roles` upper-cases | yes (both KILLED by the K4 test). M09 (service "APPROVER or ADMINISTRATOR stays" off) passes the K4 test because the deferred 0029 check refuses with the same code; it is killed by `test_the_service_refuses_a_role_set_without_an_administering_role` — acceptable, the bug type is still refused end to end. |
| K5 | `…::test_the_roles_command_replaces_the_role_set_of_the_only_account_and_records_it` | passed | M10: record with changer; M11: no audit event | yes, both KILLED by the K5 test |

## Probes (P1…P8)

Direct-SQL probes ran as the app roles through `unit_of_work` on a fresh database migrated to head
(scratchpad `probe.py`); command probes through `install.main` with the install's environment (scratchpad
`tests/db/test_reviewer_probe.py` in a copy). All data FIXTURE.

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P1 / P6 | `INSTALL_ROLES` record + membership inserted as `peep_ws`, `peep_wp2` | `InsufficientPrivilege: permission denied for table membership` (both) | no |
| P6 | Tenant whose one home account `a` is joined by a member `b` whose home tenant is another tenant (membership written around the triggers); `INSTALL_ROLES` for `a` as `peep_identity` | `ROLE_CHANGE_REFUSED: INSTALL_ROLES needs a tenant with exactly one user account (accounts of the tenant plus members), user a86380f8-…; the tenant has 2` | no |
| P6 | Empty tenant; `INSTALL_ROLES` for the sole account of another tenant | `… the tenant has 0` refused | no |
| P6 | Tenant GUC set to tenant X while inserting `INSTALL_ROLES` for tenant Y (two accounts) | `… the tenant has 2` refused (the trigger counts by `NEW.tenant_id`, not the GUC) | no |
| P6 | `peep_identity` tries to shrink the account count: `DELETE FROM platform.membership`; `UPDATE platform.membership SET tenant_id = <other>` | `permission denied for table membership`; `new row violates row-level security policy for table "membership"` | no |
| P2 / P6 (direct SQL) | Sole account of a tenant signs in OIDC: `INSTALL_ROLES` refused (`… only of an account signing in LOCAL_SINGLE_USER; user 1eb82ab1-… does not`). Then, as `peep_identity`: `UPDATE platform.user_account SET auth_mode='LOCAL_SINGLE_USER', oidc_issuer=NULL, oidc_subject=NULL WHERE user_id=…` → `OK`; `INSTALL_ROLES` again → `OK` | **yes, FND-002** |
| P5 | Install bootstrapped before 0029 (`home_tenant_id` NULL, no membership; FIXTURE around the triggers): `roles --roles AUTHOR,ADMINISTRATOR` first | `rc 1 refused: ROLE_CHANGE_REFUSED: … exactly one user account (accounts of the tenant plus members); the tenant has 0, not including this one`; after `administrator`: `rc 0 … AUTHOR, ADMINISTRATOR` | **yes, FND-003** (message / doc) |
| P5 | Upgrade 0029 → 0030 with INSTALL and MEMBER records | committed test `test_an_install_upgraded_from_0029_keeps_its_role_records_and_rules` passed in run 1; the dropped constraint name `role_change_check` is the default name of the unnamed 0029 CHECK (upgrade succeeded) | no |
| P8 | Legacy Mode B single-user install: variant set to `AUTOMOTIVE_ISO26262_ASPICE` before 0029 (around the triggers), account kind UNKNOWN; `administrator`, then `roles --roles AUTHOR,REVIEWER,ADMINISTRATOR` | `rc 1 refused: ROLE_CHANGE_REFUSED: role change refused: in Mode B the roles REVIEWER, APPROVER and SAFETY_MANAGER are held only by an account recorded as a person (A-26)`; the trigger alone refuses too (`… user 2a45163d-… is not (A-26)`) | rule works; **N-06 / author's planted #11 claim wrong, FND-001** |
| P2 | `PEEP_AUTH_MODE="  LOCAL_SINGLE_USER "`; `--roles " ADMINISTRATOR , ,AUTHOR "` | `rc 0 … AUTHOR, ADMINISTRATOR`, record `('INSTALL_ROLES', None, [], ['AUTHOR', 'ADMINISTRATOR'])` (whitespace stripped like `Settings.from_env`) | no |
| P6 | `--user-id <random>` | `rc 1 refused: RESOURCE_NOT_FOUND: user e1d64997-… not found` | no |
| P6 | Same set twice | `rc 0`, 2 records (N-02) | no |
| P6 / P8 | `administrator` after `roles` | `rc 1 refused: ROLE_CHANGE_REFUSED: role change refused: the install grant is allowed only while the tenant has no APPROVER or ADMINISTRATOR` (readable, N-03) | no |
| P6 | `INSTALL_ROLES` record alone, `new_roles = {AUTHOR}`, no membership row written | `OK` | observation O-1 |
| P6 | One transaction: `INSTALL_ROLES` + membership, then a second account with this home tenant | `OK` | observation O-2 |
| P3, P4, P7 | not applicable (no computed result, no freeze/replay, no formula) | — | — |

## Planted defects (reviewer's own; one line each, alone in a copy)

Tests: `FIX1` = `tests/db/test_wp05_001_core_fix1.py tests/api/test_wp05_001_core_fix1_cli.py`; `SR` = the `set_roles`
tests TC-PLT-501, 502, 503, 504, 517 of `tests/db/test_wp05_001_wt1_core.py`. Run with `-x`.

| # | Defect planted | Tests run | Result | First failing test |
|---|---|---|---|---|
| M01 | 0030 trigger: `AND u.auth_mode = 'LOCAL_SINGLE_USER'` removed | FIX1 | KILLED | `test_the_database_refuses_install_roles_unless_the_tenant_has_exactly_one_local_account` |
| M02 | 0030 trigger: membership half of the UNION → `SELECT NULL::uuid WHERE false` | FIX1 | KILLED | `test_the_database_counts_members_without_a_home_tenant_as_accounts` |
| M03 | 0030 trigger: `accounts IS DISTINCT FROM ARRAY[NEW.user_id]` → `NOT (NEW.user_id = ANY (coalesce(accounts,'{}')))` | FIX1 | KILLED | `…exactly_one_local_account` |
| M04 | 0030 trigger: `ELSIF NEW.basis = 'INSTALL_ROLES'` → `'XINSTALL_ROLES'` (falls into the MEMBER branch) | FIX1 | KILLED | `…replaces_the_role_set_of_the_only_account_and_records_it` |
| M05 | 0030 changer CHECK → `(basis = 'INSTALL') = (changed_by IS NULL) OR basis = 'INSTALL_ROLES'` | FIX1 | KILLED | `…exactly_one_local_account` |
| M06 | `install_roles`: `if user[1] != AUTH_MODE:` → `if False:` | FIX1 | KILLED | `…not_signing_in_locally` |
| M07 | `install_roles`: account query loses its membership UNION | FIX1 | KILLED | `…counts_members_without_a_home_tenant_as_accounts` |
| M08 | `install_roles`: `accounts != {user_id}` → `user_id not in accounts` | FIX1 | KILLED | `…two_accounts` |
| M09 | `install_roles`: "APPROVER or ADMINISTRATOR stays" → `if False:` | FIX1 | KILLED | `test_the_service_refuses_a_role_set_without_an_administering_role` |
| M10 | `install_roles`: `_record(..., None, "INSTALL_ROLES", ...)` → changer `user_id` | FIX1 | KILLED | `…records_it` |
| M11 | `install_roles`: `_audit(...)` → `pass` | FIX1 | KILLED | `…records_it` |
| M12 | `_check_role_names`: duplicate check dropped (shared by `set_roles`) | FIX1 + SR | KILLED | `…refuses_bad_role_sets[AUTHOR,AUTHOR,ADMINISTRATOR-REQ_SCHEMA_INVALID]` |
| M13 | `_check_signing`: `if False:` (A-26, `set_roles` path) | SR | KILLED | `test_tc_plt_517_mode_b_signing_roles_are_held_only_by_people_…` |
| M14 | `_audit`: `actor_kind` → constant `'USER'` | FIX1 + SR | SURVIVED | — (near-equivalent: `set_roles` refuses an AI actor before, and every caller in the tests is a USER; observation O-3) |
| M15 | command: `PEEP_AUTH_MODE` check → `if False:` | FIX1 | KILLED | `test_the_roles_command_is_refused_unless_the_install_is_local_single_user[OIDC]` |
| M16 | command: `.strip()` → `.strip().upper()` on `PEEP_AUTH_MODE` | FIX1 | KILLED | `…[local_single_user]` |
| M17 | `parse_roles`: names upper-cased | FIX1 | KILLED | `…refuses_bad_role_sets[author,ADMINISTRATOR-REQ_SCHEMA_INVALID]` |
| M18 | command: refusal returns 0 | FIX1 | KILLED | `…two_accounts` |

17 KILLED, 1 SURVIVED (near-equivalent).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| Planted #1 (K1): `if accounts != {user_id}:` → `if False:` | KILLED by `test_the_roles_command_is_refused_when_the_tenant_has_two_accounts` | yes |
| Planted #9 (K5): basis `INSTALL_ROLES` → `INSTALL` | KILLED by `…records_it` | yes |
| Planted #11: `_check_signing(...)` removed from `install_roles` | SURVIVED (`21 passed`) | the result reproduces, but the stated reason ("cannot be caught … a single-user tenant cannot be in Mode B") does not: see FND-001. With #11 planted, my legacy Mode B probe prints the trigger's message (`… user 51f80221-… is not (A-26)`) instead of the service's (`role change refused: … (A-26)`), so a test asserting the service's refusal would kill it. |

Also checked: the result's test counts (16 db + 5 CLI = 21, plus the heads test = 22 in my run 1) and the claim
"0029 untouched" (run 7).

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction |
|---|---|---|---|---|---|
| FND-001 | Minor | `src/peep/identity/rbac.py` `install_roles` (`_check_signing`); `DECISIONS.md` N-06; `RESULT_r1.md` planted #11 | The service's A-26 check in `install_roles` is reachable through the public path and is untested; N-06 and planted #11 say it "cannot be reached" / "cannot be caught". A single-user tenant whose variant became Mode B before 0029 (the 0029 two-people gate checks only new changes) with an account whose kind is UNKNOWN reaches it. A surviving planted defect that a test should catch is at least Minor. | P8 probe above: `rc 1 refused: ROLE_CHANGE_REFUSED: role change refused: in Mode B … (A-26)`; with #11 planted the refusal comes from the trigger only (different message), the 21 task tests still pass. | Add a test with the same FIXTURE technique as TC-PLT-517 (`as_superuser` sets the variant to Mode B; account kind not recorded): `roles --roles …,REVIEWER,…` refused with the service's `details.rule` (A-26), and accepted after `account-kind PERSON`. Correct N-06 and planted #11 in the result. |
| FND-002 | Minor | `migrations/sql/0030_install_roles.sql` (INSTALL_ROLES branch); pre-existing grant `0001:717` (`peep_identity` UPDATE on `platform.user_account`) | The database's "account signs in LOCAL_SINGLE_USER" rule rests on a column the app role may rewrite: `peep_identity` can switch the tenant's sole OIDC account to `LOCAL_SINGLE_USER` by direct SQL and then record `INSTALL_ROLES` (the brief asks: no way for a non-local account "also via direct SQL as the app roles"). Impact is bounded: the tenant must still have exactly one account, and OIDC is not built yet (`Settings.from_env` refuses any other mode). | P2/P6 direct-SQL probe: refused before the `UPDATE`, `UPDATE … SET auth_mode='LOCAL_SINGLE_USER', oidc_issuer=NULL, oidc_subject=NULL` → `OK`, `INSTALL_ROLES` → `OK`. | Owner question below. Recommended: make `auth_mode` recorded once (extend `tr_account_kind_once` — or a new trigger — to `auth_mode` in 0030 or a later forward migration), with a test; or accept and record it until OIDC is built. |
| FND-003 | Minor | `src/peep/identity/rbac.py` `install_roles` message; `docs/install/WINDOWS_DOCKER_DESKTOP.md` §3a; D-01 "creates the membership if none" | On an install bootstrapped before 0029 (account `home_tenant_id` not recorded, no membership) the account counts 0 until `administrator` has run, so `roles` alone is refused with "the tenant has 0, not including this one" — the person is not told what to do, and "creates the membership if none" does not hold on such an install. The guide lists `administrator` as step 1, so the documented order works. | P5 probe: `LEGACY roles-first rc 1 … the tenant has 0, not including this one`; after `administrator`: `rc 0 … AUTHOR, ADMINISTRATOR`. | Add a hint to the refusal when the account is not counted (e.g. "run `administrator` first on an install created before migration 0029"), or one sentence in §3a that step 2 needs step 1 on such an install; a test for the message. |

Observations (no change required):

- **O-1** An `INSTALL_ROLES` record with any role set can be inserted alone (no membership change); the deferred 0029
  check fires only on membership rows. Same as `MEMBER` in 0029, not introduced here; such a record changes no role.
- **O-2** The 0030 rule is a BEFORE-row trigger: a second account created later in the same transaction is not seen.
  The outcome equals two sequential transactions, which the owner's rule allows; the second account gets no roles.
- **O-3** M14 survives: no test asserts `audit_event.actor_kind` for `set_roles` with a non-USER actor; near-equivalent
  today (AI refused first, no SERVICE caller).
- **O-4** ADR-092 (line 231) still says `changed_by` is NULL "only for `basis = INSTALL`"; 0030 makes that untrue. The
  result (§5) leaves the DR/ADR row and the ADR-092 note to a records task, as the brief scopes it — the discrepancy is
  recorded there, keep it on the records list.
- **O-5** The guide's last sentence "Every change is recorded (role change record and audit event)" is true for
  `roles`; `administrator` (INSTALL) writes a role change record but no audit event (unchanged code). Consider
  "Every role change is recorded".
- **O-6** One line of §3a ("…Step 2 can be run again later with another list. It works only while") is wrapped wider
  than the rest of the file (style only).

## Acceptance-criteria check (owner decisions, brief table)

| AC | Status | Note |
|---|---|---|
| 1 command `roles`, CLI only, never the API | MET | `install.py`; `openapi --check` up to date; A-03 on the route asserted in the allowed-case test |
| 2 only LOCAL_SINGLE_USER and exactly one account, nonzero exit with the reason; default user `PEEP_LOCAL_USER_ID` | MET | runs 1, probes; see FND-003 for the message on legacy installs |
| 3 replaces the set, creates membership, APPROVER/ADMINISTRATOR stays, unknown/repeated refused, A-26, role_change + audit | MET | A-26 works but is untested in the service (FND-001) |
| 4 migration 0030, `INSTALL_ROLES` without changer, only one local account; 0029, INSTALL, MEMBER, A-03 untouched | MET (with FND-002) | run 8 diff; probes P1/P6; auth-mode rule bypassable by `peep_identity` via `UPDATE` |
| 5 "exactly one account" = home accounts + members | MET | service and trigger use the same UNION; M02, M07 killed |
| 6 checks `PEEP_AUTH_MODE` and the account's `auth_mode` | MET | M15, M16, M06 killed |
| 7 A-22 unchanged, documented | MET | `MODE_B_NEEDS_TWO_MEMBERS` asserted; guide §3a |

## Builder decisions N-01 … N-06 (reviewer's view)

| ID | View |
|---|---|
| N-01 audit actor = the account itself (USER) | Agree. The person at the PC is the one acting; an invented service id would point nowhere. The role-change record still has no changer, so the two records are distinguishable by basis. |
| N-02 same set again writes another record | Agree; consistent with `PUT /memberships/{id}/roles`, and a record per install-command run is the better audit trail. |
| N-03 readable refusal, exit 1, for all subcommands | Agree. Exit code unchanged (1), argparse keeps 2; a database that is down still ends in a traceback (not a refusal), which is fine. |
| N-04 exact names, comma list, spaces/empty items dropped | Agree; no guessing, consistent with UNKNOWN-never-defaulted. |
| N-05 shared helpers | Agree. Verified: `set_roles` body is the same checks in the same order with the same arguments (`stored`, `ctx.actor.kind.value`, `ctx.correlation_id`); its tests pass (run 2) and M12/M13 in the helpers are killed through `set_roles` tests. |
| N-06 keep A-26 in `install_roles` | Agree with keeping it (D-01 says A-26 applies), but the rationale is wrong: it is reachable on a legacy Mode B install and should be tested (FND-001). |

## Validation-claims check

The result's claims reproduce (targeted tests, ruff, openapi, head, three planted entries), except the reasoning of
planted #11 / N-06 (FND-001). No physical or simulation validation is claimed.

## Items the reviewer could not verify

- The full suite (CI's job). The two `test_ops_ci_timeout` failures of run 2 are Windows-local and unrelated.
- The real Docker install path (`docker exec peep-platform-app-1 python -m peep.identity.install roles …`) was not run
  (the review must not touch `peep-platform-db-1`); the command was exercised through `install.main` with the same
  environment variables.

## Decisions the reviewer believes need the owner

1. **May the identity module's database role rewrite an account's sign-in mode (FND-002)?** Today `peep_identity` can
   change `user_account.auth_mode`, which lets it satisfy the new database rule for a sole OIDC account.
   - (a, recommended) Record `auth_mode` once, like `account_kind` and `home_tenant_id` (a small forward migration
     with a test). Impact: the database rule of 0030 becomes airtight; no current code changes `auth_mode`.
   - (b) Accept until OIDC is built, record it as a known limit. Impact: none now; to revisit with OIDC.
2. **N-01 … N-06** are PROPOSED; the reviewer's view is above (all agreeable; N-06 needs its rationale corrected).
