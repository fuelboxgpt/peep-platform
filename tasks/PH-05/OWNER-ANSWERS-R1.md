# PH-05 — owner answers to the round-1 reviews

Source: the owner's answers in chat on 2026-12-16, given as selected choices to questions the coordinating session
put together from section 6 of the three round-1 reviews:

- `tasks/WT-1/REV-WT-1-R1.md` on `task/WT-1-CORE` (`ee6637c`; now `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md`, A-08)
- `tasks/WP-05-002/REV-WP-05-002-R1.md` on `task/WT-2-STANDARDS` (`a08f1d9`)
- `tasks/WT-3/REV-WT-3-R1.md` on `task/WT-3-UI` (`dd8c448`)

Status: answered by the owner (OWNER_STATED). Contract amendments named below are approved by the owner in
principle. Their exact text is drafted in a contract-amendment task and must be registered as an ADR before any
work package builds on them. Nothing here is a standard clause value except row A-07. Row A-07 records only the
owner's own statement and does not claim to be the ISO 26262-5 text.

## Answers

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-01 | WT-1 FND-001 | Where is the compliance profile pinned at freeze? | **Contract amendment now.** Write the profile and ASIL level into lockfile section A, with migration 0029. The gate reads the pinned value for frozen revisions and the value at draft creation otherwise. |
| A-02 | WT-1 FND-003 | Who is the author of a reviewed work product? | **The system derives it** from who created or changed the item. A reviewer or approver among them is refused. This needs an amendment of the locked review body or a database trigger. |
| A-03 | WT-1 FND-004 | Who may change roles? | **Only a member holding APPROVER, or a new administrator role**, and never their own roles. The first holder is set at install. |
| A-04 | WT-1 FND-005, FND-006 | What must the Mode B release gate cover? | **Every requirement of the revision**: tagged, reviewed and independently approved. A missing ASIL blocks the gate (UNKNOWN is never defaulted). Trace gaps are reported. |
| A-05 | WT-1 FND-009 | SEooC assumed ASIL and assumptions of use (ADR-090 Q-2) | **Build them in WT-1's fix round**, in the same migration 0029. |
| A-06 | WT-1 author item 10 | `RequirementOut` carries no entity id | **Amend the contract together with A-01 and A-02**: add the entity id to `RequirementOut`. |
| A-07 | WT-2 FND-001 | ASIL B and C FMEDA targets | **Yes, the owner stated them**: ASIL B SPFM ≥ 90 %, LFM ≥ 60 %, PMHF < 100 FIT; ASIL C SPFM ≥ 97 %, LFM ≥ 80 %, PMHF < 100 FIT. The rows stay `OWNER_STATED` and point to this record. They have not been checked against the licensed ISO 26262-5 text. |
| A-08 | WT-1 FND-013, WT-2 FND-008, WT-3 D-2 | Work-package IDs | **`WP-05-001-CORE`** (WT-1), **`WP-05-002-STANDARDS`** (WT-2), **`WP-05-003-UI`** (WT-3). Records and review files move to `tasks/<WP_ID>/`. |
| A-09 | WT-2 FND-003 | WT2-Q1 "sourced content only", WT2-Q2 "no SEooC column" | **Both confirmed.** |
| A-10 | WT-2 FND-004 | `process_group` on ISO 26262 Parts 4, 5 and 6 | **Keep it, recorded as the owner's mapping** (not ISO text). |
| A-11 | WT-3 D-4 | Required work products per stage or per standard | **Per standard, as built.** No contract change. |
| A-12 | WT-3 D-1 | Where do the UI unit tests run? | **In CI only**: the `ui` job on the pull request. No Node update on the owner's computer. |

## Closed by earlier owner answers or by agreement

| Finding | Closed by |
|---|---|
| WT-1 FND-010, WT-2 FND-002, WT-2 question 3, WT-3 FND-002, WT-3 D-5 (no local full suite) | The owner's answer of 2026-12-16 that the full suite in CI on the pull request is enough (`tasks/HANDOFF.md` 0-now C, being registered as ADR-091). CI must be green before each merge into `dev/PH-05`. |
| WT-1 question 6 (gate findings under P1) | Kept under P1 for PH-05. The author and the reviewer agree. |
| WT-3 D-3 (files outside the plan's list) | Accepted. They are needed and overlap with no other worktree. |

## Later answers the same evening (owner, in chat, 2026-12-16)

| ID | Question | Owner's answer |
|---|---|---|
| A-13 | Does ADR-091 (pull request 81) state the six working rules and the test policy as meant? | **Yes.** ADR-091 is merged. |
| A-14 | May the coordinating session push `task/WT-2-STANDARDS` and open its pull request? The permission check had refused the fix session's push. | **Yes.** Pushed; pull request #85. |
| A-15 | Does Fable rank above Opus for "reviewer tier ≥ author tier" (ADR-089 (5))? | **No. They are the same tier.** Opus reviews of Fable-authored work, and the reverse, are valid. ADR-089's model rule needs this line. |
| A-16 | When should the dashboard (WT-4) round-1 findings be fixed? | **Now, in parallel.** Only `tools/orchestrator/` is touched. |

## Answers to the A1 review and the WP-05-002 round-2 review (owner, in chat, 2026-12-16)

Sources: `tasks/PH-05-CONTRACT-A1/REV-PH-05-CONTRACT-A1-R1.md` (on `task/PH-05-CONTRACT-A1`, `8817154`) and
`tasks/WP-05-002-STANDARDS/REV-WP-05-002-STANDARDS-R2.md` (on `task/WT-2-STANDARDS`, `30dc540`).

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-17 | A1 FND-001 | Revisions created before migration 0029 have no pinned profile or ASIL. | **UNKNOWN; the gate blocks.** They are not filled from the variant's current values. A Mode B release of such a revision is blocked until a member holding APPROVER sets its profile and ASIL explicitly. |
| A-18 | A1 FND-002 | How are review rounds stored before 0029 (author declared by the reviewer) treated? | **Not independent.** Rounds with `author_basis = DECLARED` do not count as independent for the Mode B release gate; those items need a new review. |
| A-19 | A1 FND-003, FND-007 | A one-person install cannot run Mode B. Is that acceptable? | **Yes. Mode B needs two or more people.** Mode B is refused with a clear message on a single-member install. Both APPROVER and ADMINISTRATOR may change other members' roles (A-03 reading confirmed). The pin in the lockfile **header** is accepted as the reading of "section A" (A-01). |
| A-20 | WP-05-002 R2 FND-012 | The Docker image build breaks because `.dockerignore` excludes `packages/`. | **Allow the `.dockerignore` edit** in WP-05-002: add an exception for `packages/standards`, with a check that it is in the image. |

## Answers to the A1 round-2 review (owner, in chat, 2026-12-16)

Source: `tasks/PH-05-CONTRACT-A1/REV-PH-05-CONTRACT-A1-R2.md` (on `task/PH-05-CONTRACT-A1`, `bba00a0`), section 7, as
relayed by the coordinating session. Applied in ADR-092 by the fix round 2 (`RESPONSE_r2.md`). Rows A-21 … A-24 were
cut to the answer as the owner gave it (A-36, 2026-12-17); the added wording (ADR section pointers, "(service or AI
accounts)", where values are stored) is in ADR-092 §2.1–§2.3.

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-21 | A1 R2 FND-001 | Which lockfile is written for a revision whose profile and ASIL level are UNKNOWN? | **A `peep-lockfile/0.2` lockfile without a profile pin.** |
| A-22 | A1 R2 FND-003 (third point) | Who counts toward "two or more people" for Mode B? | **Only members that are people.** |
| A-23 | A1 R2 FND-002 (second point) | May an APPROVER set Mode A (`GENERAL_PE`) on an UNKNOWN revision of a Mode B variant with a rationale only? | **No. It needs an owner decision reference**, not rationale text alone. |
| A-24 | A1 R1 FND-007 (a) | Must every derived author of a Mode B item hold AUTHOR for the item to be reviewable? | **Refuse Mode B content writes by a user without the AUTHOR role** (option c), so the case cannot arise. |

## Answers to the WP-05-001-CORE round-2 review (owner, in chat, 2026-12-17)

Source: `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R2.md` (on `task/WT-1-CORE`, `0df5338`) and the A1 round-3 review,
as relayed by the coordinating session. Applied by the WP-05-001-CORE fix round 2 (`tasks/WP-05-001-CORE/RESPONSE_r2.md`).
Rows A-26, A-28, A-29, A-32, A-33, A-34 and A-36 were cut to the owner's answer (A-40, 2026-12-17); the added wording
is in ADR-092 §5 item 12.

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-25 | WP-05-001-CORE R2 FND-015 | Who may lower the ASIL of a work product, and does a tag change reopen the review? | **Only an APPROVER may lower an ASIL. A tag change that changes the ASIL invalidates earlier review and sign-off**, so the item needs a new review. |
| A-26 | WP-05-001-CORE R2 FND-016 | Must a Mode B reviewer, approver and safety manager be a person? | **In Mode B, the roles REVIEWER, APPROVER and SAFETY_MANAGER can be held only by people.** |
| A-27 | WP-05-001-CORE R2 FND-014 | Where is the suspect-link re-trace rule enforced? | **In the database too**: a trigger stops any delete, including cascades from deleting a supported requirement or other entity, that clears a suspect link without an independent reviewer (not the changer) and an audit record. **Also close the service-level cascade path.** |
| A-28 | WP-05-001-CORE R2 O-1 (N-01) | Table `wp2.revision_profile_set` or ADR-092's columns? | **Keep the table `wp2.revision_profile_set` and amend ADR-092.** |
| A-29 | WP-05-001-CORE R2 FND-018 | A pre-0029 revision whose profile is set after its submit | **It must be re-submitted, so it freezes with a 0.3 lockfile.** |
| A-30 | WP-05-001-CORE R2 O-4 (N-09) | What is a Mode B content write (A-24)? | **In Mode B all content writes need AUTHOR**: create, edit, tag, link, delete. |
| A-31 | WP-05-001-CORE R2 O-5 | Which accounts may an ADMINISTRATOR make members? | **An ADMINISTRATOR can add only accounts of their own tenant as members.** |
| A-32 | WP-05-001-CORE R2 O-2 (N-03) | Child draft of a SEooC parent after the variant leaves SEooC | **Allowed; the child copies the assumptions of use, flagged for review.** |
| A-33 | WP-05-001-CORE R2 O-5, O-6 (N-04, N-05, N-08) | The ADR-092 proposals built in fix round 1 | **Confirmed as built**: `account_kind`, the install command, the review-time AUTHOR check dropped. |
| A-34 | WP-05-001-CORE R2 O-6 (N-02, N-12); ADR-092 §5 item 2 | Gate codes and kinds without a change producer | **Confirmed**: the gate codes, and the 14 content kinds without a change producer block a Mode B release. |
| A-35 | A-23 detail | How is `decision_ref` checked? | **For form only, for now.** |
| A-36 | A1 review R3 FND-004 | Rows A-21 … A-24 of this file | **Cut them to the answer as the owner gave it; move the extra wording into ADR-092.** |

## Answers to the WP-05-001-CORE round-3 review (owner, in chat, 2026-12-17)

Source: `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R3.md` (on `task/WT-1-CORE`, `d4ae091`), section 7.2, as relayed by
the coordinating session. Applied by the WP-05-001-CORE fix round 3 (`tasks/WP-05-001-CORE/RESPONSE_r3.md`); how they
are built is in ADR-092 §2.2, §2.4a, §2.4b and §5 item 12.

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-37 | WP-05-001-CORE R3 FND-022 | Who is "the changer" of a suspect link when its source was changed more than once? | **"The changer" of a suspect link is everyone who changed the source since the link was last confirmed.** |
| A-38 | WP-05-001-CORE R3 FND-023 | Does A-30 cover the content of every module? | **A-30 covers every content write path in Mode B**, including `POST /revisions/{id}/system-root` (DESIGN_OBJECT, PORT_INSTANCE, STAGE_CONFIGURATION) and any other write path found. |
| A-39 | WP-05-001-CORE R3 §7.2 item 3 | Fix the open findings on this branch, or merge now? | **Close WP-05-001 by fixing FND-022 … FND-025 on this branch, then merge.** |
| A-40 | WP-05-001-CORE R3 FND-026 | Rows of this file with wording beyond the answer | **Cut rows A-26, A-28, A-29, A-32, A-33, A-34 (and any other row with extra wording) to the owner's answer only; move the extra wording into ADR-092.** |

## Answers to the WP-05-003-UI round-2 review (owner, in chat, 2026-12-17)

Source: `tasks/WP-05-003-UI/REV-WP-05-003-UI-R2.md`, as relayed by the coordinating session. Applied by the
WP-05-003-UI fix round 3 (`tasks/WP-05-003-UI/RESPONSE_r3.md` §5).

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| D-6 | WP-05-003-UI R2 FND-013 | An old design with an UNKNOWN profile: which forms does the page give it? | **Keep as built (N-09): an UNKNOWN design gets the Mode B forms until an APPROVER sets its profile.** |
| D-7 | WP-05-003-UI R2 FND-011 | Seven planted defects survive the UI tests. | **Add the missing cases now.** |

## Answers to the PH-05 session-report questions (owner, in chat, 2026-12-17)

Source: the open questions of `tasks/PH-05/SESSION-REPORT-2026-12-17.md` §4 and `tasks/HANDOFF.md` 0-now, as relayed by
the coordinating session. Recorded by `PH-05-RECORDS-6`.

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-41 | D-12 (`tasks/PH-05/WT-4-RESULT.md`) | Which S5 items belong to PH-05? | **None of S5-LOCKE, S5-MIG, S5-HARD; they stay PLANNED under S5. PH-05 is its own phase.** |
| A-42 | Session report §5 | Work-package ID for WT-4 | **SUPERSEDED by A-51** (withdrawn; it was offered without checking ADR-093). As first given: **`WP-05-004-DASHBOARD`** (WT-1 = `WP-05-001-CORE`, WT-2 = `WP-05-002-STANDARDS`, WT-3 = `WP-05-003-UI`). Existing folders and branches are not renamed; the mapping is recorded. |
| A-43 | Session report §6 item 1 | Naming rule for tasks and fix branches | **Rule A**: one ID per task, fixed before building; branch `task/<ID>`, folder `tasks/<ID>`, PR title `<ID>: ...`, review files `REV-<ID>-R<n>.md`; fix rounds before merge stay on `task/<ID>`; fixes after merge or from a stage review get their own ID `<PARENT>-FIX<n>` (e.g. `PH-05-STAGE-R1-FIX1`). |
| A-44 | WP-05-001-CORE and WP-05-003-UI `DECISIONS.md` | The PROPOSED author decisions | **Approved as built (option a)**: WP-05-001-CORE N-03, N-06, N-10, N-11, N-13 … N-24; WP-05-003-UI N-10 … N-15. |
| A-45 | A-34; WP-05-001-CORE N-02 | The 14 content kinds without a change producer | **Build them as a new work package in the next phase, not PH-05.** PH-05 closes with a Mode B release blocked, as A-34 says. |
| A-46 | WP-05-003-UI Q-3, Q-4 | Read route for a design's compliance record (`RevisionComplianceOut`); `account_kind` on `MembershipOut` | **Both wanted, in that next-phase package**, the contract change reviewed first. |
| A-47 | Planted defects S12, S18 without tests | When are the test gaps closed? | **Now, as task `PH-05-TESTGAP`** (its own branch). |
| A-48 | Hands-on testing: a `LOCAL_SINGLE_USER` install can never hold AUTHOR / REVIEWER / APPROVER / SAFETY_MANAGER (the install command grants only ADMINISTRATOR; A-03 forbids changing one's own roles) | Fix now or later? | **Fix in PH-05 now as task `WP-05-001-CORE-FIX1`**: a new install command `python -m peep.identity.install roles --roles ...` (run on the PC, never by the API), allowed only for `LOCAL_SINGLE_USER` with exactly one account in the tenant; recorded in `role_change` and audit. A-03 unchanged for the API; A-22 two-person Mode B approval still cannot pass on a single-user install, by design. |
| A-49 | PH-05 stage review | When does round 1 run? | **After `WP-05-001-CORE-FIX1` and `PH-05-TESTGAP` are merged into `dev/PH-05`.** |
| A-50 | A-48 (`WP-05-001-CORE-FIX1`) needs a database change | How is it built? | **A new forward-only migration 0030** adding `role_change` record type `INSTALL_ROLES` (no changer), allowed only when the tenant has exactly one account signing in `LOCAL_SINGLE_USER` (exactly one = accounts with `home_tenant_id` = tenant plus any other members, total 1); the command also checks `PEEP_AUTH_MODE` and the account's `auth_mode`; existing rules kept (an APPROVER / ADMINISTRATOR left, A-26); 0029, `INSTALL`, `MEMBER` and A-03 untouched. |
| A-51 | A-42 clashes with ADR-093 (`OPS-001-DASHBOARD`), shown to the owner by the coordinating session | Which ID does WT-4 carry? | **`OPS-001-DASHBOARD` stands. ADR-093 stands; A-42 (WT-4 = `WP-05-004-DASHBOARD`) is withdrawn.** |

Where recorded: A-41 in `OI-214`; A-42 and A-51 in `OI-215` (WT-4 maps to `OPS-001-DASHBOARD` only, ADR-093; the
`WP-05-004-DASHBOARD` row of `register_data.LEGACY_MAP` added for A-42 was removed); A-43 as ADR-094
(`docs/adr/ADR-094-TASK-ID-NAMING-RULE.md`); A-44 in the two `DECISIONS.md` files; A-45 and A-46 in `OI-213`; A-48 and
A-50 in `OI-216`, `OI-218` and ADR-095 (`docs/adr/ADR-095-INSTALL-ROLES-SINGLE-USER.md`); A-49 in `OI-217`.

## Answers to PH-05 stage review round 1 (owner, in chat, 2026-12-17 night)

Source: owner questions Q-1 … Q-7 of `tasks/PH-05/STAGE-REVIEW-R1.md` (verdict REWORK: 1 Blocker, 3 Major, 13 Minor),
put as one batch by the coordinating session. Recorded by `PH-05-RECORDS-7`. Register rows and the status changes in
the `DECISIONS.md` files are NOT made yet (next session, see `tasks/HANDOFF.md` 0-now).

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-52 | Stage R1 FND-001 (Blocker): STAGE_PLAN WT-3 "e2e once WT-1 merges" not met; PH-05 pages tested only against mocks | Build the browser test against the real server before PH-05 goes to `main`, or waive? | **Build it** (owner, 2026-12-18, cloud chat, option "Build it"; recorded by PH-05-STAGE-R1-FIX1). Before that, on 2026-12-17: not answered; the owner asked instead for a full handoff and said: "I will start new session in chat not in claude code. I want everything to on cloud not locally." |
| A-53 | Stage R1 FND-002 (Major): the person who sets or lowers an ASIL is not counted as an author | May the ASIL changer review or approve that item? | **No; one person may hold several roles.** The tag writer counts as an author (migration 0031 plus a service change), so cannot be the independent reviewer or approver; one person may still be reviewer, approver and safety manager of one item, as built. *Clarified by A-60 (2026-12-18): "tag writer" means the writer of a change of the item's ASIL.* |
| A-54 | Stage R1 FND-003 (Major): the 14 content kinds without change tracking do not block a Mode B release | What blocks? | **Block every Mode B release while such content exists** (as A-34 / A-45 say): one gate condition plus a test, in the fix round. |
| A-55 | Stage R1 FND-004 (Major): standard packages not pinned in lockfile section A (ADR-089 §4); `base_practice` not checked | When built? | **Next phase; record it now** (register row now, `standards.py` docstring corrected in the fix round). |
| A-56 | Stage R1 FND-007 (= FIX1 FND-002): `peep_identity` can change `auth_mode` after creation | Should the database refuse it? | **Yes, in the fix round**: record `auth_mode` once (trigger in migration 0031, with a test). |
| A-57 | Stage R1 Q-6 | Approve as built UI N-03, N-04, N-06, N-07 (WP-05-003-UI) and FIX1 N-01 … N-05? | **Approved as built.** FIX1 N-06's rationale is corrected in the fix round. |
| A-58 | Stage R1 Q-7 | Is "no creatable install can use Mode B" the intended state at PH-05 exit? | **Yes, by design** (A-19, A-22): say so in the HANDOFF and the install guide; adding a second person is a later phase. |
| A-59 | Stage R1 Minors FND-005 … FND-017 | What goes into the fix round? | **All Minors in the fix round** `PH-05-STAGE-R1-FIX1`. |

## Answers of 2026-12-18 after A-59 (fix round and stage review round 2)

The owner's answers to the decisions and review findings of the fix round `PH-05-STAGE-R1-FIX1` (N-01, N-03, N-04,
N-09, N-15, N-16, N-17; task review answers PR-001, PR-002, PR-006 … PR-008, PR-010; all 2026-12-18, cloud chat) are
recorded in its "Owner answers" sections, `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md`; they are not repeated here.

Answers to the owner card of `tasks/PH-05/STAGE-REVIEW-R2.md` §9 (verdict PASS with Minors), given in the cloud chat on
2026-12-18 and recorded by `PH-05-STAGE-R2-FIX1`:

| ID | Finding | Question | Owner's answer |
|---|---|---|---|
| A-60 | Stage R2 FND-018 (Q-1) | A-53 is recorded as "the tag writer counts as an author"; built: the writer of a **change of the ASIL**. Is that what was meant? | **(a) Yes, as built**: only an ASIL change makes the writer an author; say so in ADR-092 and row A-53 (records only). |
| A-61 | Stage R2 FND-023 (Q-2) | Approve as built N-02, N-05, N-06, N-07, N-08, N-10, N-11, N-12, N-13, N-14 of `tasks/PH-05-STAGE-R1-FIX1/DECISIONS.md` and WP-05-001-CORE-FIX1 N-06? | **(a) Approved as built.** (N-08 closes WP-05-003-UI N-05.) |
| A-62 | Stage R2 Q-3 | When are the seven Minors done? | **(a) Merge `dev/PH-05` into `main` now** (PR #104, merged 2026-12-18 15:50 IST) **and do the Minors as one follow-up task** `PH-05-STAGE-R2-FIX1`. |
| A-63 | Task review PH-05-TESTGAP r1 PR-PH-05-TESTGAP-001 (written by PH-05-STAGE-R2-FIX1) | The copy check of a trace link is tested for its parent-revision condition only; its type, time and writer conditions are not. Add the tests now, in a later task, or accept? | **Add now** (owner, 2026-12-18, cloud chat, option "Add now"). |
| A-64 | Task review PH-05-STAGE-R2-FIX1 r2 008 (r3 010) | The upgrade test had one ASIL writer per item; a second writer's change was added without a separate answer (same class as A-63). Confirm? | **Confirm** (owner, 2026-12-18, cloud chat). |

Where recorded: A-60 in ADR-092 (note of 2026-12-18) and the A-53 row above; A-61 in the three `DECISIONS.md` files,
ADR-095 (status line and §4) and register rows RC-205, RC-206, OI-220 and the ADR-095 row (RC-208 rests on N-16 and
OI-222 on N-01, both approved in the fix round's own owner-answer sections); A-62 in `tasks/PH-05-STAGE-R2-FIX1/`; A-63 in `tasks/PH-05-TESTGAP/RESPONSE_r1.md` (`test_tc_plt_579_…`, built in `PH-05-STAGE-R2-FIX1`); A-64 in `tasks/PH-05-STAGE-R2-FIX1/RESPONSE_r1.md` (`test_p5_…`).
