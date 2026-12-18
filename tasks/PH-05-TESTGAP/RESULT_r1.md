# PH-05-TESTGAP — result r1

Task: add the tests that kill the two planted-defect survivors S12 and S18 recorded in
`tasks/WP-05-001-CORE/RESPONSE_r3.md` §4 (owner approved 2026-12-17 in chat: "Small task now, before review").
Branch `task/PH-05-TESTGAP` from `dev/PH-05` 417219d. Tests only: no change under `src/` or `migrations/`.

## 1. What was added

Both tests are in `tests/db/test_wp05_001_wt1_core.py` (section "PH-05-TESTGAP"), through the real paths (the
database as the module role `peep_wp2`; the HTTP API).

| Test | Closes | What it does |
|---|---|---|
| `test_tc_plt_577_a_copied_link_repeats_a_link_of_the_parent_revision_only` | S12 | Mode B parent revision with a link a → b (writer: an AUTHOR), frozen (FIXTURE), a child draft, and an unrelated Mode B revision with a link by the same writer. Written around the service, a row in the child with `copied_from_link` naming (1) the unrelated revision's link and (2) the child's own copied link — each time with that source's link type, writer and `created_at` — is refused with `TRACE_LINK_IMMUTABLE` and the message "repeats a link of the parent revision". The same row naming the parent's link (its type, writer, time) is accepted, so the revision is the only reason of the two refusals. The test first asserts that type and writer are equal for all three sources and that the child's copy kept the parent's time. |
| `test_tc_plt_578_mode_b_applying_a_selection_needs_the_author_role` | S18 | The S3-SEL reference design (`switch_design`), FIXTURE library (`load_api` of `fixture_devices.json`) and FIXTURE candidate `FIX-IGBTMOD-1200-300-LSW150` (`fixture_selection_variants.json`), built in a Mode B variant: the test replaces `test_s3plan_api.draft` (pytest `monkeypatch`) by a draft of a Mode B variant (`revision(..., mode_b=True)`), the rest of the helpers are reused unchanged. A member with REVIEWER only gets `403 APPROVAL_POLICY_VIOLATION`, `details {"required_roles": ["AUTHOR"]}` on `POST /selections/{id}:apply`; the six switch positions keep their part and the selection is not applied. After AUTHOR is granted the same member's apply returns 200 and assigns the candidate at all six positions. |

No new data: every device and candidate is the existing FIXTURE data of `packages/components/`.

## 2. Planted-defect runs

Each defect planted alone in the worktree, the named tests run against it (with `PYTHONPATH` set to the worktree's
`src`, because the shared venv otherwise imports `C:\PEEP\peep-platform\src`), then the file restored with
`git checkout --`. `git diff -- src migrations` is empty afterwards.

| # | Defect (one line) | Tests run | Result | First failing test |
|---|---|---|---|---|
| S12 | `migrations/sql/0029_ph05_a1_core.sql` `wp2.tr_trace_link_writer_check`: `src.design_revision_id IS DISTINCT FROM parent OR` removed | `-k "571 or 577"` | **KILLED** | `_577` (`Failed: DID NOT RAISE PortError` on the copy from the unrelated revision); `_571` still passes, as recorded in R3 |
| S18 | `src/peep/components/selection.py` `_apply`: `wp2.require_author(c, revision, ctx.actor.id, "applying a selection")` replaced by `pass` | `-k 578` | **KILLED** | `_578` (`assert 200 == 403`: the member without AUTHOR applied the selection) |

Observation (not a defect in scope, recorded for the reviewer): with S18 planted the apply succeeded completely, so no
database rule stands behind the service check on this path (the component assignment rows carry no AUTHOR trigger).
The S18 test is therefore the only guard of A-30/A-38 on `:apply`. Whether the database should also refuse it is an
owner/lead question, not decided here.

## 3. Tests run

Throwaway `postgres:16` container on 127.0.0.1:55433 (`PEEP_TEST_DSN`), not the dev database on 5432.

- `ruff check tests/db/test_wp05_001_wt1_core.py`: `All checks passed!`
- New tests on unchanged code: `pytest -q tests/db/test_wp05_001_wt1_core.py -k "577 or 578"`: `2 passed, 45 deselected, 1 warning in 150.19s`
- The whole touched file on the final code: `pytest -q -n 4 tests/db/test_wp05_001_wt1_core.py`: `47 passed, 4 warnings in 276.56s (0:04:36)`
- The full suite: CI on the pull request (ADR-091).

## Pre-hand-over checks

- Author self-check: tests only; FIXTURE data only (existing files); no UNKNOWN defaulted; no register rows, no owner
  decision needed; one branch, one commit.
- Probes: not applicable beyond the two tests (no product change).
- Planted-bug check: §2 (the two survivors of R3; both KILLED).
- No migration, OpenAPI or register change: those checks are unaffected.
