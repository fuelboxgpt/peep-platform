# WP-05-001-CORE-FIX1 — result round 1: the install command grants roles on a single-user install

Branch `task/WP-05-001-CORE-FIX1` from `dev/PH-05` 417219d. Brief: `TASK_BRIEF.md` (from the coordinator's task message
and the owner's answers of 2026-12-17). Decisions: `DECISIONS.md` (D-01 … D-04 APPROVED, N-01 … N-06 PROPOSED).

## 1. What was found first (round 0, no code)

The first build attempt stopped before any code: the database rules of migration 0029 refuse every way of recording the
change. `platform.tr_role_change_check` allows `INSTALL` (no changer) only while the tenant has no APPROVER or
ADMINISTRATOR, and `MEMBER` never for the changer's own roles (A-03); `peep_identity` has no DELETE on
`platform.membership`. Probe on a throwaway `postgres:16` (one PERSON account, installed as ADMINISTRATOR, then a role
change for itself):

```
PROBE INSTALL REFUSED: PortError ROLE_CHANGE_REFUSED: the install grant is allowed only while the tenant has no APPROVER or ADMINISTRATOR
PROBE MEMBER REFUSED: PortError ROLE_CHANGE_REFUSED: a member never changes their own roles (A-03)
```

The options went to the owner, who chose option 1 (D-02) and answered the two details (D-03, D-04).

## 2. What was built

| Part | File | What |
|---|---|---|
| Migration 0030 (forward-only, EXPAND) | `migrations/sql/0030_install_roles.sql`, `migrations/versions/0030_install_roles.py` | `platform.role_change.basis` also takes `INSTALL_ROLES`; the changer CHECK becomes `(basis IN ('INSTALL','INSTALL_ROLES')) = (changed_by IS NULL)` (new name `role_change_changer_check`, replaces `role_change_check`); `platform.tr_role_change_check` replaced with the 0029 body plus one branch: `INSTALL_ROLES` only for an account whose `auth_mode` is LOCAL_SINGLE_USER, and only when the accounts of the tenant (home tenant = this tenant) plus its members are exactly that account. INSTALL, MEMBER, A-03, A-31 and A-26 parts unchanged (diff against 0029: only the new branch and its variable). The deferred 0029 membership check (record present, an APPROVER or ADMINISTRATOR left) is untouched and applies. |
| Service | `src/peep/identity/rbac.py` | `install_roles(conn, tenant, user_id, roles)`: role names (REQ_SCHEMA_INVALID), user exists (RESOURCE_NOT_FOUND), account auth_mode, exactly one account (`details.accounts` = the count), A-26, APPROVER or ADMINISTRATOR kept (ROLE_CHANGE_REFUSED); writes the `INSTALL_ROLES` record through `_record` and the `SET_MEMBERSHIP_ROLES` audit event through `_audit`. `set_roles` now uses the shared helpers `_check_role_names`, `_check_signing`, `_audit` (N-05; same behaviour, its tests pass). |
| Command | `src/peep/identity/install.py` | `roles [--user-id UUID] --roles A,B,…`; checks `PEEP_AUTH_MODE` first (D-04), default user `PEEP_LOCAL_USER_ID`; a refusal prints `refused: CODE: message` to stderr and exits 1 (N-03, all subcommands). |
| Install guide | `docs/install/WINDOWS_DOCKER_DESKTOP.md` §3a | The `administrator` and `roles` commands (`docker exec peep-platform-app-1 python -m peep.identity.install …`), when `roles` is refused, and that a single-user install still cannot pass Mode B two-person approval, by design (A-19, A-22). |
| Tests | `tests/db/test_wp05_001_core_fix1.py` (16), `tests/api/test_wp05_001_core_fix1_cli.py` (5), `tests/contracts/test_migration_heads.py` (head 0030) | See §3. |

The API is unchanged: no route, no OpenAPI change; `PUT /memberships/{user_id}/roles` keeps A-03 (asserted in the
allowed-case test).

## 3. Tests

Shared tests of the known bug types (`TASK_BRIEF.md`), written before the code and run first: **19 failed** (the
command, `install_roles` and `INSTALL_ROLES` did not exist). After the build, with `PYTHONPATH` set to the worktree's
`src` (checked: `peep.__file__` = `C:\PEEP\worktrees\wt-core-fix1\src\peep\__init__.py`), on a throwaway `postgres:16`
container (port 55441; never `peep-platform-db-1`):

| Run | Result |
|---|---|
| `tests/api/test_wp05_001_core_fix1_cli.py tests/db/test_wp05_001_core_fix1.py tests/contracts/test_migration_heads.py` | `20 passed` (before the P5 and P8 tests were added); final `21 passed` for the two new files (baseline of the planted-bug runs) |
| Neighbouring area, `-n 4`: `tests/db/test_ph05_contract.py tests/db/test_wp05_001_wt1_core.py tests/db/test_baseline.py tests/api/test_ph05_a1_contract.py tests/api/test_api_contract.py tests/db/test_api.py` | `502 passed, 4 warnings in 540.67s` |
| `tests/contracts/test_migration_heads.py tests/contracts/test_registers_in_sync.py tests/api` | `463 passed, 1 warning in 173.88s` |
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |

The full suite was not run locally (owner rule of 2026-12-16, ADR-091 / DR-087 as amended: the full suite runs in CI on
the pull request).

## 4. Pre-hand-over checks

### Author self-check (tasks/README.md items 1–5)

1. **Requirements against their source.** Each row of the owner's answers (TASK_BRIEF "Owner decisions" 1–7) is met:
   1 the subcommand exists, CLI only (`install.py`; no route added — `openapi --check` unchanged); 2 refused unless
   `PEEP_AUTH_MODE` is LOCAL_SINGLE_USER and the tenant has exactly one account, nonzero exit with the reason (tests
   `…refused_under_another_auth_mode`, `…two_accounts`, CLI test), default user `PEEP_LOCAL_USER_ID` (allowed-case test
   runs without `--user-id`); 3 replaces the set / creates the membership (`…creates_the_membership…`), APPROVER or
   ADMINISTRATOR kept, unknown or repeated refused (`…bad_role_sets`), A-26 kept (N-06), records in role_change and
   audit_event (`…records_it`); 4 migration 0030 with `INSTALL_ROLES`, no changer, 0029 untouched (`git diff` shows no
   change under 0029); 5 the account count is home-tenant accounts plus members (`…counts_members_without_a_home_tenant…`);
   6 both auth-mode checks (`…another_auth_mode`, `…not_signing_in_locally`); 7 A-22 documented (guide §3a) and
   asserted (`MODE_B_NEEDS_TWO_MEMBERS` in the P8 test).
2. **Claims checked line by line** against the code and the test output quoted here.
3. **Real public path.** The command tests call `install.main` with the install's settings in the environment, as
   `docker exec … python -m peep.identity.install` does; effects are read back from the database and through the HTTP
   API (`GET /memberships`, `PUT /revisions/{id}/compliance-profile`, `PUT /variants/{id}/compliance-profile`). The
   database rule is asked directly as `peep_identity`, so a service that skipped its check is still refused. Each fix
   is proved by a test that failed before it (19 failed, §3) and by the planted defects (below).
4. **Owner decisions word for word.** D-01 … D-04 as given; the record type is named `INSTALL_ROLES` with no changer;
   0029, INSTALL, MEMBER and A-03 untouched; `register_data.py` and `docs/adr` not edited (PH-05-RECORDS-6 edits them).
5. **Sweep of the defect class** ("a role the one account of a single-user install can never get blocks a Mode A
   action"): every role check in `src/peep` (`require_role` / `has_role` outside rbac): `revision/profile.py:91`
   (APPROVER, setting an UNKNOWN revision profile; Mode A reachable — now possible, P8 test), `revision/trace.py:168,
   202, 372`, `workflow/review.py:277, 327`, `revision/vmodel.py:286`, `revision/state_port.py:51` (all Mode B only).
   Mode B stays closed to a single-user install by A-22; no other Mode A action needs a role.

### Probes (real public path, real output)

| Probe | What was run | Real output |
|---|---|---|
| P1 missing input | `roles --roles AUTHOR,ADMINISTRATOR` without `PEEP_AUTH_MODE` | `rc=1`, `refused: ROLE_CHANGE_REFUSED: the roles command runs only on an install whose PEEP_AUTH_MODE is LOCAL_SINGLE_USER` |
| P1 | same, without `PEEP_LOCAL_USER_ID` | `rc=1`, `refused: PEEP_LOCAL_USER_ID is not set (written at install, see docs/install/WINDOWS_DOCKER_DESKTOP.md)` |
| P1 | `roles` without `--roles` | `SystemExit(2)`, `error: the following arguments are required: --roles` |
| P2 invalid | `--user-id not-a-uuid` | `SystemExit(2)`, `argument --user-id: invalid UUID value: 'not-a-uuid'` |
| P2 | `--roles "AUTHOR, ADMINISTRATOR ,"` | `rc=0`, `98c534cf-… (PC01\fixture-0f7b6a): AUTHOR, ADMINISTRATOR` (spaces and the empty item dropped, N-04) |
| P2 | `--roles "ADMINISTRATOR;AUTHOR"` | `rc=1`, `refused: REQ_SCHEMA_INVALID: roles are distinct values of AUTHOR, REVIEWER, SAFETY_MANAGER, APPROVER, ADMINISTRATOR` |
| P6 repeated request | the same `roles` run twice | both `rc=0`; records `[('INSTALL_ROLES', None, [], ['AUTHOR', 'ADMINISTRATOR']), ('INSTALL_ROLES', None, ['AUTHOR', 'ADMINISTRATOR'], ['AUTHOR', 'ADMINISTRATOR'])]` (N-02) |
| P6 wrong account / tenant | `--user-id <random uuid>` | `rc=1`, `refused: RESOURCE_NOT_FOUND: user caf37852-… not found`. An account that is not the tenant's one account is refused by the service (test `…unknown_user_and_for_the_other_of_two_accounts`) and by the database (`fixture-stray`, no home tenant, in `…exactly_one_local_account`) |
| P8 seam (route + command) | after `roles`, a second account added through `PUT /memberships/{id}/roles` (MEMBER, 200), then `roles` again | `rc=1`, `refused: ROLE_CHANGE_REFUSED: role change refused: the install command changes roles only when the tenant has exactly one user account (accounts of the tenant plus members); the tenant has 2` |
| P8 seam (the case found) | committed test `test_after_the_roles_command_the_only_account_sets_an_unknown_revision_profile_but_mode_b_stays_closed` | `PUT /revisions/{id}/compliance-profile` 403 `APPROVAL_POLICY_VIOLATION` after `administrator` only; 200 `SET_EXPLICITLY` after `roles`; `PUT /variants/{id}/compliance-profile` to Mode B 409 `MODE_B_NEEDS_TWO_MEMBERS` (A-22 unchanged) — `1 passed` |
| P5 old data and upgrade | committed test `test_an_install_upgraded_from_0029_keeps_its_role_records_and_rules`: a database at 0029 with an INSTALL and a MEMBER record, upgraded to head | records read unchanged; a second INSTALL, an own-roles MEMBER and an INSTALL_ROLES in the two-account tenant are all `ROLE_CHANGE_REFUSED` — `1 passed` |

P3, P4, P7 do not apply (no computed result, no freeze or replay data, no formula).

### Planted-bug check

Each defect is one change in a fresh copy of the working tree (every tracked and new file, `git ls-files -co
--exclude-standard`, outside `ui/`), run with `PYTHONPATH=<copy>/src` (checked per run that `peep` imports from the
copy) against `tests/api/test_wp05_001_core_fix1_cli.py tests/db/test_wp05_001_core_fix1.py` with `-x`. The unplanted
copy: `21 passed` (plant 0). A first attempt copied only `src tests migrations` and failed in every copy because
`contracts/` was missing; it was discarded and rerun.

| # | Bug type | Planted defect (one line) | Result | First failing test |
|---|---|---|---|---|
| 1 | K1 | `install_roles`: `if accounts != {user_id}:` → `if False:` (the single-user guard of the command/service; the owner's named plant) | KILLED | `test_the_roles_command_is_refused_when_the_tenant_has_two_accounts` |
| 2 | K2 | 0030 trigger: `IF accounts IS DISTINCT FROM ARRAY[NEW.user_id]` → `IF false` (the trigger's single-account guard) | KILLED | `test_the_database_refuses_install_roles_unless_the_tenant_has_exactly_one_local_account` |
| 3 | K3 | command: the `PEEP_AUTH_MODE` check → `if False:` | KILLED | `test_the_roles_command_is_refused_unless_the_install_is_local_single_user[OIDC]` |
| 4 | K3 | `install_roles`: account `auth_mode` check → `if False:` | KILLED | `test_the_roles_command_is_refused_for_an_account_not_signing_in_locally` |
| 5 | K3/K2 | 0030 trigger: `AND u.auth_mode = 'LOCAL_SINGLE_USER'` removed | KILLED | `test_the_database_refuses_install_roles_unless_the_tenant_has_exactly_one_local_account` |
| 6 | K4 | `install_roles`: `_check_role_names(roles)` removed | KILLED | `test_the_roles_command_refuses_bad_role_sets[AUTHOR,OWNER-REQ_SCHEMA_INVALID]` |
| 7 | K4 | `install_roles`: "APPROVER or ADMINISTRATOR stays" check → `if False:` | KILLED | `test_the_service_refuses_a_role_set_without_an_administering_role` |
| 8 | K5 | `install_roles`: `_audit(...)` → `pass` | KILLED | `test_the_roles_command_replaces_the_role_set_of_the_only_account_and_records_it` |
| 9 | K5 | `install_roles`: record basis `INSTALL_ROLES` → `INSTALL` | KILLED | `test_the_roles_command_replaces_the_role_set_of_the_only_account_and_records_it` |
| 10 | K5/K2 | 0030 changer CHECK → `(basis IN ('INSTALL','INSTALL_ROLES','MEMBER')) OR changed_by IS NOT NULL` (always true) | KILLED | `test_the_database_refuses_install_roles_unless_the_tenant_has_exactly_one_local_account` |
| 11 | — | `install_roles`: `_check_signing(...)` (A-26) removed | **SURVIVED** | — (cannot be caught: N-06. A single-user tenant cannot be in Mode B, since A-22 needs two person members, and a second member makes the tenant a two-account tenant, refused first. The trigger's A-26 check, unchanged from 0029, still applies to every record type.) |
| 12 | — | `parse_roles`: `.strip()` of each name removed | KILLED | `test_the_role_list_is_split_on_commas_without_rewriting_names` |
| 13 | K2 | 0030 trigger: the `UNION … membership` half of the account count removed | KILLED | `test_the_database_counts_members_without_a_home_tenant_as_accounts` |
| 14 | K1 | `install_roles`: the membership half of the account count → `… AND false` | SURVIVED, then a service assertion was added to `test_the_database_counts_members_without_a_home_tenant_as_accounts` (`details == {"rule": …, "accounts": 2}`); re-planted (14b) **KILLED** | `test_the_database_counts_members_without_a_home_tenant_as_accounts` |
| 15 | — | command: `except (PortError, SettingsError)` → `except (SettingsError,)` (refusal becomes a traceback) | KILLED | `test_the_roles_command_is_refused_unless_the_install_is_local_single_user[OIDC]` |

After the added assertion the unplanted copy again gives `21 passed` (plant 0b).

### Full suite, records

Not run locally (see §3; CI runs it on the pull request). Migration chain: one head `0030`
(`tests/contracts/test_migration_heads.py` passed). Register ID duplicate check: `tests/contracts/test_registers_in_sync.py`
passed (registers not edited).

## 5. Register row to add (not edited here: PH-05-RECORDS-6 edits `register_data.py` in parallel)

For PH-05-RECORDS-6 or the next records task (the ID from the free DR range):

| Register | Row |
|---|---|
| Decision register (DR) | `DR-0xx` — Install command grants roles on a single-user install: `python -m peep.identity.install roles` replaces the role set of the one account of a LOCAL_SINGLE_USER install (exactly one account = home-tenant accounts plus members; `PEEP_AUTH_MODE` and the account's `auth_mode` checked); recorded as `platform.role_change` basis `INSTALL_ROLES` without a changer (migration 0030) and a `SET_MEMBERSHIP_ROLES` audit event; A-03 (route) and A-22 (Mode B needs two people) unchanged. Status APPROVED, owner 2026-12-17 (chat). Source: `tasks/WP-05-001-CORE-FIX1/DECISIONS.md` D-01 … D-04. Amends ADR-092 §2.3 (install commands) and WP-05-001-CORE N-05. |
| ADR | A short `docs/adr/DR-0xx.md` with the same text, and a note in ADR-092 §2.3 that `INSTALL_ROLES` (0030) is a third record type. |

## 6. Open points

1. N-01 … N-06 (PROPOSED) wait for the owner.
2. The register / ADR row of §5 is to be added by a records task.
3. A-22 by design: a single-user install still cannot use Mode B (two people needed); stated in the install guide.
