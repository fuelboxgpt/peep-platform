# WT-2 (WP-05-002-STANDARDS) — result: standard packages `iso26262` and `aspice`

Branch `task/WT-2-STANDARDS` from `dev/PH-05` `01b7597`, worktree `C:\PEEP\worktrees\wt-2`. Owner brief 2026-12-16.
Authority: ADR-089 §4, ADR-090 items 6–8, `tasks/PH-05/STAGE_PLAN.md`,
`contracts/schemas/domain/standard_package.schema.json` (locked, not edited). Status: built, committed locally, not
pushed, not reviewed. Nothing here is APPROVED.

## 1. What was built

| Item | Files |
|---|---|
| `aspice` 1.0.0, Automotive SPICE PAM 4.1: 20 processes, 120 base practices, capability levels 1–3 with 5 process attributes and 19 generic practices (167 identifiers), 49 output information items as work products | `packages/standards/aspice.v4_1.json` |
| `iso26262` 1.0.0, ISO 26262:2018 Parts 2–6, 8, 9: 171 clause identifiers; FMEDA targets for ASIL B, C, D (`OWNER_STATED`) | `packages/standards/iso26262.v2018.json` |
| Loader: schema + consistency checks, publication as `STANDARD` rows of `wp2.package_version`, catalogue reads, `resolve` for the lockfile pin, `python -m peep.knowledge.standards` | `src/peep/knowledge/standards.py` (new) |
| Routes `GET /standards`, `GET /standards/{package_id}/{version}` return their locked bodies (paths, parameters and models unchanged) | `src/peep/api/routes/standards.py` (bodies only) |
| Tests | `tests/contracts/test_wp05_002_standard_packages.py` (17 at `26b2341`, not 18 as first reported: FND-010; 21 after fix round 1), `tests/db/test_wp05_002_standards_api.py` (3; 4 after fix round 1) |
| Stage-plan follow-ups for a built route | `tests/api/test_api_contract.py` (`ROUTE_MAP`: "501 until then" removed for the two routes), `tests/db/test_ph05_api.py` (the two standards rows removed from the 501 test; **outside WT-2's write list, FND-011**: the edit is needed because the two routes no longer answer 501, and is recorded here; the stage plan should name this file as a follow-up of every built route) |

## 2. Where each value comes from

- **ASPICE.** ADR-089 Q-5 (a) done: version 4.1 exists (VDA QMC, "Automotive SPICE Process Assessment / Reference
  Model", version 4.1, released 2026-08-24, `https://vda-qmc.de/wp-content/uploads/2026/09/Automotive-SPICE-PAM-v41.pdf`).
  Process, base-practice, generic-practice and output-item identifiers and short titles were extracted by script from
  that text and asserted to occur in it verbatim. No descriptive text is reproduced.
- **ISO 26262 clauses.** Numbers and titles from the Contents pages of the public previews of the seven parts (ANSI
  webstore preview PDFs of the ISO text). Part 8 was compared by script; Parts 2, 3, 4, 5, 6 and 9 were read again and
  compared entry by entry. The ISO browsing platform was not used: it asks for acceptance of terms of use, which was
  not given.
- **FMEDA targets.** The owner's values from the brief (B: 90 / 60 / < 100 FIT; C: 97 / 80 / < 100 FIT; D: 99 / 90 /
  < 10 FIT), `OWNER_STATED`, `source_ref` naming the brief. Not checked against the licensed ISO 26262-5 text.

## 3. Owner decisions taken during the task (2026-12-16, in chat)

| # | Question | Answer |
|---|---|---|
| WT2-Q1 | ISO 26262 work-product names and the `++ / + / o` tables are in the licensed text, which was not available. How does the package carry them? | **Sourced only**: clauses from the public Contents, the three FMEDA rows; `work_products` and `tailoring` stay empty until entered from the licensed text |
| WT2-Q2 | ISO 26262 tables have no SEooC column. How does SEooC appear in tailoring rows? | **No SEooC column**: a SEooC uses the column of its assumed ASIL (ADR-090 Q-2) |

Not yet in `register_data.py` or a `DR-nnn.md`: the registers are shared files outside WT-2's write list, and three
worktrees build in parallel. To be recorded on `dev/PH-05` (owner or a records task).

## 4. Not done, and open points

- **OP-1 (gap against the brief).** The `iso26262` package has **no required work products and no ASIL tailoring
  matrices** (WT2-Q1). Mode B checks that need them (independence degree, required work products per clause) have no
  data yet. Needed: the licensed ISO 26262:2018 text; then a new package version with rows marked
  `CHECKED_AGAINST_TEXT`. The `n.5 Work products` clauses in the package name where each part lists them.
- **OP-2.** FMEDA targets stay `OWNER_STATED` until checked against ISO 26262-5:2018 clauses 8 and 9. `pmhf_max_fit`
  holds the owner's bound of a strict "<" (10 and 100); the locked schema has no field for strict or not.
- **OP-3 (interpretations, mine, to confirm).** (a) `process_group` SYS / HWE / SWE is set on ISO 26262 Parts 4 / 5 / 6
  from the part titles. (b) ASPICE process attributes and generic practices are stored without the printed space
  (`PA 2.1` → `PA2.1`) because the locked `clause_id` pattern has no space; `CL1`–`CL3` are package identifiers for
  the capability levels. (c) No `v_stage` on any clause: neither standard nor ADR-089 §2a gives a clause-to-stage
  mapping. (d) Base-practice titles follow the practice definitions; the PAM's own outcome tables print a few of them
  slightly differently (e.g. SUP.9.BP5, SWE.1.BP6).
- **OP-4 (variant pinning).** No pinning route is in the locked contract and `src/peep/revision/` belongs to WT-1.
  WT-2 delivers the parts on its side: `STANDARD` rows that `peep.revision.lockfile.pin_packages` accepts and
  `StandardCatalogueImpl.resolve`. The database test pins both packages into a Mode B variant's revision and reads
  them back from section A. Choosing which versions a variant pins, and pinning at freeze, is WT-1.
- **OP-5 (install).** Standards are published by `python -m peep.knowledge.standards`. They are not yet part of
  `python -m peep.knowledge.shipped` or of the `GET /packages` shipped-complete check (those read `packages/fixtures`).
- **OP-6.** `standards.py` imports the private helpers `_path` and `_validator` of `peep.knowledge.loader` (same
  module, as `peep.analysis.allocations` already does) so that `loader.py` stays untouched.

## 5. Tests

- Owner speed rule for this task: only `pytest -k "standard"`. Run on Windows, Python of the main checkout's `.venv`,
  `PYTHONPATH=src`:
  - with a throwaway PostgreSQL 16 container (started and removed by this task): 30 passed, 1 failed; the failure
    was a wrong pattern in a new test (`5:` missing from a character class), corrected;
  - after the correction, without a database: **28 passed, 3 skipped** (the 3 database tests), 4140 deselected; 21 of the 31 are new, the other 10 are existing tests whose names contain "standard". The 3
    database tests passed in the run before and were not changed afterwards.
- **Time: 46 s without a database, 88 s with one — not under the 15 s asked for.** Most of it is pytest collecting the
  whole suite (4171 tests) before `-k` filters; the selected tests themselves are a small part.
- `ruff check` on the six changed Python files: clean.
- **Not run (owner instruction; deviation from DR-087, full suite before a commit):** the full suite, including
  `tests/api/test_api_contract.py` (edited: `ROUTE_MAP` text), `tests/db/test_ph05_api.py` (edited) and the unknown-id
  404 sweep in `tests/db/test_s2st_api.py` that now covers `GET /standards/{package_id}/{version}`. These need CI or a
  full local run before merge.

## 6. Handover

Next: independent review (`peep-i3-reviewer`, fresh session), then merge into `dev/PH-05` first in the order
WT-2 → WT-1 → WT-3 (owner). Not pushed, no PR.

## 7. Fix round 1 (after `REV-WP-05-002-STANDARDS-R1`)

The work package ID is `WP-05-002-STANDARDS` (OWNER-ANSWERS-R1 A-08); this report and the review moved from
`tasks/PH-05/WT-2-RESULT.md` and `tasks/WP-05-002/` to `tasks/WP-05-002-STANDARDS/`. The sections above are the report
of `26b2341` and are kept as written, apart from the corrections of FND-010 and FND-011. Section 5 describes the
first build: the owner's speed rule is replaced by the owner's rule that CI on the pull request is the full run
(FND-002, ADR-091). The answers to each finding are in `RESPONSE_r1.md`.

**Discrepancy recorded (FND-009), not fixed here.** ADR-090 item 6 says every clause and work product carries
`source_ref`. The locked response bodies (`src/peep/api/models_ph05.py:277-287`) have no `source_ref` on clauses and
work products, no clause `process_group` and no `licence_note`. The two routes follow the locked bodies; the files carry
`source_ref` on every row. A reader of the API cannot see where a clause comes from. CLAUDE.md: a conflict between the
architecture and the contract is recorded, not resolved silently. A contract amendment would be on `main` and is the
owner's call if the UI needs the provenance.
