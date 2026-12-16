# PH-05 (S5) stage plan — three parallel worktrees on a locked contract

Status: owner-directed (2026-12-16). Authority: ADR-089 (APPROVED), ADR-090 (APPROVED 2026-12-16, the contract
lock). Base: `main` after `task/PH-05-CONTRACT` is merged. IDs per ADR-089 §2: work packages
`WP-05-<NNN>-<TOPIC>`, reviews `REV-<WP_ID>-R<N>`.

## 1. Contract lock (done first, on `main`) — `task/PH-05-CONTRACT`

| Area | Locked artefact |
|---|---|
| Schema | Migrations `0026_ph05_profile_rbac`, `0027_ph05_trace_suspect`, `0028_ph05_review_i3` (head 0028) |
| Value sets | Profile, ASIL level, roles, link types, V-model stages, verdicts, severities, decisions — CHECKs in 0026–0028 = `Literal`s in `src/peep/api/models_ph05.py` |
| API | `contracts/openapi/peep-api.v1.json`: built `PUT /variants/{id}/compliance-profile` and profile fields on variants; WT-1 routes in `src/peep/api/routes/compliance.py` and WT-2 routes in `src/peep/api/routes/standards.py`, both 501 `NOT_IMPLEMENTED` until built |
| Package format | `contracts/schemas/domain/standard_package.schema.json`; package type `STANDARD` |
| Errors | `COMPLIANCE_PROFILE_CHANGE_REFUSED`, `TRACE_LINK_IMMUTABLE`, `TRACE_LINK_NOT_SUSPECT`, `REVIEW_ROUND_INVALID`, `REVIEW_VERDICT_INCONSISTENT`, `NOT_IMPLEMENTED`; I3 and role refusals use the existing `APPROVAL_POLICY_VIOLATION` |

**Amendment A1 (ADR-092, 2026-12-16, OWNER-ANSWERS-R1 A-01…A-06, A-17…A-19, A-21…A-24).** Lockfile `peep-lockfile/0.3` with the compliance pin in the header; a revision created before migration 0029 keeps an UNKNOWN profile (A-17), gets a `peep-lockfile/0.2` lockfile without a pin (A-21) and is release-blocked with `PROFILE_UNKNOWN` until an APPROVER sets its values on `PUT /revisions/{revision_id}/compliance-profile` (Mode A on a Mode B variant needs an owner decision reference, A-23); review authors derived by the server (`ReviewRoundIn.author_id` dropped; `DECLARED` rounds never independent, A-18; Mode B content writes need AUTHOR, A-24); role `ADMINISTRATOR` and the role-change rule; Mode B needs two or more people, only people count (A-19, A-22); Mode B gate blocker codes and `trace_gaps` on the board; SEooC assumptions of use; `RequirementOut.id`. Five new routes, 501 until built (4 assumption-of-use routes and the revision profile route). New errors `REVIEW_INDEPENDENCE_VIOLATION`, `REVIEW_AUTHOR_UNKNOWN`, `ROLE_CHANGE_REFUSED`, `SEOOC_ASSUMPTION_REFUSED`, `MODE_B_NEEDS_TWO_MEMBERS`. WT-1 builds migration 0029 to ADR-092 §3 in its fix round.

**Lock rules.** No worktree edits a locked artefact. A needed change is a contract amendment: a small commit on `main`
(owner approves), then each worktree rebases. Only WT-1 adds migrations (0029, 0030, … in its own linear chain), so
`main` keeps one Alembic head (`tests/contracts/test_migration_heads.py`).
When WT-1 or WT-2 builds a locked route it removes "501 until then" from that route's entry in
`tests/api/test_api_contract.py` `ROUTE_MAP`, so the unknown-id 404 sweep (`tests/db/test_s2st_api.py`) covers it again.

## 2. Worktrees (zero file overlap)

| | WT-1 | WT-2 | WT-3 |
|---|---|---|---|
| Path / branch | `C:\PEEP\worktrees\wt-1` · `task/WT-1-CORE` | `C:\PEEP\worktrees\wt-2` · `task/WT-2-STANDARDS` | `C:\PEEP\worktrees\wt-3` · `task/WT-3-UI` |
| Model tier (ADR-089 §5) | **opus** — database, RBAC, state machines | **sonnet** — contract-bound JSON content and tests (brief names `standard_package.schema.json`) | **fable** (owner assignment; ADR-089 §5 lists UI under sonnet when contract-bound — higher tier, allowed) |
| Scope | MOD-01 RBAC service; MOD-03 change producers; MOD-14 trace links, suspect marking, V-model board, lockfile profile pin, Mode B RELEASE gate; MOD-15 reviews and approvals | `iso26262` and `aspice` standard packages, loader, standards routes, tests | Workspace mode selector, V-model stage board, suspect-link badges, review and sign-off screens |
| Owns (writes only these) | `src/peep/identity/rbac.py` (new); `src/peep/revision/trace.py`, `src/peep/revision/vmodel.py`, `src/peep/workflow/review.py` (new); `src/peep/api/routes/compliance.py` (bodies only); hooks in `src/peep/revision/requirements.py`, `src/peep/revision/` freeze and `create_draft` copy; `migrations/` 0029+; `tests/db/test_wp05_001_*.py` | `packages/standards/iso26262.v2018.json`, `packages/standards/aspice.v4_1.json`; `src/peep/knowledge/standards.py` (new); `src/peep/api/routes/standards.py` (bodies only); `tests/contracts/test_wp05_002_*.py`, `tests/db/test_wp05_002_*.py` | `ui/src/pages/VModel.tsx`, `ui/src/pages/Reviews.tsx`, `ui/src/components/ph05/*` (new); `ui/src/api.ts` (PH-05 types and calls only); mode selector in `ui/src/pages/Variant.tsx`; `ui/src/*.ph05.test.tsx`; `ui/e2e/ph05*` |
| Must not touch | `ui/`, `packages/`, `src/peep/knowledge/` | `migrations/`, `ui/`, `src/peep/revision/`, `src/peep/workflow/`, `src/peep/identity/` | `src/`, `migrations/`, `packages/`, `contracts/` |
| Done when | Every WT-1 route returns its locked body; DB tests prove: changing a requirement marks its downstream links suspect; a Mode B RELEASE freeze is refused while a link is suspect or a work product lacks an accepted latest review and an independent approval; Mode A golden vectors unchanged; profile written into the lockfile at freeze (ADR-089 §4) and the child draft copies links and tags | Both files validate against the schema; every clause, tailoring row and target has `source_ref`; values the owner stated (ASIL D: SPFM ≥ 99 %, LFM ≥ 90 %, PMHF < 10 FIT) are `OWNER_STATED` until checked against the licensed ISO 26262-5 text; ASPICE 4.1 identifiers checked against the published PAM (ADR-089 Q-5 a); loader publishes them as `STANDARD` packages; both routes return their locked bodies | Mode selector shows and sets profile + ASIL (built endpoint); board renders seven stages from `VModelBoardOut` with suspect badges; review and sign-off forms post `ReviewRoundIn` / `ApprovalIn` and show 403 `APPROVAL_POLICY_VIOLATION` messages; vitest against mocked locked bodies, e2e once WT-1 merges |

Engineering rules for all three: CLAUDE.md (no invented standard values; UNKNOWN never defaulted; module tables via
ports), tests before every commit (DR-087), skill `peep-vmodel-author`.

## 3. Order and merge

1. Merge `task/PH-05-CONTRACT` (PR #75) → integration branch `dev/PH-05` from that `main` (owner, 2026-12-16) → the
   three worktrees branch off `dev/PH-05`; worktree branches merge into `dev/PH-05`, which merges into `main` at the
   end of PH-05.
2. Build in parallel. WT-3 works against the locked bodies with mocks; WT-2 needs nothing from WT-1.
3. Merge order: **WT-2 → WT-1 → WT-3** (WT-3's end-to-end tests need WT-1's routes). Each merge: independent review
   (`peep-i3-reviewer`, fresh session; reviewer tier ≥ author tier; every Mode B rule reviewed by fable), owner
   approves PR and merge.
4. PH-05 stage review (`stage-reviewer`) after the three merges.

## 4. Not in PH-05 parallel scope

`LEGACY_MAP` (ADR-089 §3) and its contract test — a small records task, any time, no overlap with the three
worktrees. The S5-planning issues re-gated at S4 close (OI-205 run-engine guard, OI-195 test maintenance, OI-206,
OI-207 and others) go on the PH-05 owner card; they are not part of this split.
