# REV-WT-4-DASHBOARD-R2 — independent (I3) review, round 2, of the WT-4 dashboard fix (PR #87)

| | |
|---|---|
| Work package | WT-4-DASHBOARD (no `WP-05-NNN` ID assigned yet; owner answer A-08 covers WT-1..WT-3 only) |
| Change set reviewed | `git diff origin/dev/PH-05...origin/task/WT-4-DASHBOARD-FIX1` = `84d36d1` (code) and `66821b7` (records); head `66821b7`, base `dev/PH-05` (`f18e0ea`) |
| Files | `tools/orchestrator/server.py` (+72/−25), `tools/orchestrator/index.html` (+1), `tests/contracts/test_orchestrator.py` (+170/−6), `tasks/PH-05/WT-4-RESULT.md`, `tasks/WT-4-DASHBOARD/RESPONSE_r1.md` (new). `tools/dashboard/` is not changed. |
| Mode | A — `GENERAL_PE` (tooling) |
| Reviewer | Claude Opus 5.5 (`claude-opus-5-5`), fresh session started by the lead session for this review only |
| Author of the fix | Claude Sonnet 5.5 (per `RESPONSE_r1.md` and the commit trailers), a different session |
| Date | 2026-12-16 |

This review is not an approval (DR-061). It fixes nothing; the only file it writes is this one.

## 0. Independence check

| Check | Result |
|---|---|
| Session used to author, plan or fix WT-4 or this fix | No. Started for this review; context held the lead's brief and the repository. |
| Tier | Author Sonnet, reviewer Opus: reviewer not below author. |
| Same git identity | Yes, `Fuelbox GPT` for author commits and this review; separation is by session and model only (as in R1). |
| Order of reading | The R1 review and `RESPONSE_r1.md` were read first (the brief asks to check each R1 finding); all runs, probes and planted defects below were made against the code, not against the response's claims, which were checked afterwards (§6). |

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff origin/dev/PH-05...HEAD` (5 files) | the change set |
| `tools/orchestrator/server.py`: new block `_wave_entry` / `_canon` / `_review_task` / `_names_wave_review`; `_review_files`, `_parse_review`, `reviews`, `_round`, `_check_wp`, `_removed_modes`, `_gate_check`, `gate_check`, `sign_gate`, `_task_folder_files`, `overview`, `_task_of`, `_git_state`, `WAVE`, `_phase`, `_main_task_files`, `_registry`, `ROADMAP_EDGES` | changed code and every caller / callee of the changed functions |
| `tools/orchestrator/index.html` lines 986–1090 (`wpList`, `defaultWp`, `drawGate`, `refreshCheck`, `pickWp`, `signGate`), line 874 (worktree card) | changed file; consumers of `/api/gates/check.wp_id` and of `reviews[].task` |
| `tests/contracts/test_orchestrator.py` (fixture `env`, helpers, the 8 new tests, the registry test, page harness helpers) | changed test file |
| `tests/contracts/_orchestrator_page_harness.js` | used to run the page in probes P1 and P6 |
| `tasks/WT-4-DASHBOARD/REV-WT-4-DASHBOARD-R1.md` | the findings to re-check |
| `tasks/WT-4-DASHBOARD/RESPONSE_r1.md` | author's answers (claims checked in §6) |
| `tasks/PH-05/OWNER-ANSWERS-R1.md` (A-08) | owner's wave IDs |
| `docs/adr/ADR-091-PH05-WORKING-RULES-AND-TEST-POLICY.md` (grep) | FND-006 answer |
| `tools/dashboard/status.py` lines 326, 392 | FND-007 correction |
| `CLAUDE.md` | repository rules |

## 2. Runs

Worktree `C:\PEEP\worktrees\rev-wt4-r2` at `66821b7`; interpreter `.venv` of the main checkout, `PYTHONPATH=src`, Windows 11.

| Command | Output (excerpt) | Result |
|---|---|---|
| `python -m ruff check src tests migrations tools` (ruff 0.17.7) | `All checks passed!` | pass |
| `pytest -q -p no:cacheprovider tests/contracts/test_orchestrator.py -n 4` | `97 passed, 4 warnings in 237.13s (0:03:57)` | pass |
| Reviewer probes (scratch file outside the repository, uses the test file's `env` fixture and the page harness; 6 tests, they print behaviour) | quoted in §4 | ran |
| Planted defects, subset `-k` of the 8 new tests + registry, gate-check, latest-round and Mode B tests (21 tests), each defect alone in its own copy | §3 | §3 |
| Full suite, `tests/contracts tests/golden`, openapi check, migrations, register | not run: brief says CI is green on the PR and the change touches no API, migration or register | n/a |

## 3. Planted defects

Each alone in a copy of `tools/orchestrator/`, `tools/dashboard/` and the test file. N00 = unchanged control: 21 passed.

| # | Location | Defect | Result |
|---|---|---|---|
| N01 | `_ROUND_SUFFIX_RE` | `-R\d+$` → `-R\d$` | KILLED |
| N02 | `_review_task` | file-name rule dropped (folder only) | KILLED |
| N03 | `_wave_entry` | short `key` no longer an alias | KILLED |
| N04 | `_check_wp` | returns the request ID, not canonical | KILLED |
| N05 | `_gate_check` `merged` | alias folders ignored (`(wp_id,)` only) | **SURVIVED** |
| N06 | `_gate_check` `reviewed` | `n_open == 0` dropped | KILLED |
| N07 | `_registry` stage row | `_names_wave_review` exclusion dropped (R1 M16) | KILLED |
| N08 | `_task_of` | no `_canon` | KILLED |
| N09 | `_registry` folders | `setdefault(d.name)` without `_canon` | KILLED |
| N10 | `_registry` wave files | `or _review_task(...) == w["id"]` dropped | KILLED |
| N11 | `_removed_modes` | no `_canon` on archived `wp_id` | **SURVIVED** |
| N12 | `_gate_check` `linked` | no `_canon` on worktree `wp_id` | **SURVIVED** |
| N13 | `sign_gate` | record keeps `body.wp_id` (alias) instead of canonical | **SURVIVED** |
| N14 | `overview` `approved` | no `_canon` on gate records | **SURVIVED** |
| N15 | `_registry` `marks` | `tasks/<legacy>/RESULT`, `tasks/<key>/RESULT` dropped | **SURVIVED** |
| N16 | `WAVE` | WP-05-001-CORE `key` `WT-1` → `WT-2` | KILLED |
| N17 | `index.html` `drawGate` | `!c.merged_reviewed` → `c.merged_reviewed` | KILLED |
| N18 | `_task_folder_files` | alias folders ignored | **SURVIVED** |

Killed 11 of 18. Re-plant of R1's survivors (R1 FND-005), same subset: M07 (`_git_state` returns zero changes on a git error) KILLED by `test_a_failing_git_call_is_an_error_never_zero_changes`; M08 (`tasks/{n}` without slash) KILLED; M10 (`any` instead of `all`) KILLED; M15 (Running Live on Done) KILLED; M16 = N07 KILLED.

## 4. Probes (real public path: `/api/*` via TestClient; the page via the Node harness)

```
P1 worktree launched with wp_id "WT-3-UI" (mode GENERAL_PE), review tasks/WP-05-003-UI/REV-WP-05-003-UI-R1.md (PASS, 0 open)
   worktree meta wp_id: ['WT-3-UI']          review task: ['WP-05-003-UI']
   GET /api/gates/check?wp_id=WT-3-UI: wp_id WP-05-003-UI  review REV-WP-05-003-UI-R1.md  ready True
   page after pickWp("WT-3-UI") + refreshCheck():
     wpList()            ["WT-3-UI","WP-05-003-UI"]
     S.gateWp            WT-3-UI
     S.check.wp_id       WP-05-003-UI
     #g-verdict          <div class="verdict locked">…<b>Checking</b>asking the server</div>
     #g-approve.disabled true
P2 worktree wt-fix1 on branch task/WT-4-DASHBOARD-FIX1 with one commit
   rows: WP-05-001-CORE, WP-05-001-RBAC, WP-05-002-STANDARDS, WP-05-003-UI, WT-4-DASHBOARD, WT-4-DASHBOARD-FIX1
   WT-4-DASHBOARD-FIX1  In Progress  PH-05  task/WT-4-DASHBOARD-FIX1  wt-fix1
   WT-4-DASHBOARD       Planned      PH-05
P3 tasks/PH-05/REVIEW_claude_WT-3_r1.md (Outcome: REWORK_REQUIRED, 1 open Major)
   review task: ['PH-05']      PH-05: review True, REWORK_REQUIRED | WP-05-003-UI: review False, None
   /api/gates/check?wp_id=PH-05 -> review_file REVIEW_claude_WT-3_r1.md
P4 tasks/PH-05/WT-4-RESULT.md on main
   registry WT-4-DASHBOARD: Done | /api/gates/check?wp_id=WT-4: merged False, merged_reviewed False
   POST /api/gates {wp_id: "WT-3", ...} -> 201, record wp_id WP-05-003-UI, review REV-WT-3-R1.md   (alias accepted, stored canonical)
P5 tasks/WT-1/REV-WT-1-R1.md (REWORK_REQUIRED, 1 open Major) and tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md (PASS)
   /api/reviews: [(WP-05-001-CORE, REV-WP-05-001-CORE-R1.md, PASS), (WP-05-001-CORE, REV-WT-1-R1.md, REWORK_REQUIRED)]
   gate judged on REV-WT-1-R1.md REWORK_REQUIRED, rounds 2
P6 tasks/S9-H/ on main with RESULT.md and REV-S9-H-R1.md (REWORK_REQUIRED); page after pickWp + refreshCheck
   #g-verdict: <div class="verdict locked">…⚠…<b>Merged without an independent review on record</b>S9-H: its records are on
   main, but its latest review (REV-S9-H-R1.md) is not an accepting one with 0 open Blocker/Major. …(DR-061).</div>
```

P6 shows FND-003 of R1 fixed on the page; P4 (second line) shows the sign-off log stores the canonical ID.

## 5. Status of the round-1 findings

| R1 finding | Severity | Status in round 2 | Evidence |
|---|---|---|---|
| R1 FND-001 | Major | **Resolved** for `REV-<ID>-R<N>.md` files: a wave review lands on its wave row wherever filed and is never the stage's latest round (7 placements tested; N02, N07, N10 killed). Residual for the other review name form: new FND-005. | test `test_a_wave_review_lands_on_the_wave_row_wherever_it_is_filed`; P3 |
| R1 FND-002 | Major | **Resolved**: `tasks/WT-3/` joins the WP-05-003-UI row; no stray Planned row (N09 killed). | same test, placement `WT-3/REV-WT-3-R1.md` |
| R1 FND-003 | Minor | **Resolved**: `merged_reviewed` added; page shows "Merged without an independent review on record" (P6; N06, N17 killed). Related gap: new FND-004. | P6 |
| R1 FND-004 | Minor | **Partly resolved**: `-R<n>` round branches map to the task (N08 killed). The fix-branch form this repository actually uses (`task/WT-4-DASHBOARD-FIX1`, this PR) still makes its own row: new FND-003. | P2 |
| R1 FND-005 | Minor | **Resolved**: R1's M07, M08, M10, M15, M16 each re-planted and killed (§3). New survivors in the fix code: new FND-002. | §3 |
| R1 FND-006 | Minor | **Resolved** (records): ADR-091 registers the owner's rules (CI on the pull request is the full-suite run; agent merges after independent review). This PR is not merged before review. | ADR-091 §1–3, table rows 44–45 |
| R1 FND-007 | Minor | **Resolved**: D-8 and D-9 corrected in `WT-4-RESULT.md`; checked `status.py:326` (OD-06, APPROVED) and `:392` (S2-REL depends on OD-06). | `tasks/PH-05/WT-4-RESULT.md` §2, §5 |
| R1 FND-008 | Minor | **Resolved** for WT-1..WT-3 per A-08 (`WAVE`, roadmap edges, registry, gate). WT-4 keeps `WT-4-DASHBOARD` until the owner assigns a WP ID (Decision 1). | `WAVE`; registry test |

## 6. Author's claims re-checked

| Claim (RESPONSE_r1 / commit `84d36d1`) | Re-run | Result |
|---|---|---|
| `tests/contracts/test_orchestrator.py`: 97 passed (local Windows) | §2 | reproduced: 97 passed |
| `ruff check src tests migrations tools`: all passed | §2 | reproduced |
| FND-005: each R1 survivor killed by a named test | §3 re-plants M07, M08, M10, M15 (+ M16 = N07) | reproduced, each killed by the named test |
| "Everything that takes a task name from ... a worktree record or a request goes through `_canon`" | P1, N11–N14 | true on the server; the page does not, see FND-001; the server-side mapping is not covered by tests for worktree records and gate records (FND-002) |

## 7. Findings (round 2)

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `tools/orchestrator/index.html:1007` (with `:993–999`, `:874`); `tools/orchestrator/server.py:850` | **New regression.** The server now answers `/api/gates/check` with the canonical ID (`_check_wp` returns `_canon(wp_id)`), but the page keeps a check only when `S.check.wp_id === S.gateWp`. The page's work-package list takes IDs raw from worktree records (`w.meta.wp_id`) and prefers them as default (`defaultWp`). For a worktree recorded under an alias — `WT-3-UI`, the wave's own ID before A-08, or a round ID like `WT-4-DASHBOARD-R2` — the gate panel stays at "Checking… asking the server" for ever and Approve stays disabled although the server says `ready True`; the list shows the same package twice (`WT-3-UI`, `WP-05-003-UI`). The worktree card (`:874`, `lat[m.wp_id]`) also no longer finds the review, which is now keyed by the canonical ID. Fails closed (no false approval), but the Human Gate panel cannot be used from its default choice. Before this change `_check_wp` returned the ID unchanged, so this did not happen. | P1 (server `ready True`, page `Checking`, `disabled true`) | Use one ID on both sides: e.g. the server adds the canonical ID to each worktree record (`wp_canon`) and the page lists and compares that; or the page accepts the check when it answers the ID it asked for. Add a page-harness test with a worktree recorded under an alias. | Open |
| FND-002 | Minor | `tests/contracts/test_orchestrator.py` (fix-round tests); `server.py:868`, `:886`, `:936`, `:972`, `:991`, `:1037`, `:1407–1408` | Seven planted defects in the new mapping survive (§3): N05 gate `merged` alias folders, N11 `_removed_modes` canon, N12 `linked` canon, N13 sign-off record ID, N14 `overview` approved canon, N15 registry `marks` for `tasks/<legacy>/RESULT` and `tasks/<key>/RESULT`, N18 `_task_folder_files` alias folders. N11/N12 matter most: without the mapping a Mode B worktree recorded as `WT-n-…` is not linked to `WP-05-00n-…`, which is what decides Mode B and the author ≠ signer check. | §3 | A test that kills each of N05, N11–N15, N18 (worktree and archived records under an alias ID; a gate record under an alias; records in `tasks/WT-n/RESULT.md`) | Open |
| FND-003 | Minor | `server.py:1103–1110` (`_task_of`), `:707–712` (`_wave_entry`), `:1436` | R1 FND-004 is fixed only for `-R<n>`. The fix-round branch form in use here (`task/WT-4-DASHBOARD-FIX1`, also `task/S4-FIX`, `task/S3-ST-FIX` on the remote) is not mapped: the checkout becomes its own row `WT-4-DASHBOARD-FIX1` (PH-05, In Progress) and the real `WT-4-DASHBOARD` row shows Planned. | P2 | Map the fix-round suffix used by the process (`-FIX<n>`) like `-R<n>`, or record the naming rule (`-R<n>` only) in the stage plan / ADR-091 and name fix branches so; test the chosen form | Open |
| FND-004 | Minor | `server.py:935–937` vs `:1407–1409` | The gate check's `merged` looks only at `tasks/<id|legacy|key>/`; the registry's `on_main` also counts `tasks/PH-05/<key>-RESULT.md`, where the wave writes its result. With `tasks/PH-05/WT-4-RESULT.md` on main the registry says Done while the gate check says `merged False` (so neither the "merged without review" warning nor "Closed" appears). Two rules for one fact; fails towards "not merged". | P4; N05 survives | One helper for "records of this task on a ref", used by both; test | Open |
| FND-005 | Minor | `server.py:720–729` (`_review_task`), `:731–734`, `:745` | `_review_task` resolves only `REV-<ID>-R<N>.md`. A review written with the reviewer template name `REVIEW_claude_<ID>_r<N>.md` (also globbed at `:745`) and filed in `tasks/PH-05/` with a wave ID is still taken as the **stage's** latest round and not shown on the wave row — the R1 FND-001 failure for the second name form. | P3 (`check(PH-05) -> REVIEW_claude_WT-3_r1.md`) | Resolve the ID in `REVIEW_claude_<ID>_r<N>.md` the same way (and exclude it from the stage row), or refuse that form for wave tasks visibly; test | Open |
| FND-006 | Minor | `server.py:810` (`reviews` sort), `:884–885` | After A-08 a wave task's reviews can sit in two folders (`tasks/WT-1/` and `tasks/WP-05-001-CORE/`, RESPONSE says records stay in `tasks/WT-1/` until moved). Two files of the same round then tie on the sort key and the "latest round" the gate judges is whichever the file system lists last. Here the REWORK copy won (safe); the order is not defined, so it could be the PASS one. | P5 | Break ties explicitly and fail closed (e.g. if two files of the latest round disagree, the gate is not ready and says so); test | Open |

Observations (no finding): the new banner text is built from a plain template literal inside `html\`…\``, so `c.review_file` is escaped by the tag (P6 output shows it as text). `_canon` leaves non-wave names unchanged (`S4-NPCW-FIX`, `WT-30`, `WP-05-003-UI-X` tested). The roadmap and registry tests were updated to the new IDs consistently.

## 8. Gate verdict

Gate status: REWORK_REQUIRED

Open: 0 Blocker, 1 Major (FND-001), 5 Minor (FND-002..006). Both R1 Majors are resolved. The new Major is a regression
of the fix itself: the server canonicalises the work-package ID but the gate panel still compares raw IDs, so the panel
hangs for worktrees recorded under an alias.

## 9. Decisions the reviewer believes need the owner

1. **WP ID for WT-4** (R1 FND-008 residual). A-08 named WT-1..WT-3 only. Options: (a) assign `WP-05-004-DASHBOARD`
   now, so all four wave tasks follow ADR-089 §2; (b) keep `WT-4-DASHBOARD` as an exception, recorded in ADR-091.
2. **Fix-branch naming** (FND-003). Options: (a) fix rounds use `task/<ID>-R<n>` (the tool already maps it); (b) the
   tool also maps `-FIX<n>`. Either way the rule should be written down once.
