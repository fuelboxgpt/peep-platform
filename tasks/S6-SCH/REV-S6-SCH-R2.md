# Review — S6-SCH — electrical design repository, SC-01…SC-10, ERC ingestion, scaffold, cross-probe — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-18/19 |
| Reviewed branch / commit | `task/S6-SCH` @ `4f2a399`, round-2 diff `27aa8eb..4f2a399` (21 files) |
| Inputs read | Round-2 change set in full: `src/peep/schematic/erc_parse.py` (new), `erc.py`, `checks.py` (`sc03`, `xg1_findings`), `revision_port.py` (`serialise`), `service.py` (`NET_NAME`), `api/models_schematic.py` (`SchIn`), `api/routes/schematic.py` (net routes), `design_model/revision_port.py` (`net_natures`), migration `0042` (net-name CHECK), `tests/db/test_s6sch_api.py` (round-2 tests and KB-2 rewrite), `tests/db/test_s2st_api.py`, `tests/db/test_ph05_stage_r1_fix1.py`, register rows ADR-110 / OI-261, ADR-110 file, `DECISIONS.md`, `RESULT_r1.md` row. Touched files: `revision/evidence.py` `read_artifact` (called by `serialise` for the native project sha256); `migrations/sql/0002_wp4a_knowledge.sql` `terminal_def.nature` (NOT NULL, read by `net_natures`); `design_model/structure.py:732,817` (topology net paths can be renamed — bears on the X-stale "equivalent" claim); `service.py` `design_row`, `_optional_id`, `set_domain_nets` (ERC transaction scope; NUL path probe). Sources: `TASK_BRIEF.md`, `REV-S6-SCH-R1.md`, `tasks/LESSONS.md`, CLAUDE.md. `RESULT_r2.md` read only after the probes and plants below were run |
| Outcome | **REWORK_REQUIRED** (2 MAJOR, both new in this round; all 3 round-1 MAJOR verified closed) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/db/test_s6sch_api.py` | `31 passed in 51.00s` |
| 1b | `pytest -q tests/db/test_s2st_api.py::test_every_get_route_answers_404_for_an_unknown_id "tests/db/test_ph05_stage_r1_fix1.py::test_p5_an_upgrade_from_0030_names_the_asil_writers_of_existing_tag_changes_as_authors"` (shared CI tests, lead request) | `2 passed in 6.64s` |
| 1c | `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` (OpenAPI up to date, register sync / duplicates, migration heads) | `1 failed, 1446 passed, 1 skipped` — the one failure is the known base failure `test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` |
| 2 | `ruff check src tests migrations tools` (ruff 0.17.8, the pin) | `All checks passed!` |
| 3 | OpenAPI check | in 1c (`tests/api/test_api_contract.py` passed) |
| 4 | register IDs: duplicates | in 1c (`test_registers_in_sync.py` passed); OI-261 inside the reserved block OI-261…265 |
| 5 | migration chain, one head | in 1c (`test_migration_heads.py` passed); 0042 edited in place — acceptable, 0042 is not merged anywhere yet |

Full suite not run (review rules: shared cores; CI runs it on the PR).

## Round-1 findings verified

| R1 finding | Round-2 claim | Reviewer verification | Closure |
|---|---|---|---|
| PR-S6-SCH-001 MAJOR (all-UNKNOWN isolation crossing passed) | FIXED | P1 probe: HV↔HV domains, no groups → `FINDINGS [('SC-03','UNKNOWN','R1','R1 spans 2 power domains; the isolation group of net X, Y is UNKNOWN: the crossing cannot be checked'), …]`; one domain without group → `PASS []`; two domains same group → `PASS []`. Plant P05 (round-1 condition) KILLED. Neighbour case → PR-S6-SCH-017 | VERIFIED_CLOSED |
| PR-S6-SCH-002 MAJOR (hash omits native project / snapshot; KB-2 test misses field omissions) | FIXED | KB-2 test now enumerates every column of every `COPY_TABLES` table from `information_schema`; each is edited alone or excluded with a reason. Exclusions checked: `*_kind` (constant, CHECK-tied to the id), `pin_instance.symbol_instance_id` (parent key, pins serialised under refdes/unit), `no_connect.actor_id` (audit), `sync_snapshot.created_at` (per-run) — all justified. Native project by sha256 through WP2 `read_artifact` (re-hashed, so a tampered artefact fails closed with ARTIFACT_HASH_MISMATCH); current snapshot by its two hashes; child gets its own snapshot row (asserted). Plants P12 (native sha → constant), P13 (current snapshot → None), P18 (barrier back to `DISTINCT refdes`) all KILLED | VERIFIED_CLOSED |
| PR-S6-SCH-003 MAJOR (ERC parser raw exceptions) | FIXED | All 20 hostile reports in the test give 422; P01–P04 KILLED. But the new depth pre-scan is itself unbounded in time → PR-S6-SCH-013 (MAJOR, new) | VERIFIED_CLOSED (for the 500s); successor PR-S6-SCH-013 |
| PR-S6-SCH-004 MINOR (`/` in net names unaddressable) | FIXED (N-20) | P6: `DC/P`, `A/members/B`, `A/MEMBERS`, `nets`, `+5V` all addressable raw and `%2F`-encoded; `X/members`, `A/`, `A//B`, `/` refused 422. Dot segments not covered → PR-S6-SCH-016 | VERIFIED_CLOSED; neighbour PR-S6-SCH-016 |
| PR-S6-SCH-005 … 009 MINOR | tests added | Tests read and pass; author plants of R10/R14/R15/R20/hier-parent reported KILLED (not re-planted by me) | VERIFIED_CLOSED |
| PR-S6-SCH-010, 011 OBS | noted | — | VERIFIED_CLOSED |
| PR-S6-SCH-012 OBS → owner | A-87 / A-88 applied; OI-261 | Register ADR-110 item 5 APPROVED with A-87/A-88, rest PROPOSED (status words right, LS-06); OI-261 OPEN. P8 reference-product probe below | VERIFIED_CLOSED |

## Known bug types (from the brief)

| KB | Shared test | On the branch | Planted defect of this type (round 2) | Caught? |
|---|---|---|---|---|
| KB-1 pin on two nets | `test_pin_cannot_join_two_nets` | pass | not touched in round 2 (R1 plants R01/R02 stand) | — |
| KB-2 schematic not in hash / copy | `test_schematic_edit_changes_hash_and_copies` | pass | P12 native sha → constant; P13 current snapshot dropped; P18 barrier unit dropped | yes ×3 |
| KB-3 isolation crossing missed | `test_gate_net_reference_other_isolation_group_is_sc06` + new `test_sc03_crossing_with_unknown_isolation_groups_is_unknown` | pass | P05 round-1 SC-03 condition — KILLED; **P06 domain-less nets merged into one "domain" — SURVIVED** | partly → PR-S6-SCH-017 (MINOR: the surviving case is an UNKNOWN-only case whose intended answer is an owner question, not a known crossing) |
| KB-4 scaffold citable | `test_scaffold_cannot_be_cited` | pass | not touched in round 2 | — |
| KB-5 cross-tenant read | `test_second_tenant_cannot_read_design` | pass | not touched in round 2 | — |
| KB-6 refdes race | `test_concurrent_refdes_allocation_unique` | pass | not touched in round 2 | — |
| KB-7 missing creepage inputs pass SC-10 | `test_hv_net_without_class_is_sc10` | pass | not touched in round 2 | — |

## Probes (P1…P8) — through the API, inputs differ from the author's

| Probe | What was tried | Real output | Defect? |
|---|---|---|---|
| P1 UNKNOWN | (a) plain schematic: R1 N1–N2, R2 N2–N3, no domains, no classes; (b) R1 inside one domain without group, R2 across two domains of the same group; (c) R1 across two HV domains without groups | (a) `FINDINGS [('SC-03','UNKNOWN','R1'), ('SC-03','UNKNOWN','R2'), ('SC-10','UNKNOWN',None)×3]`; (b) `PASS []`; (c) `FINDINGS` SC-03 UNKNOWN + SC-10 | (c) correct; (a) message says "spans 2 power domains" with no domain at all, untested → PR-S6-SCH-017 |
| P2 hostile ERC, time | depth pre-scan on `\"` repeated (`b'\\"' * (n//2)`), direct `erc_parse.parse_report` | 20 000 B `1.39s`, 80 000 B `23.62s`, 320 000 B `414.02s` (quadratic); unterminated quote / `"` runs / `"\"` runs all ≤ 0.05 s | **yes** — PR-S6-SCH-013 |
| P2 hostile ERC, through the API | same input in `POST /electrical-designs/{id}/erc-results` | `10000 B: 422 ERC_REPORT_INVALID in 0.4s`; `40000 B: 422 ERC_REPORT_INVALID in 5.6s` (the request holds a DB transaction open the whole time: `ErcServiceImpl.ingest` opens the unit of work before `parse_report`) | **yes** — PR-S6-SCH-013 |
| P2 hostile ERC, memory | 10 MiB report whose one violation has `items` = `{}`×3.5 M / `0`×5 M | `maxrss 316 MB` → `INVALID … more than 200 items`; `463 MB` → `INVALID … items is not a list of objects` (counts checked after `json.loads` builds everything) | OBS — PR-S6-SCH-018 |
| P6 net names | `..`, `.`, `a/../b`, `a/./b`, `#PWR01`, `/`, `+5V`, `A/members/B`, `nets`, `A/MEMBERS`, `~{RST}`; PATCH and POST members raw, `%2F`-encoded and `%2E`/`%23`-encoded | `..`: create 201, raw → `405 METHOD_NOT_ALLOWED` / 404, only `%2E%2E` → 200; `.`: same; `a/../b`: raw → `404` (the client sends `/nets/b`), `a%2F..%2Fb` → 200; `#PWR01` raw 404 (fragment; client's job), `%23` → 200; `/` 422; the rest 200/201 | **yes** — PR-S6-SCH-016 |
| P6 NUL in path parameters | `%00` in `symbols/{refdes}/component`, `symbols/{symbol_ref}`, `power-domains/{name}/nets`, `cross-probe?refdes=`, `nets/{name}/members`; `%ED%A0%80` | only `PUT /electrical-designs/{id}/power-domains/A%00/nets` → raised `psycopg.DataError: PostgreSQL text fields cannot contain NUL (0x00) bytes` (500); the others 4xx | **yes** — PR-S6-SCH-015 |
| P6 nested request bodies | `POST …/net-classes` with `rules` nested 300 / 400 / 900 / 3000 levels | 300, 400: POST raised `PydanticSerializationError` (500) **after commit**: `stored=1`, then `GET /electrical-designs/{id}` raised `PydanticSerializationError` (500) on every read; `serialise` ok, `:check` 200. 900, 3000: `RecursionError` (500; at 900 raised inside the round-2 `SchIn._unstorable`), nothing stored | **yes** — PR-S6-SCH-014 |
| P8 XG-1 reference product | 2L VSI + DC link (`design()`): power-net oracle, then realise all, add a 2nd design realising a gate net, clear one, two nets on one power net | power nets `['sys#neg[dclink-1-DC_2W]', 'sys#pos[dclink-1-DC_2W]', 'sys/inverter[1]#MID[A]', '…#MID[B]', '…#MID[C]']` (5, matches F.6 via the binding merge); all realised → `{'passed': True, 'findings': []}`; 2nd design with one SIGNAL realisation → still passed; PWR0 cleared → `['XG-1: power net sys#neg[dclink-1-DC_2W] is realised by no schematic net']`; two nets → `SC-04 … realised by 2 nets of this design (PWR0B, PWR0C)` | no |
| P8 seam N-21 | `net_natures` read | runs `with as_module(c, "peep_wp4a")`, SELECT only on `wp4a.net_instance` / `net_membership` / `terminal_def`; `terminal_def.nature` is `NOT NULL CHECK (POWER, SIGNAL, THERMAL)`, so no NULL nature can slip past the POWER test; schematic module does not read wp4a tables itself | no (module boundary kept, read-only) |

## Planted defects (reviewer's own; each alone in a fresh `git archive HEAD` copy; whole task file run)

| # | Defect (one line) | Result | First failing test |
|---|---|---|---|
| P01 | `_depth_ok`: `depth > MAX_DEPTH` → `> MAX_DEPTH * 100000` | KILLED | test_erc_hostile_reports_are_catalogued_refusals |
| P02 | `json.loads(text)` without `parse_constant` | KILLED | same |
| P03 | `_text`: `if not _clean(value)` → `if False` | KILLED | same |
| P04 | item cap `if len(items) > MAX_ITEMS` → `if False` | KILLED | same |
| P05 | SC-03 back to `len(known) >= 1 and None in groups` | KILLED | test_sc03_crossing_with_unknown_isolation_groups_is_unknown |
| P06 | SC-03 `domains = {m.nets[n]["domain"] for n in nets}` (domain-less nets no longer "own domains") | **SURVIVED** | — (PR-S6-SCH-017) |
| P07 | XG-1 `if own == 0` → `if own < 0` | KILLED | test_xg1_power_nets_must_all_be_realised |
| P08 | XG-1 `elif POWER in kinds` → `elif False` | KILLED | same |
| P09 | XG-1 UNKNOWN-nature branch `if not kinds` → `if False` | KILLED | test_xg1_topology_net_of_unknown_nature_is_not_passed |
| P10 | XG-1 realised test reduced to `if t is not None` (stale counted) | SURVIVED (= author X-stale; see re-run) | — |
| P11 | `net_natures` without `merged_into IS NULL` | KILLED | test_xg1_power_nets_must_all_be_realised (+ unknown-nature test) |
| P12 | `serialise`: native sha256 → `True` | KILLED | test_schematic_edit_changes_hash_and_copies |
| P13 | `serialise`: `current_sync_snapshot` → `None` | KILLED | same |
| P14 | `NET_NAME` without `(?!.*/members$)` | KILLED | test_net_names_with_slash_are_addressable |
| P15 | `_unstorable` ignores dict keys | KILLED | test_text_with_nul_or_lone_surrogate_is_refused_on_every_write |
| P16 | DB CHECK `name !~ '(//|/$)'` (no `/members$`) | KILLED | test_net_names_with_slash_are_addressable |
| P17 | `_unstorable` without the surrogate check | KILLED | test_text_with_nul_or_lone_surrogate_is_refused_on_every_write |
| P18 | barrier serialisation back to `array_agg(DISTINCT s.refdes …)` | KILLED | test_schematic_edit_changes_hash_and_copies |

18 plants: 16 KILLED, 2 SURVIVED (P06 a real test gap, P10 the author's declared equivalent).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| E-depth "`MAX_DEPTH = 10**9` … KILLED run 2 (reason asserted)" | P01: `1 failed, 30 passed :: test_erc_hostile_reports_are_catalogued_refusals` | yes |
| X-merged "`net_natures` without `merged_into IS NULL` — KILLED" | P11: `2 failed` (power-nets test and unknown-nature test; the merged `…#P` shows as UNKNOWN nature) | yes |
| X-stale "SURVIVED — equivalent: a stale realisation points at a merged net" | P10: `31 passed` | yes for the result; the reason is incomplete: a realisation is also stale when the active net's path was renamed (`design_model/structure.py:732,817` update `net_path` on the same id). There the plant drops the "power net … is realised by no schematic net" line, but SC-04's stale finding keeps XG-1 failed, so pass/fail is unchanged — OBS PR-S6-SCH-019 |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S6-SCH-013 | MAJOR | `src/peep/schematic/erc_parse.py:44` (`_STRING`), `:48-55` (`_depth_ok`); `erc.py` `ErcServiceImpl.ingest` (transaction opened before the parse) | The "bounded, non-recursive" depth pre-scan is quadratic in time: `_STRING.sub` restarts at every `"`, and on an input of escaped quotes (`\"\"\"…`, no closing quote) each start scans to the end of the text and fails. The parser runs in the API worker thread (until the S6-INTEG hook-up, N-22 says "its own limits are the defence") inside an open DB transaction; the 10 MiB cap allows an input that would run for days (extrapolated from n²). Any member who can upload an ERC report can tie up workers and DB connections. LS-20 / LS-12; the DECISIONS N-22 / RESULT_r2 claim "bounded on its own" does not hold for time | P2: `20000 B 1.39s`, `80000 B 23.62s`, `320000 B 414.02s`; API `40000 B: 422 … in 5.6s` | Replace the regex pre-scan by a single linear pass (state: in-string, escape) that counts bracket depth outside strings, or run `json.loads` under a raised-but-bounded recursion budget; parse outside the DB transaction (parse first, then open the unit of work). Add a test: adversarial inputs (escaped quotes, unterminated string, `"` runs) at ~1 MiB must be refused in < 1 s | (successor of PR-S6-SCH-003) | NEW |
| PR-S6-SCH-014 | MAJOR | `src/peep/api/models_schematic.py:181` (`NetClassIn.rules: dict[str, Any]`), `:52-64` (`_unstorable`, recursive); no net-class delete/update route | A net class whose `rules` is nested a few hundred levels deep is stored, then the response and every later `GET /electrical-designs/{id}` fail with a raw `PydanticSerializationError` (500): the design becomes unreadable through the API, and a child draft copies the row. Deeper bodies (≈900+) make the round-2 `SchIn._unstorable` raise `RecursionError` (500). LS-12 ("never a 500"), and the round-2 sweep claim "every schematic request body" | P6 nested bodies: depth 300/400 `POST RAISED PydanticSerializationError stored=1 GET=RAISED PydanticSerializationError`; depth 900 `RecursionError in _unstorable` | Bound nesting (and size) of every free-form JSON field at the edge — e.g. in `SchIn` walk iteratively with a depth limit (say 16) and refuse deeper with REQ_SCHEMA_INVALID; or type `rules` as a flat map of scalars. Test: deep `rules` → 422 and the design still readable | — | NEW |
| PR-S6-SCH-015 | MINOR | `src/peep/schematic/service.py:111-114` (`_optional_id`) via `set_domain_nets` (`:400`); route `PUT /electrical-designs/{id}/power-domains/{name}/nets` | NUL in a path parameter reaches PostgreSQL: the round-2 NUL sweep covered request bodies only (LS-17 neighbour case of PR-S6-SCH-003) | P6: `PUT …/power-domains/A%00/nets` → raised `psycopg.DataError: PostgreSQL text fields cannot contain NUL (0x00) bytes` | Validate the `{name}` path parameter against the domain-name pattern (`Path(pattern=…)`) or in `set_domain_nets`; add the case to `test_text_with_nul_or_lone_surrogate_is_refused_on_every_write` | PR-S6-SCH-003 | NEW |
| PR-S6-SCH-016 | MINOR | `src/peep/schematic/service.py:41` (`NET_NAME`), `migrations/sql/0042_s6sch_schematic.sql:149` (CHECK) | Net names with dot segments (`.`, `..`, `a/../b`, `a/./b`) are accepted but standard HTTP clients normalise dot segments before sending, so the net cannot be addressed unless the client percent-encodes the dots; worse, a client that sends `…/nets/a/../b` reaches net `b` — a PATCH/DELETE on the wrong net. Same defect class as PR-S6-SCH-004, left open by N-20 | P6: `..` raw → `405`/404, `%2E%2E` → 200; `a/../b` raw → 404 (request went to `/nets/b`) | Refuse a segment equal to `.` or `..` (start, end or between slashes) in `NET_NAME` and the DB CHECK; extend `test_net_names_with_slash_are_addressable` | PR-S6-SCH-004 | NEW |
| PR-S6-SCH-017 | MINOR | `src/peep/schematic/checks.py:176` (`domains = {… or ("no domain", n)}`), test `test_sc03_crossing_with_unknown_isolation_groups_is_unknown` | (a) A part between two nets that have **no power domain** fires SC-03 UNKNOWN; no test covers that case (plant P06 survives). (b) In a schematic without domains every two-pin part fires, and the message says "R1 spans 2 power domains" when it touches none. The conservative answer is in line with LS-10, but it is untested and the wording is wrong; whether domain-less nets should count as separate isolation domains is an owner question (below) | P1 (a): `FINDINGS [('SC-03','UNKNOWN','R1'), ('SC-03','UNKNOWN','R2'), …]`; P06 SURVIVED | Decide the rule (owner question 1); then test the two-domain-less-nets case and say "nets without a power domain" in the message | PR-S6-SCH-001 | NEW |
| PR-S6-SCH-018 | OBSERVATION | `src/peep/schematic/erc_parse.py` (`json.loads` before the count caps); DECISIONS N-22 | The item, violation and sheet caps are checked after `json.loads` has built the whole document; a 10 MiB report peaks at ~300–460 MB RSS. Acceptable for one upload; set a memory limit when the parser is registered in the S6-INTEG sandbox (N-22) and do not describe the parser as memory-bounded | P2 memory: `maxrss 316 MB`, `463 MB` | State the memory bound in N-22; give the sandbox operation an RSS limit | — | NEW |
| PR-S6-SCH-019 | OBSERVATION | `src/peep/schematic/checks.py` `xg1_findings` (current-realisation test), RESULT_r2 X-stale row | The "equivalent" reason covers merged nets only; an active net renamed in WP4A also leaves a stale realisation, where the plant changes the finding text but not pass/fail (SC-04 still fails XG-1). No change needed beyond correcting the reason, if wanted | Re-run table | Optional: one sentence in RESULT | — | NEW |
| PR-S6-SCH-020 | OBSERVATION | `src/peep/schematic/revision_port.py` `serialise` → `wp2_evidence.read_artifact` | Every content serialisation reads and re-hashes the whole native project artefact (fail-closed on tamper, which is good). With S6-KICAD projects of several MB this runs on every freeze/impact computation. Fine now; for S6-KICAD consider the stored `sha256` plus a periodic integrity check | Code reading | Backlog note with PR-S6-SCH-010 | — | NEW |

## Acceptance-criteria check

| AC (brief "Done when") | Status | Note |
|---|---|---|
| 1. T-SCH-05…11 pass through the API | MET | 31 passed |
| 2. Seven shared tests pass; planted defects KILLED | PARTIAL | all pass; 16/18 round-2 plants killed; P06 (KB-3 neighbour) survives (PR-017); hostile-input guard has its own time defect (PR-013) |
| 3. DR-021, DR-022 rows; OI-150 closed with tests | MET | unchanged from round 1 |

## Validation-claims check

RESULT_r2 test counts, the KB-2 column inventory, the shared-test results and the three re-run plant entries reproduce. Two
claims are too strong: N-22 / §1 PR-003 "bounded on its own" (time: PR-013; memory: PR-018) and §3.5 "Fixed for all
S6-SCH routes" for NUL (bodies only: PR-015; nesting: PR-014).

## Items the reviewer could not verify

Full suite (CI); the S6-INTEG hook-up (`parse_sandboxed`, not built here); the wording of the owner's A-88 card (I have the
lead's summary only: "every POWER topology net must be realised; UNKNOWN nature never passes"); whether a VIEWER-only member
can upload an ERC report (the route uses the read session dependency; round-1 scope, not probed).

## Decisions the reviewer believes need the owner

1. **Should a part between two nets that have no power domain at all count as an UNKNOWN isolation crossing (SC-03)?**
   Today it does, so a schematic without power domains gets one SC-03 UNKNOWN finding per part.
   (a, recommended) Yes, keep it (UNKNOWN is never a pass), but word the finding "nets without a power domain" and test it;
   (b) No — only nets that belong to a power domain take part in SC-03; nets without a domain are reported once by SC-10
   instead (fewer findings, but a part bridging HV and an undeclared net is then not reported by SC-03).
2. **Per-design "realises nothing" rule (S6SCH-N-21, PROPOSED).** The builder also fails XG-1 for each electrical design
   that realises no topology net, e.g. a second board that only carries housekeeping circuits. (a, recommended) Keep it
   and confirm it on the end-of-task card; (b) drop it — XG-1 then fails only when a power net is missing.

## New lesson

LS-new: a guard written to bound untrusted input (pre-scan, regex, validator) must itself be linear and non-recursive —
test it with adversarial inputs at the size limit under a time bound (PR-S6-SCH-013, PR-S6-SCH-014).
