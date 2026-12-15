# Review — PH-05-GOV — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring; 2026-12-15 |
| Reviewed branch / commit | `task/PH-05-GOV` at `461d24a` (one commit on `main` = `e6097da`); reviewed in a detached worktree `/tmp/rev-PH-05-GOV`, planted defects in separate `git archive` copies `/tmp/plant-<n>` |
| Brief | **There is no `tasks/PH-05-GOV/TASK_BRIEF.md`.** By the lead's instruction the brief for this task is **ADR-089** (`docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md`, added by this change). The change was reviewed against what ADR-089 says this task delivers (§2, §2a, §5, §8 and the register rule of §2). |
| Inputs read | The change set (`git diff --stat main...task/PH-05-GOV`, `git diff main...task/PH-05-GOV`) and every changed file in full: ADR-089, `docs/adr/README.md`, `register_data.py` (diff + ADR table), `build_registers.py` (diff), `csv/ADR.csv` (diff), `T_governance.md` (diff), `PEEP_Registers.xlsx` (rebuilt and compared cell by cell), both skills, `tools/orchestrator/server.py`, `tools/orchestrator/index.html`, `tests/contracts/test_orchestrator.py`, `tests/contracts/test_registers_in_sync.py`; `tasks/HANDOFF.md` only after the runs and probes below were written down. Touched files: `CLAUDE.md`, `tasks/README.md`, `tasks/templates/REVIEW_TEMPLATE.md`, `.claude/agents/task-reviewer.md` (role); `.claude/agents/builder.md` (the skill `peep-vmodel-author` says it adds to it; commit rule only); `migrations/versions/0025_*.py` and `migrations/env.py` (the skill's migration invariant); `tools/dashboard/status.py` (run once, consumer of the registers); `tools/ci/run_tests.sh` (the suite). The 64 legacy `tasks/*/REVIEW_claude_*_r*.md` files of `main` were **not read**: they were only fed to the orchestrator's own parser (`_parse_review`), because parsing them is what the changed code does (probe P5); only counts and file names are quoted. |
| Outcome | **REWORK_REQUIRED** (3 MAJOR open) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | full suite once: `PEEP_TEST_DSN=…:5591 PEEP_REQUIRE_DB=1 PYTHONDONTWRITEBYTECODE=1 nohup bash tools/ci/run_tests.sh auto -p no:cacheprovider` (2 workers) | parallel part: `3729 passed, 267 skipped in 3586.57s (0:59:46)`; serial part: `3 passed, 3996 deselected in 7.22s` — green |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `PYTHONPATH=src python3 -m peep.api.openapi --check` | `openapi: up to date` (rc 0) |
| 4 | register IDs: duplicates (every list in `register_data`, by first column) | `ADR 88 dups []`, `OPEN 142 dups []`, `RECON 118 dups []`, `ASSUMPTIONS 14 dups []`, `INTERFACES 25 dups []`, `MODEL_VAL 13 dups []`, `MODULES 19 dups []`, `QUALITY 7 dups []`, `RISKS 17 dups []`, `RTM 22 dups []`, `VERIF 12 dups []` |
| 5 | migration chain, one head | no file under `migrations/` changed (`git diff --stat main...HEAD -- migrations` empty); heads: `['0025']` |
| 6 | register rebuild and compare: `python3 registers/build_registers.py` in a clean `git archive` copy of `docs/architecture` | `recon 118 adr 88 decisions 33 issues 109`; `diff -rq` against the branch: only `PEEP_Registers.xlsx differ`; cell-by-cell compare with openpyxl: same 13 sheets, `sheets differing 0`, last ADR rows `['DR-087', 'DR-088', 'ADR-089']`; the only byte difference is `docProps/core.xml` (created/modified time stamps). `T_governance.md`, `Y_appendix_A.md` and every CSV identical. `register_data.py`, `ADR.csv`, `T_governance.md` and the xlsx are consistent. |
| 7 | `tools/dashboard/status.py /tmp/dash` (registers consumer) | `rc=0`, 7 JSON files written |
| 8 | `ruff check .` (the command the new skill `peep-vmodel-author` §5 tells authors to run) | `Found 49 errors.` — all in pre-existing files (`worksheets/peep_methods.py` 18, `docs/architecture/diagrams/plots.py` 8, `docs/architecture/registers/build_registers.py` 7, `tasks/S3-entry/dashboard_patch_draft.py` 5, …) → PR-PH-05-GOV-008 |
| 9 | the real server: `python3 tools/orchestrator/server.py`, then `curl` | `Uvicorn running on http://127.0.0.1:8090`; `127.0.0.1 GET / -> 200`; `Host: evil.example:8090` → `{"detail":"host not allowed"}`; the machine's own address `192.0.2.2:8090 -> connection refused (exit 7)` — binds only to 127.0.0.1 |

## Known bug types (from the brief)

ADR-089 lists no known bug types. The one rule it says a shared test checks is the decision number space (§2: "an ADR
never reuses a DR number (checked by `tests/contracts/test_registers_in_sync.py`)"; the test's own docstring: "an
ADR-nnn never reuses the number of a DR-nnn (or of another ADR)"). It was treated as the known bug type.

| KB | Shared test | Result on the branch | Planted defect of this type (register regenerated with `build_registers.py`, so only the number defect remains) | Shared test caught it? |
|---|---|---|---|---|
| Decision number reused | `test_registers_in_sync.py::test_adr_and_dr_share_one_number_space` | passes | 19b: row `DR-001` relabelled `ADR-002` (DR-002 exists) | **yes** — `AssertionError: [2]` / `assert 88 == 87` |
| (same) | (same) | — | 17b: row `DR-001` relabelled `DR-002` (the exact ID twice) | **no** — `125 passed`; Part T then lists the row DR-002 twice (`grep -c` → `2`) |
| (same) | (same) | — | 18b: row `DR-001` relabelled `ADR-089` (the exact ADR ID twice) | **no** — `125 passed` |
| (same) | — | — | 20b: 19b with the number-space assertion removed | no other test catches it — `125 passed` |

Without a regenerated Part T, plants 17–19 are killed only by `test_generated_markdown_matches_register_data[T_governance.md]`
(the generated file is stale), not by the number-space test; an author who regenerates (as the skill tells them to)
removes that net. → PR-PH-05-GOV-003 (MAJOR: the shared test misses its own bug type).

## Probes (P1…P8, `tasks/README.md`)

All through the real public path: the FastAPI app over HTTP (`TestClient`, `base_url=http://127.0.0.1:8090`) on a fresh
git repository and worktree root, and the page `index.html` executed in jsdom 24 against the API's real JSON. Inputs differ
from the author's tests.

| Probe type | What was tried | Real output | Defect? |
|---|---|---|---|
| P1 Missing input | Gate APPROVE for a work package whose only review says `Outcome: INCONCLUSIVE (full suite did not run)` and has no findings table | `201 {"wp_id":"S9-Y","decision":"APPROVE","signer":"Parvez",…,"mode":""…}` | yes → 004 |
| P1 Missing input | Mode B worktree `t3` (author `Ann`); APPROVE signed by `Ann` **without** the `worktree` field | `201 {"wp_id":"WP-05-001-RBAC","decision":"APPROVE","signer":"Ann","worktree":"","review_file":"REV-WP-05-001-RBAC-R1.md",…,"mode":""` (with `"worktree":"t3"`: `409 {"detail":"Mode B: the author cannot sign the gate (I3)"}`) | yes → 002 |
| P2 Invalid | `name "../../etc"` on `/api/sessions`; `base "-h"`; `wp_id "<img src=x>"`; `estimate_min -1`; `model_tier "haiku"`; DELETE `/api/worktrees/..%2F..%2Frepo` | `400 name: a-z, 0-9 and '-'…`; `400 base: not a safe git ref name`; `400 wp_id: …`; `422`; `400 model_tier: one of ['fable', 'opus', 'sonnet']`; `404` | no |
| P2 Invalid | Review whose finding table has severity in column 3 (`| PR-S9-X-001 | src/a.py | CRITICAL | wrong | NEW |`) and `Outcome: REWORK_REQUIRED` | parsed `"gate": "REWORK_REQUIRED", "open_blocker_major": 0`; APPROVE → `201` | yes → 004 |
| P3 Change after the fact | Review R2 (open Blocker) added after R1 (only a Minor); APPROVE naming `review_file: R1` | `201 {…"signer":"Parvez","worktree":"t3","review_file":"REV-WP-05-001-RBAC-R1.md",…"mode":"AUTOMOTIVE_ISO26262_ASPICE"` (without `review_file`: `409 REV-WP-05-001-RBAC-R2.md has open Blocker/Major findings`) | yes → 002 |
| P3 Change after the fact | Transcript appended after a first read (cache keyed on mtime and size): one Fable message added to a worktree planned `fable` but worked on Opus | before: `tiers ['opus'] planned fable tier_mismatch True`; after: `tiers ['fable', 'opus'] mismatch False active_min 15.0` — refresh works, but one message of the planned tier hides the mismatch | yes → 006 |
| P4 Freeze and replay | Not applicable as stated (no frozen data, lockfile or replay is touched). Nearest analogue: hand-edit the "append-only" gate log | a hand-written `APPROVE … "mode":"AUTOMOTIVE_ISO26262_ASPICE"` line is served by `/api/gates` as a real sign-off | observation → 012 |
| P5 Old data | The orchestrator's parser over the 64 legacy `REVIEW_claude_*_r*.md` files of `main` | `files with 0 parsed findings: 10`; `REWORK_REQUIRED/INCONCLUSIVE/HUMAN_DECISION_REQUIRED but 0 open Blocker/Major parsed: 0`; `no verdict found: 3`; `'| Outcome |' row differs from the parsed verdict: 2` — `('REVIEW_claude_OPSCIF_r1.md', 'ACCEPT_WITH_FIXES', None)`, `('REVIEW_claude_S4ST_r1.md', 'REJECT', 'REWORK_REQUIRED')` | observation → 010 |
| P6 Boundaries | Foreign Host; `Origin: null` + header; `Origin: https://127.0.0.1:8090`; CORS preflight from `http://evil.example` | `403 host not allowed`; `403 origin not allowed` (×3) | no |
| P6 Boundaries / XSS | A review file in a worktree branch named `REVIEW_claude_<img src=x onerror=alert(document.domain)>_r9.md` in the folder of a linked work package; page run in jsdom with the API's JSON | `/api/reviews` returns the name raw; jsdom: `injected <img> elements in the worktree lanes: [ '<img src="x" onerror="alert(document.domain)">' ]`, `alert() calls: [ 'undefined' ]` — the handler ran | yes → 001 |
| P6 Boundaries / command | A worktree folder made by hand under the root: `git worktree add <root>/wt-$(Start-Process calc)` | `/api/worktrees` launch command: `cd "/tmp/…/wts/wt-$(Start-Process calc)"; claude --model claude-opus-5-5` — PowerShell expands `$( )` inside double quotes when pasted | yes → 007 |
| P7 Hand re-derivation | Events at 10:00:00, 10:00:30, 10:04:30, 10:44:30 → by hand active = 30 + 240 + min(2400, 600) = 870 s = 14.5 min; wall = 44.5 min | `t2 active_min (hand: 14.5), wall_min (hand: 44.5): 14.5 44.5` | no |
| P8 Cross-feature seam | Sibling worktrees `wt-t2` and `wt-t20` (prefix of each other) with sessions in each; registers → generator → CSV/Part T/xlsx → dashboard generator | `wt-t20` tokens `{'sonnet': … 50}`, `wt-t2` `{'opus': … 4}` (no leak); registers consistent (run 6), `status.py` rc 0 (run 7) | no |

## Planted defects (reviewer's own, at least 10)

Each defect alone in a fresh `git archive HEAD` copy; tests run: `tests/contracts/test_orchestrator.py` and
`tests/contracts/test_registers_in_sync.py` (`PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`, `-x`).

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| 1 | `server.py` Host check → `if False:` | both files | KILLED | `test_guards_refuse_foreign_host_missing_header_and_cross_origin` |
| 2 | `server.py` Origin check → `if False:` | both | KILLED | `test_guards_refuse_foreign_host_missing_header_and_cross_origin` |
| 3 | `server.py` `uvicorn.run(app, host="0.0.0.0", …)` (listens on every interface) | both | **SURVIVED** (`125 passed`) | — |
| 4 | `server.py` `_wt_path` containment check → `if False:` | both | SURVIVED (`NAME_RE` still guards; defence in depth only) | — |
| 5 | `server.py` `git worktree remove --force` | both | KILLED | `test_create_never_force_removes_and_keeps_the_branch` |
| 6 | `server.py` usage key `mid = str(len(part["usage"]))` (no de-duplication) | both | KILLED | `test_transcript_usage_counts_only_events_inside_the_worktree` |
| 7 | `server.py` `_inside`: `return c.startswith(root)` (`wt-t2` would claim `wt-t20`) | both | **SURVIVED** | — |
| 8 | `server.py` `"CRITICAL": "Minor"` (ADR-089 §3 says Blocker) | both | **SURVIVED** | — |
| 9 | `server.py` gate `if latest["open_blocker_major"]:` → `if False:` | both | KILLED | `test_gate_refuses_approve_with_open_major_and_author_signing_in_mode_b` |
| 10 | `server.py` I3 check keyed on `"GENERAL_PE"` instead of Mode B | both | KILLED | `test_gate_refuses_approve_with_open_major_and_author_signing_in_mode_b` |
| 11 | `server.py` `open_bm` counts Blockers only | both | KILLED | `test_review_parser_reads_closure_in_any_column_and_bold_verdicts` |
| 12 | `server.py` reviews sorted by `-_round` (oldest treated as latest) | both | KILLED | `test_gate_refuses_approve_with_open_major_and_author_signing_in_mode_b` |
| 13 | `server.py` `active = sum(b - a …)` (idle gaps counted) | both | **SURVIVED** | — |
| 14 | `server.py` `STILL_OPEN` read as Closed | both | KILLED | `test_review_parser_reads_closure_in_any_column_and_bold_verdicts` |
| 15 | `index.html` lane shows `${w.branch}` without `esc()` | both | **SURVIVED** | — |
| 16 | `index.html` `esc()` no longer escapes `<` and `>` | both | **SURVIVED** | — |
| 17b | `register_data.py` `DR-001` → `DR-002` (exact duplicate), registers regenerated | both | **SURVIVED** | — |
| 18b | `register_data.py` `DR-001` → `ADR-089` (exact duplicate), registers regenerated | both | **SURVIVED** | — |
| 19b | `register_data.py` `DR-001` → `ADR-002` (number of DR-002), registers regenerated | both | KILLED | `test_adr_and_dr_share_one_number_space` |
| 20b | 19b plus the number-space assertion → `pass` | both | SURVIVED (expected: shows no second net) | — |

Totals: plants 1, 2, 5, 6, 9, 10, 11, 12, 14, 19b = **10 KILLED**; 3, 4, 7, 8, 13, 15, 16, 17b, 18b =
**9 SURVIVED**; 20b = control (survives by design). Plants 17–19 without regeneration (first table rows of the KB section) are not counted. Surviving plants that a test should catch: 3, 7, 8, 13, 15, 16 (→ 001, 005), 17b, 18b (→ 003); 4 is defence in depth behind `NAME_RE` and needs no test.

## Author's pre-hand-over check re-run

The author left no result report and no pre-hand-over table (no `tasks/PH-05-GOV/RESULT_r1.md`; see 009). The
author's claims are in the commit message and the new `tasks/HANDOFF.md` §"0-now". Three of them were re-run:

| Author claim (HANDOFF §0-now / commit message) | Re-run result | Reproduces? |
|---|---|---|
| "ruff (CI scope) and `openapi --check` clean" | `All checks passed!`; `openapi: up to date` (runs 2, 3) | yes |
| "re-run on a clean cache `tests/contracts tests/golden` 926 passed" | clean `git archive` copy: `916 passed, 10 skipped in 88.83s` — the 10 are `tests/contracts/_history.py:17: not a git checkout`; the files that use `_history` run in the git worktree: `407 passed in 52.80s` (no skip). 916 + 10 = 926 | yes |
| "Full suite … 3727 passed, 267 skipped, 2 failed + serial 3 passed; the 2 failures were register tests reading a stale bytecode cache of a planted defect" | reviewer's full suite with `PYTHONDONTWRITEBYTECODE=1`: `3729 passed, 267 skipped` + serial `3 passed`, no failure | yes — 3727 + 2 = 3729, the same tests now all pass on a cache-free run, which supports the stale-bytecode explanation |
| "Next free IDs: decision 090 (ADR-090), OI-208, RC-204" (extra check) | `max OI 207 max RC 203 max DR/ADR 89` | yes |


## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-GOV-001 | MAJOR | `tools/orchestrator/index.html` lines 588–589 (`drawLanes`, review chip) | Repository data reach `innerHTML` unescaped: the review chip writes `${lat.file.replace(/\.md$/, "")}` without `esc()`. Review file names come from any branch checked out in any `wt-*` worktree (`_review_files` globs `tasks/*/REVIEW_claude_*_r*.md` in each). A file name such as `REVIEW_claude_<img src=x onerror=…>_r9.md` (legal on Linux, macOS and in git trees) runs script in the orchestrator's own origin, where it can send the custom header and POST `/api/gates` (record an APPROVE), `/api/worktrees` or DELETE — every guard of `local_only` is bypassed because the request is same-origin. No test checks escaping: plants 15 (`${w.branch}` unescaped) and 16 (`esc()` without `<`/`>`) survived. | P6 XSS probe: `/api/reviews` returns `'REVIEW_claude_<img src=x onerror=alert(document.domain)>_r9.md'`; jsdom: `injected <img> elements in the worktree lanes: [ '<img src="x" onerror="alert(document.domain)">' ]`, `alert() calls: [ 'undefined' ]` | Wrap both occurrences in `esc()`; sweep every `${…}` in template literals that is not a number or a fixed string (the reviewer found no second unescaped repository value, but `TIER_NAME[rec] || rec` and `TIER_NAME[t] || t` also print stored metadata raw); add a test that renders the page with hostile names (jsdom or a server-side check that every interpolation goes through `esc`), and consider a `Content-Security-Policy` header without `unsafe-inline` handlers | — | NEW |
| PR-PH-05-GOV-002 | MAJOR | `tools/orchestrator/server.py` `sign_gate` lines 633–644 | The Human Gate check can be steered by the caller. (a) `review_file` selects **which** review counts, so an APPROVE is recorded against an older clean round while the latest round has an open Blocker. (b) The Mode B I3 rule (author ≠ signer) is looked up only through the optional `worktree` field; omitted, `mode` is `""` and the author signs his own Mode B work. The page text promises otherwise ("The gate opens only when the latest review has no open Blocker or Major finding and, in Mode B, the person signing is not the author"), and ADR-089 §2 makes PASS depend on 0 Blocker / 0 Major. The log then records `"mode": ""`, so the approval later looks like Mode A. | P3: `review_file: R1` while R2 has an open Blocker → `201 … "review_file":"REV-WP-05-001-RBAC-R1.md" … "mode":"AUTOMOTIVE_ISO26262_ASPICE"`; P1: author `Ann` without `worktree` → `201 … "signer":"Ann","worktree":"" … "mode":""` (with `worktree` → `409 Mode B: the author cannot sign the gate (I3)`) | Always judge the **latest** review of the work package (accept `review_file` only if it is the latest, else 409); derive the worktree and mode from the work package ID (`meta.wp_id`) instead of a free field, and refuse an APPROVE whose mode cannot be determined when any worktree of that work package is Mode B; add both cases to `test_gate_refuses_approve_…` | — | NEW |
| PR-PH-05-GOV-003 | MAJOR | `tests/contracts/test_registers_in_sync.py` `test_adr_and_dr_share_one_number_space` and `_rows` | The shared test of the one rule ADR-089 says is checked by a test does not catch an exact repeated ID: `_rows()` builds a dict keyed by ID, so a second `DR-002` or a second `ADR-089` row collapses before counting. The docstring says "never reuses the number of a DR-nnn (or of another ADR)". After regeneration (which the new skill tells authors to do) no other test catches it either; Part T then lists the ID twice. | KB table: 17b `DR-001`→`DR-002`, regenerated: `125 passed`, `grep -c "^\| DR-002 \|"` → `2`; 18b `DR-001`→`ADR-089`: `125 passed`; 19b `DR-001`→`ADR-002`: KILLED (`assert 88 == 87`) | Count over the raw list: `ids = [r[0] for r in register_data.ADR]`, assert `len(ids) == len(set(ids))` and numbers unique; optionally the same for every register list (OI, RC, …), since `_rows` hides duplicates for every table | — | NEW |
| PR-PH-05-GOV-004 | MINOR | `server.py` `sign_gate` and `index.html` `gateState` ("Reviewer verdict … for information") | The gate opens on "0 open Blocker/Major **parsed**" alone; the reviewer's verdict is ignored. A review that says `REWORK_REQUIRED` or `INCONCLUSIVE` but whose finding rows the parser does not read (another column order, no table, a suite that did not run) is approvable. `tasks/README.md` keeps the loop going "until ACCEPT". None of the 64 legacy files hits this today (P5), so it is a latent defect. | P1: `Outcome: INCONCLUSIVE …` → `201`; P2: `REWORK_REQUIRED` with severity in column 3 → parsed `open_blocker_major: 0`, APPROVE `201` | Block APPROVE unless the parsed verdict is `PASS`, `ACCEPT` or `ACCEPT_WITH_OBSERVATIONS` (or require an explicit override note); add a test | — | NEW |
| PR-PH-05-GOV-005 | MINOR | `tests/contracts/test_orchestrator.py` | Planted defects in changed code that a test should catch survived: 3 (server binds `0.0.0.0` — the safety property ADR-089 §8 names, "127.0.0.1:8090"), 7 (`_inside` without the `/`, so `wt-t2` would take `wt-t20`'s sessions), 8 (legacy `CRITICAL` mapped to Minor against ADR-089 §3 Q-3), 13 (idle gaps counted as active time). | Plant table: `125 passed` for each | One assertion each: the `uvicorn.run` host (e.g. read it from a module constant `HOST = "127.0.0.1"` and assert it), a sibling-prefix worktree pair, a `CRITICAL` row, a timeline with a gap longer than `IDLE_CUT_S` | — | NEW |
| PR-PH-05-GOV-006 | MINOR | `server.py` `benchmarks` (`tier_mismatch`) | ADR-089 §5: "the orchestrator reads the actual model from the session transcripts, so a mismatch is visible". `tier_mismatch` is `planned not in used_tiers`, so one message of the planned tier hides a session that ran almost entirely on another (lower) tier; nor is "reviewer tier never below author tier" shown anywhere. | P3: planned `fable`, three Opus messages → `tier_mismatch True`; one Fable message appended → `tiers ['fable', 'opus'] mismatch False` | Flag any used tier below the planned one (order opus/fable above sonnet/haiku as §5 defines), or show the share of output tokens per tier against the plan | — | NEW |
| PR-PH-05-GOV-007 | MINOR | `server.py` `_list_worktrees` / `_launch`; `index.html` launch and check buttons | Every other path validates names with `NAME_RE`, but the worktree list takes any `wt-*` folder registered in git and builds a PowerShell command `cd "<path>"; claude …` from it. In PowerShell, `$( )` inside double quotes is executed, so a hand-made worktree folder name runs code when the owner pastes the copied command. Needs someone who can create a worktree under the owner's root, hence MINOR. | P6: `launch cmd of foreign worktree: ['cd "/tmp/…/wts/wt-$(Start-Process calc)"; claude --model claude-opus-5-5']` | Skip (or list as "foreign, no actions") worktrees whose name fails `NAME_RE`; quote paths with single quotes for PowerShell | — | NEW |
| PR-PH-05-GOV-008 | MINOR | `.claude/skills/peep-vmodel-author/SKILL.md` §2 and §5; `.claude/skills/peep-i3-reviewer/SKILL.md` §2 | Instructions that do not match the repository: (a) both skills tell the author/reviewer to run `ruff check .`, which fails on `main` today (49 errors in `worksheets/`, `docs/architecture/`, `tasks/`) while CI and CLAUDE.md use `ruff check src tests migrations tools`; (b) "Migrations: forward-only, linear files `migrations/sql/NNNN_<topic>.sql`" omits the Alembic wrapper `migrations/versions/NNNN_*.py` (`revision`/`down_revision`) that every migration needs to run (`0025_s3st_approval_time.py`); (c) the author skill says "Nothing is committed … without his explicit approval", while `builder.md` and `tasks/README.md` step 3 have the builder commit on the task branch (owner question 4). | Run 8: `Found 49 errors.`; `ls migrations/versions` → `0023_envelope_generation.py 0024_s3_selection.py 0025_s3st_approval_time.py` | Use the CI ruff scope; name the wrapper file and the `down_revision` chain; align the commit rule with the owner's answer | — | NEW |
| PR-PH-05-GOV-009 | MINOR | `tasks/PH-05-GOV/` (missing) | The S4+ process (`tasks/README.md` §"Process from S4") expects a brief, a `DECISIONS.md` with the owner's answers, and a `RESULT_rN.md` with the self-check, probes and planted-bug table. None exists; the approval of ADR-089 rests on the ADR's own quotation of the owner ("Approved … With all decisions approved", 19:51 IST). The change touches code (`tools/`, `tests/`), so DR-087 requires a green full suite before the commit; the author's own run had 2 failures and only the contracts/golden part was re-run (the reviewer's full run, run 1, is green, so the code is not at fault; the record is). | `ls tasks/PH-05-GOV` → no such directory on the branch; commit message: "3727 passed, 267 skipped, 2 failed; … re-run on a clean cache, tests/contracts + tests/golden: 926 passed" | Add `tasks/PH-05-GOV/DECISIONS.md` (owner's answers Q-1…Q-5 with time) and a `RESULT_r1.md` with the pre-hand-over checks, or have the owner state that governance tasks may use the ADR as brief and HANDOFF as report (owner question 1) | — | NEW |
| PR-PH-05-GOV-010 | OBSERVATION | `index.html` lines 435, 490; `server.py` `_parse_review` verdict search | (a) The page states Mode B independence is "checked in the database"; that check is a PH-05 work package (ADR-089 §8) and does not exist yet — the page describes the target, not the current state. (b) The verdict is the first match of any verdict word anywhere in the file; P5 found two legacy files where it differs from the `| Outcome |` row (`OPSCIF_r1 ACCEPT_WITH_FIXES → None`, `S4ST_r1 REJECT → REWORK_REQUIRED`). Information only today (the gate does not use it; see 004). | P5 output | (a) Add "(from PH-05)" to the two texts; (b) read the `| Outcome |` row or `Gate status:` line first | — | NEW |
| PR-PH-05-GOV-011 | OBSERVATION | `tests/contracts/test_registers_in_sync.py` | `PEEP_Registers.xlsx` is not compared by any test (only Part T, Appendix A and the CSVs). The reviewer's rebuild matched it cell for cell (run 6), so nothing is wrong now. Pre-existing gap. | Run 6: `sheets differing 0`; only `docProps/core.xml` time stamps differ | Optionally compare cell values of the regenerated workbook | — | NEW |
| PR-PH-05-GOV-012 | OBSERVATION | `server.py` `/api/gates`, `gates.jsonl` | The sign-off log is "append-only" by convention only: a hand-written line is shown as a real Mode B APPROVE. Acceptable for a local convenience log, as long as nobody treats it as audit evidence (ADR-089 §4 puts the real Mode B approval record in the database). | P4: `[{'wp_id': 'WP-05-001-X', 'decision': 'APPROVE', 'signer': 'Parvez', 'mode': 'AUTOMOTIVE_ISO26262_ASPICE', 'signed_at': '2026-12-01T00:00:00+00:00'}]` | State in the page and ADR §8 that the log is not audit evidence; optionally chain each line's hash | — | NEW |


## Acceptance-criteria check (what ADR-089 says this task delivers)

| What ADR-089 says this task delivers | Status | Note |
|---|---|---|
| §2 ID taxonomy and §2a V-model labels recorded | MET | ADR text; register row; page uses `V-REQ`…`V-SYS`, no `PH-01-REQ` (test) |
| §2 "an ADR never reuses a DR number (checked by `test_registers_in_sync.py`)" | PARTIAL | number collision across DR/ADR caught; exact repeated ID not caught (003) |
| §2 ADR file `ADR-<NNN>-<SLUG>.md` repeats status and closure gate | MET | `test_adr_file_status_and_gate_match_the_register[ADR-089-NAMING-AND-DUAL-MODE]` passes; slug enforced |
| Register row `ADR-089`, Part T, CSV, xlsx regenerated and consistent | MET | run 6 |
| §3 `LEGACY_MAP`, §4 `compliance_profile` migration, Mode B DB rules | NOT IN SCOPE | ADR-089 §3 and §8 place them in PH-05 work packages; correctly not built |
| §5 model routing; "a mismatch is visible" in the orchestrator | PARTIAL | tier recorded per worktree; mismatch hidden by one message of the planned tier (006) |
| §5 skill `peep-i3-reviewer` (fresh session, tier rule) | MET with notes | 008 |
| §8 skill `peep-vmodel-author` | MET with notes | 008 |
| §8 orchestrator on 127.0.0.1:8090: worktrees, transcript metrics, review findings, Human Gate sign-offs; "never signs in to anything and never approves" | PARTIAL | binds 127.0.0.1 only (run 9), Host/Origin/header guards hold (P6), no shell, no path traversal found; XSS (001) and steerable gate (002). Built **beyond** §8: it also **creates and removes git worktrees and creates branches** (§8 says it "shows" worktrees; the register row says "passive") — owner question 2 |
| `tests/contracts/test_orchestrator.py` | PARTIAL | 9 of 16 orchestrator plants (1–16) killed; 001, 005 |


## Validation-claims check

- The commit message and HANDOFF claim a full-suite run with **2 failures**, explained as a stale bytecode cache, and a
  re-run of `tests/contracts tests/golden` only. The explanation is plausible (a same-size one-character edit of
  `register_data.py` inside the same second reuses its `.pyc`), and the reviewer's own runs used
  `PYTHONDONTWRITEBYTECODE=1`; the reviewer's full suite is green (run 1: 3729 passed, 267 skipped; serial 3 passed). The author did not show a green full suite on
  the committed tree as DR-087 requires (009).
- "APPROVED (owner, 2026-12-15 19:51 IST …)": the reviewer has no record of the owner's message other than the ADR's
  quotation; nothing in the repository (no `DECISIONS.md`) carries it (009, owner question 1).
- No conformance claim is made for ISO 26262 or Automotive SPICE content: ADR-089 and the skills say clause and process
  identifiers come from the licensed texts when the packages are authored. The only standard identifiers in the change are
  the ASIL letters and the ASPICE group names SYS/HWE/SWE, which are general names, not clause values.


## Items the reviewer could not verify

- The owner's approval of ADR-089 at 19:51 IST and the answers Q-1…Q-5 (no record outside the ADR text).
- Windows behaviour (the defaults `C:\PEEP\…`, PowerShell commands, `_norm` lower-casing paths): reviewed on Linux only.
- Real Claude Code transcript format: the parser was tested with synthetic records shaped like the author's test data; no
  real `~/.claude/projects` transcript was used.
- The page's layout and charts in a real browser (jsdom executes the script but does not lay out the page).


## Decisions the reviewer believes need the owner

Ready for a question card. "Orchestrator" = the small local web page and server in `tools/orchestrator/` that
shows the task folders, token use and review findings and lets you record a release sign-off.

1. **How should this task's approval be recorded?** ADR-089 says you approved it at 19:51 IST, but the repository has
   no brief, no decisions file and no result report for this task — the usual records for every task since S4.
   - (a, recommended) Author adds `tasks/PH-05-GOV/DECISIONS.md` with your answers Q-1…Q-5 and the time, and a short
     `RESULT_r1.md` with the checks run. Impact: small records-only commit; the audit trail matches every other task.
   - (b) You accept that a governance decision (an ADR) may be its own brief and the handoff its own report. Impact: no
     extra work; future reviewers must be told this each time.
2. **May the orchestrator create and remove task folders (git worktrees) and branches, or only show them?** ADR-089
   §8 says it "shows" worktrees and the register calls it "passive"; the built tool also creates worktrees and new
   branches and removes worktrees (never with force, never deleting a branch).
   - (a, recommended) Keep it as built and add one sentence to ADR-089 §8 saying so. Impact: the convenient buttons stay;
     the record matches the tool.
   - (b) Make it read-only and show the git commands to copy instead. Impact: safer, a little more typing for you.
3. **How strict should the release sign-off button be?** Today a sign-off can be recorded against an older review
   round, a Mode B sign-off by the author slips through when no task folder is linked, and a review that says
   "rework required" can still be approved if its finding table is not readable (findings 002 and 004).
   - (a, recommended) Strict: always judge the latest review, refuse when the reviewer's verdict is not ACCEPT/PASS,
     and refuse Mode B sign-offs when the author cannot be checked. Impact: the button never shows green by mistake;
     an unusual review format needs fixing before you can sign.
   - (b) Warn only (show red lights but let you sign). Impact: flexible, but the log can hold approvals that the rules
     would refuse.
4. **May the builder commit on its own task branch without asking you each time?** The new author skill says nothing
   is committed without your explicit approval; the builder rules (`builder.md`, `tasks/README.md`) have the builder
   commit on the task branch and only you merge.
   - (a, recommended) Builder commits on its task branch freely; pushing, pull requests and merging need you. Impact:
     matches how S4 ran; the skill sentence is changed.
   - (b) Every commit needs your approval. Impact: one more question per commit; slower tasks.

