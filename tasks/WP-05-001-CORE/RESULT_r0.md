# WT-1 result — MOD-01 RBAC, MOD-03 change producer, MOD-14 trace and V-model, MOD-15 reviews (r1)

Branch `task/WT-1-CORE` (worktree `C:\PEEP\worktrees\wt-1`), base `dev/PH-05` at `01b7597`. Author: Claude (Fable 5.2;
the stage plan names tier opus or higher). Source: `tasks/PH-05/STAGE_PLAN.md`, migrations 0026–0028 (locked), ADR-089
§2, §2a, §4, §8, ADR-090. Status of everything new here: **PROPOSED** — nothing is approved; not pushed, not merged.

## 1. What was built

| Area | File | Content |
|---|---|---|
| MOD-01 RBAC | `src/peep/identity/rbac.py` (new) | List members; replace a member's roles (audited); role port `has_role` / `require_role` over `platform.has_role` |
| MOD-14 trace | `src/peep/revision/trace.py` (new) | Link create / list (both directions with `item_id`) / delete; confirmation of a suspect link; content fingerprint; change port `record_item_change` |
| MOD-03 producer | `src/peep/revision/requirements.py` (3 lines) | A requirement update records the change, so the 0027 trigger marks its downstream links suspect |
| MOD-14 board, gate | `src/peep/revision/vmodel.py` (new) | Work-product tag (upsert); seven-stage board; `release_blockers` (Mode B) |
| MOD-15 reviews | `src/peep/workflow/review.py` (new) | Review round with findings; approval record; review state per subject; stale flag |
| Freeze | `src/peep/revision/service.py` (7 lines) | RELEASE evaluation adds the Mode B blockers to P1 as `MODE_B_GATE: …` findings; Mode A adds nothing |
| Routes | `src/peep/api/routes/compliance.py` | All 12 WT-1 routes call the services; paths, parameters and bodies unchanged (`openapi --check`: up to date) |
| Tests | `tests/db/test_wp05_001_wt1_core.py` (new, 13 tests); `tests/api/test_api_contract.py` (`ROUTE_MAP`: 12 routes "WT-1 built"); `tests/db/test_ph05_api.py` (the 501 test keeps the two WT-2 routes) | |

Rules kept: raw SQL with psycopg in the owning module; other modules through ports (`platform.has_role`,
`platform.revision_profile`, the workspace port for the variant's ASIL level); no migration added (head stays 0028);
no locked artefact edited.

**If-Match.** Trace-link create and delete and the tag PUT are revision writes: `RevisionWriteDep`, `claim_edit`
inside the transaction, new version returned as `ETag`; a stale `If-Match` is 409 `REVISION_CONFLICT`
(`test_tc_plt_511`). Confirmations, reviews and approvals take no `If-Match`, as the locked contract defines them.

**I3 independence.** Mode B refusals (403 `APPROVAL_POLICY_VIOLATION`) are checked in the service first and again by
the 0027 / 0028 triggers: author = reviewer, author = approver (also when signing as SAFETY_MANAGER), `SELF_APPROVED`,
approval without a review round, missing role, changer confirming their own suspect link. Mode A needs no role; the
author may review; an own sign-off is `SELF_APPROVED`.

## 2. Tests run (real output)

Owner instruction for this task: run only `pytest -k "wt1 or trace or review or profile"`, never `test_api.py` or whole
files, under 15 s. Two parts of that could not be met as written — see section 4, items 1 and 2.

| Command | Result |
|---|---|
| `pytest -k "wt1 or trace or review or profile" tests/db/test_wp05_001_wt1_core.py tests/db/test_ph05_contract.py tests/db/test_ph05_api.py tests/api/test_api_contract.py -q` (PostgreSQL 16, `PYTHONPATH=src`) | `38 passed, 275 deselected, 1 warning in 63.52s` |
| `pytest tests/db/test_wp05_001_wt1_core.py -q` | `13 passed, 1 warning in 35.44s` |
| `ruff check src tests migrations tools` | `All checks passed!` |
| `python -m peep.api.openapi --check` | `openapi: up to date` |

**Not run:** the full suite (`pytest -q` / `tools/ci/run_tests.sh`) that CLAUDE.md (DR-087) requires before a code
commit; `alembic upgrade head` on its own (each test session migrates a fresh database to head 0028); the unknown-id
404 sweep in `tests/db/test_s2st_api.py`, which now covers the 12 routes; the golden vectors.

## 3. Trace table (Mode B). IDs are PROPOSED — no brief assigned an ID range

| REQ | Design element | TC (test in `test_wp05_001_wt1_core.py`) |
|---|---|---|
| REQ-PLT-501 roles on the membership | `rbac.RbacServiceImpl` | `test_tc_plt_501`, `_502` |
| REQ-PLT-510 authored bidirectional trace links, edit check | `trace.TraceServiceImpl` | `_510`, `_511`, `_540` |
| REQ-PLT-511 a source change marks links suspect | `requirements.update` → `trace.record_item_change` → trigger `tr_mark_suspect` | `_512` |
| REQ-PLT-512 independent confirmation (I3) | `trace.confirm` + trigger `tr_confirmation_check` | `_513` |
| REQ-PLT-520 Mode A stays flexible | `review.ReviewServiceImpl` | `_520`, `_532` |
| REQ-PLT-521 author ≠ reviewer, roles | `review.create_review` + trigger `tr_review_check` | `_521` |
| REQ-PLT-522 author ≠ approver, no self-approval, role | `review.create_approval` + trigger `tr_approval_check` | `_522` |
| REQ-PLT-530 / 531 board and RELEASE gate | `vmodel.board`, `vmodel.release_blockers`, `service._evaluate` | `_530`, `_531` |

Evidence (EVD) rows: none yet. ASPICE group of this work: SWE.

## 4. Deviations, limits and open questions (owner)

1. **Test scope.** The literal command collects the whole tree (51 s for collection alone here) and selects 84 tests in
   25 files, one of them in `tests/db/test_api.py`, which the instruction forbids. I ran the same `-k` expression on the
   four test files this change touches.
2. **15 s.** Not met: 63 s for the selection, 35 s for the new file. A fresh database migration is about 4 s and each
   HTTP test 1–3 s. The limit is reachable only by dropping the HTTP tests, which I did not do.
3. **Full suite before commit (CLAUDE.md, DR-087)** was not run, by the instruction above. The commit message says so.
   Recommended before the review: one full run (`bash tools/ci/run_tests.sh`).
4. **Stage-plan items not built** (they need a schema or contract change and the full suite): the compliance profile
   written into the lockfile at freeze (`wp2.lockfile` has no column for it; the lockfile schema is a contract); the
   child draft copying trace links and tags (`create_draft`); change producers other than requirements.
5. **RELEASE gate under P1.** Migration 0001 fixes the preconditions to P1–P9, so the Mode B blockers are findings of
   P1. A precondition of its own needs migration 0029. Options: (a) keep under P1 — recommended for now; (b) add P10.
6. **N-01 Who may change roles.** The contract does not say. Built: the LOCAL_SINGLE_USER account administers its
   tenant; any other caller needs APPROVER. Owner to confirm.
7. **N-02 Fingerprints.** Only requirements have a content fingerprint. A link whose source is another kind is never
   marked suspect until that kind's owner calls `record_item_change`.
8. **N-03 Gate rule detail.** "Work product" = an entity with a tag. A tag with ASIL A–D additionally needs an APPROVED
   sign-off as SAFETY_MANAGER. ADR-089 §4 states the principle, not this detail. Owner to confirm.
9. **N-04 Board labels.** A requirement shows its key; other kinds show kind and id (no label port yet).
10. **Contract gap found.** `RequirementOut` carries no entity id, so an API client cannot name a requirement as a
    trace end or review subject. The tests read the id from the table. Needs a contract amendment on `main`.
11. **Single local user.** The API signs in one user per install; a Mode B review needs a second signed-in user.
    The tests run one API app per FIXTURE user. Real multi-user sign-in (OIDC) is not built.
12. **Test database.** The run began on the container `peep-wt4-test-db` (port 5591), which disappeared mid-session
    (not stopped by this session). The results above are from a throwaway `postgres:16` container started for this
    task and removed afterwards.

## 5. Hand-over

Independent review by a fresh session (skill `peep-i3-reviewer`); every Mode B rule reviewed on tier fable. Push, pull
request and merge wait for the owner.
