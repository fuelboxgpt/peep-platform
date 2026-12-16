# REV-PH-05-CONTRACT-A1-R2 — independent review round 2 of contract amendment A1 (ADR-092)

| Field | Value |
|---|---|
| Work package | PH-05-CONTRACT-A1 (contract amendment A1 to the PH-05 contract lock ADR-090) |
| Pull request | fuelboxgpt/peep-platform#84, `task/PH-05-CONTRACT-A1` → `dev/PH-05` |
| Commit reviewed | `7fd967c` (merge of `origin/dev/PH-05`, parents `2882556` and `73fd74b`) over the fix commit `901041a`; diff `git diff origin/dev/PH-05...HEAD` (30 files) |
| Mode | Contract work for Mode B rules (independence, release gate, SEooC, profile pin); no runtime Mode B code built |
| Reviewer | Claude Fable 5.2 (`claude-fable-5-2`), started by the PH-05 coordinating session; branch `rev/PH-05-CONTRACT-A1-R2`, worktree `C:\PEEP\worktrees\rev-a1-r2` |
| Author sessions seen | Fix commit `901041a` by the session that drafted A1 (Opus 5.5, per `RESPONSE_r1.md`); merge `7fd967c` by the coordinating session (Sonnet 5.5 trailer). Not this session |
| Date | 2026-12-16 |
| Round | R2 of max. 3 (ADR-091) |

## 0. Independence

1. This session took no part in drafting A1, in its fix round or in the merge. Its context holds the brief from the
   coordinating session, the repository, the owner answers and the round-1 review.
2. Tier: Fable and Opus count as the same tier (ADR-089 item 5, ADR-091). Not below the author.
3. No approval is given by this report (DR-061). The owner decides.

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff origin/dev/PH-05...HEAD`; `git show --cc 7fd967c`; `git diff HEAD^1 HEAD` and `HEAD^2 HEAD` for the two conflict files | The change set and the merge resolution |
| `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md` | The amended ADR, in full |
| `tasks/PH-05-CONTRACT-A1/REV-PH-05-CONTRACT-A1-R1.md` | The round-1 findings FND-001 … FND-007 to check |
| `tasks/PH-05/OWNER-ANSWERS-R1.md` (A-01 … A-06, A-17 … A-19) | The owner's answers the fix must reflect |
| `src/peep/api/models_ph05.py`, `models.py` (`RequirementOut`, `VariantIn`), `routes/compliance.py`, `routes/requirements.py` | Changed contract bodies and routes |
| `contracts/schemas/domain/lockfile.schema.json`, `contracts/fixtures/examples/lockfile/{valid,invalid}/a1_*` | Lockfile 0.3 pin and its examples |
| `contracts/errors/error_codes.json` (5 new codes; `COMPLIANCE_PROFILE_CHANGE_REFUSED`, `APPROVAL_POLICY_VIOLATION`, `REQ_SCHEMA_INVALID`) | New codes and the existing codes the ADR cites |
| `src/peep/revision/lockfile.py:220-256` (`write_header`), `src/peep/revision/service.py:530-540` (`_p1`) | Caller of the lockfile schema version: what is written at submit / freeze (FND-001 of this round) |
| `migrations/sql/0026_ph05_profile_rbac.sql:26-95`, `src/peep/workspace/service.py:172-188` | Checks the ADR's claim "GENERAL_PE with no `profile_decision_ref` has never been Mode B" and the helper 0029 redefines |
| `migrations/sql/0001…baseline.sql` (freeze classes, `platform.membership`) | Freeze classes WORKING / RELEASE; what a "member" is |
| `docs/architecture/registers/register_data.py` (row ADR-092), `tasks/PH-05/STAGE_PLAN.md` (A1 paragraph) | Register row and plan record |
| `tests/api/test_api_contract.py`, `tests/db/test_ph05_api.py`, `tests/contracts/test_schemas.py`, `tests/contracts/conftest.py` | Tests touched or exercised |
| `tasks/PH-05-CONTRACT-A1/RESPONSE_r1.md` | Author's response; read after the runs and probes below |

## 2. Runs

Windows, `.venv` of the main checkout, `PYTHONPATH=src` (verified: `peep.__file__` is in this worktree),
`PYTHONDONTWRITEBYTECODE=1`. Database: own `postgres:16` container on `127.0.0.1:55461`, stopped afterwards.

| Command | Output (excerpt) | Result |
|---|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` | PASS |
| `python -m peep.api.openapi --check` | `openapi: up to date` (exit 0) | PASS |
| `pytest -q tests/api/test_api_contract.py tests/contracts/test_schemas.py test_catalogue_and_ports.py test_registers_in_sync.py test_migration_heads.py test_code_sweep.py` | `586 passed, 1 warning in 69.23s` | PASS |
| `pytest -q tests/db/test_ph05_api.py` (`PEEP_REQUIRE_DB=1`) | `10 passed, 1 warning in 201.84s` | PASS |
| `pytest -q tests/contracts tests/golden` (records-only rule, before the commit of this file) | `2 failed, 1050 passed, 1 skipped, 1 warning in 478.08s`; the two failures are `test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]`, the same two local-only cases as in round 1 and in the author's report; not caused by this change set and not investigated further here | PASS with the two known local failures |
| `python tools/dashboard/status.py <tmp-dir>` | exit 0 | PASS |
| Register uniqueness | `"ADR-092"` on 1 row, no `DR-092`; `ADR-091` now on 1 row | PASS |
| Migration chain | A1 adds no migration; head stays `0028` (`test_migration_heads.py` passes). 0029 is WT-1's (ADR-090 item 8) | PASS |
| CI on `7fd967c` | Reported all green by the coordinating session; not re-queried here | Not re-run |

### 2.1 Merge resolution of `7fd967c`

| Check | Evidence | Result |
|---|---|---|
| `tests/api/test_api_contract.py` keeps the five A1 lines | Against dev (`HEAD^2`): exactly `+5` lines (4 assumptions-of-use, 1 `PUT /revisions/{revision_id}/compliance-profile`) | PASS |
| … and dev's built standards lines | Against A1 (`HEAD^1`): the two `/standards` lines changed from "WT-2 builds, 501 until then" to "built by WT-2, WP-05-002-STANDARDS" | PASS |
| No route lost or duplicated | `ROUTE_MAP` has 119 keys, no duplicate key (AST count); the test compares it with the served routes and with the OpenAPI paths, both pass | PASS |
| `tests/db/test_ph05_api.py` | 501 list keeps `GET …/assumptions-of-use`, drops the two `/standards` rows (now built); `test_requirement_out_carries_its_entity_id` kept; docstring is dev's | PASS |
| Live probe | `GET /standards` → 200; `GET /revisions/{r}/assumptions-of-use` → 501 `NOT_IMPLEMENTED` | PASS |

### 2.2 Probes (own inputs, through the schema validator, the models and HTTP)

| Probe | Real output | Result |
|---|---|---|
| Lockfile 0.3, Mode B `ASIL_C` / `'UNKNOWN'` / `''` / `'seooc'` | valid / INVALID / INVALID / INVALID | PASS |
| Lockfile 0.3, `compliance_profile: null` and `'UNKNOWN'` | INVALID / INVALID | PASS for the schema; see FND-001 (an UNKNOWN revision has no valid 0.3 form) |
| Lockfile 0.3 Mode A with `QM`; Mode B without the `asil_level` key; extra header key | INVALID / INVALID / INVALID | PASS |
| Lockfile 0.2 with both pin keys; with `asil_level: null` only; without pin; 0.1 without pin and E; `0.4` | INVALID / INVALID / valid / valid / INVALID | PASS |
| `lockfile_hash` covers the pin (`ASIL_B` → `QM` changes the hash) | `True` | PASS |
| `RevisionComplianceIn`: no rationale; `rationale=''`; profile `UNKNOWN`; extra `decision_ref` | `missing` / `string_too_short` / `literal_error` / `extra_forbidden` | PASS |
| `RevisionComplianceIn`: `GENERAL_PE` + `ASIL_D`; Mode B without ASIL | both accepted by the body (same as the locked `CompliancePolicyIn`; the 422 is left to the service) | As designed |
| `ReleaseBlocker`: `PROFILE_UNKNOWN: …`; `PROFILE_UNKNOWN:`; `profile_unknown: x`; `MODE_B_GATE: PROFILE_UNKNOWN: x` | accepted / refused / refused / refused | PASS |
| `ReleaseBlocker`: `'PROFILE_UNKNOWN: a\nNOT_REVIEWED: b'` | accepted | FND-004 |
| `MembershipRolesIn`: `[ADMINISTRATOR]`; six with a duplicate; `[ADMIN]` | accepted / `too_long` / `literal_error` | PASS |
| `ReviewRoundIn` with `author_id`, `author_ids`, `author_basis` | `extra_forbidden` each | PASS |
| `AouKey`: `aou-1`, `AOU-`, 64-character tail, trailing newline | refused each | PASS |
| HTTP `PUT /revisions/{r}/compliance-profile` (Mode B, `SEooC`, rationale) | `501 NOT_IMPLEMENTED` | PASS |
| HTTP same route with `decision_ref`; without `rationale` | `422 REQ_SCHEMA_INVALID` both | PASS |
| HTTP `POST /revisions/{r}/reviews` without / with `author_id` | `501 NOT_IMPLEMENTED` / `422 REQ_SCHEMA_INVALID` | PASS (ADR §2.2 claim holds) |
| HTTP `PUT /memberships/{u}/roles` `[ADMINISTRATOR]` / `[ADMIN]` | `501` / `422 REQ_SCHEMA_INVALID` | PASS |
| ADR claim "GENERAL_PE with no `profile_decision_ref` has never been Mode B" | `ws.tr_profile_change` (0026:45-55) refuses Mode B → Mode A without a new reference; the service keeps the stored reference (`coalesce`) | Holds |

## 3. Planted defects

Each alone, in a scratch copy of `HEAD` (`git archive`), judged by the named guard.

| ID | Location | Defect | Guard | Result |
|---|---|---|---|---|
| S3 (R1) | `lockfile.schema.json` `asil_level` enum | drop `SEooC` | `test_schemas.py` | KILLED (`1 failed, 59 passed`) — was SURVIVED in R1 |
| S4 (R1) | 0.3 conditional | `asil_level` key not required | `test_schemas.py` | KILLED (`1 failed, 105 passed`) — was SURVIVED in R1 |
| M9 (R1) | `routes/requirements.py:46` | `id` = a stable but wrong UUID (uuid5 of the key) | `test_requirement_out_carries_its_entity_id` | KILLED (`1 failed`) — was SURVIVED in R1 |
| N1 | `RELEASE_BLOCKER_CODES` | drop `PROFILE_UNKNOWN` | `openapi --check` | KILLED |
| N2 | `VModelBoardOut.compliance_profile` | not nullable | `openapi --check` | KILLED |
| N4 | `ProfileBasis` | drop `UNKNOWN` | `openapi --check` | KILLED |
| N5 | `routes/compliance.py` | `PUT` → `POST` on the revision profile route | `test_api_contract.py` | KILLED |
| N6 | `error_codes.json` | `MODE_B_NEEDS_TWO_MEMBERS` 409 → 403 | catalogue, code-sweep and schema tests | **SURVIVED** — FND-005 |
| N7 | `error_codes.json` | code renamed `MODE_B_NEEDS_2_MEMBERS` | same | **SURVIVED** — FND-005 |
| N9 | `ROUTE_MAP` | drop the revision profile line | `test_api_contract.py` | KILLED |
| N10 | lockfile section-E conditional | E required for 0.2 only | `test_schemas.py` | KILLED |
| N11 | `ReleaseBlockerCode` Literal | drop `PROFILE_UNKNOWN` (tuple unchanged) | `openapi --check` | **SURVIVED** (`openapi: up to date`) — FND-004 |
| N12 | `ReviewRoundOut.author_basis` | optional | `openapi --check` | KILLED |
| N13 | `put_revision_compliance` | body `CompliancePolicyIn` (no rationale) | `openapi --check` | KILLED |
| N14 | profile conditional | Mode B `asil_level` unconstrained (null allowed) | `test_schemas.py` | KILLED |
| N15 | AOU `DELETE` | path parameter renamed | `test_api_contract.py` | KILLED |

16 planted, 13 killed, 3 survived. The three R1 survivors are now killed.

## 4. Round-1 findings: status

| R1 finding | Severity | Status in R2 | Evidence |
|---|---|---|---|
| FND-001 UNKNOWN defaulted by the backfill; ADR self-contradiction | Major | **Resolved to A-17**; one new gap from the fix, FND-001 of this round | ADR §2.1 lines 57-72 and §3 item 1 ("No backfill"); helpers return NULL, "never the variant's current value" (§2.1 76-80); blocker `PROFILE_UNKNOWN` in `RELEASE_BLOCKER_CODES`; route `PUT /revisions/{revision_id}/compliance-profile` (501), APPROVER only; `VModelBoardOut.compliance_profile` nullable; §4 lists the backfill as rejected by the owner |
| FND-002 legacy `DECLARED` rounds count as independent | Major | **Resolved to A-18** | ADR §2.2 lines 102-106, §2.4 `NO_INDEPENDENT_APPROVAL` row, §3 item 3; `ReviewRoundOut.independent` and `author_basis` descriptions in the model and the OpenAPI file |
| FND-003 readings of A-01 and A-03 not put to the owner | Minor | **Resolved** | A-19 confirms both; ADR §2.1 line 47, §2.3 line 144, §5 item 9; the ADR-089 wording conflict stays recorded (§5 last paragraph) |
| FND-004 status word | Minor | **Resolved** | ADR header and register status column: `APPROVED (owner, in chat, 2026-12-16: OWNER-ANSWERS-R1 A-01...A-06, A-17...A-19); field names, codes and shapes PROPOSED` — reads correctly on its own |
| FND-005 two schema rules without an example | Minor | **Resolved** | `valid/a1_mode_b_seooc_pinned.json`, `invalid/a1_v03_without_asil_key.json` + `.why.txt`; S3 and S4 killed |
| FND-006 no test of `RequirementOut.id` | Minor | **Resolved** | `tests/db/test_ph05_api.py::test_requirement_out_carries_its_entity_id` passes; M9 killed |
| FND-007 consequences of two proposals not stated | Minor | **Resolved** as asked: (b) decided by A-19 (`MODE_B_NEEDS_TWO_MEMBERS`); (a) stated in §2.2 and put to the owner in §5 item 6 | The owner has not answered (a) yet: see §7 item 1 |

## 5. Findings of this round

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md:57-65`, `:73-75`; `contracts/schemas/domain/lockfile.schema.json` (0.3 conditional and its description); `src/peep/revision/lockfile.py:225-240` | The A-17 fix leaves one case without a rule: **what lockfile is written for a revision whose profile is UNKNOWN.** §2.1 says `write_header` "writes `peep-lockfile/0.3` with the revision's values". A revision created before 0029 has no values. `peep-lockfile/0.3` requires `compliance_profile` from two values and cannot say UNKNOWN. The ADR allows such a revision to be frozen in two cases: every WORKING freeze (only RELEASE is blocked), and a RELEASE freeze on a variant that has never been Mode B. `write_header` also runs at every submit. So, read literally, either every revision that existed before 0029 produces a schema-invalid lockfile, or the builder writes `GENERAL_PE` into a hashed, immutable record. The second is the defaulting the owner refused in A-17. It also makes `platform.revision_profile` return a pinned `GENERAL_PE` for a WORKING-frozen revision of a Mode B variant ("a FROZEN revision with a 0.3 lockfile returns the lockfile pin"). | Probe §2.2: 0.3 with `compliance_profile: null` → INVALID; with `'UNKNOWN'` → INVALID; 0.2 without pin → valid. Freeze classes `WORKING`, `RELEASE` (baseline `:163`, `:245`). `_p1` today checks "E exactly in 0.2" (`service.py:538`). | State the rule in §2.1 and §3 item 1, and in the schema description. Recommended (no schema change, nothing inferred): a revision whose profile is UNKNOWN gets a `peep-lockfile/0.2` lockfile (section E, no pin); 0.3 is written only when the revision has a value (draft-creation or set explicitly). The helpers then already return NULL for it, and a value set later on the frozen revision is read from the revision columns, as §2.1 says. Add one valid example or a sentence in the schema description, and tell WT-1 to change the `_p1` rule to "E in 0.2 and 0.3". | Open |
| FND-002 | Minor | `ADR-092…:66-71`, `:241`; `src/peep/api/models_ph05.py` `RevisionComplianceIn`, `RevisionComplianceOut` | (a) `rationale` is required by the body, but the contract names no place for it: §3 item 1 adds only `set_by` and `set_at`, and `RevisionComplianceOut` does not return it. A required input that is stored nowhere is not evidence. (b) An APPROVER can set `GENERAL_PE` on an UNKNOWN revision of a variant that is Mode B, with free text only. That takes the revision out of the Mode B gate without the owner decision record that ADR-089 Q-4 a requires for Mode B → Mode A on the variant; the body refuses `decision_ref` (`extra_forbidden`). A-17 gives the APPROVER the authority to set the values, but does not say whether a Mode A value on a Mode B variant needs more. | Lines cited; probe "extra `decision_ref`" → `extra_forbidden`. | (a) Add a `set_rationale` column to §3 item 1 and return `rationale` in `RevisionComplianceOut`, or write an audit event and say so. (b) Put the question to the owner (§7 item 2). | Open |
| FND-003 | Minor | `tasks/PH-05/STAGE_PLAN.md:17`; `src/peep/api/models.py:47-51` (`VariantIn`); `ADR-092…:158-165` | Records behind the fix round. (a) The A1 paragraph of the stage plan still names A-01…A-06, "4 routes" and four new errors. It misses A-17…A-19, `MODE_B_NEEDS_TWO_MEMBERS`, `PROFILE_UNKNOWN` and `PUT /revisions/{revision_id}/compliance-profile`. (b) §2.3 says variant creation with Mode B is also refused on a single-member install, but the creation body `VariantIn` carries no word of it (the profile route's body does). (c) The owner said "two or more **people**"; the ADR counts membership rows. It does not say whether a member that is not a person (the ADR itself refuses role changes "by an AI actor") counts. | Lines cited. | Update the plan paragraph; add the refusal to the `VariantIn` comment or the create-variant summary; state in §2.3 which members count. | Open |
| FND-004 | Minor | `src/peep/api/models_ph05.py:41-47` | Two small defects of the blocker contract. (a) `ReleaseBlockerCode` (Literal) is used by no model, so it is not in the OpenAPI file; only the tuple `RELEASE_BLOCKER_CODES` binds. The two lists can drift without any test failing. (b) The pattern `^(…): .+` has no end anchor and `.` stops at a newline, so one entry may carry a second line with any text. | Mutant N11 survived (`openapi: up to date`); probe `'PROFILE_UNKNOWN: a\nNOT_REVIEWED: b'` accepted. | (a) Derive the tuple from the Literal (`typing.get_args`) or assert equality in a contract test. (b) Make the pattern `^(…): [^\r\n]+$`. | Open |
| FND-005 | Minor | `tests/db/test_ph05_api.py:47-58`; `contracts/errors/error_codes.json` (5 new codes) | Thin guards on the new contract parts. (a) The 501 list has one A1 route (`GET …/assumptions-of-use`); the new `PUT /revisions/{revision_id}/compliance-profile` is not in it (it does answer 501: probe §2.2). (b) No test refers to the five new error codes, so a changed status or name passes. This is expected while nothing raises them, but it means WT-1's tests are the only guard. | Mutants N6, N7 survived. | (a) Add the revision profile route to the 501 list. (b) No change here; the WT-1 review must check each new code by name and status through HTTP. | Open |

Counts: Blocker 0, Major 1, Minor 4.

Contract against implementation at this commit (recorded, not findings): the built route
`PUT /variants/{variant_id}/compliance-profile` and variant creation do not yet refuse Mode B on a single-member
install, although the contract now says so; `tests/db/test_ph05_api.py` still switches to Mode B under
LOCAL_SINGLE_USER. The ADR (§2.3) and the `CompliancePolicyIn` text record this and give it to WT-1's fix round. The
`Role` Literal leads the 0026 CHECK by `ADMINISTRATOR` until 0029 (recorded in §2.3). No other difference found.

## 6. Gate status

Gate status: REWORK_REQUIRED

Open Major = 1 (FND-001). All seven round-1 findings are resolved. The rework is text: one rule in ADR-092 §2.1 and
§3 and in the lockfile schema description (FND-001), plus the small items FND-002 … FND-005. No code change is needed
for FND-001. One round is left (R3 of max. 3, ADR-091).

## 7. Decisions the reviewer believes need the owner

1. **AUTHOR role of derived authors (R1 FND-007 a; ADR-092 §5 item 6): still open.** In Mode B, must everyone who
   created, changed or inherited an item hold AUTHOR for the item to be reviewable? As drafted, yes, and one such
   person without the role blocks every review of the item. Options: (a) check only the creator; (b) check the role
   held at the time of the change; (c) *recommended by the author*: refuse a Mode B content write by a user without
   AUTHOR, so the case cannot arise; (d) keep as drafted. Impact: one rule in WT-1's migration 0029. It is better
   answered before WT-1 builds 0029.
2. **Setting Mode A on an UNKNOWN revision of a Mode B variant (FND-002 b).** Options: (a) *recommended*: when the
   variant is or has been Mode B, setting `GENERAL_PE` needs an owner decision reference (`decision_ref`, as for the
   variant); (b) the APPROVER's rationale is enough, as drafted.
3. **Lockfile of an UNKNOWN revision (FND-001).** Options: (a) *recommended*: it is written as `peep-lockfile/0.2`
   without a pin; (b) block every freeze and submit of an UNKNOWN revision until an APPROVER sets the values (this
   stops existing Mode A work on installs that have no member holding APPROVER); (c) add an explicit UNKNOWN value to
   the 0.3 pin (schema change). The reviewer believes (a) follows from A-17 without a new decision, but it changes
   what "pinned at freeze" means for old revisions, so it is listed.
4. **Who counts as a member for "two or more people" (FND-003 c).** Options: (a) *recommended*: only members that
   are people; (b) every membership row.
