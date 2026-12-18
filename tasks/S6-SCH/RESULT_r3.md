# S6-SCH — result report, round 3 (fix round 2; builder claims, not approval)

Branch `task/S6-SCH`. Review answered: `REV-S6-SCH-R2.md` (REWORK_REQUIRED, 2 MAJOR). Code commits: `46b8269` (fixes),
`b3a2efa` (parse-order test); records in the commit that adds this file. Owner answers (18 Dec 2026): A-96 (SC-03 between
nets without a power domain = UNKNOWN, worded "nets without a power domain"); N-21 APPROVED under A-88.

## 1. Per-finding table

| Finding | Severity | What was done | Test; re-plant | Status |
|---|---|---|---|---|
| PR-S6-SCH-013 | MAJOR | `erc_parse._depth_ok` is linear: escape pairs removed by one fixed-width pass (`\\.`), split at quotes (even parts are outside strings), brackets counted with C-level iteration; no backtracking regex. `ErcServiceImpl.ingest` parses **before** opening the unit of work | `test_erc_guard_is_linear_at_the_size_limit`: escaped-quote runs (with and without a string head), bare quotes, deep `[`, brackets in and out of strings — at 60 KB and at 1 MiB, each refused 422 in < 2 s through the API; unknown design + invalid report → 422 (parsed first), valid report → 404. Re-plant of the round-2 regex (R3-oldregex) **KILLED**; parse inside the transaction (R3-parse-in-tx) KILLED | FIXED |
| PR-S6-SCH-014 | MAJOR | `SchIn._unstorable` is iterative (explicit stack) and refuses depth > 17 for the body (free-form `rules` ≤ 16 levels) and > 20 000 values; DB CHECK on `sch.net_class.rules`: 16 levels (`jsonb_path_exists(rules, 'strict $.**{16 to last} ? (@.type() == "object" \|\| @.type() == "array")')`) and 64 KiB, so no stored row can make GET fail | `test_deep_json_in_a_body_is_refused_and_the_design_stays_readable`: 16 accepted; 17, 300, 400, 900 → 422; 20 001 values → 422; design GET 200; direct insert of 17 levels → CheckViolation. Plants R3-bodydepth, R3-bodynodes, R3-dbjsoncheck KILLED. Probe: raw bodies 2000 and 5000 levels → `422 REQ_SCHEMA_INVALID` | FIXED |
| PR-S6-SCH-015 | MINOR | Path parameters typed with their name patterns: `NetName` (`{name:path}` net routes), `DomainName`, `RefdesP`, `SymbolRefP` → 422 REQ_SCHEMA_INVALID; OpenAPI regenerated (+8 lines, patterns only) | `test_nul_in_path_parameters_is_a_catalogued_refusal` (7 routes). Plants R3-path-net, R3-path-domain KILLED. Probe: lone surrogate `%ED%A0%80` in a net path → `422 REQ_SCHEMA_INVALID` | FIXED |
| PR-S6-SCH-016 | MINOR | No `.` or `..` segment in a net name (service lookahead after a length check, DB CHECK `(^|/)\.{1,2}(/|$)`); dots inside a segment allowed | `test_net_names_with_slash_are_addressable` extended (`.`, `..`, `a/../b`, `a/./b`, `../x`, `x/..` → 422; DB refuses `a/../b`, `..`; `a.b`, `..a` accepted). Plants R3-dots-svc, R3-dots-db KILLED | FIXED |
| PR-S6-SCH-017 | MINOR | A-96: SC-03 message lists real domains and "nets without a power domain (…)"; never "spans N power domains" | `test_sc03_…` new part R5 between two domain-less nets: exact message asserted. Plant P06 (domain-less nets merged, R3-P06) KILLED; R3-sc03msg KILLED | FIXED |
| PR-S6-SCH-018 | OBS | Objects counted while json builds the report (`object_pairs_hook`, cap 500 000 → "more than 500000 JSON objects", tested). Memory is not tightly bounded and is no longer described as such (N-22): probe peak 495 MB (test process) at the 10 MiB case; the sandbox operation needs an RSS limit at the hook-up | test above; plant R3-objhook KILLED | DONE |
| PR-S6-SCH-019 | OBS | Reason corrected: X-stale is equivalent for **merged** nets (not in the required set) and for an active net **renamed** in WP4A pass/fail is unchanged too (SC-04 still fails XG-1 on the stale path); only the finding text differs | — | NOTED |
| PR-S6-SCH-020 | OBS | The native artefact is read and re-hashed once per artefact per `serialise` call (cache keyed by artefact id). Stored-sha + periodic integrity check stays a backlog note for S6-KICAD with PR-S6-SCH-010 | plant R3-cache SURVIVED — equivalent (output identical; only the number of reads differs, not observable through a public path) | DONE |

## 2. Pre-hand-over checks

**Self-check (tasks/README.md 1–5).** (1) Each finding against REV-S6-SCH-R2; A-96 wording applied. (2) Every claim
below is quoted from a run. (3) New tests through the API or the database as `peep_sch`; each fix has a plant that the
tests kill (table §3). (4) A-96 word for word ("nets without a power domain"); N-21 marked APPROVED (A-88). (5) Sweep:
every schematic route with a string path parameter is typed (net, domain, refdes, symbol reference; the others are
UUIDs); every jsonb column written from a request (`net_class.rules`; `hier_block_def.sheet_ports` is checked as a list of
net names in the service); `NET_NAME` has a length check before the lookaheads so it stays linear.

**Lesson (for LESSONS):** a guard that bounds untrusted input (pre-scan, regex, validator) must itself be linear and
non-recursive; test it with adversarial input at the size limit under a time limit (PR-S6-SCH-013, -014).

**Probes (API, quoted).**

| Probe | Output |
|---|---|
| P2 ERC 1 MiB escaped quotes / deep / 500k+ objects | `422 ERC_REPORT_INVALID 0.06s not JSON`, `422 … 0.02s nested deeper than 32 levels`, (1 MiB of `{}` is below the cap: `201 0.13s`) |
| P2 ERC 10 MiB same | `422 … 0.52s`, `422 … 0.13s`, `422 … 0.50s more than 500000 JSON objects`; test-process maxrss 348 / 375 / 495 MB |
| P2 body depth 2000 / 5000 (raw JSON) | `422 REQ_SCHEMA_INVALID` ×2 |
| P6 lone surrogate in a net path | `422 REQ_SCHEMA_INVALID` |

**Planted defects (fresh `git archive` copy each, whole task file, `-x`).** Run on `46b8269`; R3-parse-in-tx re-run on
`b3a2efa`.

| # | Defect | Result | First failing test |
|---|---|---|---|
| R3-oldregex | round-2 quadratic regex pre-scan restored | KILLED | test_erc_guard_is_linear_at_the_size_limit |
| R3-objhook | object cap off | KILLED | same |
| R3-parse-in-tx | parse inside the transaction | SURVIVED → test added (unknown design + invalid report → 422) → KILLED | same |
| R3-bodydepth | body depth limit 10**6 | KILLED | test_deep_json_in_a_body_is_refused_and_the_design_stays_readable |
| R3-bodynodes | value-count limit off | KILLED | same |
| R3-dbjsoncheck | DB depth CHECK off | KILLED | same |
| R3-path-net | PATCH net name untyped | KILLED | test_nul_in_path_parameters_is_a_catalogued_refusal |
| R3-path-domain | domain name untyped | KILLED | same |
| R3-dots-svc | dot-segment lookahead off | KILLED | test_net_names_with_slash_are_addressable |
| R3-dots-db | dot-segment DB CHECK off | KILLED | same |
| R3-sc03msg | "nets without a power domain" wording off | KILLED | test_sc03_crossing_with_unknown_isolation_groups_is_unknown |
| R3-P06 | domain-less nets counted as one domain (reviewer P06) | KILLED | same |
| R3-cache | native hash cache bypassed | SURVIVED — equivalent (performance only) | — |

**Test runs (final code commit `b3a2efa`; full suite left to CI, 2 shared cores).**

| Command | Result |
|---|---|
| `pytest -q tests/db/test_s6sch_api.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id "tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_…"` | `36 passed in 65.73s` |
| `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` + the two shared tests, `--deselect …test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (known base failure) | `1448 passed, 1 skipped, 1 deselected` (on `46b8269`; `b3a2efa` changes one test only) |
| `ruff check src tests migrations tools` | `All checks passed!` |

**LESSONS checked:** LS-10 (A-96 UNKNOWN), LS-11 (round-2 claims "bounded on its own" and "every request body"
corrected in N-22 / this file), LS-12 (bodies, path values, ERC), LS-14 (depth and dot segments in service and DB), LS-20
(linear guard, timed test).

## 3. Shared-file edits this round

`contracts/openapi/peep-api.v1.json` (regenerated: path parameter patterns, +8 lines). Own files otherwise
(`erc_parse.py`, `erc.py`, `models_schematic.py`, `routes/schematic.py`, `service.py`, `checks.py`, `revision_port.py`,
migration 0042, task tests). No register change this round.

## 4. Open items

None for the owner. N-20 ("/" in net names) is still PROPOSED in DECISIONS; the coordinator's card record shows an owner
answer "Allow '/' in net names", which the lead can number and record.

## 5. Round-3 fixes (REV-S6-SCH-R3, ACCEPT_WITH_OBSERVATIONS)

Code commits `a7f71d4`, `fb03170`. Plants on `a7f71d4` (R4-rules-edge re-run on `fb03170`), fresh `git archive` copy each,
whole task file with `-x`.

| Finding | Fix | Test | Re-plant |
|---|---|---|---|
| PR-S6-SCH-021 | `NetClassIn` refuses `rules` over 64 KiB as JSON (same text form as jsonb); CHECK `net_class_rules_check` mapped to REQ_SCHEMA_INVALID in `db/session.py` CONSTRAINT_CODES | `test_deep_json_…`: `{"x": "a"*70000}` and `["abcdefghij"]*19000` → 422 with the edge message; direct insert of 70 000 chars → PortError REQ_SCHEMA_INVALID; 17-level direct insert → REQ_SCHEMA_INVALID | R4-rules-edge SURVIVED first (the mapped CHECK gave the same code) → test asserts the edge message → KILLED; R4-rules-map KILLED |
| PR-S6-SCH-022 | Cross-probe query parameters: `net` NET pattern, `path` no control characters (3–1000), `electrical_design` design-name pattern; other schematic query parameters (`refdes`, `pin` of the member delete) already had patterns | `test_nul_in_path_parameters_…`: `?path=abc%00`, `?electrical_design=X%00&refdes=R1`, `?net=N1&electrical_design=GD%00`, `?net=N1%00`, `…/members?refdes=R1&pin=1%00` → 422 | R4-q-path, R4-q-ed KILLED |
| PR-S6-SCH-023 | Tests only | `test_erc_depth_guard_boundary_and_escaped_quotes`: depth 32 → 201, 33 → 422; `a"b` and `a\"[[[` in a string before 40 levels → reason `nested deeper than 32 levels` | Q02 (escape pass removed) KILLED; Q15 (32 → 33) KILLED |
| PR-S6-SCH-024 | Comment now "no transaction open while parsing" | — | — |
| PR-S6-SCH-025 | The pre-scan counts objects and arrays together (cap 1 000 000, reason "more than 1000000 JSON objects and arrays"); scalars are not counted, so the N-22 RSS limit at the hook-up stays | same test: 1 000 000 `[]` + the wrapper → 422 with that reason | R4-containers KILLED |
| PR-S6-SCH-026 | DECISIONS: A-93 in the owner-answer table, S6SCH-N-20 APPROVED (owner A-93, 18 Dec 2026) | — | — |

Test runs (final code `fb03170`):

| Command | Result |
|---|---|
| `pytest -q tests/db/test_s6sch_api.py tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id "tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_…"` | `37 passed in 69.41s` |
| `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` + the two shared tests, `--deselect …test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (known base failure) | `1449 passed, 1 deselected in 147.77s` (on `a7f71d4`; `fb03170` changes one assertion in the task test file) |
| `ruff check src tests migrations tools` | `All checks passed!` |

Shared-file edits of this step: `src/peep/db/session.py` (one CONSTRAINT_CODES line, `net_class_rules_check`),
`contracts/openapi/peep-api.v1.json` (regenerated: query patterns, rules description).
