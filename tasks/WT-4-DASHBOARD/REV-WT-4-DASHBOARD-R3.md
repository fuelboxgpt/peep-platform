# REV-WT-4-DASHBOARD-R3 — independent (I3) review, round 3, of the WT-4 dashboard fix (PR #87)

| | |
|---|---|
| Work package | WT-4-DASHBOARD (no `WP-05-NNN` ID assigned yet; owner question, not a finding here) |
| Change set reviewed | `git diff origin/dev/PH-05...origin/task/WT-4-DASHBOARD-FIX1`, head `f876bfa`; the round-3 delta is `1e87097..f876bfa` (code + `RESPONSE_r2.md`) |
| Files of the delta | `tools/orchestrator/server.py`, `tools/orchestrator/index.html`, `tests/contracts/test_orchestrator.py` (+153), `tasks/WT-4-DASHBOARD/RESPONSE_r2.md` (new). `tools/dashboard/` not changed. |
| Mode | A — `GENERAL_PE` (tooling) |
| Reviewer | Claude Opus 5.5 (`claude-opus-5-5`), fresh session started by the lead session for this review only |
| Author of the fix | Claude Sonnet 5.5 (commit trailer of `f876bfa`, `RESPONSE_r2.md`), a different session |
| Round | 3 of 3 (last allowed, DR-061, ADR-091) |
| Date | 2026-12-16 |

This review is not an approval (DR-061). It fixes nothing; the only file it writes is this one.

## 0. Independence check

| Check | Result |
|---|---|
| Session used to author, plan or fix WT-4 | No. Started for this review. |
| Tier | Author Sonnet, reviewer Opus: reviewer not below author. |
| Same git identity | Yes, `Fuelbox GPT`; separation is by session and model only (as in R1, R2). |
| Order of reading | R2 review first (the findings to re-check), then the code diff; runs, probes and planted defects were made and written down before `RESPONSE_r2.md` was read (§6). |

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff 1e87097 f876bfa -- tools tests`, `git diff --stat origin/dev/PH-05...HEAD` | the change set |
| `tools/orchestrator/server.py`: `_list_worktrees`, wave-name block (`_ROUND_SUFFIX_RE`, `_REVIEW_NAME_RE`, `_wave_entry`, `_canon`, `_review_task`, `_review_name_id`, `_names_wave_review`, `_accepting`, `_latest_review`), `_review_files`, `_parse_review`, `reviews`, `_round`, `_check_wp`, `_removed_modes`, `_gate_check`, `sign_gate`, `_task_folder_files`, `overview`, `_task_of`, `_records_on`, `_wave_marks`, `_registry`; every `wp_id` use (grep) | changed code, its callers and callees |
| `tools/orchestrator/index.html`: `latestReviews` (:482), `drawOverview` (:819–830), `drawWorktrees` (:871–882), `wtWp`/`wpList`/`defaultWp`/`drawGate` (:991–1050), `refreshCheck`/`signGate` (:1076–1087) | changed file and every consumer of `/api/reviews` order and of `wp_canon` |
| `tests/contracts/test_orchestrator.py` (fixture `env`, `_wt`, `_review`, `_rows`, `_run_page`, `_hostile_routes`, `RED`, the 19 new tests) | changed test file; reused by the probes |
| `tests/contracts/_orchestrator_page_harness.js` | runs the page in Node for probes P1, P5 |
| `tasks/WT-4-DASHBOARD/REV-WT-4-DASHBOARD-R2.md` | the findings to re-check |
| `tasks/WT-4-DASHBOARD/RESPONSE_r2.md` | author's answers (claims checked in §6, read after §2–§4) |
| `CLAUDE.md` | repository rules |

## 2. Runs

Worktree `C:\PEEP\worktrees\rev-wt4-r3` (branch `rev/WT-4-DASHBOARD-R3` at `f876bfa`); interpreter `.venv` of the main
checkout, `PYTHONPATH=src`, Windows 11.

| Command | Output (excerpt) | Result |
|---|---|---|
| `python -m ruff check src tests migrations tools` (ruff 0.17.7) | `All checks passed!` | pass |
| `pytest -q -p no:cacheprovider tests/contracts/test_orchestrator.py -n 4` | `116 passed, 4 warnings in 232.43s (0:03:52)` | pass |
| CI on PR #87, run `49827454907`, head `f876bfa8bf…` | `scope pass`, `stack pass`, `test (1) pass 14m28s`, `test (2) pass 18m59s`, `test (3) pass 19m11s`, `ui pass`; run `completed success` | pass (full suite) |
| Reviewer probes P1–P5 (scratch test file outside the repository, imports the test file's `env` fixture and page harness) | §4 | 5 ran |
| Planted defects, 25, each alone in a fresh copy of `tools/orchestrator`, `tools/dashboard` and the test file; subset `-k` of 33 tests (the 19 new + alias, registry, gate-check, latest-round, Mode B, merged tests); survivors re-run against the whole test file | §3 | §3 |
| openapi check, migration chain, register duplicates | not run: the change touches no API schema, migration or register; CI green | n/a |

## 3. Planted defects

N00 = unchanged control on the subset: `33 passed`. In a copy, three tests that read the real repository
(`test_this_tasks_own_round_1_review_…`, `test_skills_and_adr_…`, `test_the_real_decision_register_…`) fail for lack of
`tasks/`/`docs/`; on the whole-file re-run a survivor counts as KILLED only if a test beyond those three fails.

| # | Location | Defect | Result (first failing test) |
|---|---|---|---|
| M01 | `_list_worktrees` | `wp_canon` = raw `wp_id` | KILLED (`test_the_gate_panel_works_for_a_worktree_recorded_under_an_alias`) |
| M02 | `index.html` `wtWp` | `w.wp_canon \|\|` dropped | KILLED (same) |
| M03 | `index.html` worktree card | `lat[m.wp_id]` | KILLED (same) |
| M04 | `_ROUND_SUFFIX_RE` | `-FIX` dropped | KILLED (`test_a_fix_round_branch_has_no_row_of_its_own` ×3) |
| M05 | `_ROUND_SUFFIX_RE` | `\d+` → `\d*` | KILLED (same ×3) |
| M06 | `_REVIEW_NAME_RE` | `REVIEW_claude_` alternative broken | KILLED (`test_a_review_in_the_reviewer_template_name_…[PH-05]`) |
| M07 | `_review_name_id` | `group(2)` ignored | KILLED (same) |
| M08 | `_latest_review` | accepting file judged first | KILLED (`test_two_reviews_of_the_same_round_…` ×2) |
| M09 | `_latest_review` | peers from every round | KILLED (`test_gate_refuses_approve_with_open_major_…`) |
| M10 | `_gate_check` | `review_agree` only for > 2 peers | KILLED (`test_two_reviews_…` ×2) |
| M11 | `_gate_check` | `review_agree` always ok | KILLED (same) |
| M12 | `_wave_marks` | `tasks/PH-05/<KEY>-RESULT` dropped | KILLED (`test_records_of_a_wave_task_on_main_…[PH-05/WT-3-RESULT.md]`) |
| M13 | `_wave_marks` | `tasks/<legacy>/RESULT` dropped | KILLED (`…[WT-3-UI/RESULT.md]`) |
| M14 | `_registry` | `integrated=_records_on(…, main_files)` instead of `integ_files` | **SURVIVED** (subset and whole file) |
| M15 | `overview` | `latest = revs[-1]` instead of `_latest_review` | **SURVIVED** (subset and whole file) |
| M16 | `_registry` | `latest = rs[-1]` instead of `_latest_review` | KILLED (`test_two_reviews_…[False]`) |
| M17 | `reviews` | sort key without `file` | SURVIVED (subset and whole file); server-side equivalent (`_latest_review` re-sorts), it only changes `/api/reviews` order, see FND-007 |
| M18 | `_removed_modes` | no `_canon` (R2 N11) | KILLED (`test_a_worktree_recorded_under_an_alias_is_linked_…`) |
| M19 | `_gate_check` `linked` | no `_canon` (R2 N12) | KILLED (3 tests) |
| M20 | `sign_gate` | record keeps `body.wp_id` (R2 N13) | KILLED (`test_a_sign_off_is_stored_…`) |
| M21 | `overview` `approved` | no `_canon` (R2 N14) | KILLED (same) |
| M22 | `_task_folder_files` | alias folders dropped (R2 N18) | KILLED (`test_a_brief_in_any_folder_…` ×2) |
| M23 | `_task_of` | no `_canon` | KILLED (4 tests) |
| M24 | `_gate_check` `merged` | back to "any file in `tasks/<id>/`" (R2 N05/FND-004) | KILLED (3 placements) |
| M25 | `index.html` `defaultWp` | raw `wp_id` for `linked` | SURVIVED (subset and whole file); equivalent in practice: `wpList` already sorts linked canonical IDs first, so the `list[0]` fallback picks the same entry |

Killed 21 of 25; of the 4 survivors M17 and M25 are equivalent in effect, M14 and M15 are real test gaps (FND-008).

## 4. Probes (real public path: `/api/*` via TestClient; the page via the Node harness)

```
P1 worktrees ui (wp_id WT-3-UI) and dash (wp_id WT-4-DASHBOARD-R2), PASS reviews in tasks/WP-05-003-UI and tasks/WT-4-DASHBOARD
   /api/worktrees: [('dash', 'WT-4-DASHBOARD-R2', 'WT-4-DASHBOARD'), ('ui', 'WT-3-UI', 'WP-05-003-UI')]   (name, meta.wp_id, wp_canon)
   ask=WT-3-UI: server wp_id=WP-05-003-UI ready=True; page wpList 'WP-05-003-UI,WT-4-DASHBOARD', gateWp WP-05-003-UI,
                approve.disabled 'false'; verdict 'Gate ready' True, 'Checking' False
   card review refs: ['REV-WP-05-003-UI-R1.md', 'REV-WT-4-DASHBOARD-R2.md']   (both cards find their review)
   pickWp WT-4-DASHBOARD + refreshCheck (server check for WT-4-DASHBOARD): ['WT-4-DASHBOARD', 'false']
P2 _task_of: task/WT-4-DASHBOARD-FIX1 -> WT-4-DASHBOARD | task/WT-4-DASHBOARD-R2 -> WT-4-DASHBOARD | task/WT-3-FIX2 -> WP-05-003-UI
   | task/WP-05-003-UI-FIX10 -> WP-05-003-UI | task/WT-4-DASHBOARD-FIX01 -> WT-4-DASHBOARD | task/S4-NPCW-FIX1 -> S4-NPCW-FIX1
   | task/WT-4-DASHBOARD-FIX -> unchanged | task/WT-4-DASHBOARD-fix1 -> unchanged | task/WT-4-DASHBOARD-FIX1-R2 -> unchanged
   worktree on task/WT-4-DASHBOARD-FIX1 with one commit: rows WP-05-001-CORE, WP-05-001-RBAC, WP-05-002-STANDARDS,
   WP-05-003-UI, WT-4-DASHBOARD; WT-4-DASHBOARD In Progress wt-fix
P3 tasks/PH-05/WT-4-RESULT.md + tasks/WT-4-DASHBOARD/REV-WT-4-DASHBOARD-R1.md (REWORK, 1 open Major) committed on main
   ask WT-4 / WT-4-DASHBOARD / WT-4-DASHBOARD-FIX1: wp_id WT-4-DASHBOARD merged True merged_reviewed False ready False
   registry WT-4-DASHBOARD: Done                                     (gate and registry agree)
   only tasks/WT-3/REV-WT-3-R1.md on main (no result): gate merged False, registry In Review   (agree)
   tasks/WT-3-FIX1/RESULT.md on main: gate merged False, registry In Review, no FIX row
P4 REVIEW_claude_WT-3-UI_r1.md, REVIEW_claude_WT-4-DASHBOARD-FIX1_r1.md, REVIEW_claude_PH-05_r1.md, REVIEW_claude_WT-30_r1.md
   in tasks/PH-05/; REVIEW_claude_WP-05-003-UI_r2.md in tasks/WT-3/
   /api/reviews: (PH-05, REVIEW_claude_PH-05_r1.md), (PH-05, REVIEW_claude_WT-30_r1.md), (WP-05-003-UI, …WT-3-UI_r1.md),
                 (WP-05-003-UI, …WP-05-003-UI_r2.md), (WT-4-DASHBOARD, …WT-4-DASHBOARD-FIX1_r1.md)
   PH-05 row review_file REVIEW_claude_PH-05_r1.md | UI REVIEW_claude_WP-05-003-UI_r2.md | WT-4 REVIEW_claude_WT-4-DASHBOARD-FIX1_r1.md
   gate PH-05 -> REVIEW_claude_PH-05_r1.md | gate WT-3 -> REVIEW_claude_WP-05-003-UI_r2.md
P5 round 2 filed three times: tasks/WT-3/REV-WT-3-R2.md (REWORK, 1 open Major), tasks/WP-05-003-UI/REV-WP-05-003-UI-R2.md
   (PASS), tasks/PH-05/REVIEW_claude_WT-3_r2.md (PASS); plus REV-WP-05-003-UI-R1.md (PASS)
   gate: REV-WT-3-R2.md REWORK_REQUIRED ready False; review_agree False "REV-WT-3-R2.md (main): REWORK_REQUIRED, 1 open,
         REV-WP-05-003-UI-R2.md (main): PASS, 0 open, REVIEW_claude_WT-3_r2.md (main): PASS, 0 open"
   registry: REV-WT-3-R2.md REWORK_REQUIRED
   page latestReviews()['WP-05-003-UI']: ["REVIEW_claude_WT-3_r2.md","PASS"]
   page #verdicts row for WP-05-003-UI: shows REVIEW_claude_WT-3_r2.md, contains "PASS", not "REWORK"
   same file REV-WP-05-003-UI-R3.md: main copy REWORK, worktree copy PASS -> gate judges the worktree copy, PASS, ready True
```

P1 shows R2 FND-001 fixed for both alias forms the brief named (`WT-3-UI`, `WT-4-DASHBOARD-R2`). P5 shows the server
fails closed on a same-round tie, but the page's "latest verdict" table, worktree card and overview tile still show
the accepting copy (FND-007).

## 5. Status of the round-2 findings

| R2 finding | Severity | Status in round 3 | Evidence |
|---|---|---|---|
| FND-001 | Major | **Resolved.** `/api/worktrees` carries `wp_canon`; the page lists, defaults, compares and looks up reviews by it. Panel reaches "Gate ready", Approve enabled, one list entry per package, cards find their review, for `WT-3-UI` and `WT-4-DASHBOARD-R2`. | P1; M01, M02, M03 killed; new page-harness test |
| FND-002 | Minor | **Resolved.** R2 survivors N05, N11, N12, N13, N14, N15, N18 re-planted as M24, M18, M19, M20, M21, M12/M13, M22: all killed by the new tests. New gaps in the fix's own code: FND-008. | §3 |
| FND-003 | Minor | **Resolved** (mapping). `-FIX<n>` and `-R<n>` both map for wave tasks; no stray row for `task/WT-4-DASHBOARD-FIX1`; non-wave and digit-less names unchanged. The naming rule itself is an open owner question (not a finding). | P2; M04, M05 killed |
| FND-004 | Minor | **Resolved.** One helper `_records_on` for gate `merged`, registry `on_main` and `integrated`; gate and registry agree for `tasks/PH-05/<KEY>-RESULT.md` and for review-only folders. Behaviour change (documented in RESPONSE_r2): a wave task counts as merged only by its result report. | P3; M12, M13, M24 killed; M14 survives (FND-008) |
| FND-005 | Minor | **Resolved.** `REVIEW_claude_<ID>_r<N>.md` resolves like `REV-<ID>-R<N>.md`; filed in `tasks/PH-05/` it lands on the wave row and is never the stage's latest; non-wave IDs stay with their folder. | P4; M06, M07 killed |
| FND-006 | Minor | **Resolved on the server** (gate, registry, overview judge the first non-accepting file of the latest round; `review_agree` check fails closed). **Residual on the page**: new FND-007. | P5; M08–M11, M16 killed |

## 6. Author's claims re-checked (RESPONSE_r2, commit `f876bfa`)

| Claim | Re-run | Result |
|---|---|---|
| `ruff check src tests migrations tools`: all passed | §2 | reproduced |
| `tests/contracts/test_orchestrator.py`: 116 passed (97 + 19 new) | §2 | reproduced: `116 passed` |
| R2 survivors N05, N11–N15, N18 each killed by the named test | §3 M24, M18–M22, M12/M13 | reproduced, each killed by the test the response names |
| F6 family (accepting first, no agree check, peers from all rounds, agree always true) killed | M08, M10, M09, M11 | reproduced (M09 is killed by an older test, not the new one) |
| "The page's 'latest verdict per task' table still takes the last file in server order; the gate panel uses the server's check" | P5 | true; it is a stated, unfixed residual, recorded as FND-007 |

## 7. Findings (round 3)

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-007 | Minor | `tools/orchestrator/index.html:482–486` (`latestReviews`), consumers `:821–823`, `:871–874`, `:1027–1033`, `:1037` | **Residual of R2 FND-006 on the page.** The server now judges a same-round tie by the first non-accepting file, but the page still takes the last review per task in `/api/reviews` order (`task, round, file, where`). With REV-WT-3-R2.md (REWORK, 1 open Major) and REVIEW_claude_WT-3_r2.md (PASS) the "latest verdict per task" table, the worktree card and the overview tile "Open Blockers / Majors" show PASS / 0 open while the gate panel on the same page says not ready, judged on the REWORK file. Fails closed at the gate (Approve stays disabled); the display contradicts it. Acknowledged in RESPONSE_r2. | P5 (`latestReviews` → `["REVIEW_claude_WT-3_r2.md","PASS"]`; gate → `REV-WT-3-R2.md REWORK_REQUIRED ready False`) | Let the server mark the review it judges (e.g. a `judged: true` field per task in `/api/reviews`, from `_latest_review`) and have `latestReviews` use it; a page-harness test with a same-round tie. | Open |
| FND-008 | Minor | `tests/contracts/test_orchestrator.py`; `server.py` `overview` (`latest, _ = _latest_review(revs)`), `_registry` (`integrated=_records_on(w["id"], integ_files)`) | Two planted defects in the fix's own code survive the whole test file: M15 (`overview` judges `revs[-1]` instead of `_latest_review`, so a tie with the PASS copy last would show the package as V-SYS "waiting for your sign-off" while the gate is closed) and M14 (`integrated` computed from main instead of the integration branch). | §3 | Add an overview assertion to the same-round tie test (stage is not V-SYS) and a registry test where a wave result is on the integration branch but not on main. | Open |

Observations (no finding):
- A fix branch that also carries a round suffix (`task/WT-4-DASHBOARD-FIX1-R2`) and a lower-case `-fix1` are not
  mapped (P2); a result in a fix-round folder (`tasks/WT-3-FIX1/RESULT.md`) joins the wave row but does not count as
  "on main" (P3). Both depend on the fix-branch naming rule, which is an open owner question.
- When the same review file name exists on main and in a worktree, the worktree copy is judged even if main's copy is
  non-accepting (P5 last line). This is the documented rule ("one report: the worktree's copy counts") and matches
  the pre-change order; noted because a worktree can thereby override a merged review record.
- `/api/benchmarks` rows still carry the raw recorded `wp_id` (server `:684`); display only, never compared.
- M09 (peers from every round) is caught only by an older Mode B test, not by the new tie test.

## 8. Gate verdict

Gate status: PASS

Open: 0 Blocker, 0 Major, 2 Minor (FND-007, FND-008). The R2 Major (FND-001) and all five R2 Minors are resolved
(FND-006 on the server; its page residual is FND-007). Local orchestrator tests 116 passed, ruff clean, CI on
`f876bfa` green. This is a review outcome, not an approval: the owner decides and merges (DR-061).

## 9. Decisions the reviewer believes need the owner

None new. The two questions already open (WP ID for WT-4; fix-branch naming rule) are deliberately left undecided and
are not findings of this review.
