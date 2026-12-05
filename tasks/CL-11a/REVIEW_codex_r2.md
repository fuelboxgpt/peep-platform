# Review — CL-11a — DELIVERABLES — round 2

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6, 2026-12-05) |
| Reviewed branch / commit | task/CL-11a / 61bd92d9f1a69222402ed6c1890e7ea1569660f6 |
| Inputs read | tasks/CL-11a/RESPONSE_r1.md; tasks/CL-11a/RESULT_r3.md; tasks/CL-11a/REVIEW_codex_r1.md; tasks/CL-11a/TASK_PACKET.md; tasks/templates/REVIEW_TEMPLATE.md; migrations/sql/0001_platform_ws_wp2_baseline.sql; tests/db/test_baseline.py; tests/db/test_hardening.py; contracts/errors/error_codes.json; S1 Rev 0.2 extracted text, §§4.9 and 6.4 |
| Outcome | **HUMAN_DECISION_REQUIRED** |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11a-D-001 | MAJOR | migrations/sql/0001_platform_ws_wp2_baseline.sql, design_revision CHECKs (R-13); platform.user_account CHECKs | **Verified closed.** Each freeze hash now has its own state equivalence, so a lone hash cannot pass while the revision is DRAFT or IN_REVIEW. The response’s sweep also corrected the analogous partial-identity defect. | The design_revision CHECKs independently equate FROZEN/SUPERSEDED with non-NULL lockfile_hash and content_hash. The user_account CHECKs independently require both OIDC issuer and subject exactly when auth_mode is OIDC. tests/db/test_hardening.py includes pre-freeze single-column hash cases and test_cx001_sweep_local_user_cannot_carry_half_an_oidc_identity covers half-populated OIDC identities in both auth modes. The response reports no other CHECK with the defective “state iff A AND B” form; the inspected CHECKs and changes are consistent with that sweep result. | None for this finding. | CX-CL-11a-D-001 | VERIFIED_CLOSED |
| CX-CL-11a-D-002 | MAJOR | migrations/sql/0001_platform_ws_wp2_baseline.sql, wp2.tr_freeze_evaluation_complete and tr4_lifecycle; tests/db/test_baseline.py, R-17 tests | **Verified closed.** An evaluation must contain exactly the selected class’s expected checks, correct blocking flags and a passed value matching all blocking checks. A transition to FROZEN also requires a passing evaluation for the same class. | The deferred constraint trigger validates missing/extra checks, wrong blocking flags and the aggregate passed value at commit. TR-4 rejects freezing without a passing same-class evaluation. Regression coverage includes complete WORKING/RELEASE sets, missing and extra rows, flag and passed inconsistencies, nonblocking P6 failure, and freeze attempts with no, failing or wrong-class evaluation. The new FREEZE_EVALUATION_INCOMPLETE code is present in contracts/errors/error_codes.json. | None for the mechanical completeness and freeze gate. Resolve N-29 as an owner decision (below). | CX-CL-11a-D-002 | VERIFIED_CLOSED |
| CX-CL-11a-D-003 | MAJOR | migrations/sql/0001_platform_ws_wp2_baseline.sql, platform.verify_audit_chain; tests/db/test_hardening.py, test_cx003_* | **Verified closed.** The verifier now checks that the chain head agrees with the scanned events even when the event table is empty. | The head is considered valid only when both the scanned chain and head are empty, or when sequence and hash match. Tests delete every event while retaining the head, delete the head while retaining events, and verify a genuinely empty tenant chain. Existing tests also cover a removed tail event and altered event content. | None for this finding. | CX-CL-11a-D-003 | VERIFIED_CLOSED |
| CX-CL-11a-D-004 | MINOR | migrations/sql/0001_platform_ws_wp2_baseline.sql, platform.tr_audit_chain and sequence grants; tests/db/test_hardening.py, test_cx004_overriding_system_value_cannot_choose_the_audit_id | **Verified closed.** The trigger assigns the audit id itself, including when an INSERT uses OVERRIDING SYSTEM VALUE. | tr_audit_chain assigns NEW.id from the identity sequence. The sequence has USAGE/UPDATE granted to peep_integrity, the trigger’s security-definer owner. The regression test uses OVERRIDING SYSTEM VALUE and confirms the stored id is the generated positive id. | None for this finding. | CX-CL-11a-D-004 | VERIFIED_CLOSED |
| CX-CL-11a-D-005 | OBSERVATION | tasks/CL-11a/RESPONSE_r1.md, N-29; migrations/sql/0001_platform_ws_wp2_baseline.sql, expected_preconditions | **New owner decision, not a code defect established by the cited source.** The implementation follows the response’s stated interpretation: WORKING expects P1–P6 with P6 nonblocking; RELEASE expects P1–P9 with all blocking. The source language does not unambiguously settle both points. | S1 I-1 says WORKING evaluates P1–P5, whereas the §4.9 table includes P6 as a reported, nonblocking row. The source does not explicitly say RELEASE P6 is blocking; the response identifies its GC-08 analogy. N-29 records this distinction rather than presenting the interpretation as source-mandated. | Owner to confirm or revise N-29. Preserve the selected policy and source rationale in the decision record. | — | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-13 | MET | Each freeze hash is constrained independently; sweep fixed the analogous OIDC pair. |
| R-17 | MET, subject to N-29 | Completeness, flags, and passed consistency are enforced at commit; freezing requires a passing same-class evaluation. The exact class-specific precondition policy still needs owner confirmation. |
| R-18 | MET | Head and scanned chain are compared for empty and nonempty cases; regression coverage exercises both deletion directions. |
| Audit ID policy (D-004) | MET | Trigger overwrites caller-supplied id, including with OVERRIDING SYSTEM VALUE. |

## Validation-claims check

RESULT_r3 reports `pytest -q`: 368 passed (236 non-database, 132 database) on PostgreSQL 16.15, and `ruff check src tests migrations`: clean. The targeted regressions described above are present in the checked-in test files. I did not rerun the suite. GitHub Actions runs and commit status checks were not available for commit 61bd92d (the repository returned no runs or status checks), so CI success for this commit is not independently verified.

## Items the reviewer could not verify

- I did not independently execute `pytest -q` or Ruff in this review.
- The owner has not yet confirmed N-29’s WORKING P6 and RELEASE blocking interpretation in the reviewed materials.

## Decisions the reviewer believes need the owner

- Confirm or revise N-29: whether WORKING stores P6 as a nonblocking reported check despite I-1 naming P1–P5, and whether RELEASE P6 is blocking. Until that decision is recorded, the implementation-level fixes are verified closed but the deliverable’s overall disposition remains HUMAN_DECISION_REQUIRED.
