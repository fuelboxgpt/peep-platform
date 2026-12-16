# PH-05 — owner answers to the round-1 reviews

Source: the owner's answers in chat on 2026-12-16, given as selected choices to questions the coordinating session
put together from section 6 of the three round-1 reviews:

- `tasks/WT-1/REV-WT-1-R1.md` on `task/WT-1-CORE` (`ee6637c`)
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
