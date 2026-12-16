# PH-05-CONTRACT-A1 — response to review round 1

| Field | Value |
|---|---|
| Review | `tasks/PH-05-CONTRACT-A1/REV-PH-05-CONTRACT-A1-R1.md` (REWORK_REQUIRED: 0 Blocker, 2 Major, 5 Minor) |
| Owner answers used | `tasks/PH-05/OWNER-ANSWERS-R1.md` A-17, A-18, A-19 (owner, 2026-12-16; PR #88), as relayed by the coordinating session |
| Author | Claude Opus 5.5, the session that drafted A1 (`ph-05-contract-a1-3ff2df`) |
| Branch | `task/PH-05-CONTRACT-A1` (PR #84) |
| Date | 2026-12-16 |

## 1. Findings

| Finding | Severity | Response | Where |
|---|---|---|---|
| FND-001 | Major | **Fixed to A-17.** The backfill from the variant's current value is removed from §2.1 and §3. Revisions created before 0029 keep NULL = UNKNOWN profile and ASIL. The helpers return NULL for them and never the variant's current value. A RELEASE freeze of such a revision is blocked with the new blocker code `PROFILE_UNKNOWN` until a member holding APPROVER sets the values once. The new route `PUT /revisions/{revision_id}/compliance-profile` (`RevisionComplianceIn` / `RevisionComplianceOut`, 501 until WT-1 builds it) does this. `VModelBoardOut.compliance_profile` is nullable (None = UNKNOWN). Frozen 0.1 / 0.2 lockfiles are not rewritten. Proposals, not owner words: the block applies when the variant is or has been Mode B (a variant that is GENERAL_PE with no `profile_decision_ref` has never been Mode B); a trigger whose mode is NULL applies the Mode B rule under the same condition; and the shape of the set route. | ADR-092 §2.1, §2.4, §3 items 1–2, §5 item 5; `models_ph05.py`; `routes/compliance.py`; `ROUTE_MAP` |
| FND-002 | Major | **Fixed to A-18.** A round with `author_basis = DECLARED` is never independent. It does not count for the Mode B release gate, and approvals resting on it do not satisfy `NO_INDEPENDENT_APPROVAL` or `NO_SAFETY_APPROVAL`. The `independent` and `author_basis` field descriptions say so. | ADR-092 §2.2, §2.4, §3 item 3; `ReviewRoundOut` |
| FND-003 | Minor | **Recorded as owner-confirmed (A-19).** The pin in the lockfile header is the reading of "section A". Both APPROVER and ADMINISTRATOR may change other members' roles. | ADR-092 §2.1, §2.3, §5 item 9; `MembershipRolesIn` text |
| FND-004 | Minor | **Status kept APPROVED, as the coordinating session relayed.** The status now names A-01…A-06 and A-17…A-19. The register column now reads on its own: "field names, codes and shapes PROPOSED". | ADR-092 header; `register_data.py` ADR-092 row; regenerated Part T, CSV, xlsx |
| FND-005 | Minor | **Fixed.** `valid/a1_mode_b_seooc_pinned.json` and `invalid/a1_v03_without_asil_key.json` (+ `.why.txt`). They kill mutants S3 and S4. | `contracts/fixtures/examples/lockfile/` |
| FND-006 | Minor | **Fixed.** `tests/db/test_ph05_api.py::test_requirement_out_carries_its_entity_id`: POST, GET, list and PUT return the same `id`, and `platform.entity` holds it with kind `REQUIREMENT_REVISION` in that revision. It kills mutant M9. | `tests/db/test_ph05_api.py` |
| FND-007 | Minor | **(b) decided by A-19:** Mode B needs two or more people. On a tenant with fewer than two members it is refused with 409 `MODE_B_NEEDS_TWO_MEMBERS` (new code; message names the member count), on the variant profile route and on variant creation. This route is already built, so WT-1 builds the refusal and adapts `tests/db/test_ph05_api.py`, which switches to Mode B under LOCAL_SINGLE_USER. **(a) stated, owner question open:** §2.2 states the consequence of "every derived author holds AUTHOR" and lists alternatives. §5 item 6 asks the owner. | ADR-092 §2.2, §2.3, §5 item 6; `error_codes.json`; `CompliancePolicyIn` text |

## 2. Question for the owner (not asked by this session; for the coordinating session)

**AUTHOR role of derived authors (FND-007 a).** In Mode B, should every user who created, changed or (through a child
draft) inherited an item have to hold AUTHOR for the item to be reviewable?

Today's draft keeps the 0028 rule for every derived author. If any of them lacks AUTHOR, every review round of the item
is refused, and only a role grant by another APPROVER or ADMINISTRATOR unblocks it. Options:

- (a) check only the `CREATED` author;
- (b) check the role held at the time of each change;
- (c) refuse a Mode B content write by a user without AUTHOR, so the case cannot arise (recommended: it puts the
  check where the work happens);
- (d) keep the rule as drafted.

## 3. Runs (Windows, `PYTHONPATH=src`, `PYTHONDONTWRITEBYTECODE=1`)

| Command | Result |
|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |
| `pytest -q tests/contracts tests/golden` | `2 failed, 1028 passed, 1 skipped`: the two failures are the known local-only cases `test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` |
| `pytest -q tests/db/test_ph05_api.py tests/api/test_api_contract.py` (own `postgres:16` container, `PEEP_REQUIRE_DB=1`) | `294 passed` |

The full suite runs in CI on the pull request (ADR-091).
