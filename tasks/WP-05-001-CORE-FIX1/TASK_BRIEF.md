# WP-05-001-CORE-FIX1 — task brief (install command grants roles on a single-user install)

Branch `task/WP-05-001-CORE-FIX1` from `dev/PH-05` 417219d. Brief written by the author from the coordinator's task
message of 2026-12-17, which carries the owner's answers given in chat.

## Problem (hands-on testing)

On a LOCAL_SINGLE_USER install there is exactly one user account. `python -m peep.identity.install administrator`
grants it ADMINISTRATOR only, and the role rules refuse a member changing their own roles (A-03, service and migration
0029 trigger). So nobody can hold AUTHOR, REVIEWER, APPROVER or SAFETY_MANAGER: setting an UNKNOWN revision profile,
Mode B writes, suspect-link confirmation, review and sign-off are impossible on such an install.

## Sources

- `src/peep/identity/install.py`, `src/peep/identity/rbac.py` (WP-05-001-CORE N-05, owner A-33).
- `migrations/sql/0029_ph05_a1_core.sql` §4 (platform.role_change and its triggers).
- ADR-092 §2.3; OWNER-ANSWERS-R1 A-03, A-19, A-22, A-26, A-31.
- `docs/install/WINDOWS_DOCKER_DESKTOP.md`.

## Owner decisions (2026-12-17, chat)

| # | Question | Answer |
|---|---|---|
| 1 | How may the only account of a single-user install get the roles it needs? | Option "Install command grants roles": `python -m peep.identity.install roles [--user-id UUID] --roles …`, run on the PC only, never by the API. |
| 2 | When is it allowed? | Only when the install's auth mode is LOCAL_SINGLE_USER and the tenant has exactly one user account; otherwise refused with a clear message and a nonzero exit. Default user: `PEEP_LOCAL_USER_ID`. |
| 3 | What does it do? | Replaces the member's role set (creates the membership if none); an APPROVER or ADMINISTRATOR must stay; unknown or repeated roles refused; A-26 still applies; records in `platform.role_change` and `platform.audit_event` like `set_roles`. |
| 4 | How does the database accept it (0029 refuses both INSTALL and MEMBER here)? | Option 1: a new forward-only migration 0030 with the record type `INSTALL_ROLES` (no changer), allowed only when the tenant has exactly one account signing in LOCAL_SINGLE_USER; existing rules kept (an APPROVER or ADMINISTRATOR left; A-26); 0029, INSTALL, MEMBER and A-03 untouched. |
| 5 | What is "exactly one account"? | Accounts whose `home_tenant_id` is this tenant plus any other members of the tenant: total 1. |
| 6 | Which auth-mode checks? | The command checks `PEEP_AUTH_MODE` and the account's `auth_mode`. |
| 7 | A-22 (Mode B needs two people) | Unchanged: a single-user install still cannot pass Mode B two-person approval, by design; documented. |

Not in scope: register rows and ADRs (task PH-05-RECORDS-6 edits `register_data.py` in parallel; the row is listed in
`RESULT_r1.md`).

## Known bug types

| # | Bug type | Shared test (file) |
|---|---|---|
| K1 | The command or the service lets a second account's install change roles (single-user guard missing) | `tests/db/test_wp05_001_core_fix1.py::test_the_roles_command_is_refused_when_the_tenant_has_two_accounts` |
| K2 | The database accepts an `INSTALL_ROLES` record in a tenant with two accounts or for a non-local account | `tests/db/test_wp05_001_core_fix1.py::test_the_database_refuses_install_roles_unless_the_tenant_has_exactly_one_local_account` |
| K3 | The command runs under another auth mode | `tests/api/test_wp05_001_core_fix1_cli.py`, `tests/db/test_wp05_001_core_fix1.py::test_the_roles_command_is_refused_for_an_account_not_signing_in_locally` |
| K4 | Unknown / repeated roles or a role set without APPROVER or ADMINISTRATOR accepted | `tests/db/test_wp05_001_core_fix1.py::test_the_roles_command_refuses_bad_role_sets` |
| K5 | The change is not recorded (role_change, audit_event) or recorded with a changer | `tests/db/test_wp05_001_core_fix1.py::test_the_roles_command_replaces_the_role_set_of_the_only_account_and_records_it` |
