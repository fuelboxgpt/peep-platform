# PH-05-CONTRACT-A1 — response to review round 2

| Field | Value |
|---|---|
| Review | `tasks/PH-05-CONTRACT-A1/REV-PH-05-CONTRACT-A1-R2.md` (REWORK_REQUIRED: 0 Blocker, 1 Major, 4 Minor), on `bba00a0` |
| Owner answers used | `tasks/PH-05/OWNER-ANSWERS-R1.md` A-21 … A-24 (owner, in chat, 2026-12-16), as relayed by the coordinating session and recorded by this fix round |
| Author | Claude Opus 5.5, fix-round session started by the PH-05 coordinating session (not the reviewer) |
| Branch | `task/PH-05-CONTRACT-A1-FIX2` from `origin/task/PH-05-CONTRACT-A1` (`bba00a0`); fast-forwards onto `task/PH-05-CONTRACT-A1` (PR #84) |
| Commits | `408fe49` (contract and text fix), `59f9647` (test strengthened after the planted-defect check), this records commit |
| Date | 2026-12-16 |

Contracts and text only. No implementation: WT-1 builds migration 0029 and the routes to ADR-092 §3.

## 1. Findings

| Finding | Severity | Response | Where |
|---|---|---|---|
| FND-001 | Major | **Fixed to A-21.** A revision whose profile is UNKNOWN gets a `peep-lockfile/0.2` lockfile, with section E and without a pin. Nothing is defaulted into the hashed header. `write_header` chooses the version each time it writes: 0.3 when the revision has both values, 0.2 while the profile is UNKNOWN. A value set later, also on a revision frozen with 0.2, is read from the revision columns (the helpers already return NULL until then). Proposals: at freeze a 0.3 pin equals the revision's values, and a 0.2 lockfile is accepted only for a revision created before 0029. WT-1 changes `_p1` from "E exactly in 0.2" to "E in 0.2 and 0.3". The schema description also no longer says E is present "exactly in 0.2". | ADR-092 §2.1 "The pin", §3 item 1; `lockfile.schema.json` description |
| FND-002 | Minor | **(a) Fixed.** `rationale` is stored in the revision column `profile_set_rationale` (§3 item 1, Proposal name) and returned in `RevisionComplianceOut.rationale`. **(b) Fixed to A-23.** `GENERAL_PE` on a revision whose variant is or has been Mode B needs `decision_ref` (owner decision record, ADR-089 Q-4 a). Rationale alone is refused with 409 `COMPLIANCE_PROFILE_CHANGE_REFUSED`. `RevisionComplianceIn.decision_ref` (form `^(ADR\|DR)-[0-9]{3,}$`, as for the variant), stored in `profile_decision_ref` and returned in `RevisionComplianceOut.decision_ref`. Proposal: form check only, as the variant route does today; optional and stored when given in every other case. The catalogue meaning of `COMPLIANCE_PROFILE_CHANGE_REFUSED` names the revision route. | ADR-092 §2.1, §3 items 1–2; `models_ph05.py`; `error_codes.json` |
| FND-003 | Minor | **(a) Fixed.** The STAGE_PLAN A1 paragraph names A-17 … A-19 and A-21 … A-24, `PROFILE_UNKNOWN`, the 0.2 lockfile of UNKNOWN revisions, the revision profile route, five routes 501 until built and the five new errors. **(b) Fixed.** `VariantIn` has a docstring with the `MODE_B_NEEDS_TWO_MEMBERS` refusal, so the OpenAPI body says it. **(c) Fixed to A-22.** Only members that are people count; service or AI accounts do not. `platform.user_account` records no account kind today. Proposal: 0029 records it per account (for example `account_kind` ∈ {`PERSON`, `SERVICE`, `AI`}), and an account whose kind is not recorded does not count (UNKNOWN is never defaulted to a person). The catalogue meaning and message of `MODE_B_NEEDS_TWO_MEMBERS` count people. | `tasks/PH-05/STAGE_PLAN.md`; `models.py` `VariantIn`; `CompliancePolicyIn`; ADR-092 §2.3, §3 item 4, §5 item 10; `error_codes.json` |
| FND-004 | Minor | **Fixed.** (a) `RELEASE_BLOCKER_CODES = get_args(ReleaseBlockerCode)`: one list, so dropping a code from the `Literal` now changes the pattern and the OpenAPI file (planted P1 killed). A contract test also keeps the list equal to the ADR-092 §2.4 table. (b) Pattern `^(…): [^\r\n]+$`: one line per entry. `'PROFILE_UNKNOWN: a\nNOT_REVIEWED: b'`, a trailing `\n` or `\r` are refused. | `models_ph05.py`; ADR-092 §2.4; `tests/api/test_ph05_a1_contract.py` |
| FND-005 | Minor | **Fixed.** (a) `PUT /revisions/{r}/compliance-profile` with a valid body is in the 501 list. (b) As the coordinating session asked, the new `tests/api/test_ph05_a1_contract.py` refers to each of the five new codes. For each it checks the catalogue status, owner and surface; the HTTP problem status; that ADR-092 names it with that status; and that the served OpenAPI text names it. A sixth code citing ADR-092, or a renamed one, also fails. Mutants N6 and N7 of the review are now killed (P3, P4). The WT-1 review still checks the codes through HTTP once they are raised. | `tests/db/test_ph05_api.py`; `tests/api/test_ph05_a1_contract.py` |

## 2. Owner answers applied (recorded as A-21 … A-24)

| ID | Applied in |
|---|---|
| A-21 lockfile of an UNKNOWN revision: `peep-lockfile/0.2` without a pin, nothing defaulted | ADR-092 §2.1, §3 item 1, §5 items 5 and 10; lockfile schema description |
| A-22 only people count toward "two or more people" | ADR-092 §2.3, §3 item 4; `VariantIn`, `CompliancePolicyIn`; `MODE_B_NEEDS_TWO_MEMBERS` meaning and message |
| A-23 Mode A on an UNKNOWN revision of a Mode B variant needs an owner decision reference | ADR-092 §2.1, §3 item 2; `RevisionComplianceIn` / `RevisionComplianceOut`; `COMPLIANCE_PROFILE_CHANGE_REFUSED` meaning |
| A-24 Mode B content writes by a user without AUTHOR are refused | ADR-092 §2.2, §3 item 3, §5 item 6 (marked answered); `RequirementIn`, `AssumptionOfUseIn`, `ReviewRoundIn` |

The ADR-092 status, the register row ADR-092 (status, description, evidence) and the STAGE_PLAN paragraph name A-21 … A-24.
Registers were regenerated (`build_registers.py`, Part T, CSV, xlsx).

## 3. Proposals of this round (not owner-approved)

1. Column names `profile_set_rationale` and `profile_decision_ref` on `wp2.design_revision`.
2. `decision_ref` on the revision route: form check only (as for the variant), and optional outside the A-23 case.
3. Freeze: a 0.2 lockfile is accepted only for a revision created before 0029.
4. A-24: a "content write" is every write that records a `CREATED` or `CHANGED` author row (today requirements and
   assumptions of use). The check is in the service and in the 0029 trigger that writes the author row. As a
   consequence, the review trigger no longer checks "the author holds AUTHOR" for the derived authors at review time,
   so a later loss of AUTHOR or an `INHERITED` author does not block reviews. This follows the owner's reason "so the
   case cannot arise". If the owner wants the review-time check kept as well, it is one line in 0029.
5. A-22: how an account is recorded as a person (`account_kind`, or another form WT-1 proposes). Accounts without a
   recorded kind do not count.

## 4. Pre-hand-over checks

### 4.1 Author self-check (`tasks/README.md` items 1–5)

1. Scope: only the review findings and A-21 … A-24. Contracts, contract text, tests and records. No migration, service or route behaviour changed (the 501 route is unchanged).
2. No manufacturer or standard data. Test bodies are FIXTURE.
3. UNKNOWN is never defaulted: the UNKNOWN revision's lockfile carries no pin, and an account without a recorded kind does not count as a person.
4. Owner words and proposals are kept apart (§3 above; "Proposal" marks in ADR-092).
5. Records: OWNER-ANSWERS-R1, ADR-092, register row, STAGE_PLAN and this response are updated.

### 4.2 Shared tests first

`tests/api/test_ph05_a1_contract.py` was written before the fix and run on `bba00a0` + the new file:
`6 failed, 25 passed`. The failures were the three multi-line blocker entries, the missing `decision_ref`, the missing
A-24 text and the missing A-21 schema sentence. After the fix: `34 passed`.

### 4.3 Probes

| Probe | Output |
|---|---|
| `ReleaseBlocker` `'PROFILE_UNKNOWN: a\nNOT_REVIEWED: b'`, `'…: a\n'`, `'…: a\r'` | refused each (`test_malformed_blocker_entries_are_refused`) |
| Every code of `ReleaseBlockerCode` + `': FIXTURE item REQ-1'` | accepted (11 cases) |
| `RevisionComplianceIn` `decision_ref='OI-001'`; without `rationale` | `ValidationError` each |
| `PUT /revisions/{r}/compliance-profile` (Mode B, SEooC, rationale) over HTTP, own `postgres:16` | `501 NOT_IMPLEMENTED` (`tests/db/test_ph05_api.py`, 11 passed) |

### 4.4 Planted defects

Each alone in a copy of `git archive HEAD`. Guards: `tests/api/test_ph05_a1_contract.py` and `python -m peep.api.openapi --check`.

| ID | Location | Defect | openapi --check | Test result (first failing test) |
|---|---|---|---|---|
| P1 | `ReleaseBlockerCode` | drop `PROFILE_UNKNOWN` (review N11) | differs | KILLED `test_release_blocker_codes_are_one_list` |
| P2 | `ReleaseBlocker` | pattern back to `: .+` | differs | KILLED `test_malformed_blocker_entries_are_refused[…\nNOT_REVIEWED: b]` |
| P3 | `error_codes.json` | `MODE_B_NEEDS_TWO_MEMBERS` 409 → 403 (review N6) | up to date | KILLED `test_each_new_a1_code_…[MODE_B_NEEDS_TWO_MEMBERS]` |
| P4 | `error_codes.json` | renamed `MODE_B_NEEDS_2_MEMBERS` (review N7) | up to date | KILLED same |
| P5 | `RevisionComplianceIn` | `decision_ref` removed | differs | KILLED `test_revision_profile_body_carries_rationale_and_decision_ref` |
| P6 | `RevisionComplianceOut` | `rationale` removed | differs | KILLED same |
| P7 | lockfile schema | UNKNOWN revision gets "0.3" | up to date | KILLED `test_lockfile_schema_states_the_unknown_rule` |
| P8 | `VariantIn` | "only members that are people count" removed | differs | SURVIVED in `408fe49` (test read the committed file) → test now renders the served OpenAPI (`59f9647`) → KILLED `test_owner_answers_reach_the_openapi_bodies[VariantIn-…]` |
| P9 | `RequirementIn` | A-24 sentence replaced | differs | SURVIVED in `408fe49` → KILLED in `59f9647` `test_owner_answers_reach_the_openapi_bodies[RequirementIn-…]` |
| P10 | `error_codes.json` | `REVIEW_AUTHOR_UNKNOWN` 409 → 403 | up to date | KILLED `test_each_new_a1_code_…[REVIEW_AUTHOR_UNKNOWN]` |
| P11 | ADR-092 §2.4 | one table row loses its code | up to date | KILLED `test_release_blocker_codes_are_one_list` |
| P12 | `RevisionComplianceOut.decision_ref` | `str` instead of `DecisionRef` | differs | SURVIVED in `408fe49` → KILLED in `59f9647` `test_revision_profile_body_carries_rationale_and_decision_ref` |
| P13 | `error_codes.json` | `ROLE_CHANGE_REFUSED` owner MOD-01 → MOD-02 | up to date | KILLED `test_each_new_a1_code_…[ROLE_CHANGE_REFUSED]` |

13 planted, 13 killed (three after the test was strengthened). Not planted: a defect in the 501 placeholder of the
revision route. The route is a one-line `_todo`, and `tests/db/test_ph05_api.py` (501 list) covers it through HTTP.

### 4.5 Runs (Windows, `.venv` of the main checkout, `PYTHONPATH=src`, `PYTHONDONTWRITEBYTECODE=1`)

| Command | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| `pytest -q tests/api/test_api_contract.py tests/api/test_ph05_a1_contract.py tests/contracts/test_schemas.py test_catalogue_and_ports.py test_registers_in_sync.py test_migration_heads.py test_code_sweep.py` | `620 passed, 1 warning` (on `408fe49`); `test_ph05_a1_contract.py` `34 passed` on `59f9647` |
| `pytest -q tests/db/test_ph05_api.py` (`PEEP_REQUIRE_DB=1`, own `postgres:16` on `127.0.0.1:55472`, stopped afterwards) | `11 passed, 1 warning` |
| Register uniqueness | `("ADR-092"` on 1 row; no `DR-092`; no new register ID |
| Migration chain | no migration added; head stays `0028` (`test_migration_heads.py` passes) |
| Records commit: `pytest -q tests/contracts tests/golden` (on `59f9647` + this file) | `2 failed, 1050 passed, 1 skipped, 1 warning`; the two failures are `test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]`, the same local-only cases as in rounds 1 and 2 |
| `python tools/dashboard/status.py <tmp-dir>` | exit 0 |

The full suite runs in CI on the pull request (ADR-091).

## 5. Open points

1. ADR-092 §5 items 1–4 and 7 stay open as before (FND-002 suspect-link delete and re-create, reviewer-proposed codes,
   SEooC assumption-of-use minimum, trace-gap link types, install command).
2. Proposals of §3 above, in particular item 4 (review-time AUTHOR check dropped as a consequence of A-24) and item 5
   (how a person account is recorded), for the reviewer and the owner.
3. `COMPLIANCE_PROFILE_CHANGE_REFUSED.user_message` still names `{variant}`. It is not changed because the built
   variant route renders it. WT-1 chooses the message parameters for the revision route.
