# ADR-095 — Install command grants roles on a single-user install (WP-05-001-CORE-FIX1, migration 0030)

| Field | Value |
|---|---|
| Status | APPROVED (owner, 2026-12-17, chat: D-01...D-04); builder choices N-01...N-05 APPROVED (owner, 2026-12-17, OWNER-ANSWERS-R1 A-57) and N-06 APPROVED (owner, 2026-12-18, A-61) |
| Owner | Owner |
| Source / where specified | `tasks/PH-05/OWNER-ANSWERS-R1.md` A-48, A-50; `tasks/WP-05-001-CORE-FIX1/DECISIONS.md` D-01 … D-04 and `RESULT_r1.md` §5 (on `task/WP-05-001-CORE-FIX1`, PR #97) |
| Amends | ADR-092 §2.3 (install commands; a third `platform.role_change` record type); WP-05-001-CORE N-05 |
| Closure gate | Merge of task/WP-05-001-CORE-FIX1 into dev/PH-05 |
| Register row | `ADR-095` in `register_data.ADR` |

## 1. Context

Hands-on testing on 2026-12-17 found that a `LOCAL_SINGLE_USER` install can never hold AUTHOR, REVIEWER, APPROVER or
SAFETY_MANAGER. The install command grants only ADMINISTRATOR, and A-03 forbids anyone changing their own roles.

## 2. Decision (owner, D-01 … D-04)

1. `python -m peep.identity.install roles [--user-id UUID] --roles AUTHOR,REVIEWER,…` replaces the role set of the one
   account of a single-user install (creating the membership if there is none). It runs on the PC only, never through
   the API. Default user: the account of `PEEP_LOCAL_USER_ID`.
2. Allowed only when the install's auth mode is `LOCAL_SINGLE_USER` and the tenant has exactly one account. Otherwise
   the command refuses with a clear message and a nonzero exit. "Exactly one account" means the accounts whose
   `home_tenant_id` is this tenant plus any other members of the tenant, together exactly the account whose roles
   change (D-03). The command checks `PEEP_AUTH_MODE` first and then the account's own `auth_mode` (D-04).
3. An APPROVER or ADMINISTRATOR must remain. Unknown or repeated role names are refused, and A-26 still applies.
4. Database (D-02): a new forward-only migration 0030 adds the `platform.role_change` record type `INSTALL_ROLES`
   with no changer. The database accepts it only when the tenant has exactly one account and that account signs in
   with `LOCAL_SINGLE_USER`. Existing rules are kept. Migration 0029, the `INSTALL` and `MEMBER` record types and
   A-03 are untouched.
5. Each change is recorded in `platform.role_change` and as a `SET_MEMBERSHIP_ROLES` event in `platform.audit_event`.
6. The API rule A-03 is unchanged. A-22 is unchanged: Mode B needs two people, so two-person Mode B approval still
   cannot pass on a single-user install. This is by design.

## 3. Alternatives considered (D-02)

- A new migration that widens `INSTALL` instead of adding a record type.
- Amending migration 0029.
- A second "installer" account.

## 4. Builder choices (`tasks/WP-05-001-CORE-FIX1/DECISIONS.md`; all APPROVED, see the notes below)

These stayed PROPOSED until the owner decided them (*note 2026-12-18: N-01 … N-05 were approved as built by the owner on
2026-12-17, OWNER-ANSWERS-R1 A-57; N-06 stays PROPOSED with its reason corrected. Note 2026-12-18 (PH-05-STAGE-R2-FIX1): N-06 approved as built by the
owner on 2026-12-18, OWNER-ANSWERS-R1 A-61; all six are APPROVED*):

- N-01: the audit actor is the account itself.
- N-02: a repeated run writes another record.
- N-03: refusals print `refused: <CODE>: <message>` and exit 1.
- N-04: role names are taken exactly as typed.
- N-05: helpers are shared with `set_roles`.
- N-06: the A-26 check is kept ~~although it cannot be reached on a single-user install~~. *Corrected 2026-12-18
  (PH-05-STAGE-R1-FIX1, stage review R1 FND-006): it is reached on an install upgraded from before 0029 that already
  had a Mode B variant and whose one account has no recorded kind; it then refuses REVIEWER, APPROVER and
  SAFETY_MANAGER with its own message (test `test_fnd_006_…` in `tests/db/test_ph05_stage_r1_fix1.py`).*
