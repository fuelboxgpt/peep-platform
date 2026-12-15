# Task brief — PH-05-GOV — Phase 0 governance: naming, dual-mode profiles, model routing, Control Tower

| Field | Value |
|---|---|
| Stage | Before S5 = PH-05 entry (governance; no product code) |
| Branch | `task/PH-05-GOV` (from `main` at `e6097da`) |
| Written by | the lead (Claude Fable session), 2026-12-15 ~23:05 IST — **written after the first build**, see the note below |
| Built by / reviewed by | Claude Fable session (author) / `task-reviewer` (Opus, fresh context), each in its own chat |
| Register ID ranges | decision 089 (`ADR-089`) only. No OI, RC or migration number is used |
| Brief status | OWNER DECISIONS ANSWERED (2026-12-15 19:51 IST and 22:25 IST, `DECISIONS.md`) |

**Note (PR-PH-05-GOV-009).** The first build (`461d24a`) was made from the owner's request and ADR-089, without this
file; review r1 used ADR-089 as the brief and recorded the missing brief as a finding. Owner answer Q1 (a) asks for the
task records "as for every task". This brief states the scope as built and as fixed in round r1; it does not add scope.

## 1. Scope

**In scope**

1. `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md` and register row `ADR-089`: ID taxonomy from PH-05, V-model stage labels,
   `legacy_id` rule (nothing of S0–S4 renamed), dual-mode compliance profiles (Mode A `GENERAL_PE`, Mode B
   `AUTOMOTIVE_ISO26262_ASPICE`), quality-first model routing, and §8 consequences (who may commit, what the
   orchestrator does, the Human Gate).
2. Skills `.claude/skills/peep-vmodel-author/SKILL.md` and `.claude/skills/peep-i3-reviewer/SKILL.md`.
3. `tools/orchestrator/` — a local page on 127.0.0.1:8090 (the "Control Tower"): four tabs — Overview & V-Model;
   Worktrees & 1-Click Terminal Launcher; AI Benchmarks & Telemetry; Reviews, ADRs & Human Gates.
4. Tests: `tests/contracts/test_orchestrator.py` (with `_orchestrator_page_harness.js`) and the ID checks of
   `tests/contracts/test_registers_in_sync.py`.
5. Fix round r1: findings PR-PH-05-GOV-001…012 of `REVIEW_claude_PH-05-GOV_r1.md`, per owner answers 1a 2a 3a 4a.

**Not in scope** (later PH-05 work packages): the `compliance_profile` column and its migration, the Mode B approval
and trace tables, any change under `src/peep/`, any change to S0–S4 IDs, files or golden vectors, CI workflow changes.

## 2. Acceptance criteria

| AC | Criterion (testable) | Source |
|---|---|---|
| AC-1 | `ADR-089` is in the register and in `docs/adr/`; no ID appears on two rows of any register list; `ADR-<NNN>` never reuses a `DR-<NNN>` number; generated files match the register | ADR-089 §2; PR-PH-05-GOV-003 |
| AC-2 | The page writes no data into `innerHTML` unescaped: every dynamic value passes `escapeHtml()`; hostile file names, branch names and review text render as text | PR-PH-05-GOV-001 |
| AC-3 | The sign-off endpoint judges the latest review round of the work package (the caller cannot choose another), requires an explicit ACCEPT / PASS verdict and 0 open Blocker/Major, and refuses a Mode B sign-off when the task folder or Author ≠ Approver cannot be verified | owner answer Q3 (a); PR-PH-05-GOV-002, -004 |
| AC-4 | The server listens on 127.0.0.1 only; a worktree name cannot leave the worktree root; a sibling folder with the same name prefix is not counted as the worktree; CRITICAL maps to Blocker; idle gaps are not counted as active time | PR-PH-05-GOV-005 (plants 3, 4, 7, 8, 13) |
| AC-5 | The model mix is derived from verified assistant responses (own message id, model name, token usage) only; one message on the planned tier cannot hide a different mix | PR-PH-05-GOV-006 |
| AC-6 | Launch commands have the form `wt.exe -d "<path>" cmd /k claude --model <model>`; the path is always quoted; a folder whose name or path is not shell-safe gets no command | PR-PH-05-GOV-007 |
| AC-7 | The skills name the CI lint scope, the migration pair (SQL + Alembic wrapper), the ADR-089 paths and IDs, and the commit / push rule of owner answer Q4 (a) | PR-PH-05-GOV-008 |
| AC-8 | ADR-089 §8 says that `tools/orchestrator/` creates and removes local task worktrees and branches, that builder agents commit on `task/*` on their own, and that push, PR and merge need human approval | owner answers Q2 (a), Q4 (a) |
| AC-9 | Each of the nine defects that survived review r1 (3, 4, 7, 8, 13, 15, 16, 17b, 18b), planted alone, makes a test fail | PR-PH-05-GOV-005 |
| AC-10 | Full suite green before the commit (DR-087); `ruff check src tests migrations tools` and `openapi --check` clean | CLAUDE.md |

## 3. Owner decisions

All answered; word for word in `DECISIONS.md`.

| Q | Question in plain words | Owner answer (date) |
|---|---|---|
| Q-1…Q-5 | ADR-089 questions (record number, phase numbers, fourth severity, Mode B → Mode A, Automotive SPICE version) | all (a), 2026-12-15 19:51 IST |
| 1 | How is this task's approval recorded? | (a) `DECISIONS.md` and a result report, 2026-12-15 22:25 IST |
| 2 | May the orchestrator create and remove task worktrees and branches? | (a) yes, say so in ADR-089 §8, 22:25 IST |
| 3 | How strict is the release sign-off? | (a) strict, 22:25 IST |
| 4 | May the builder commit on its own task branch without asking each time? | (a) yes; push, PR, merge need the owner, 22:25 IST |

## 4. Known bug types — one shared test each

| KB | Bug type (plain words) | Where it was seen before | Shared test (`tests/contracts/…`) | What it asserts |
|---|---|---|---|---|
| KB-1 | Data written into the page as HTML | PR-PH-05-GOV-001; plants 15, 16 | `test_orchestrator.py::test_page_escapes_every_value_that_comes_from_the_repository_or_a_person` (runs the page's own script in Node), `::test_page_writes_markup_only_through_the_escaping_template_tag` | no tag or attribute comes from data; every hostile string appears escaped |
| KB-2 | The caller chooses what the gate judges | PR-PH-05-GOV-002 | `test_orchestrator.py::test_the_gate_always_judges_the_latest_review_round`, `::test_the_gate_needs_an_explicit_accepting_verdict`, `::test_mode_b_*` | latest round, accepting verdict, Mode B author and task folder |
| KB-3 | A check that keys rows by ID hides a duplicated ID | PR-PH-05-GOV-003; plants 17b, 18b | `test_registers_in_sync.py::test_register_ids_are_unique`, `::test_a_duplicate_row_planted_in_the_register_fails_the_real_checks` | raw ID lists, not dictionaries |
| KB-4 | A security check that passes because the test never tries the bad input | plants 3, 4, 7 | `test_orchestrator.py::test_server_listens_on_loopback_only`, `::test_worktree_path_must_stay_inside_the_root`, `::test_sibling_worktrees_whose_names_share_a_prefix_do_not_share_sessions` | the bad input is refused |
| KB-5 | A metric read from text anyone can write | PR-PH-05-GOV-006 | `test_orchestrator.py::test_model_and_tokens_come_only_from_verified_model_responses`, `::test_one_message_on_the_planned_tier_does_not_hide_a_tier_mismatch` | user text and tool results never count as a model response |

## 5. Stop-and-ask rules

Any change outside §1; any new decision number; any change to an S0–S4 ID, file or golden vector; push, pull request or
merge (owner only).
