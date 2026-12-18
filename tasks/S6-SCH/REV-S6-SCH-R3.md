# Review — S6-SCH — electrical design repository, SC-01…SC-10, ERC ingestion, scaffold, cross-probe — round 3 (narrow)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-19 |
| Reviewed branch / commit | `task/S6-SCH` @ `395fb15`, round-3 diff `e0e1534..395fb15` (12 files) |
| Inputs read | Round-3 change set in full: `src/peep/schematic/erc_parse.py` (`_depth_ok`, `MAX_OBJECTS` hook), `erc.py` (`ingest`, `ingest_in`), `api/models_schematic.py` (`_unstorable`, `SchIn`), `api/routes/schematic.py` (path-parameter types), `schematic/service.py` (`NET_NAME`, `add_block` sheet ports, `add_net`), `checks.py` (`sc03` wording), `revision_port.py` (native sha cache), migration `0042` (net-name and `net_class.rules` CHECKs), `contracts/openapi/peep-api.v1.json` (+8 patterns), `tests/db/test_s6sch_api.py` (round-3 tests), `DECISIONS.md`, `RESULT_r3.md` (after my probes). Touched files: `api/deps.py` `session` (opens the request's connection before the route runs: bears on "parsed outside the transaction"); `api/errors.py` `on_unexpected` (how an unmapped DB error leaves the API); `schematic/crossprobe.py` `probe` (query parameters reach SQL unchecked); `migrations/sql/0041_s6sch_pin_map.sql` and 0042 (all `sch.*` jsonb columns: `pin_map.pins`, `hier_block_def.sheet_ports`, `net_class.rules`, `erc_result.summary`, `erc_finding.location`); `tests/db/conftest.py` `database` (plants on migration 0042 take effect: fresh DB per run). Sources: `REV-S6-SCH-R2.md`, `tasks/LESSONS.md`, `CLAUDE.md`, `/home/claude/review_rules.txt` |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** — both round-2 MAJOR (PR-013, PR-014) verified closed; 3 MINOR + 3 OBS new; no second review round needed (speed rules) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/db/test_s6sch_api.py` | `34 passed in 60.99s` |
| 1b | shared CI tests: `tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id` and `tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_names_the_asil_writers_of_existing_tag_changes_as_authors` | `2 passed in 7.78s` |
| 1c | `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` (OpenAPI current, registers, migration heads) | `1 failed, 1446 passed, 1 skipped in 150.00s` — the one failure is the known base failure `test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | OpenAPI check | in 1c (`test_api_contract.py` passed); diff is 8 path-parameter `pattern`s only |
| 4 | register duplicates | in 1c; no register change this round |
| 5 | migration chain | in 1c; 0042 edited in place (not merged anywhere yet) |

Full suite not run (review rules: shared cores; CI runs it on the PR).

## Round-2 findings verified (against RESULT_r3 §1)

| R2 finding | RESULT_r3 claim | Reviewer verification | Closure |
|---|---|---|---|
| PR-S6-SCH-013 MAJOR (quadratic ERC pre-scan; parse inside the transaction) | FIXED | `_depth_ok` = one fixed-width `\\.` pass + `split('"')[::2]` + `filter`: every step linear; no backtracking. Timed 16 hostile shapes direct and 8 through the API at 1 MiB and 10 MiB (P2 below): worst `0.72 s` at 10 MiB via API. Reasoned bypass check: a backslash outside a string desynchronises the quote parity, but `json` fails at that backslash before it reaches any bracket after it, and the brackets before it were counted correctly. Parse before the unit of work: a spy in `parse_report` saw the request connection `idle` (not `idle in transaction`) during the parse; plant Q05b (parse moved back inside) KILLED. Escape-pass removal not caught by a test → PR-S6-SCH-023 | VERIFIED_CLOSED |
| PR-S6-SCH-014 MAJOR (deep JSON body, design unreadable) | FIXED | `_unstorable` iterative, depth 17 / 20 000 values; DB CHECK 16 levels agrees with the edge (P6b: `rules` with 15 inner array levels 201, 16 → 422; DB refuses `_nested(17)`). Raw body nested 100 000 → `422 … There was an error parsing` (FastAPI's json, not a 500). GET of the design after all attempts `200`. All other `sch.*` jsonb columns checked: `pins` is `dict[str,str]`, `sheet_ports` a list of net names (129 chars / `..` → 422), `summary` and `location` are built by the server in a fixed shape — no other route stores free-form JSON. Neighbour: the new 64 KiB part of the CHECK has no edge bound → PR-S6-SCH-021 | VERIFIED_CLOSED; neighbour PR-021 |
| PR-S6-SCH-015 MINOR (NUL in path parameter) | FIXED | All four string path parameters typed; NUL, lone surrogate `%ED%A0%80` and invalid UTF-8 `%FF` → 422 on every net, domain, refdes and symbol route (P6). Query parameters of `cross-probe` are still unchecked → PR-S6-SCH-022 | VERIFIED_CLOSED; neighbour PR-022 |
| PR-S6-SCH-016 MINOR (dot segments) | FIXED | Service lookahead and DB CHECK both refuse `.`/`..` segments (Q10, Q11 KILLED); `a%2F..%2Fb`, `%2E%2E` → 404 (no such net can exist) | VERIFIED_CLOSED |
| PR-S6-SCH-017 MINOR (SC-03 domain-less wording, A-96) | FIXED | Message asserted word for word for R5 (two domain-less nets) and R4 (1 domain + domain-less); Q14 KILLED. A-96 applied as the owner answered | VERIFIED_CLOSED |
| PR-S6-SCH-018 OBS (memory) | DONE | Object cap works (Q03, Q04 KILLED). Arrays are not counted: 10 MiB of `[]` is a valid report → `201` in 0.89 s, test-process maxrss 760 MB over the whole P2 run. N-22 now says memory is not tightly bounded and the sandbox needs an RSS limit — accurate. See OBS PR-S6-SCH-025 | VERIFIED_CLOSED |
| PR-S6-SCH-019 OBS | reason corrected in RESULT_r3 | read; matches my round-2 note | VERIFIED_CLOSED |
| PR-S6-SCH-020 OBS | per-call cache | code read: cache keyed by artefact id, local to one `serialise` call, still re-hashes on first read (fail-closed kept) | VERIFIED_CLOSED |

## Known bug types (from the brief) — round-3 relevance

| KB | Shared test | On the branch | Planted defect this round | Caught? |
|---|---|---|---|---|
| KB-3 isolation crossing missed | `test_sc03_crossing_with_unknown_isolation_groups_is_unknown` | pass | Q14 (A-96 wording branch off) | yes |
| KB-1, KB-2, KB-4…KB-7 | unchanged | pass (in the 34) | not touched by the round-3 diff | — |
| round-3 guards (PR-013/014/015/016) | `test_erc_guard_is_linear_at_the_size_limit`, `test_deep_json_in_a_body_is_refused_and_the_design_stays_readable`, `test_nul_in_path_parameters_is_a_catalogued_refusal`, `test_net_names_with_slash_are_addressable` | pass | Q01–Q13, Q15–Q17 | 14 of 17 effective plants (see table) |

## Probes — through the API, inputs differ from the author's

| Probe | What was tried | Real output | Defect? |
|---|---|---|---|
| P2 ERC time, direct `parse_report` | 16 shapes at 1 MiB and 10 MiB: escaped-quote run, even/odd backslash runs, `"\` and `\"` alternations, `"\\` triples, string full of `[{`, unterminated string, `\u005b` escapes, deep `[`, `[]` pairs, bare quotes, `["\"[` mix, many strings, many small arrays, many numbers | 1 MiB all ≤ `0.09s`; 10 MiB worst `many_small_arrays 0.65s OK`, `deep_close 0.36s`, `in_out 0.34s INVALID nested deeper than 32 levels`; maxrss 367 MB | no |
| P2 ERC time, `POST /electrical-designs/{id}/erc-results` | 8 shapes at 1 MiB and 10 MiB | 1 MiB ≤ `0.13s`; 10 MiB: `esc_quote_run 0.72s 422`, `alt_q_bs 0.50s 422`, `bs_run 0.49s 422`, `in_out 0.57s 422`, `str_brackets_unterminated 0.16s 422`, `uescape 0.44s 201`, `deep 0.14s 422`, `small_arrays_valid 0.89s 201` | no (time); OBS-025 (arrays) |
| P2 transaction state during parse | spy wrapping `erc.parse_report`, reads `pg_stat_activity` of the test DB | `[('idle', 1)]` on every call — a connection is open, no transaction | no; wording OBS-024 |
| P2 hidden depth | `{"kicad_version":"8","sheets":[],"q":"\"","x":` + 200 000 `[` … | HEAD: `INVALID nested deeper than 32 levels`; with Q02 (escape pass off): `_depth_ok → True`, then `INVALID not JSON (RecursionError)` | backstop holds; test gap PR-023 |
| P6 path parameters | lone surrogate / `%FF` / NUL in net (PATCH, DELETE, POST/DELETE members), domain, refdes, symbol_ref; NUL in `pin` query | all `422 REQ_SCHEMA_INVALID` | no |
| P6 query parameters (cross-probe) | `GET /revisions/{rev}/cross-probe?path=abc%00`, `?electrical_design=X%00&refdes=R1`, `?net=N1&electrical_design=GD%00`; `?net=N1%00` | first three **raised `DataError: PostgreSQL text fields cannot contain NUL (0x00) bytes`** (500); `net=N1%00` → 404 | **yes** — PR-S6-SCH-022 |
| P6 bodies | `rules` `{"x": "a"*70000}`; `{"x": ["abcdefghij"]*19000}` (< 20 000 values); 5 MB flat string; 20 001 keys; NUL in a key at depth 10; raw body nested 100 000 | 70 000-char, 19 000×10 and 5 MB: **raised `CheckViolation: … violates check constraint "net_class_rules_check"`** (500, nothing stored); 20 001 keys, NUL key, deep raw → 422; GET design `200` | **yes** — PR-S6-SCH-021 |
| P6 422-before-404 (N-22, routes) | `PATCH` unknown design `/nets/N1%00` vs `/nets/N1`; ERC invalid report on unknown design | `422` vs `404`; ERC invalid → 422 on any id | no leak: the 422 depends on the input only, never on the design or tenant |

## Planted defects (reviewer's own; each alone in a fresh `git archive HEAD` copy; whole task file, `-x`)

| # | Defect (one line) | KILLED / SURVIVED | First failing test |
|---|---|---|---|
| Q01 | `_depth_ok` counts the inside-string parts (`[1::2]`) | KILLED | test_erc_hostile_reports_are_catalogued_refusals |
| Q02 | escape-pair pass removed (`"".join(text.split('"')[::2])`) | **SURVIVED** | — (PR-023) |
| Q03 | object cap ×10 | KILLED | test_erc_guard_is_linear_at_the_size_limit |
| Q04 | `except ErcReportInvalid: raise` removed | KILLED | same |
| Q05 | `parsed=parsed` not passed to `ingest_in` (double parse) | SURVIVED — equivalent (pre-parse still refuses invalid input first; performance only); replaced by Q05b | — |
| Q05b | `parsed = None` in `ingest` (parse inside the transaction) | KILLED | test_erc_guard_is_linear_at_the_size_limit |
| Q06 | `MAX_BODY_DEPTH = 18` | KILLED | test_deep_json_in_a_body_is_refused_and_the_design_stays_readable |
| Q07 | `_unstorable` does not increase depth | KILLED | same |
| Q08 | node cap ×10 | KILLED | same |
| Q09 | DB CHECK `{17 to last}` | KILLED | same |
| Q10 | `NET_NAME` dot-segment lookahead removed | KILLED | test_net_names_with_slash_are_addressable |
| Q11 | DB CHECK dot-segment alternative removed | KILLED | same |
| Q12 | `NetName` without pattern | KILLED | test_nul_in_path_parameters_is_a_catalogued_refusal |
| Q13 | `DomainName` without pattern | KILLED | same |
| Q14 | SC-03 `if no_domain:` → `if False:` | KILLED | test_sc03_crossing_with_unknown_isolation_groups_is_unknown |
| Q15 | `_depth_ok` `peak > MAX_DEPTH + 1` (off by one) | **SURVIVED** | — (PR-023) |
| Q16b | `_unstorable` no longer checks dict keys (`pass`) | KILLED | test_text_with_nul_or_lone_surrogate_is_refused_on_every_write |
| Q17 | `RefdesP` without pattern | KILLED | test_nul_in_path_parameters_is_a_catalogued_refusal |

(Q16, the same as Q16b but leaving an empty `if` body, did not compile and is not counted.) 17 effective plants: 14 KILLED,
1 equivalent, 2 SURVIVED (Q02, Q15).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| R3-parse-in-tx "KILLED (after the test was added)" | Q05b: `1 failed, 31 passed :: test_erc_guard_is_linear_at_the_size_limit` | yes |
| R3-dbjsoncheck "DB depth CHECK off — KILLED" | Q09 (one level weaker, a stricter plant): `1 failed :: test_deep_json_in_a_body_is_refused_…` | yes |
| R3-path-domain "domain name untyped — KILLED" | Q13: `1 failed :: test_nul_in_path_parameters_is_a_catalogued_refusal` | yes |
| Probe "10 MiB … refused in ≤ 0.52 s through the API" | my 10 MiB API runs: 0.14–0.72 s | yes in order of magnitude (shared CPU) |
| §2 sweep "every jsonb column written from a request" bounded | true for depth; the 64 KiB size bound exists only in the DB → PR-021 | partly |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S6-SCH-021 | MINOR | `migrations/sql/0042_s6sch_schematic.sql:119` (CHECK `octet_length(rules::text) <= 65536`); `src/peep/api/models_schematic.py:203` (`NetClassIn.rules`, no size bound) | The round-3 CHECK added a 64 KiB size limit on `net_class.rules` that the edge does not enforce: a body within 17 levels and 20 000 values but over 64 KiB reaches the database and fails as an unmapped `CheckViolation` → 500 INTERNAL_ERROR (`api/errors.py` `on_unexpected`). Nothing is stored, the design stays readable. LS-12 / LS-17 (the neighbour case of the PR-014 fix) | P6b: `{"x": "a"*70000}`, `{"x": ["abcdefghij"]*19000}`, 5 MB string → `RAISED CheckViolation: new row for relation "net_class" violates check constraint "net_class_rules_check"` | Refuse at the edge with REQ_SCHEMA_INVALID when the serialised `rules` exceed 64 KiB (or map `net_class_rules_check` to REQ_SCHEMA_INVALID in the constraint map); add the 70 000-char case to `test_deep_json_in_a_body_is_refused_…` | PR-S6-SCH-014 | NEW |
| PR-S6-SCH-022 | MINOR | `src/peep/api/routes/schematic.py:376-377` (`cross-probe` `path`, `electrical_design` query parameters: length only); `schematic/crossprobe.py:100-105` | NUL in a query parameter of `GET /revisions/{id}/cross-probe` reaches PostgreSQL → 500. The PR-015 sweep covered path parameters only; `refdes` and `net` are safe (pattern / compared in Python) | P6: `?path=abc%00`, `?electrical_design=X%00&refdes=R1`, `?net=N1&electrical_design=GD%00` → `RAISED DataError: PostgreSQL text fields cannot contain NUL (0x00) bytes` | Give `electrical_design` the design-name pattern and `path` a pattern without control characters (or refuse NUL/surrogates in `probe`); add the three cases to `test_nul_in_path_parameters_is_a_catalogued_refusal` | PR-S6-SCH-015 | NEW |
| PR-S6-SCH-023 | MINOR | `tests/db/test_s6sch_api.py` `test_erc_guard_is_linear_at_the_size_limit`, `test_erc_hostile_reports_are_catalogued_refusals`; code `src/peep/schematic/erc_parse.py:58`, `:63` | Two parts of the PR-013 guard can be broken without a test failing (LS-01): (a) the escape-pair pass — without it an escaped quote flips the inside/outside parity and a deep report passes the pre-scan (only `json`'s RecursionError backstop then refuses it, with the wrong reason); (b) the depth boundary (32 vs 33) | Q02, Q15 SURVIVED; P2 hidden depth: HEAD `nested deeper than 32 levels`, Q02 `_depth_ok → True`, `not JSON (RecursionError)` | Add a report with an escaped quote in a string before deep nesting and assert the reason `nested deeper than 32 levels`; add depth 32 accepted / 33 refused | PR-S6-SCH-013 | NEW |
| PR-S6-SCH-024 | OBSERVATION | `src/peep/schematic/erc.py:150` comment "no DB connection held while parsing" | The parse runs outside the transaction (verified: `idle`), but the request's connection is already open (`api/deps.py` `session` opens it before the route). The claim in the comment is too strong; N-22 says "before the database transaction is opened", which is right | P2 spy: `[('idle', 1)]` | Reword the comment ("no transaction open") | — | NEW |
| PR-S6-SCH-025 | OBSERVATION | `src/peep/schematic/erc_parse.py:42` (`MAX_OBJECTS` counts objects only) | Arrays and scalars are not counted: a valid 10 MiB report of 3.5 M empty arrays is stored (`201` in 0.89 s). Consistent with N-22 ("memory not tightly bounded; RSS limit at the sandbox hook-up"); listed so the hook-up sets that limit | P2 API `small_arrays_valid 0.89s 201` | Keep the N-22 note; optionally count arrays in the pre-scan (`[` count) | PR-S6-SCH-018 | NEW |
| PR-S6-SCH-026 | OBSERVATION | `tasks/S6-SCH/DECISIONS.md:42` (S6SCH-N-20 "PROPOSED"); RESULT_r3 §4 | The owner answered "Allow '/' in net names" (A-93, in force per the lead); N-20 is still PROPOSED and A-93 is not in the owner-answer table (LS-06) | DECISIONS / RESULT_r3 §4 | Lead records A-93 and marks N-20 APPROVED (records only) | — | NEW |

## Acceptance-criteria check

| AC (brief "Done when") | Status | Note |
|---|---|---|
| 1. T-SCH-05…11 pass through the API | MET | 34 passed |
| 2. Seven shared tests pass; planted defects KILLED | MET with gaps | all pass; 14/17 round-3 plants killed, 1 equivalent, 2 survive (PR-023, MINOR) |
| 3. DR-021, DR-022 rows; OI-150 closed with tests | MET | unchanged |

## Validation-claims check

RESULT_r3 test counts, the two shared tests, ruff and the three re-run plant entries reproduce. The 10 MiB timing claim
reproduces in order of magnitude. Too strong: §2 "every jsonb column written from a request" is bounded at the edge (size
is DB-only: PR-021), and the `erc.py:150` comment (PR-024).

## Items the reviewer could not verify

Full suite (CI); the S6-INTEG sandbox hook-up and its RSS limit (not built here); behaviour on PostgreSQL versions other than
the local one for `jsonb_path_exists(… strict $.**{16 to last} …)` (the CHECK is version-sensitive syntax, PG ≥ 12).

## Decisions the reviewer believes need the owner

None. (N-20 needs only the record of the owner's existing answer A-93: PR-026.)

## New lesson

LS-new (fits LS-17, as a sub-rule): when a fix adds a database CHECK limit, the same limit must be enforced at the API edge
with a catalogued code, or the CHECK becomes a new 500 (PR-S6-SCH-021).
