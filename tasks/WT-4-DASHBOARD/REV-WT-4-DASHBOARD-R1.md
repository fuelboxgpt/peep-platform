# REV-WT-4-DASHBOARD-R1 — independent (I3) review of WT-4-DASHBOARD (Control Tower)

| | |
|---|---|
| Work package | WT-4-DASHBOARD (owner request of 2026-12-16; not in the ADR-090 stage plan; no `WP-05-NNN` ID assigned) |
| Change set reviewed | `git diff 01b7597..398aa58` = PR #76 (`62cf946`, `3f58996`, `02fec8f`) and PR #77 (`76b0d40`), both merged into `dev/PH-05` |
| Reviewed at | `dev/PH-05` `bbc9ace` (differs from `398aa58` only in `tasks/HANDOFF.md`) |
| Mode | A — `GENERAL_PE` (tooling: `tools/orchestrator/`, its test file, `tasks/`) |
| Reviewer model | Claude Opus 5.5 (`claude-opus-5-5`), fresh session started by the lead session; skill `peep-i3-reviewer` |
| Author | Model Fable (per `tasks/PH-05/WT-4-RESULT.md`); commits by git identity `Fuelbox GPT` |
| Date | 2026-12-16 |

This review is not an approval (DR-061). It never fixes anything; it touches no source or test file.

Folder: the review sits in `tasks/WT-4-DASHBOARD/` because that is the only place where the orchestrator attaches a
review to the WT-4 row and to its gate check (probe P3 below; see FND-001 and FND-002 for the other two places).

## 0. Independence check

| Check | Result |
|---|---|
| Session used to author, plan or fix WT-4 | No. This session was started for the review only; its context held the lead's brief and the repository. |
| Tier (ADR-089 §5): reviewer not below author | Author Fable, reviewer Opus. ADR-089 §5 gives no order between the two; the orchestrator ranks them equal (`tools/orchestrator/server.py:88`, `TIER_RANK opus = fable = 2`). Mode A, so the Mode B "fable only" rule does not apply. Passes on that reading; see Decision 3. |
| Same human identity as author / reviewer | All six commits of the range are by `Fuelbox GPT <…>` (the owner's account; merges by `fuelboxgpt` via GitHub). This review is committed under the same git identity. Separation is by session and model only. |
| Authoring sessions listed by the orchestrator | Not looked up (the orchestrator server was not running in this session). This session's ID is not one of the author's, because it was created for this review. |
| Order of reading | Deviation from skill §1.5: the lead's brief listed `tasks/PH-05/WT-4-RESULT.md` as input, and it was read **before** the runs and probes below. Its claims were then checked against the code and the probes; FND-007 corrects two of them. |

## 1. Inputs read

| File | Reason |
|---|---|
| `git diff 01b7597..398aa58` (4 files, +1530 / −21) | the change set |
| `tools/orchestrator/server.py` (changed parts in full; `_review_files`, `_parse_review`, `reviews`, `_gate_check`, `_merge`, `_inside`, `TIER_RANK`) | changed file and the functions the new code calls |
| `tools/orchestrator/index.html` (gate verdict block, polling, `setHTML` / `html` sink) | changed file |
| `tests/contracts/test_orchestrator.py` (fixture `env`, helpers, the six new WT-4 tests) | changed test file |
| `tasks/PH-05/WT-4-RESULT.md` | author's report (claims checked) |
| `tasks/PH-05/STAGE_PLAN.md` | wave definition, merge order and review rule (§3) |
| `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md` §2, §2a, §5, §8 | ID taxonomy, tiers, orchestrator duties, Human Gate |
| `tools/dashboard/status.py` (lines 36, 326, 392, 438, 627–632) | read by the new `/api/plan`; D-9 and D-12 |
| `tasks/HANDOFF.md` at `6831034` (commit message) | owner's answer "CI is enough" (DR-087 amendment, ADR-091 pending) |
| `gh pr view 76`, `gh pr view 77` | merge base, merger, checks, review count |
| `CLAUDE.md` | repository rules (DR-087 test rule, records list) |
| Shared notes `rev-wt3-note.md` | where the parallel WT-3 review was filed; known Windows-only test failures |

## 2. Runs

| Command | Output (excerpt) | Result |
|---|---|---|
| `ruff check src tests migrations tools` (ruff 0.17.7, `.venv`) | `All checks passed!` | pass |
| `ruff check tools/orchestrator tests/contracts/test_orchestrator.py` | `All checks passed!` | pass |
| `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/contracts/test_orchestrator.py -rA` (Python 3.15.2, Windows 11, at `bbc9ace`) | `83 passed, 1 warning in 429.23s (0:07:09)`; 83 `PASSED` lines, no FAILED / ERROR / SKIPPED. Warning: Starlette `httpx` deprecation. | pass |
| Reviewer probes `test_probe_wt4.py` (scratch file outside the repository, uses the test file's `env` fixture; 5 tests) | `5 passed in 85.07s`; printed results quoted under §4 | ran (they print behaviour, they assert nothing) |
| Planted defects (§3), WT-4 subset `-k "radar or every_task or statistics or throughput or recorded_plan or page_escapes or markup_only"`, each in its own copy | see §3 | see §3 |
| `PYTHONPATH=src python3 -m peep.api.openapi --check` | **not run**: the change set touches no API module | n/a |
| `pytest -q tests/contracts tests/golden` | **not run** here (about 18 minutes on this computer, two known Windows-only failures in `test_ops_ci_timeout.py`, see the WT-3 reviewer's note and the author's D-11) | not run |
| Full suite | **not run** here. CI ran it on both pull requests: PR #76 and PR #77 each show `scope`, `test (1)`, `test (2)`, `test (3)`, `ui`, `stack` = SUCCESS (`gh pr view`). The owner accepted CI on the pull request as the full-suite run (`6831034`, 2026-12-16), to be registered in ADR-091. | CI pass |
| Migrations, register | not applicable: no migration, no register row, no ADR in the change set | n/a |

## 3. Planted defects

Each defect alone, in its own copy of `tools/orchestrator/`, `tools/dashboard/` and the test file (scratch folder,
outside the repository), run with the WT-4 test subset (8 tests). M00 is the unchanged control.

| # | Location (`server.py`) | Defect | Result |
|---|---|---|---|
| M00 | — | none (control) | 8 passed (130.8 s) |
| M01 | `LIVE_S, IDLE_S` | LIVE window 300 → 600 s | KILLED (radar test) |
| M02 | `_radar`, file filter | transcript files up to 10 × IDLE_S old are opened | SURVIVED — equivalent: cards are still filtered by age; only slower. No finding. |
| M03 | `ACTION_KEYS` | `command` added first (shell line reaches the radar) | KILLED (radar test, `SECRET`) |
| M04 | `PROGRESS` | Integrated 90 → 75 | KILLED (registry test) |
| M05 | `entry()` | Integrated only when no result/review | KILLED (registry test) |
| M06 | `_own_commits` | `--exclude=<branch>` dropped | KILLED (registry test) |
| M07 | `_git_state` | failing git call returns zero changes instead of `error` | **SURVIVED** |
| M08 | `_gate_check` `merged` | `tasks/{wp_id}/` → `tasks/{wp_id}` (prefix: `S1-OLD` matches `S1-OLDER`) | **SURVIVED** |
| M09 | `_roadmap` | node `done` at ≥ 75 % | KILLED (registry test) |
| M10 | `_registry`, stage row | stage Done when **any** wave task is Done | **SURVIVED** |
| M11 | `_task_of` | `dev/<PHASE>` no longer names its phase | KILLED (registry test) |
| M12 | `_radar` | sort puts IDLE before LIVE | KILLED (radar test) |
| M13 | `_lines` | size cut-off 1 MB → 10 bytes | KILLED (radar test) |
| M14 | `_plan` | `unlisted` always empty (dependency dropped silently) | KILLED (recorded-plan test) |
| M15 | `entry()` | Running Live also on Done tasks | **SURVIVED** |
| M16 | `_registry`, folder rows | `REV-WT-*` no longer excluded from a folder's review flag | **SURVIVED** |

Killed 10 of 15 non-equivalent defects. The five survivors that a test should catch are FND-005.

## 4. Findings

Probe output quoted as evidence (scratch test, not in the repository):

```
P1 (review filed as tasks/PH-05/REV-WT-4-R1.md, REWORK_REQUIRED, 1 open Major)
   wave row WT-4-DASHBOARD: records {'result': True, 'review': True}  review_file ''  verdict None  open_blocker_major 0
   GET /api/gates/check?wp_id=PH-05:          review_file REV-WT-4-R1.md  verdict REWORK_REQUIRED
   GET /api/gates/check?wp_id=WT-4-DASHBOARD: review_file ''  verdict None
P2 (review filed as tasks/WT-3/REV-WT-3-R1.md, REWORK_REQUIRED — the form used by the WT-3 review today)
   rows: WT-1-CORE, WT-2-STANDARDS, WT-3, WT-3-UI, WT-4-DASHBOARD
   WT-3-UI: review False, verdict None      WT-3: status Planned, phase PH-05, verdict REWORK_REQUIRED
P3 (review filed as tasks/WT-4-DASHBOARD/REV-WT-4-DASHBOARD-R1.md)
   wave row: In Review  REV-WT-4-DASHBOARD-R1.md  REWORK_REQUIRED  open_blocker_major 1
P4 (hand-made worktree wt-4-r2 on branch task/WT-4-DASHBOARD-R2)
   rows: WT-1-CORE, WT-2-STANDARDS, WT-3-UI, WT-4-DASHBOARD, WT-4-DASHBOARD-R2   (R2 row: phase PH-05, Planned)
P5 (tasks/S9-X/RESULT.md on main, no review anywhere)
   /api/gates/check?wp_id=S9-X: merged True  review_file ''  verdict None  ready False
```

| Finding | Severity | File & line | Description | Evidence | Required fix | Status |
|---|---|---|---|---|---|---|
| FND-001 | Major | `tools/orchestrator/server.py:1344`, `:1295`, `:1326`, `:755`, `:895` | A wave review filed in the stage folder as `tasks/PH-05/REV-WT-<n>-R<N>.md` — the form the registry itself looks for (`:1344`, prefix `REV-{key}-`) — is counted as "a review exists" for the wave row, but its verdict and open Blocker/Major are dropped, because reviews are keyed by folder name (`:755` `task = path.parent.name` = `PH-05`) and the row looks up `latest.get("WT-4-DASHBOARD")` (`:1326`). Worse, the Human Gate check for `PH-05` takes that WT review as the **stage's** latest round, and the WT task's own gate check sees no review at all. ADR-089 §8 makes the gate depend on "the latest review round of the work package"; here it is the wrong package. | Probe P1 | One rule for where a wave review lives, applied the same way in the registry, `reviews()` and `_gate_check` (for example: a `REV-WT-<n>-…` file belongs to the wave task `WT-<n>-…`, wherever it is filed, and never to `PH-05`); a test for each placement the registry accepts | Open |
| FND-002 | Major | `tools/orchestrator/server.py:1361`, `:1233–1238`, `:1343` | A wave review filed as the skill says, `tasks/<ID>/REV-<ID>-R<N>.md`, with the short key as ID (`tasks/WT-3/REV-WT-3-R1.md`, the WT-3 review filed on 2026-12-16) creates a separate task row `WT-3` (phase PH-05) whose status is **Planned** although it holds a REWORK_REQUIRED review — `:1361` drops every `REV-WT-*` file from a folder's review flag — while the real wave row `WT-3-UI` shows no review (only the folder named with the full ID is popped, `:1343`). The owner sees two rows and the wrong state for a live review. | Probe P2; shared note of the WT-3 reviewer | Attach `tasks/WT-<n>/` (short key) to its wave task, or refuse/flag it visibly; never show a folder with a review as Planned; test it | Open |
| FND-003 | Minor | `tools/orchestrator/index.html:1003`; `tools/orchestrator/server.py:895` | The gate panel shows a green "✔ Closed — already merged" for any task whose records are on `main`, also when no review of it exists at all (`merged` ignores reviews). Under DR-061 a merge without an independent review — WT-4's own history, PRs #76 and #77 have 0 reviews — would read as closed. | Probe P5 (`merged True`, `review_file ''`) | When merged with no accepting latest review, say so ("merged without an independent review on record") instead of a green tick | Open |
| FND-004 | Minor | `tools/orchestrator/server.py:1377–1379` (with `_task_of`, `_phase` `:1238`) | A round-2 branch (`task/WT-4-DASHBOARD-R2`) in a worktree not named `wt-4` becomes an extra task row `WT-4-DASHBOARD-R2` (phase PH-05, Planned) instead of counting towards `WT-4-DASHBOARD`; it also lowers the PH-05 stage percentage. | Probe P4 | Map `-R<n>` round branches to their task (or document the naming rule and show the row as a round of WT-4) | Open |
| FND-005 | Minor | `tests/contracts/test_orchestrator.py` (WT-4 tests); `server.py:1113`, `:895`, `:1365–1372`, `:1327`, `:1361` | Five planted defects survive the WT-4 tests: M07 (a failing git call shown as zero changes — the result report §1 row 4 claims this cannot happen, but only "folder missing" is tested), M08 (`merged` prefix match without the slash), M10 (stage Done when any wave task is Done), M15 (Running Live on a Done task), M16 (the `REV-WT-*` exclusion, see FND-002). | §3 | Add a test that kills each of M07, M08, M10, M15, M16 | Open |
| FND-006 | Minor | commits `62cf946`, `3f58996`, `76b0d40`; PRs #76, #77 | Process: the three code commits were made without a completed full-suite run (DR-087; author's D-6, D-8 confirmed), and both PRs were merged into `dev/PH-05` before any independent review (stage plan §3: "Each merge: independent review"; `gh pr view`: 0 reviews). Mitigated: CI ran the full suite green on both PRs, the owner accepted CI as the full-suite run (`6831034`), and this report is the owed review. | `gh pr view 76/77`; `tasks/HANDOFF.md` at `6831034` | None in code. Register the owner's DR-087 amendment (ADR-091, pending) so the record matches the practice | Open |
| FND-007 | Minor | `tasks/PH-05/WT-4-RESULT.md` §2 (D-8, D-9) | Two claims need correcting. **D-8** ("no full-suite result for this branch") is overtaken: CI ran the full suite green on PR #76 and PR #77. **D-9** says `status.py` "names an item it does not list"; `OD-06` is listed — as a decision, `tools/dashboard/status.py:326` (APPROVED / DONE, DR-062) — it only has no row in the item graph that `S2-REL` (`:392`) depends from. **D-11** is consistent with the WT-3 reviewer's independent observation (not re-run here). **D-12** confirmed: `status.py:36` still records S5 as "Hardening and migration", `NOT_STARTED`. | `gh pr view`; `status.py:36`, `:326`, `:392` | Amend the result report (records only) | Open |
| FND-008 | Minor | `tools/orchestrator/server.py` `WAVE` `:1201–1210`, `_phase` `:1238` | The wave tasks are hard-coded under `WT-<n>-<TOPIC>` IDs. ADR-089 §2 and the stage plan header say PH-05 work packages are `WP-05-<NNN>-<TOPIC>` and reviews `REV-WP-05-…-R<N>`; a `REV-WT-…` name does not match the §2 review pattern. Not WT-4's invention (the stage plan names the worktrees so), but the dashboard now bakes it in. | ADR-089 §2 table; `STAGE_PLAN.md` line 4 | Owner decision (Decision 2) | Open |

Observations (no finding): all new endpoints are GET and read-only; the new markup goes only through `html\`…\`` and
`setHTML` (test `test_page_writes_markup_only_through_the_escaping_template_tag` passes); the radar never shows a
shell command line (test asserts `SECRET` absent). `/api/plan` runs `tools/dashboard/status.py` of the main checkout
with the server's interpreter on a GET (cached by mtime and size): it executes whatever version of that file is
checked out there. Acceptable for a loopback-only local tool; worth knowing.

## 5. Gate verdict

Gate status: REWORK_REQUIRED

Open: 0 Blocker, 2 Major (FND-001, FND-002), 6 Minor. Both Majors are one root cause: the orchestrator has no single
rule for where a wave task's review lives, so the Human Gate check can read a worktree review as the stage's latest
round, and a live review shows as "Planned".

## 6. Decisions the reviewer believes need the owner

1. **Where a wave review is filed** (blocks FND-001 / FND-002). Options: (a, recommended) `tasks/<full wave ID>/REV-<full wave ID>-R<N>.md`, e.g. `tasks/WT-4-DASHBOARD/` — works with the code as it is (probe P3); the WT-3 review would move from `tasks/WT-3/`; (b) `tasks/PH-05/REV-WT-<n>-R<N>.md` beside the result reports — needs the code fix of FND-001; (c) `tasks/WT-<n>/` short key — needs the fix of FND-002. Impact: until one is chosen and coded, the gate check and the task list can show the wrong state.
2. **IDs of the wave** (FND-008). Options: (a, recommended) assign `WP-05-NNN-<TOPIC>` IDs to WT-1…WT-4 and keep `WT-n` as worktree names only, per ADR-089 §2; (b) record an exception for this wave in ADR-091. Impact: review file names and gate lookups.
3. **Opus vs Fable order** (independence check). ADR-089 §5 does not rank them; the code ranks them equal. If Fable is meant to rank above Opus, this Opus review of Fable work does not satisfy "reviewer tier ≥ author tier" and must be repeated on Fable.
