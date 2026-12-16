# REV-PH-05-CONTRACT-A1-R1 — independent review of contract amendment A1 (ADR-092)

| Field | Value |
|---|---|
| Work package | PH-05-CONTRACT-A1 (contract amendment A1 to the PH-05 contract lock ADR-090) |
| Pull request | fuelboxgpt/peep-platform#84, `task/PH-05-CONTRACT-A1` → `dev/PH-05` |
| Commit reviewed | `1b407c2` (merge of `origin/dev/PH-05`) over `7c7ac08` (the amendment); diff `git diff origin/dev/PH-05...HEAD` |
| Mode | Contract work for Mode B rules (it changes the Mode B independence, gate and SEooC contracts); no runtime Mode B code built |
| Reviewer | Claude Opus 5.5 (`claude-opus-5-5`), session started by the PH-05 coordinating session; branch `rev/PH-05-CONTRACT-A1` |
| Author sessions seen | `contract-a1` (local_8027b3a2…), worktree `ph-05-contract-a1-3ff2df` (hand-over note in the shared notes folder). Not this session |
| Date | 2026-12-16 |
| Round | R1 of max. 3 (ADR-091) |

## 0. Independence

1. This session took no part in drafting A1; its context holds only the brief from the coordinating session, the
   repository, the owner answers, the WT-1 R1 review and the author's hand-over note (read for the file list only).
2. Tier: Opus and Fable count as the same tier (brief, ADR-091); the author was the same tier. Not below the author.
3. Git identity: both commits are by `Fuelbox GPT`, the single human identity of this repository; no reviewer or
   approver sign-off is recorded in the change set. No approval is given by this report (DR-061).

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff origin/dev/PH-05...HEAD` (25 files) | The change set |
| `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md` | The new ADR, in full |
| `tasks/PH-05/OWNER-ANSWERS-R1.md` | The owner's answers A-01 … A-06 the amendment must reflect |
| `C:\PEEP\worktrees\wt-1\tasks\WT-1\REV-WT-1-R1.md` (`ee6637c`) | FND-001 … FND-009 and §6 questions behind the answers |
| `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md` §4 | Pinning ("section A header, DR-009"), Mode A / Mode B rules, SEooC |
| `docs/architecture/registers/register_data.py` (ADR rows), `docs/architecture/src/T_governance.md` | Register row ADR-092, ADR-090 row it amends |
| `src/peep/api/models_ph05.py`, `src/peep/api/models.py`, `routes/compliance.py`, `routes/requirements.py` | Contract bodies and routes |
| `src/peep/revision/requirements.py:40-60, 160-175` | `Requirement.id` is the `platform.entity` id of kind `REQUIREMENT_REVISION` (A-06) |
| `contracts/schemas/domain/lockfile.schema.json`, `contracts/fixtures/examples/lockfile/{valid,invalid}/a1_*` | Lockfile 0.3 pin |
| `contracts/errors/error_codes.json` (4 new codes) | Refusal codes |
| `migrations/sql/0001…baseline.sql:83-90`, `0026_ph05_profile_rbac.sql`, `0028_ph05_review_i3.sql:78-170` | Membership table, role CHECK, the triggers 0029 replaces |
| `C:\PEEP\worktrees\wt-1\src\peep\identity\rbac.py:78` | How WT-1 writes membership rows (bootstrap reasoning, FND-007) |
| `tests/api/test_api_contract.py`, `tests/db/test_ph05_api.py`, `tests/contracts/test_schemas.py` | Contract tests touched or exercised |
| Shared notes `contract-a1-note.md` | Author's file list for WT-1 (read after own runs) |

## 2. Runs

Windows, `.venv` of the main checkout, `PYTHONPATH=src`, `PYTHONDONTWRITEBYTECODE=1`.

| Command | Output (excerpt) | Result |
|---|---|---|
| `ruff check src tests migrations tools` | `All checks passed!` | PASS |
| `python -m peep.api.openapi --check` | `openapi: up to date` (exit 0) | PASS |
| `pytest -q tests/contracts tests/golden` | `2 failed, 1026 passed, 1 skipped … in 1003.42s`; the two failures are `test_ops_ci_timeout.py::test_a_hung_test_fails_with_a_traceback_instead_of_hanging[None]` and `[2]` | PASS (the two failures are the known local-only cases named in the brief) |
| `gh pr checks 84` (head `1b407c2`) | `scope pass 7s`, `stack pass 2m20s`, `test (1) pass 19m38s`, `test (2) pass 11m29s`, `test (3) pass 16m24s`, `ui pass 31s` | PASS — CI green (full suite) |
| `registers/build_registers.py` | exit 0; Part T and the CSVs regenerate byte for byte; only `PEEP_Registers.xlsx` differs in bytes (same size, zip timestamps), restored | PASS |
| Register uniqueness | `"ADR-092"` on 1 row, no `DR-092`; ADR-091 not yet registered (reserved, other session) | PASS |
| Probe: lockfile schema | valid A1 examples pass; 0.3 Mode B without `asil_level` key → invalid; 0.3 Mode A without key → invalid; 0.2 with `asil_level` only → invalid; 0.3 Mode B `SEooC` → valid; `UNKNOWN` → invalid; 0.3 without section E → invalid | PASS |
| Probe: models | `ReviewRoundIn(author_id=…)` → `extra_forbidden`; `ReleaseBlocker` accepts `UNTAGGED: REQ-1`, refuses `MODE_B_GATE: UNTAGGED: x`, `UNTAGGED:x`, `ASIL_MISSING: `, `UNTAGGEDX: y`; 5 roles incl. ADMINISTRATOR accepted, duplicate refused; `asil_basis`, `trace_gaps` required | PASS |

Migration chain: A1 adds no migration (ADR-090 item 8 kept; 0029 is WT-1's). Nothing to check.

## 3. Planted defects

Each alone, in a scratch copy. Schema mutants are judged by the lockfile examples (`test_schemas.py` logic); model
and route mutants by re-rendering the OpenAPI document and comparing with the committed file
(`openapi --check`).

| ID | Location | Defect | Result |
|---|---|---|---|
| S1 | `lockfile.schema.json` header enum | drop `peep-lockfile/0.3` | KILLED |
| S2 | `asil_level` enum | drop `null` | KILLED |
| S3 | `asil_level` enum | drop `SEooC` | **SURVIVED** (no valid SEooC example) — FND-005 |
| S4 | 0.3 conditional | require only `compliance_profile` (key `asil_level` optional) | **SURVIVED** (no invalid example without the key) — FND-005 |
| S5 | 0.3 conditional | delete `else` (pin allowed in 0.1/0.2) | KILLED |
| S6 | profile conditional | Mode B `asil_level` type `[string, null]` | KILLED |
| S7 | profile conditional | delete Mode A `null` branch | KILLED |
| S8 | section-E conditional | E required for 0.2 only | KILLED |
| M1 | `models_ph05.Role` | drop `ADMINISTRATOR` | KILLED |
| M2 | `MembershipRolesIn` | `max_length=4` | KILLED |
| M3 | `ReviewRoundIn` | `author_id` back as optional | KILLED |
| M4 | `RELEASE_BLOCKER_CODES` | add `MODE_B_GATE` | KILLED |
| M5 | `TraceGapKind` | drop `EVIDENCE` | KILLED |
| M6 | `VModelItemOut.asil_basis` | default `None` (optional) | KILLED |
| M7 | `AouKey` | drop `AOU-` prefix | KILLED |
| M8 | `RequirementOut.id` | optional | KILLED |
| M9 | `routes/requirements.py:46` | `RequirementOut(id=None, …)` | SURVIVED at contract level (a 500 on every requirement route would fail the DB tests in CI; a *wrong* id would not) — FND-006 |
| M10 | AOU `DELETE` | `status_code=200` | KILLED |
| M11 | AOU list | `requirement_id` query required | KILLED |
| M12 | `ReviewRoundOut` | keep `author_id` | KILLED |

Most model kills come from the OpenAPI drift check, which kills any change of shape; that is the right guard for a
contract-only change.

## 4. Owner answers against the amendment

| Answer | Reflected | Notes |
|---|---|---|
| A-01 profile + ASIL pinned at freeze; gate reads pin when frozen, draft-creation value otherwise | Yes (§2.1; schema 0.3; `VModelBoardOut` doc) | Placement in the header, not "section A" — labelled Proposal, conflict recorded (FND-003). Pre-0029 data rule defaults (FND-001) |
| A-02 author derived by the system; reviewer or approver among them refused | Yes (§2.2; `author_id` dropped; 2 new codes; triggers named) | Legacy `DECLARED` rounds (FND-002) |
| A-03 only APPROVER or a new administrator role; never own roles; first holder at install | Yes (§2.3; `ADMINISTRATOR`; `ROLE_CHANGE_REFUSED`) | AI-actor and "last holder" refusals labelled Proposal. Reading "APPROVER *and* ADMINISTRATOR both" (FND-003). Single-user consequences (FND-007) |
| A-04 every requirement tagged, reviewed, independently approved; missing ASIL blocks; trace gaps reported | Yes (§2.4; `UNTAGGED`, `ASIL_MISSING`; `trace_gaps` non-blocking) | Codes are labelled Proposal; `APPROVAL_REJECTED`, `CHANGE_TRACKING_MISSING` listed in §5 as not owner-ruled |
| A-05 SEooC assumed ASIL and assumptions of use: contract shape | Yes (§2.5; 3 bodies, 4 routes 501, `SEOOC_ASSUMPTION_REFUSED`) | — |
| A-06 entity id on `RequirementOut` | Yes (`models.py:711`, `routes/requirements.py:46`) | No route test of the value (FND-006) |

Proposals are marked "Proposal" in the ADR, and the four error codes carry `NEW, PROPOSED` in `source`. FND-002 of
the WT-1 review (suspect link delete / re-create) is correctly left out and recorded in §5 item 1.

## 5. Findings

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `docs/adr/ADR-092-PH05-CONTRACT-AMENDMENT-A1.md:57`, `:63-65`, `:200`, `:245` | UNKNOWN is defaulted for existing data, and the ADR contradicts itself. §2.1 has 0029 backfill every existing revision's draft-creation profile and ASIL from the variant's **current** values, then says the helpers "never return the variant's current value". It also does not say what the helpers return for a FROZEN revision whose lockfile is 0.1 / 0.2 (no pin, pin columns NULL). Read literally, they would fall back to the backfilled current value. That is the FND-001 defect of REV-WT-1-R1 kept alive for every revision frozen before 0029. §5 item 5 lists the backfill as not decided by the owner, but §3 item 1 tells WT-1 to build it. | Lines cited. Facts the ADR does not use: revisions created before 0026 were GENERAL_PE by construction (ADR-089 §4: every existing variant became GENERAL_PE), so their value is known. For 0026–0029 the value may be reconstructible from the audited profile changes. | State the rule for revisions without a pin or draft-creation value. Proposal for the owner: before 0026, `GENERAL_PE` (known); 0026–0029, from the audit history of the variant's profile, else recorded as UNKNOWN; in Mode B an UNKNOWN profile or level blocks the gate and is never silently set to the current value. Either take the backfill out of §3 until the owner rules, or mark §3 item 1 "backfill to the owner's §5 item 5 answer". | Open |
| FND-002 | Major | `ADR-092…:79-82`, `:154`; `src/peep/api/models_ph05.py:39`, `:259` | The FND-003 bypass of REV-WT-1-R1 survives for legacy rounds. A round stored before 0029 keeps its *declared* author as `author_ids` with `author_basis = DECLARED`, and `independent` is computed from it. `NO_INDEPENDENT_APPROVAL` accepts any "latest accepting, independent round". So a Mode B round whose author was chosen by the reviewer still satisfies the independence part of the RELEASE gate after A1. The ADR does not say whether a `DECLARED` round counts in Mode B. | Lines cited. Owner answer A-02: the author is derived by the system. | State that in Mode B a round with `author_basis = DECLARED` never counts as independent (never satisfies `NO_INDEPENDENT_APPROVAL` or the approval rules), so the item needs a new round on derived authors. Or put the question to the owner in §5. Reflect it in the `author_basis` / `independent` field descriptions. | Open |
| FND-003 | Minor | `ADR-092…:35-50`, `:112-125`, `:250` | Two readings of the owner's words are taken without being listed as owner questions. (a) A-01 says "lockfile **section A**"; the pin goes into the header. The ADR records it as a conflict with the schema and ADR-089 ("section A header"), but §5 does not ask the owner to confirm the departure from the answer's own wording. (b) A-03 "Only a member holding APPROVER, **or** a new administrator role" is read as *both* routes, not one of them. | Lines cited; `OWNER-ANSWERS-R1.md:19`, `:21`. | List both in §5 as readings for the owner to confirm, recommended option first (header placement; both roles). No contract change needed if confirmed. | Open |
| FND-004 | Minor | `ADR-092…:5`; `register_data.py:218` (status column) | Status word. The ADR and its register row read `APPROVED (owner …)`. The owner approved the six answers "in principle" and said the exact text is drafted and registered afterwards (`OWNER-ANSWERS-R1.md:10-12`); under ADR-091 the owner does not see this text before merge. The qualifier "details beyond the answers are proposals" is present, so nothing is misrepresented. But a reader of the register column sees APPROVED for a record whose text, codes and shapes the owner has not seen. | Lines cited; CLAUDE.md "nothing is APPROVED unless the owner approved it". | Word the status so the register reads correctly on its own, e.g. `APPROVED IN PRINCIPLE (owner 2026-12-16, OWNER-ANSWERS-R1 A-01…A-06); text, codes and shapes PROPOSED`. Or record the owner's acceptance of this wording. | Open |
| FND-005 | Minor | `contracts/fixtures/examples/lockfile/valid/`, `…/invalid/` | Two schema rules have no example, so their removal passes the contract tests: (a) `SEooC` as a pinned Mode B level (mutant S3 survived); (b) the 0.3 header must carry the `asil_level` **key** (mutant S4 survived; the existing invalid example has the key with `null`). | §3 S3, S4. | Add `valid/a1_mode_b_seooc_pinned.json` and `invalid/a1_v03_without_asil_key.json` (+ `.why.txt`). | Open |
| FND-006 | Minor | `src/peep/api/routes/requirements.py:46`; no test | A-06 is the only built behaviour of A1, and no test checks that `RequirementOut.id` is the requirement's entity id (for example, that it equals the subject id a trace link or review accepts). A wrong id passes every test. | Mutant M9; `git diff --stat -- tests` shows only ROUTE_MAP and the 501 list. | Add one API test: create a requirement, check `id` is a UUID that `platform.entity` holds with kind `REQUIREMENT_REVISION` and that GET / PUT return the same id. | Open |
| FND-007 | Minor | `ADR-092…:104`, `:90`, `:119-125` | Consequences of two proposals are not stated. (a) "Every derived author holds AUTHOR" (Mode B) together with `CHANGED` and `INHERITED` authors: a user who changed the item while holding another role, or a parent-draft author who later lost AUTHOR, makes every Mode B review of the item fail with `APPROVAL_POLICY_VIOLATION`. Nobody can fix that except by re-granting a role. (b) "Never their own roles" with a LOCAL_SINGLE_USER install (the only identity mode, REV-WT-1-R1 FND-004): the installed ADMINISTRATOR can never hold AUTHOR, REVIEWER or APPROVER, so a one-person install cannot work in Mode B at all. That may be intended (independence needs two people), but it is not said. | Lines cited; `0028_ph05_review_i3.sql:95-104`; `wt-1/src/peep/identity/rbac.py:78`. | Add both consequences to §5 (item 6 and item 7) so the owner sees them. For (a), consider checking AUTHOR only for `CREATED` authors, or recording the role held at the time. | Open |

Counts: Blocker 0, Major 2, Minor 5.

## 6. Gate status

Gate status: REWORK_REQUIRED

(Open Major = 2: FND-001, FND-002. CI is green and the contract tests pass; the rework is in the ADR text and two
lockfile examples, plus one API test.)

## 7. Decisions the reviewer believes need the owner

1. **Profile of revisions that have no pin (FND-001).** Options: (a) *recommended*: before 0026, GENERAL_PE (known);
   0026–0029, from the audited history of the variant's profile, else UNKNOWN, which blocks a Mode B gate;
   (b) backfill from the variant's current value, as drafted (defaults UNKNOWN; against CLAUDE.md). Impact: whether
   WT-1's 0029 backfill is built now.
2. **Legacy review rounds with a declared author (FND-002).** Options: (a) *recommended*: never independent in
   Mode B; a new round is needed; (b) accepted as recorded. Impact: one rule in 0029's gate and the field text.
3. **Readings of A-01 and A-03 (FND-003).** Confirm the pin in the lockfile header (not inside the section-A array)
   and that both APPROVER and ADMINISTRATOR may change roles.
4. **Single-person Mode B (FND-007 b).** Confirm that a one-person install cannot run Mode B. This follows from
   "never their own roles" plus I3 independence.
