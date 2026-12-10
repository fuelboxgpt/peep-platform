# UI-02 — response to review round 2

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_UI02_r2.md` (commit `27913dd`, outcome ACCEPT: PR-UI02-014…018 MINOR, -019…021 observations) |
| Branch | `task/UI-02`; `origin/task/S2-ST` at `fe4e7d1` merged first (merge `05b5632`, no conflict). Not rebased |
| Decisions | `DECISIONS.md`: UI02-N-21…25 new, owner questions C.2 widened and C.3 added. All PROPOSED |

Every finding is ACCEPTED. Unit tests are in `ui/src/s2.test.tsx` (describe blocks named in quotes); Python tests in
`tests/db/test_ui02_api.py`; browser tests in `ui/e2e/design.spec.ts`.

## 1. Findings

| ID | Sev. | What changed | Where (file:line) | Proved by |
|---|---|---|---|---|
| PR-UI02-014 | MINOR | The design page is keyed by the design in the address, so a change of address unmounts the previous design at once: nothing of it is shown or requested while the next one loads | `ui/src/App.tsx:104` | "PR-UI02-014 …": `shows and requests nothing of the previous design while the next one loads` (whole `App`, the next design's read held open: no title block, chain or run of the first design, no request naming it). Planted defect "no key": caught |
| PR-UI02-015 | MINOR | On a refusal inside a batch the callback returns `undefined`, so the page writer shows no "done" banner; the form keeps the refusal and the list of terminals declared before it, and the writer's reload lists them | `ui/src/design/Structure.tsx:140-143` | "PR-UI02-015 / -019 / -021 …": `a batch of three with the last refused gives no banner and names the two declared`, `a batch with a refusal shows no "done" banner …`. Planted defect: caught |
| PR-UI02-016 | MINOR | PEEP refuses a declaration for a terminal that is a member of a net, before storing anything: 409 BINDING_EXISTS (existing code, terminal named in `detail`, `element_path`; a dedicated code is an owner choice, UI02-N-22). The run screen's hint now says the declaration is only for a terminal in no net. Withdraw route **not built**: not small and safe here (UI02-N-23) | `src/peep/design_model/structure.py:834-839`; `ui/src/design/Run.tsx:186` | `test_a_terminal_in_a_net_cannot_be_declared_not_connected` (409, nothing stored, version unchanged, verdict reasons unchanged). **One S1 test changed:** `tests/db/test_structure.py::test_r11_nc_and_in_a_net_is_a_finding` declared a connected terminal through the service to provoke the CV-02 "declared NOT_CONNECTED but is a member of a net" finding. It now asserts the refusal, and keeps the structure check covered by writing such a declaration as WP4A directly (as data stored before the guard would be); the finding is still reported |
| PR-UI02-017 | MINOR | `create_envelope` also checks the full point keys `ENV/OP` against existing contexts (made through `POST …/contexts`, which stores no short name): 409 RESOURCE_EXISTS naming them | `src/peep/parameters/service.py:314-319` | `test_an_envelope_point_that_clashes_with_an_existing_context_is_a_conflict`; the case added to `test_a_repeated_envelope_name_is_a_conflict_not_an_internal_error` |
| PR-UI02-018 | MINOR | Freeze headline: "Freeze passed: frozen as WORKING; recorded assessment X (…)" with a plain gloss for PASS / FAIL / UNKNOWN; green only when X is PASS, otherwise amber, with a sentence that a WORKING freeze does not need FEASIBLE | `ui/src/design/Lifecycle.tsx:37-40,118-123` | "PR-UI02-018 …": `an INCOMPLETE run: headline says recorded assessment UNKNOWN, amber, never green`, `FAIL and a word the page does not know are amber too; only PASS is green`. Browser: test 1 (no run: UNKNOWN), tests 3 and 4 (PASS). Planted defect "green for any pass": caught |
| PR-UI02-019 | OBS. | The "Open a run" form goes through the same handler as `openRun`: a reference already shown keeps the version the page started it at | `ui/src/pages/Revision.tsx:134-141,198` | `typing the design's own run reference keeps the version the page started it at`. Planted defect: caught |
| PR-UI02-020 | OBS. | Not changed: noted with UI02-N-17 (a) as owner question C.3 | `DECISIONS.md` C.3 | — |
| PR-UI02-021 | OBS. | (a) Tests for U2 (an earlier reference's refusal not shown while a new run loads), U17 (a new design version in review asks P7 again) and B4 (the stored reason is trimmed). (b) Tests for 014, 015, 016: rows above. (c) Reason limited to 2000 characters in the API model and the page field (UI02-N-21). (d) Owner question C.2 widened to the whole structure module | `src/peep/api/models.py:263`; `ui/src/design/Structure.tsx:110`; `DECISIONS.md` C.2 | `U2: …`, `U17: …` (unit); `test_the_reason_is_stored_trimmed_and_has_a_length_limit` (B4: fails when the route passes the unstripped reason, checked) |
| Owner question 3 | — | "Run: done … INCOMPLETE" in green recorded as UI02-N-24 with both options | `DECISIONS.md` A2 | — |

## 2. Author self-check (5 points)

1. **Requirements against their source.** Each row follows the review's "Recommended correction" and the lead's
   instructions. PR-UI02-016 follows F_topology T-3 as quoted by the reviewer ("exactly one net or a NOT_CONNECTED
   declaration"); no error code was invented (existing BINDING_EXISTS, a new one put to the owner). The withdraw
   route was not built and is put to the owner (UI02-N-23) with the reason.
2. **Claims checked against code and tests.** file:line taken with `grep -n` on the final tree; counts in §4 copied
   from the final runs.
3. **Real public path; a fix proved by a failing test.** Python tests go through `TestClient` and PostgreSQL. Seven
   UI defects planted one at a time (`/tmp/ui02-e2e/mutate2.py`: no key, batch returns done, own reference loses its
   version, run not settled, P7 key without version, green for any pass, reason limit dropped): 7 caught. B4 planted
   in the route: caught. 016 and 017 tests fail on the code before the fix (the first gave 201, the second 500).
4. **Owner decisions word for word.** N-115 If-Match unchanged; nothing marked approved; handoff and dashboard
   untouched.
5. **Defect classes swept.**
   - *Previous object on screen under a new address* (014): the other pages keyed by an id (project, product,
     variant) show only names and links, no runs or edits of the previous object; not keyed. Only the design page
     carries edits and runs.
   - *Success banner for a partial result* (015): every `w.run` / `useAttempt` callback in `ui/src/design` returns
     `undefined` on a refusal; the declaration batch was the only one returning a partial result.
   - *Database error instead of a refusal* (017): the point keys of an envelope were the remaining unique key of
     `wp3.operating_context` not checked; all three unique keys of that table are now checked before the insert.
   - *Free text without a limit* (021 c): only the new declaration reason was changed. Other free texts (requirement
     statement, return / reject comments) have no limit either: **not changed**, part of the reviewer's owner
     question 5.

## 3. Not done

- Withdraw route (UI02-N-23), dedicated error code (UI02-N-22), catalogue fill (N-17 a): owner choices.
- CI and Docker: not run here.

## 4. Test output (2026-12-09, final state of the branch; Playwright run after pytest had finished)

```
$ PEEP_REQUIRE_DB=1 python3 -m pytest -q -p no:cacheprovider        → 2374 passed, 267 skipped in 388.89s
$ ruff check src tests migrations                                  → All checks passed!
$ python3 -m peep.api.openapi --check                              → openapi: up to date
$ cd ui && npx vitest run                                          → Test Files 6 passed (6), Tests 131 passed (131)
$ npx tsc --noEmit / npx eslint .                                  → exit 0 / exit 0
$ npx vite build                                                   → ✓ built
$ /tmp/ui02-e2e/start.sh 8110 && PEEP_E2E_INSTALL_KEY=$(cat /tmp/ui02-e2e/install_key) \
    PEEP_E2E_BASE_URL=http://127.0.0.1:8110 PEEP_E2E_CHANNEL=chrome npx playwright test
                                                                   → 5 passed (1.3m)
```

An earlier full pytest run of this round had 1 failure, `test_r11_nc_and_in_a_net_is_a_finding`, changed as described
under PR-UI02-016.
