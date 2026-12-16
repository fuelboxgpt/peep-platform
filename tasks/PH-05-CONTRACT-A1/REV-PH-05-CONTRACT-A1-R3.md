# REV-PH-05-CONTRACT-A1-R3 — independent review round 3 of contract amendment A1 (ADR-092)

| Field | Value |
|---|---|
| Work package | PH-05-CONTRACT-A1 (contract amendment A1 to the PH-05 contract lock ADR-090) |
| Pull request | fuelboxgpt/peep-platform#84, `task/PH-05-CONTRACT-A1` → `dev/PH-05` |
| Commit reviewed | `84959e4` (fix round 2: `408fe49`, `59f9647`, `84959e4` over the round-2 review commit `bba00a0`); diff `git diff origin/dev/PH-05...HEAD` (34 files), fix-round diff `git diff bba00a0..HEAD` (15 files) |
| Mode | Contract work for Mode B rules (independence, release gate, SEooC, profile pin); no runtime Mode B code built |
| Reviewer | Claude Fable 5.2 (`claude-fable-5-2`), started by the PH-05 coordinating session; branch `rev/PH-05-CONTRACT-A1-R3`, worktree `C:\PEEP\worktrees\rev-a1-r3` |
| Author session seen | Fix round 2 by Claude Opus 5.5 (per `RESPONSE_r2.md`). Not this session |
| Date | 2026-12-16 |
| Round | R3 of max. 3 (ADR-091): the last round |

## 0. Independence

1. This session took no part in drafting A1 or in either fix round. Its context holds the brief from the coordinating
   session, the repository, the owner answers as relayed in that brief, and the round-2 review.
2. Tier: Fable and Opus count as the same tier (OWNER-ANSWERS-R1 A-15). Not below the author.
3. No approval is given by this report (DR-061). The owner decides.
4. The owner's answers A-21 … A-24 reached this session only as one line each in the brief. The chat itself was not
   seen. FND-004 says what that means for the check of the OWNER-ANSWERS rows.

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff origin/dev/PH-05...HEAD` (stat), `git diff bba00a0..HEAD` (in full) | The change set and the fix round |
| `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md` | The amended ADR, in full |
| `tasks/PH-05-CONTRACT-A1/REV-PH-05-CONTRACT-A1-R2.md` | The round-2 findings FND-001 … FND-005 to check |
| `tasks/PH-05/OWNER-ANSWERS-R1.md` | Rows A-21 … A-24 against the owner's answers as relayed |
| `src/peep/api/models_ph05.py`, `src/peep/api/models.py` (`VariantIn`, `RequirementIn`), `src/peep/api/routes/compliance.py` (revision profile route) | Changed contract bodies and the 501 route |
| `contracts/schemas/domain/lockfile.schema.json`, `contracts/fixtures/examples/lockfile/{valid,invalid}/` | Lockfile description, conditionals and examples (A-21) |
| `contracts/errors/error_codes.json` (five A1 codes, `COMPLIANCE_PROFILE_CHANGE_REFUSED`, `APPROVAL_POLICY_VIOLATION`), `src/peep/api/errors.py:40-62` | Catalogue entries and how `user_message` is rendered |
| `contracts/openapi/peep-api.v1.json` (revision profile route, `RevisionComplianceIn/Out`, `VModelBoardOut`) | OpenAPI against the models and the ADR |
| `src/peep/revision/service.py:425-545`, callers of `lockfile.write_header` | When the lockfile header is written (FND-001 of this round) |
| `docs/architecture/registers/register_data.py` (row ADR-092), `csv/ADR.csv`, `src/T_governance.md`, `tasks/PH-05/STAGE_PLAN.md` | Register row and plan record |
| `tests/api/test_ph05_a1_contract.py`, `tests/api/test_api_contract.py`, `tests/db/test_ph05_api.py`, `tests/db/api_support.py`, `tests/contracts/conftest.py` | Tests touched or exercised |
| `tasks/PH-05-CONTRACT-A1/RESPONSE_r2.md` | Author's response; read after the runs and probes of §2 were started and the probes of §2.1 were written down |

## 2. Runs

Windows, `.venv` of the main checkout, `PYTHONPATH=src` (`peep.__file__` is in this worktree),
`PYTHONDONTWRITEBYTECODE=1`. Database: own `postgres:16` container `rev-a1-r3-pg` on `127.0.0.1:55473`, removed
afterwards. The owner's containers were not touched.

| Command | Output (excerpt) | Result |
|---|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` | PASS |
| `python -m peep.api.openapi --check` | `openapi: up to date` (exit 0) | PASS |
| `pytest -q tests/api/test_api_contract.py tests/api/test_ph05_a1_contract.py tests/contracts/test_schemas.py test_catalogue_and_ports.py test_registers_in_sync.py test_migration_heads.py test_code_sweep.py` | `620 passed, 1 warning in 83.98s` | PASS |
| `pytest -q tests/db/test_ph05_api.py` (`PEEP_REQUIRE_DB=1`) | `11 passed, 1 warning in 340.01s` | PASS |
| `pytest -q tests/contracts tests/golden` (records-only rule, before the commit of this file) | `2 failed, 1050 passed, 1 skipped, 1 warning in 474.65s`; the two failures are `test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]`, the same two local-only cases as in rounds 1 and 2 and in the author's report; not caused by this change set and not investigated here | PASS with the two known local failures |
| `python tools/dashboard/status.py <tmp-dir>` | exit 0 | PASS |
| Register uniqueness | `ADR-092` on one row of `register_data.py`; `test_registers_in_sync.py` passes (CSV, Part T and data file agree) | PASS |
| Migration chain | No migration added; head stays `0028` (`test_migration_heads.py` passes) | PASS |
| CI on `84959e4` (`gh pr checks 84`) | Run 49860353592 on head `84959e4`: `scope` pass, `stack` pass, `test (1)` pass, `test (2)` pass, `test (3)` pass, `ui` pass | PASS (all six checks green) |

### 2.1 Probes (own inputs, through the schema validator, the models and HTTP)

| Probe | Real output | Result |
|---|---|---|
| Lockfile 0.2 with section E and no pin (the A-21 form), built from `a1_mode_b_pinned.json` | `valid` | PASS |
| Lockfile 0.2 without E; 0.2 + `compliance_profile`; 0.2 + `asil_level: null` only | `INVALID` each | PASS |
| Lockfile 0.3 with `compliance_profile: 'UNKNOWN'`; with both `null`; without the profile key; without E | `INVALID` each | PASS (UNKNOWN has no 0.3 form, as the description now says) |
| Lockfile 0.3 Mode A with an ASIL; Mode A with `null`; Mode B `ASIL_E` | `INVALID` / `valid` / `INVALID` | PASS |
| Valid example files that are `peep-lockfile/0.2` | none (`[]`) | FND-002 |
| `RevisionComplianceIn` `GENERAL_PE` + rationale, no `decision_ref` | accepted by the body (the 409 of A-23 needs the variant's history; left to the service, as the ADR says) | As designed |
| `decision_ref`: `DR-061`, `ADR-0920` / `ADR-92`, `adr-092`, `'ADR-092 '`, `'ADR-092\n'`, `''`, `OWNER` | accepted / `string_pattern_mismatch` each | PASS |
| `rationale` of 4001 characters; extra `set_by` | `string_too_long`; `extra_forbidden` | PASS |
| `rationale='   '` (spaces only) | accepted | Observation O-1 |
| `RevisionComplianceOut` without the `rationale` and `decision_ref` keys; with both `None` | `missing`; accepted | PASS (both always returned) |
| `ReleaseBlocker`: `'UNTAGGED: a\r\nb'`, `' UNTAGGED: a'`, `'ASIL_MISSINGX: a'` | `string_pattern_mismatch` each | PASS |
| `ReleaseBlocker`: `'ASIL_MISSING: x\u2028y'`, `'…x\x0by'`, `'…x\x85y'`, `'ASIL_MISSING:  '` | accepted each | Observation O-2 |
| HTTP `PUT /revisions/{r}/compliance-profile` `GENERAL_PE` + rationale + `DR-061`; same without ref; ref `null`; Mode B `QM` + ref | `501 NOT_IMPLEMENTED` each | PASS |
| HTTP same route: `decision_ref: 'OWNER-CHAT'` | `422 REQ_SCHEMA_INVALID` (`decision_ref`, "String should match pattern '^(ADR\|DR)-[0-9]{3,}$'") | PASS |
| HTTP same route: no `rationale`; key `profile_decision_ref`; profile `UNKNOWN` | `422 REQ_SCHEMA_INVALID` each (`Field required`; `Extra inputs are not permitted`; literal error) | PASS |
| HTTP `POST /revisions/{r}/reviews` with `author_id` | `422 REQ_SCHEMA_INVALID` | PASS |
| OpenAPI: `RevisionComplianceOut.required` | all eight fields, `rationale` and `decision_ref` included | PASS |
| OpenAPI: `release_blockers.items.pattern` | `^(PROFILE_UNKNOWN\|…\|CHANGE_TRACKING_MISSING): [^\r\n]+$` | PASS |
| When is the lockfile header written? | Only caller of `lockfile.write_header`: `revision/service.py:254` (submit). The freeze reads the stored document (`_p1`, `:530`) | Basis of FND-001 |

## 3. Planted defects

Each alone, in a scratch copy of `HEAD` (`git archive`). For a defect in a model, the OpenAPI file was regenerated
after `--check` had been noted, so "tests" means: would a test still fail if the author had regenerated the file.
Tests run per defect: `tests/api/test_ph05_a1_contract.py`, `test_api_contract.py`, `tests/contracts/test_schemas.py`,
`test_catalogue_and_ports.py`, `test_code_sweep.py`.

| ID | Location | Defect | `openapi --check` | Tests | Result |
|---|---|---|---|---|---|
| M1 | `error_codes.json` | `MODE_B_NEEDS_TWO_MEMBERS` 409 → 403 (R2 N6) | up to date | 1 failed | KILLED (was SURVIVED in R2) |
| M2 | `error_codes.json` | code renamed `MODE_B_NEEDS_2_MEMBERS` (R2 N7) | up to date | 1 failed | KILLED (was SURVIVED in R2) |
| M3 | `ReleaseBlocker` | end anchor `$` dropped | differs | 1 failed | KILLED |
| M4 | `ReleaseBlocker` | `[^\r\n]+` → `.+` | differs | 1 failed | KILLED |
| M5 | `RevisionComplianceIn.decision_ref` | `str` instead of `DecisionRef` | differs | 1 failed (`test_revision_profile_body_…`) | KILLED |
| M6 | `RevisionComplianceOut.rationale` | optional (default `None`) | differs | 1 failed | KILLED |
| M7 | `RevisionComplianceIn` | `decision_ref` removed | differs | 1 failed | KILLED |
| M8 | `ReleaseBlockerCode` | `PROFILE_UNKNOWN` dropped (R2 N11) | differs | 1 failed | KILLED (was SURVIVED in R2) |
| M9 | lockfile schema description | UNKNOWN revision "gets a 0.3 lockfile with GENERAL_PE" | up to date | 1 failed | KILLED |
| M10 | lockfile schema, 0.1 / 0.2 branch | `asil_level` no longer forbidden outside 0.3 | up to date | `484 passed` | **SURVIVED** — FND-002 |
| M11 | `VariantIn` text | "only members that are people count" → "every member counts" | differs | 1 failed | KILLED |
| M12 | `error_codes.json` | A-23 sentence removed from the meaning of `COMPLIANCE_PROFILE_CHANGE_REFUSED` | up to date | `484 passed` | **SURVIVED** — FND-003 |
| M13 | `error_codes.json` | A-22 wording removed from the meaning of `MODE_B_NEEDS_TWO_MEMBERS` | up to date | `484 passed` | **SURVIVED** — FND-003 |
| M14 | `RevisionComplianceOut.decision_ref` | `str` instead of `DecisionRef` | differs | 1 failed | KILLED |
| M15 | `error_codes.json` | `REVIEW_AUTHOR_UNKNOWN` 409 → 422 | up to date | 1 failed | KILLED |
| M16 | `RevisionComplianceIn.rationale` | optional | differs | 1 failed | KILLED |

16 planted, 13 killed, 3 survived. The three round-2 survivors (N6, N7, N11) are now killed.

Two further defects landed on the locked variant body `CompliancePolicyIn.decision_ref` (same source line as the new
field; not changed by this round): type `str`, and the field removed. Both are caught by `openapi --check`. After
regeneration the five contract test files pass (`484 passed`); the guard for them is the database test
`test_the_compliance_profile_changes_and_mode_b_to_a_needs_a_decision`, which was not run per defect. Not counted.

## 4. Author's pre-hand-over table, re-run

| Claim (`RESPONSE_r2.md`) | Re-run | Result |
|---|---|---|
| §4.4 P8: `VariantIn` sentence removed → KILLED by `test_owner_answers_reach_the_openapi_bodies[VariantIn-…]` | M11 above: 1 failed | Reproduced |
| §4.4 P11: one row of the ADR-092 §2.4 table loses its code → KILLED by `test_release_blocker_codes_are_one_list` | `1 failed, 33 passed`, that test | Reproduced |
| §4.4 P13: `ROLE_CHANGE_REFUSED` owner MOD-01 → MOD-02 → KILLED | `1 failed, 33 passed`, `test_each_new_a1_code_…[ROLE_CHANGE_REFUSED]` | Reproduced |
| §4.2: the new test on `bba00a0` gave `6 failed, 25 passed` | The test file of `408fe49` on an archive of `bba00a0`: `11 failed, 23 passed` | **Numbers not reproduced** (FND-005); the substance holds: the test fails before the fix |
| §4.5: `620 passed`; `tests/db/test_ph05_api.py` `11 passed` | `620 passed`; `11 passed` | Reproduced |

## 5. Round-2 findings: status

| R2 finding | Severity | Status in R3 | Evidence |
|---|---|---|---|
| FND-001 lockfile of a revision whose profile is UNKNOWN | Major | **Resolved to A-21** | ADR §2.1 "The pin" (lines 82-93): `write_header` writes `peep-lockfile/0.2`, section E, no pin, while the profile is UNKNOWN, and 0.3 once both values exist; "Nothing is defaulted". §3 item 1 says the same and gives WT-1 the `_p1` change ("section E in 0.2 and 0.3"). Schema description: E "exactly when … 0.2 or … 0.3", and the UNKNOWN sentence with A-21. Probes §2.1: the 0.2 form is valid, UNKNOWN has no 0.3 form. Helpers return NULL for it (§2.1 lines 94-98). One case next to it is not stated: FND-001 of this round (Minor) |
| FND-002 (a) `rationale` stored nowhere | Minor | **Resolved** | Column `profile_set_rationale` (§3 item 1, marked Proposal); `RevisionComplianceOut.rationale`, required in the OpenAPI schema |
| FND-002 (b) Mode A on a Mode B variant's UNKNOWN revision | Minor | **Resolved to A-23** | `RevisionComplianceIn.decision_ref` (`^(ADR\|DR)-[0-9]{3,}$`); ADR §2.1 lines 72-78, §3 item 2; 409 `COMPLIANCE_PROFILE_CHANGE_REFUSED` without it; stored in `profile_decision_ref`, returned in `RevisionComplianceOut.decision_ref`; catalogue meaning extended. HTTP probes §2.1. The `user_message` of that code still speaks of the variant: FND-003 |
| FND-003 (a) stage plan behind | Minor | **Resolved** | `tasks/PH-05/STAGE_PLAN.md` A1 paragraph: A-17 … A-19, A-21 … A-24, `PROFILE_UNKNOWN`, five routes, five errors |
| FND-003 (b) `VariantIn` silent on the refusal | Minor | **Resolved** | `VariantIn` docstring; in the OpenAPI schema description (test and M11) |
| FND-003 (c) who counts as a member | Minor | **Resolved to A-22** | ADR §2.3 lines 183-189; `CompliancePolicyIn`, `VariantIn`; catalogue meaning and message of `MODE_B_NEEDS_TWO_MEMBERS`. How an account is known to be a person is a proposal: §7 item 2 |
| FND-004 (a) two blocker lists can drift | Minor | **Resolved** | `RELEASE_BLOCKER_CODES = get_args(ReleaseBlockerCode)`; `test_release_blocker_codes_are_one_list` also ties it to the ADR table; M8 killed |
| FND-004 (b) a second line in one entry | Minor | **Resolved** | Pattern `^(…): [^\r\n]+$`; M3, M4 killed; `'UNTAGGED: a\r\nb'` refused |
| FND-005 (a) revision profile route not in the 501 list | Minor | **Resolved** | `tests/db/test_ph05_api.py:60-61`; `11 passed` |
| FND-005 (b) no test names the five new codes | Minor | **Resolved** | `tests/api/test_ph05_a1_contract.py`: name, status, owner module, surface, HTTP problem status, ADR and OpenAPI text; M1, M2, M15 killed |

All five round-2 findings are resolved.

### 5.1 Consistency of the six artefacts

| Rule | Contract text (models / OpenAPI) | ADR-092 | Schema | Error catalogue | Registers and plan |
|---|---|---|---|---|---|
| A-21 0.2 lockfile, no pin | n/a (no API body) | §2.1, §3 item 1, §5 items 5, 10 | description; conditionals unchanged and correct | n/a | register row, STAGE_PLAN |
| A-22 only people count | `VariantIn`, `CompliancePolicyIn` | §2.3, §3 item 4, §5 item 10 | n/a | `MODE_B_NEEDS_TWO_MEMBERS` meaning, message (`{people}`) | register row, STAGE_PLAN |
| A-23 `decision_ref` for Mode A | `RevisionComplianceIn/Out` | §2.1, §3 items 1-2, §5 item 5 | n/a | `COMPLIANCE_PROFILE_CHANGE_REFUSED` meaning (message not: FND-003) | register row, STAGE_PLAN |
| A-24 Mode B write needs AUTHOR | `RequirementIn`, `AssumptionOfUseIn`, `ReviewRoundIn` | §2.2, §3 item 3, §5 item 6 | n/a | existing `APPROVAL_POLICY_VIOLATION` (403) | register row, STAGE_PLAN |

`openapi --check` passes, so the OpenAPI file equals the models. No contradiction found between the six.

### 5.2 Status words and proposals

| Check | Evidence | Result |
|---|---|---|
| ADR-092 status | "APPROVED (owner, in chat, 2026-12-16: … A-21 … A-24 …). … Field names, error codes, table and trigger shapes and every other detail beyond the answers stay this amendment's **proposals** … not owner-approved" | Correct |
| Register status column | "APPROVED (owner, in chat, 2026-12-16: OWNER-ANSWERS-R1 A-01...A-06, A-17...A-19, A-21...A-24); field names, codes and shapes PROPOSED" | Correct |
| New catalogue codes | `source` of each: "NEW, PROPOSED" | Correct |
| Author's additions of round 2 marked "Proposal" in the ADR | Column names `profile_set_rationale`, `profile_decision_ref` (§3 item 1 "Proposal names"); form-only check of `decision_ref` (§2.1 line 75); 0.2 accepted at freeze only for pre-0029 revisions (§2.1 line 91); what a content write is, the trigger check, and the dropped review-time AUTHOR check (§2.2 lines 148-157, §5 item 6 "Still a proposal"); `account_kind` and "unrecorded kind does not count" (§2.3 lines 185-189, §5 item 10) | Each is marked; none is presented as approved |
| A proposal that contradicts an owner answer | None found. Two proposals reach further than the answer they hang on; they are put to the owner in §7 items 1 and 2 | No finding |
| OWNER-ANSWERS rows A-21 … A-24 hold only what the owner said | The core of each row equals the answer as relayed to this session. Each row also carries more text: FND-004 | FND-004 |

## 6. Findings of this round

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Minor | `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md:66-71`, `:82-93` | One path gives a **Mode B RELEASE freeze whose lockfile carries no pin**. The header is written only at submit. A revision created before 0029 is submitted while UNKNOWN and gets a 0.2 lockfile (A-21). An APPROVER then sets Mode B values while it is IN_REVIEW (the set route works on IN_REVIEW). `PROFILE_UNKNOWN` no longer blocks. The freeze rule (Proposal) accepts a 0.2 lockfile "only for a revision created before 0029", which this revision is. So the RELEASE is frozen with a hashed lockfile that says nothing about the profile, although the revision had both values at freeze. The gate still reads the right values (revision columns, immutable once set), and nothing is defaulted. But A-01 and ADR-089 §4 ("pinned in the lockfile at freeze") are not met for this release, and the ADR does not say that this is intended. A-21 covers a revision that is UNKNOWN; it does not cover one that has values at freeze. | Only caller of `write_header`: `revision/service.py:254` (submit); `_p1` reads the stored document. ADR lines 69, 83-84, 91-92. | State the rule in §2.1 and §3 item 1. Recommended: at freeze, a 0.2 lockfile is accepted only while the revision's profile is still UNKNOWN; a revision that has both values needs a 0.3 lockfile, so a value set while IN_REVIEW needs the header written again (return to DRAFT and submit, or the set route rewrites the header of a revision that is not frozen). The alternative is to keep it as drafted and say so. Owner question: §7 item 3. Can be done in WT-1's fix round with a one-line ADR change; no contract body changes. | Open |
| FND-002 | Minor | `contracts/fixtures/examples/lockfile/valid/`, `invalid/`; `contracts/schemas/domain/lockfile.schema.json` (second `allOf` entry, `else`) | The lockfile form A-21 makes the live form for UNKNOWN revisions (0.2, section E, no pin) has **no example file**, and the rule "0.1 and 0.2 carry no pin" is guarded for `compliance_profile` only. No valid example is `peep-lockfile/0.2` at all. Round 2 offered "one valid example or a sentence"; the sentence was added and a test checks the sentence, not the schema behaviour. | M10 survived (`484 passed`): with `asil_level` allowed in a 0.2 header, every test passes. Probe §2.1: valid examples with 0.2: `[]`. | Add `valid/a1_v02_unknown_no_pin.json` (0.2, E, no pin) and `invalid/a1_v02_with_asil_level.json` (+ `.why.txt`). | Open |
| FND-003 | Minor | `contracts/errors/error_codes.json:1335-1341`, `:1455`; `src/peep/api/routes/compliance.py:163-164` | Catalogue and route text behind A-22 / A-23. (a) `COMPLIANCE_PROFILE_CHANGE_REFUSED` now has two causes on the revision route (already set; Mode A without `decision_ref`), but its `user_message` is still "Variant {variant} cannot leave Mode B without an owner decision record". For "already set" that message is wrong, and `{variant}` renders `?` unless WT-1 passes it. The author lists this as open point 3 and leaves it to WT-1. (b) The A-22 and A-23 wording of the two catalogue meanings is guarded by no test. (c) The route summary says "(APPROVER, once)" and does not name the `decision_ref` rule; the body description does. | `errors.py:46-49` (missing placeholders render `?`). M12 and M13 survived. | (a) WT-1, when it builds the route: either a message that fits both causes, or a separate code for "already set"; the WT-1 review checks the rendered message through HTTP. (b) and (c): one assertion on the two meanings; half a sentence in the summary. None blocks the merge. | Open |
| FND-004 | Minor | `tasks/PH-05/OWNER-ANSWERS-R1.md:68-71` | Rows A-21 … A-24 hold more than the owner's answer as it was relayed to this review. A-21 adds "State it in ADR-092 §2.1, §3 item 1 and the lockfile 0.3 schema description"; A-22 adds "(service or AI accounts)"; A-23 adds "The contract states where the reference and the rationale are stored and returned"; A-24 adds "State it in ADR-092 §5 and the relevant contract descriptions". These read like the reviewer's recommendations and the relaying session's instructions, written into the column "Owner's answer". None changes the meaning of an answer, and the section header does say "as relayed by the coordinating session". But the record cannot be told apart from the owner's own words, and ADR-092 §2.3 line 183 repeats "service or AI accounts" under "(owner, A-22)". This session did not see the chat, so it cannot say which words are the owner's. | Brief of this review: A-21 "UNKNOWN revision gets a peep-lockfile/0.2 lockfile without a pin"; A-22 "only members that are people count toward 'two or more people'"; A-23 "Mode A on an UNKNOWN revision of a Mode B variant needs an owner decision reference"; A-24 "Mode B writes by a user without AUTHOR role refused". | Either the owner confirms the four rows as written (§7 item 4), or each row is cut to the answer and the "state it in …" parts move to a separate "applied in" column. | Open |
| FND-005 | Minor | `tasks/PH-05-CONTRACT-A1/RESPONSE_r2.md:61-63` | A claim that does not reproduce in its numbers: "run on `bba00a0` + the new file: `6 failed, 25 passed`". With the test file as first committed (`408fe49`) on an archive of `bba00a0` the result is `11 failed, 23 passed`. The claim is probably about an earlier draft of the test file that is not in the repository. The point it makes (the test fails before the fix and passes after) holds. | §4 row 4. | Correct the sentence, or say which version of the file was run. Records only. | Open |

Counts: Blocker 0, Major 0, Minor 5.

Observations (no fix required):

- **O-1.** `RevisionComplianceIn.rationale` accepts text of spaces only (`min_length=1`). The locked bodies of ADR-090
  behave the same; WT-1 may refuse blank text in the service.
- **O-2.** A blocker entry may carry U+2028, U+0085 or a vertical tab, and a detail of one space. "One line" is
  bound for `\r` and `\n` only, which is what round 2 asked for.
- **O-3.** A-24 uses the existing 403 `APPROVAL_POLICY_VIOLATION`, whose `user_message` is "Approval refused: {rule}".
  For a refused requirement write the word "Approval" will read oddly. ADR-090 already uses this code for role
  refusals, so it is consistent; WT-1 chooses the `{rule}` text.
- **O-4.** `decision_ref` on the revision route is checked for form only (Proposal, as the variant route does today):
  any `ADR-nnn` or `DR-nnn` is accepted, also one that does not exist or is not about this revision. See §7 item 5.

Contract against implementation at this commit (recorded, not findings; unchanged from round 2): the built variant
route and variant creation do not yet refuse Mode B on an install with fewer than two people, and
`tests/db/test_ph05_api.py` still switches to Mode B under LOCAL_SINGLE_USER. ADR-092 §2.3 gives both to WT-1's fix
round. `_p1` still checks "E exactly in 0.2" (`service.py:538`); §3 item 1 gives the change to WT-1.

## 7. Decisions the reviewer believes need the owner

1. **Review-time AUTHOR check dropped (author's proposal, ADR-092 §2.2 lines 155-157).** Today (migration 0028,
   ADR-090 item 5) a Mode B review is refused when the author does not hold AUTHOR. The author proposes to drop that
   check for derived authors, because A-24 refuses the write itself. It does not contradict A-24. But the case A-24
   was meant to remove can still arise in two ways: an author loses AUTHOR after writing; and an `INHERITED` author
   who wrote the item in a Mode A parent revision without holding AUTHOR, when the child draft is Mode B. With the
   proposal, neither blocks a review. Options: (a) accept the proposal: AUTHOR is checked at the write only;
   (b) keep the review-time check as well (one rule in 0029; an author without the role then blocks reviews of the
   item again, which is what A-24 set out to avoid); (c) check at review time only the authors with basis `CREATED`
   or `CHANGED` in this revision, not `INHERITED` ones.
2. **How an account is known to be a person (author's proposal, §2.3 lines 185-189).** Proposed: a recorded
   `account_kind` ∈ {PERSON, SERVICE, AI} per user account, and an account without a recorded kind does not count.
   Consequence the owner should know: right after migration 0029 no existing account has a kind, so every existing
   install has zero counted people, and Mode B is refused everywhere until someone records the kinds. Open with it:
   who may record that an account is a person (the install command, an ADMINISTRATOR, never the account itself?),
   and what happens to variants that are already Mode B (as drafted: nothing changes for them). Options: (a) accept
   as proposed and let WT-1 name who sets it; (b) 0029 marks existing accounts as PERSON (this would default an
   UNKNOWN, against the working rules); (c) the owner names the people per install once, at migration time.
3. **A revision whose values are set after submit (FND-001).** Options: (a) *recommended*: a RELEASE or WORKING
   freeze of a revision that has both values needs a 0.3 lockfile, so the header is written again after the values
   are set; (b) as drafted: the 0.2 lockfile is accepted and the values are read from the revision columns.
4. **Wording of rows A-21 … A-24 (FND-004).** Do the four rows state the answers as meant, including "service or AI
   accounts do not count" (A-22)?
5. **Is a form check of `decision_ref` enough (O-4)?** Options: (a) as proposed, form only, as on the variant today;
   (b) the reference must name a decision record that exists in the register.

Carried from round 2 and now answered: lockfile of an UNKNOWN revision (A-21), who counts (A-22), Mode A on a Mode B
variant (A-23), AUTHOR role of derived authors (A-24).

## 8. Gate status

Gate status: PASS (5 Minor findings open; no Blocker, no Major)

All five round-2 findings are resolved, the Major one (FND-001) to the owner's answer A-21. Contract bodies, ADR-092,
lockfile schema, error catalogue, OpenAPI file and registers agree with each other and with A-21 … A-24. The author's
additions are marked as proposals and none is presented as approved. The five Minor findings of this round need no
change before the merge: FND-001 and FND-003 (a) belong to WT-1's fix round and its review, FND-002 and FND-003 (b),
(c) are small additions, FND-004 and FND-005 are records. This was the last round (R3 of 3, ADR-091). This report
approves nothing; the owner decides on the contract amendment and on the items of §7.
