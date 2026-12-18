# Review — PH-05-STAGE-R2-FIX1 — focused round 3 (r2 008, r2 007, PH-05-TESTGAP 001 / A-63) — round 3

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061, DR-074); 2026-12-18 |
| Reviewed branch / commit | `task/PH-05-STAGE-R2-FIX1` at `d076205`; this round's change `git diff e98ea88 d076205`; base `origin/main` `0725bd3`. Worked in a separate worktree `/tmp/rev-r3` (removed afterwards) |
| Inputs read | The round diff (8 files) in full where changed: `tests/db/test_wp05_001_wt1_core.py` (new `test_tc_plt_579_…`, plus `_577` and its helpers `User`, `roles`, `module`, `revision`, `requirement`, `link_body`, `frozen_fixture` it reuses), `tests/db/test_ph05_stage_r1_fix1.py` `test_p5_an_upgrade_from_0030_…`, `docs/adr/ADR-095-INSTALL-ROLES-SINGLE-USER.md` §4, `tasks/PH-05/OWNER-ANSWERS-R1.md` A-60…A-63 and pointer line, `tasks/PH-05-STAGE-R2-FIX1/STATUS.md`. Code the tests pin: `migrations/sql/0029_ph05_a1_core.sql` `wp2.tr_trace_link_writer_check` (lines 568–592; target of the T plants), `migrations/sql/0031_ph05_stage_r1_fix1.sql` basis CHECK and backfill (lines 24–27, 112–127; target of P09). `tests/db/conftest.py` lines 80–95 (to confirm the worktree's `migrations/` are the ones migrated, so SQL plants take effect). `migrations/versions/*.py` (chain), `docs/architecture/registers/register_data.py` (duplicate IDs). `tasks/README.md` P1…P8, `tasks/templates/REVIEW_TEMPLATE.md`. Review r2 of this task (findings 007, 008, owner question 1) and `tasks/PH-05-TESTGAP/REVIEW_claude_PH-05-TESTGAP_r1.md` (finding 001 and the definition of plants T1, T2, T4), named by the caller. Read only after the runs below were written down: `tasks/PH-05-STAGE-R2-FIX1/RESPONSE_r1.md` (round 2 section) and `tasks/PH-05-TESTGAP/RESPONSE_r1.md` |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** |

## Validation runs (quoted)

Environment: `PEEP_TEST_DSN="host=/tmp/pg port=5544 …" PEEP_REQUIRE_DB=1`, `nice`, 2 CPUs. Full suite not run (CI, by
instruction).

| # | Command | Real output |
|---|---|---|
| 1 | full suite | not run here (runs in CI on the pull request; caller's instruction) |
| 1a | `pytest -q tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_stage_r1_fix1.py` | `75 passed, 1 warning in 74.16s` |
| 1b | `pytest -q -n 2 tests/contracts tests/golden` | `1092 passed, 2 skipped, 2 warnings in 43.88s` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` (no `src/` change in this round) |
| 4 | register IDs: duplicates (script over `register_data.py`) | `514 ids; duplicates: []`; `register_data.py` not changed in this round |
| 5 | migration chain, one head (script over `migrations/versions`) | `revisions 25 heads {'0031'}`; no migration changed in this round |

## Known bug types (from the brief and the caller)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| Copy check of a trace link lets a forged copy through (PH-05-TESTGAP 001; T1 type) | `test_tc_plt_579_…` | passed | T1: `OR src.link_type <> NEW.link_type` removed in 0029 | **Yes** — `DID NOT RAISE PortError`, `name = 'type'` |
| same (T2 time) | `test_tc_plt_579_…` | passed | T2: `OR src.created_at <> NEW.created_at` removed | **Yes** — `DID NOT RAISE PortError`, `name = 'time'` |
| same (T4 writer; the A-38 case) | `test_tc_plt_579_…` | passed | T4: `OR src.created_by <> NEW.created_by` removed | **Yes** — `DID NOT RAISE PortError`, `name = 'writer'` |
| Backfill misses an ASIL writer (r2 008, N05 class) | `test_p5_an_upgrade_from_0030_…` | passed | P09: `SELECT DISTINCT ON (x.entity_id) …` in the 0031 backfill | **Yes** — `assert [(UUID('61c99…), 'CREATED')] == […]`, `Right contains one more item: (…, 'ASIL_CHANGED')` |

Each T plant fails only `_579` and in exactly its own case (`pytest -l` locals show `name`), so each of the three
cases is independently load-bearing; `_577` stays green under all three, as expected.

## Probes (P1…P8, `tasks/README.md`)

Temporary probe test in the worktree (deleted afterwards), same Mode B parent/child set-up as `_579`, plus a second
member holding AUTHOR and a REVIEWER-only member; raw inserts through the WP2 module connection (`module(stack)`), i.e.
around the service, as the attacker of A-38 would.

| Probe type | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P2 (just outside) | copy naming the parent link, time −1 µs | `TRACE_LINK_IMMUTABLE \| a copied trace link repeats a link of the parent revision (same type, writer and time)` | No |
| P2 (far outside) | time −1 day | `TRACE_LINK_IMMUTABLE \| …` | No |
| P6 / P8 | writer = another member who **holds AUTHOR** (the author's test uses a REVIEWER-only member) | `TRACE_LINK_IMMUTABLE \| …` — a copy is never a new write, whatever the writer's roles | No |
| P1 | `copied_from_link` = a random UUID (no such link) | `TRACE_LINK_IMMUTABLE \| …` | No |
| P2 | type, writer (REVIEWER-only) and time +1 h all differ | `TRACE_LINK_IMMUTABLE \| …` | No |
| P8 (seam to the A-38 write check) | same row by the REVIEWER-only member with `copied_from_link` NULL | `APPROVAL_POLICY_VIOLATION \| a Mode B trace link write needs the AUTHOR role (A-30, A-38)` | No |
| control | exact copy of the parent link | `ACCEPTED` | No (as `_577`) |
| P5 | covered by the plants P09, R01, O8 on the upgrade test (two ASIL writers of one item, one of them already CREATED author) | see plant table | No |

## Planted defects (reviewer's own; each alone, restored with `git checkout -- <file>`, tree clean after each)

T labels follow `tasks/PH-05-TESTGAP/REVIEW_claude_PH-05-TESTGAP_r1.md` (T2 = time, T4 = writer). Trigger plants run
against `_577` + `_579`; backfill plants against `test_p5_an_upgrade_from_0030_…`.

| # | Defect planted (one line, alone in a copy) | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| T1 | 0029: `OR src.link_type <> NEW.link_type` removed | `_577`, `_579` | KILLED | `_579` (`name = 'type'`) |
| T2 | 0029: `OR src.created_at <> NEW.created_at` removed | `_577`, `_579` | KILLED | `_579` (`name = 'time'`) |
| T4 | 0029: `OR src.created_by <> NEW.created_by` removed | `_577`, `_579` | KILLED | `_579` (`name = 'writer'`) |
| P09 | 0031 backfill `SELECT DISTINCT ON (x.entity_id) …` | `test_p5_…` | KILLED | `test_p5_…` |
| R01 | 0031 backfill `NOT EXISTS`: `AND a.basis = 'ASIL_CHANGED'` dropped (author's CREATED row hides his ASIL change) | `test_p5_…` | KILLED | `test_p5_…` (new second writer is what catches it) |
| R02 | 0031 backfill `NOT EXISTS`: `AND a.user_id = x.changed_by` dropped | `test_p5_…` | SURVIVED (`1 passed`) | — equivalent on an upgrade from 0030: no `ASIL_CHANGED` row can exist before 0031 adds the basis (CHECK at 0031 line 27), and `NOT EXISTS` reads the pre-insert snapshot; not a finding |
| O1 | 0029 time compared to the hour: `date_trunc('hour', src.created_at) <> date_trunc('hour', NEW.created_at)` | `_577`, `_579` | KILLED | `_579` (`'time'`) |
| O2 | 0029 time compared one way: `OR src.created_at < NEW.created_at` (an earlier forged time passes) | `_577`, `_579` | **SURVIVED** (`2 passed`) | — (observation 009) |
| O3 | 0029 refusal code `TRACE_LINK_IMMUTABLE` → `APPROVAL_POLICY_VIOLATION` | `_577`, `_579` | KILLED | `_577` (`'other'`), `_579` |
| O4 | 0029 writer compared to itself: `src.created_by <> COALESCE(NULLIF(NEW.created_by, NEW.created_by), src.created_by)` | `_577`, `_579` | KILLED | `_579` (`'writer'`) |
| O5 | 0029 writer mismatch allowed when the writer holds REVIEWER | `_577`, `_579` | KILLED | `_579` (`'writer'`) |
| O6 | 0029 parent-revision condition removed | `_577`, `_579` | KILLED | `_577` (`'other'`) |
| O7 | 0029 type check compares `source_kind` instead of `link_type` | `_577`, `_579` | KILLED | `_579` (`'type'`) |
| O8 | 0031 backfill writes only the item's last ASIL writer (`(SELECT y.changed_by … ORDER BY y.changed_at DESC, y.id LIMIT 1)`) | `test_p5_…` | KILLED | `test_p5_…` |
| O9 | 0029 writer comparison replaced by a second time comparison (`src.created_at::text <> NEW.created_at::text`) | `_577`, `_579` | KILLED | `_579` (`'writer'`) |

**15 plants: 13 KILLED, 2 SURVIVED (R02 equivalent; O2 observation 009).**

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| `RESPONSE_r1.md` round 2 / TESTGAP RESPONSE: T4 (writer) KILLED | KILLED, `name = 'writer'` | Yes |
| `RESPONSE_r1.md` round 2: P09 KILLED | KILLED | Yes |
| `STATUS.md`: two DB files `75 passed`; contracts + golden `1092 passed, 2 skipped` | `75 passed`; `1092 passed, 2 skipped` | Yes |

(T1 and T2 also reproduce, see the table above.)

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-PH-05-STAGE-R2-FIX1-008 | MINOR | `tests/db/test_ph05_stage_r1_fix1.py` `test_p5_…` | The upgrade test now holds two ASIL writers of one item (author ASIL_B→ASIL_D, then tagger ASIL_D→QM) and expects both `ASIL_CHANGED` rows; because the second writer is also the CREATED author it also pins the basis condition of the backfill's `NOT EXISTS` | P09, R01, O8 KILLED | — | r2 008 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R2-FIX1-007 | OBSERVATION | ADR-095 §4 | "These stayed PROPOSED until the owner decided them (…)"; the remaining "N-06 stays PROPOSED" sits inside the dated note of 2026-12-18 followed by the A-61 note — reads as history | ADR-095 lines 42–44 | — | r2 007 | VERIFIED_CLOSED |
| PR-PH-05-TESTGAP-001 | MINOR | `tests/db/test_wp05_001_wt1_core.py` `test_tc_plt_579_…` | Type, time and writer conditions of the copy check each pinned alone; the writer case uses a REVIEWER-only member, the A-38 bypass | T1, T2, T4 KILLED, each in its own case | — | PH-05-TESTGAP r1 001 | VERIFIED_CLOSED |
| PR-PH-05-STAGE-R2-FIX1-009 | OBSERVATION | `test_tc_plt_579_…` time case | Only a later time (+1 s) is tried; a one-way comparison (`src.created_at < NEW.created_at`) survives. Not a plausible regression of an equality check, and the built code refuses −1 µs and −1 day (probe P2), so no change is required | O2 SURVIVED (`2 passed`); probe P2 | Optional: add a `when=at - timedelta(microseconds=1)` case to the same loop | — | NEW |
| PR-PH-05-STAGE-R2-FIX1-010 | OBSERVATION | `RESPONSE_r1.md` round 2 row "r2 008"; `OWNER-ANSWERS-R1.md` | Review r2 put 008 to the owner (options a: fix now / b: defer). No owner answer for 008 is recorded; the response took option (a) by analogy ("same class as PH-05-TESTGAP 001, which the owner chose to close now"). It does not claim an owner answer, the change is test-only and is the reviewer's recommended option, so nothing is overstated, but the owner question of r2 is closed by the author, not the owner | `grep A-63` hits only the TESTGAP finding; no A-row names r2 008 | Tell the owner in the PR summary that r2 question 1 was taken as option (a); no A-row needed unless the owner wants one | r2 owner question 1 | NEW |
| PR-PH-05-STAGE-R2-FIX1-011 | OBSERVATION | `tasks/PH-05-STAGE-R2-FIX1/STATUS.md` "Next"; `OWNER-ANSWERS-R1.md` A-63 answer cell | STATUS "Next: review r2 → owner approves…" is stale (step line says r3 next). The A-63 answer cell adds "`test_tc_plt_579_…` in `PH-05-STAGE-R2-FIX1`" after the owner's words; A-40 asks answer rows to carry the owner's words only (the pointer line below the table already says where A-63 is recorded) | lines quoted above | Update "Next"; optionally move the test name out of the answer cell | — | NEW |

A-63 check: the row records the owner's answer as "**Add now**" (owner, 2026-12-18, cloud chat), which matches the
answer the owner gave to the question as asked ("Add now (Recommended)"). STATUS, both RESPONSE files and the test
docstring cite A-63 only for PH-05-TESTGAP 001; none claims an owner approval beyond adding the tests now (observation
011 is wording only).

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| r2 008 closed (two ASIL writers of one item in the upgrade test) | MET | P09 KILLED |
| r2 007 wording | MET | past tense |
| PH-05-TESTGAP 001 / A-63: type, time, writer each tested | MET | T1, T2, T4 KILLED in their own case |
| A-63 recorded as the owner's answer, nothing more claimed | MET | observation 011 (wording) |
| Records-only / test-only round: no `src/`, migration, contract or register change | MET | diff `--name-only` |

## Validation-claims check

The claims in `STATUS.md`, `RESPONSE_r1.md` round 2 and `PH-05-TESTGAP/RESPONSE_r1.md` (ruff pass, 75 passed,
1092 passed / 2 skipped, T1 T2 T4 P09 KILLED) all reproduce. No simulation or physical validation is claimed.

## Items the reviewer could not verify

- Full suite, CI jobs, vitest/tsc and the dashboard generator: not run (by instruction; no UI or `src/` change in this round).
- The owner's chat answer behind A-63 was taken as written in `OWNER-ANSWERS-R1.md`, cross-checked only against the question/answer text passed to this review.

## Decisions the reviewer believes need the owner

1. **r2 question 1 (finding 008) was closed by the author as option (a), without a recorded owner answer.** Options:
   (a, recommended) accept it as done — test-only, the reviewer's recommended option, verified here (P09 KILLED); no record needed beyond a line in the PR summary;
   (b) record it as an A-row in `OWNER-ANSWERS-R1.md` for completeness — one line, no code impact.
