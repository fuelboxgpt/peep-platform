# Review — S4-NPCW-FIX — records fix round r1 (DR-079, owner answers N-01, N-02, R1–R3) — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent, no part in the authoring (`task-reviewer`, Opus; DR-061), 2026-12-15 |
| Reviewed branch / commit | `task/S4-NPCW-FIX` at `e9c2056`; change set reviewed `724037b..e9c2056` (`9629346` owner answers after r1, `e9c2056` author's records fix round). Work copy: `git worktree add /tmp/rev-S4NPCWFIX-r2 e9c2056` |
| Inputs read | The change set `git diff 724037b..e9c2056` (9 files: `docs/adr/DR-079.md`, `register_data.py`, `csv/ADR.csv`, `csv/Open_issues.csv`, `T_governance.md`, `PEEP_Registers.xlsx`, `tasks/HANDOFF.md`, `tasks/S4-NPCW-FIX/DECISIONS.md`, `tasks/S4-NPCW-FIX/RESPONSE_r1.md`), each in full or by its changed rows. Files the changes touch: `docs/architecture/registers/build_registers.py` (generator of the CSV, Part T and xlsx — regenerated to check drift); `tests/contracts/test_registers_in_sync.py` (the test that checks ADR file vs register; used for plants); `tasks/S4/DECISIONS.md` Q-5 (the owner answer DR-079's status cites); `tasks/S4-NPCW-FIX/REVIEW_claude_S4NPCWFIX_r1.md` (the round-1 findings this round closes — own task's prior review); `packages/fixtures/methods.npc@1.0.0…1.3.0.json`, `packages/fixtures/topo.inverters@2.17.0.json`, `@2.20.0.json`, `src/peep/analysis/methods/kernels/loss_switching_npc3l_v2_0_0.py` (to check the facts DR-079 items 1, 2, 5 now state); existence of the files named in DR-079 "Source"; `tasks/S4-NPCW-FIX/RESULT_r1.md` lines on branch base and package commits (HANDOFF claims); `/tmp/dash/*.json` (dashboard output, whether it reads DR-079). Author's `RESPONSE_r1.md` and the commit message of `e9c2056` read after my own runs |
| Outcome | **ACCEPT_WITH_OBSERVATIONS** — no CRITICAL or MAJOR finding. PR-S4NPCWFIX-001 VERIFIED_CLOSED. One new MINOR records finding (PR-S4NPCWFIX-007: DR-079 item 1 misstates the content of `methods.npc` 1.3.0) and three observations. An AI review never approves; the owner decides and merges |

## Validation runs (quoted)

No code, package or test changed in `724037b..e9c2056`, so the full suite is not run (caller's instruction, DR-087).

| # | Command | Real output |
|---|---|---|
| 0 | `bash tools/ci/change_scope.sh 724037b e9c2056` | `records` |
| 1 | records checks (DR-087): `pytest -q tests/contracts tests/golden` (worktree `src/` on `PYTHONPATH`) | `914 passed in 50.21s` |
| 1b | `python3 tools/dashboard/status.py /tmp/dash` | exit 0; writes `blockers.json decisions.json gates.json graph.json phases.json reviews.json tasks.json` (the dashboard reads task records, not the register rows changed here) |
| 2 | `ruff check src tests migrations tools` | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates (every CSV under `registers/csv/`) | no duplicates: ADR 87, Open_issues 109 (was 108; + OI-207), Reconciliation 118, Open_decisions 33, the rest unchanged |
| 5 | migration chain | no migration in the change set (not re-run) |
| 6 | generated files in sync: `python3 docs/architecture/registers/build_registers.py` in the worktree | `recon 118 adr 87 decisions 33 issues 109`; `git status`: only `PEEP_Registers.xlsx` differs in bytes; cell-by-cell compare with openpyxl of all 13 sheets against the committed file: `diff rows 0` (zip metadata only). CSV and `T_governance.md` byte-identical |
| 7 | ADR status word vs register status word, every `docs/adr/DR-*.md` | one mismatch, `DR-048` (`Items APPROVED` parse), not in this change set; DR-079: `PROPOSED` / `PROPOSED` |

## Known bug types (from the brief)

The brief's KB-1…KB-5 are about the kernel, builder and battery test; none of those files changed in this round, so
their shared tests are unchanged since r1 (run in r1 with planted defects, all caught). Here they ran only inside
run 1 (`914 passed`; the DB API tests are not in the records set). The relevant bug type for a records round is
"ADR file and register row disagree", whose shared test is `tests/contracts/test_registers_in_sync.py`; see the plants below.

## Probes (P1…P8, `tasks/README.md`)

The change is records only; the probes are checks of each record against its source, not API calls.

| Probe | What was checked | Real output | Defect? |
|---|---|---|---|
| P1 record vs owner answer N-01/N-02 | `DECISIONS.md` N table Status column; DR-079 status and item 2 | both rows `APPROVED (a) as built (owner, 2026-12-15, end-of-task card after review r1)`; DR-079 status `…S4NPCWFIX-N-01 and N-02 (a) APPROVED 2026-12-15…`; item 2 no longer says "PROPOSED" for N-01 | no |
| P2 record vs owner answer R1 | OI-206 in `register_data.py` / CSV | description adds "Revision 1.2.0 also stays selectable for new designs (owner S4-NPCW-FIX R1 a, …): … about 15 % low on the test design (700/800 V), and no run note says so"; options (c) run note, (d) mark superseded added for S5; status `…; R1 (a) of 2026-12-15: 1.2.0 stays selectable for new designs with no note; a warning or hiding it is S5 work`; gate `S5` unchanged | no |
| P3 record vs owner answer R2 | gates of the nine OIs | OI-082 `S5 planning (re-gated from S4 or later, owner S4-NPCW-FIX end-of-task card R2 a, 2026-12-15)`; OI-086, -087, -099, -130, -131, -142, -145, -146 `S5 planning (re-gated from S4, …R2 a, 2026-12-15)`; each status keeps its old text and appends the Q-3 wording. Exactly the nine the owner named; no other row changed | no (but see PR-S4NPCWFIX-008) |
| P4 record vs owner answer R3 | new OI-207 | `OI-207, "Which DC voltage(s) the NPC DC-link capacitor ripple current must evaluate (PR-S4NPCWFIX-006, owner R3 a)", Lead, S5, OPEN — … R3 (a) of 2026-12-15: records only now`; options (a) evaluate both voltages, (b) keep V_dc,lo with an argument; DR-079 item 2 points to it | no |
| P5 PR-001: closure gate | DR-079 file and register `Closure gate` | identical in both: `S4-NPCW merge (items 1-5 as first built); S4-NPCW-FIX merge and S4-REVIEW round 2 approval (item 2 and the S4-NPCW-FIX parts of items 1 and 5)` | no |
| P6 PR-001: Source | file and register Source; files exist | both list the S4-NPCW-FIX brief, DECISIONS, RESULT_r1, `build_s4npcwfix_packages.py`, `loss_switching_npc3l_v2_0_0.py`, `test_s4npcwfix_packages.py`, `test_s4npcwfix_api.py`; all seven exist at `e9c2056` | no |
| P7 PR-001: items 1, 2, 5 and layout | DR-079 file vs register Decision text; facts vs packages | Same item layout in both (register's separate item (6) folded into item (2)). Item 5: seventh kernel `loss_switching_npc3l_v2_0_0.py`, 1.0.0 unchanged — true (`ls kernels`). Item 2: N-02 refusal — true (kernel line 202 `if v_comm <= 0 or v_comm < v_dc: return "PARAM_RANGE_VIOLATION"`). Item 1 topology part — true (2.20.0 holds only `inv.npc3l` 1.3.0; versus 1.2.0 the only difference is SWITCHING_LOSS `^1.0` → `^2.0`, change_class MINOR). Item 1 method-package part — **wrong**: `methods.npc@1.3.0.json` methods `[('loss.switching_npc3l', '2.0.0')]` only; its label: "1.0.0 stays in methods.npc 1.1.0, the other methods in 1.0.0–1.2.0" | **yes, PR-S4NPCWFIX-007** |
| P8 status words | DR-079 file and register start with `PROPOSED`; no APPROVED word leads; status cites Q-5 a | `ADR Status => PROPOSED (…)`, `REG Status => PROPOSED (…)`. Condition reads "stays PROPOSED until the S4-NPCW-FIX merge and the S4-REVIEW round 2 approval"; Q-5 says "DR-079 stays PROPOSED until the Q-1 fix is merged" | no (see PR-S4NPCWFIX-009) |

## Planted defects (reviewer's own, records)

Each plant alone in the worktree, restored with `git checkout -- .` after; "regen" = generator re-run so the generated
copies are consistent with the plant (the way a careful author would ship it). Tests run:
`pytest -q tests/contracts/test_registers_in_sync.py` (P4 also the whole records set).

| # | Defect planted | Tests run | KILLED / SURVIVED | First failing test |
|---|---|---|---|---|
| 1 | register DR-079 status `PROPOSED` → `APPROVED`, no regen | register sync | KILLED | `test_generated_markdown_matches_register_data[T_governance.md]` (+ CSV, ADR vs register) |
| 1b | same, regen | register sync | KILLED | `test_adr_file_status_and_gate_match_the_register[DR-079]` |
| 2 | ADR file closure gate back to `S4-NPCW merge` (the r1 PR-001 state) | register sync | **SURVIVED** | — (gate check compares only the first token and gate codes; see PR-S4NPCWFIX-010) |
| 3 | OI-086 gate back to `S4`, no regen | register sync | KILLED | `test_generated_markdown_matches_register_data[T_governance.md]` |
| 3b | same, regen | register sync | SURVIVED | — (no test pins owner answer R2; expected for records) |
| 4 | OI-207 row duplicated, regen | register sync; then `tests/contracts tests/golden` | **SURVIVED** | — (`914 passed`; generator prints `issues 110`; no duplicate-ID test; PR-S4NPCWFIX-010) |
| 5 | ADR file status `PROPOSED` → `APPROVED` | register sync | KILLED | `test_adr_file_status_and_gate_match_the_register[DR-079]` |
| 6 | OI-207 row removed, regen | register sync | SURVIVED | — (records content; expected) |
| 7 | OI-206 R1 sentence removed from status, regen | register sync | SURVIVED | — (expected) |
| 8 | DR-079 register Source: S4-NPCW-FIX files removed, regen | register sync | SURVIVED | — (expected) |
| 9 | ADR file status `PROPOSED` → `ACCEPTED` | register sync | KILLED | `test_adr_file_status_and_gate_match_the_register[DR-079]` |
| 10 | `DECISIONS.md` N-01 status back to `PROPOSED` | register sync | SURVIVED | — (no test reads task DECISIONS; expected) |

Status words are guarded (1, 1b, 5, 9 KILLED); record content (gate text, sources, owner answers in OI rows) is not,
which is normal for records and is why each was checked by hand above. Plants 2 and 4 are tooling gaps of a test
outside this change set (PR-S4NPCWFIX-010).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| `e9c2056` message: `pytest -q tests/contracts tests/golden` → `914 passed in 50.15s` | `914 passed in 50.21s` | yes |
| `e9c2056` message: `python3 tools/dashboard/status.py /tmp/dash` → exit 0 | exit 0 | yes |
| `RESPONSE_r1.md`: CSV, `T_governance.md`, xlsx regenerated from `register_data.py` | generator re-run: CSV and Part T byte-identical; xlsx 0 cell differences | yes |
| `RESPONSE_r1.md` PR-001 row: "item 1 names methods.npc 1.3.0 …" | named, but with the wrong content (PR-S4NPCWFIX-007) | partly |
| `HANDOFF.md` 0-now: r1 "13/13 reviewer plants KILLED", base `0ce6a56` (PR #71) | r1 review: "13 of 13 KILLED"; RESULT_r1: "from `main` `0ce6a56` (PR #71)" | yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S4NPCWFIX-001 | MINOR | `docs/adr/DR-079.md`; register row DR-079 | Closure gate, Source, items 1, 2, 5, one layout in file and register, wrapped line, status PROPOSED: all done as recommended | P5–P8 above; `test_adr_file_status_and_gate_match_the_register[DR-079]` passes; file and register gate strings identical | — (the content error introduced in item 1 is raised separately as -007) | PR-S4NPCWFIX-001 | VERIFIED_CLOSED |
| PR-S4NPCWFIX-007 | MINOR | `docs/adr/DR-079.md` item 1; `register_data.py` DR-079 Decision item (1) (and generated CSV, Part T, xlsx) | The new sentence says "S4-NPCW-FIX adds `methods.npc` 1.3.0 (`methods.npc` 1.1.0 plus `loss.switching_npc3l` 2.0.0)". Package 1.3.0 holds **only** `loss.switching_npc3l` 2.0.0; the other five NPC methods stay in 1.1.0 (the package's own label says so). Read as written, the ADR says 1.3.0 carries six or seven methods | `methods.npc@1.3.0.json` methods: `[('loss.switching_npc3l', '2.0.0')]`; label "1.0.0 stays in methods.npc 1.1.0, the other methods in 1.0.0–1.2.0" | Records only, file and register alike: "`methods.npc` 1.3.0 (only `loss.switching_npc3l` 2.0.0; the other methods stay in 1.1.0)"; regenerate. Before merge, or carried by S4-REVIEW round 2 where DR-079 is decided | — | NEW |
| PR-S4NPCWFIX-008 | OBSERVATION | register Open_issues OI-134 | One more OPEN item still has gate "S4": OI-134 part (b), "the freeze listing of UNKNOWN generated coordinates" (`(a) CLOSED …; (b) OPEN — re-gated to S4, PROPOSED (owner question Q-5)`). Neither Q-3 nor R2 named it (r1's PR-S4NPCWFIX-004 missed it because the row starts "(a) CLOSED"). The author correctly re-gated only the nine the owner named | scan of all OPEN rows whose gate contains "S4" and not "S5": only `OI-134 \| S4 \| … (b) OPEN — re-gated to S4` | Owner question below; no change in this task | — | NEW |
| PR-S4NPCWFIX-009 | OBSERVATION | DR-079 status and closure gate (file and register) | The condition is now "stays PROPOSED until the S4-NPCW-FIX merge **and the S4-REVIEW round 2 approval**"; Q-5 a reads "DR-079 stays PROPOSED until the Q-1 fix is merged". The addition is stricter, not looser, and matches CLAUDE.md (nothing APPROVED unless the owner approves) and the HANDOFF plan ("DR-079 decided there"). Noted so the owner sees that merging alone will not flip DR-079 | `tasks/S4/DECISIONS.md` line 21; DR-079 Status / Closure gate | None; the owner confirms when deciding DR-079 at S4-REVIEW round 2 | — | NEW |
| PR-S4NPCWFIX-010 | OBSERVATION | `tests/contracts/test_registers_in_sync.py`, `build_registers.py` (not in the change set) | (a) The ADR-vs-register gate check compares only the first word and the gate codes, so an ADR file whose gate drops the second half of the register's gate passes (plant 2 — exactly the r1 PR-001 shape). (b) No test or generator check refuses a duplicate register ID (plant 4: `914 passed`, generator prints `issues 110`) | plants 2 and 4 above | Candidate for the OI-195 test-maintenance task: compare the full gate string (normalised) and assert unique IDs per table. No change in this task (code scope) | — | NEW |

No CRITICAL or MAJOR finding. Minor wording differences between file and register (register item 2 drops "30 unknowns",
kept in item 1; register item 4 drops "T_j ≤ T_j,max − margin") change no fact and are not raised.

## Acceptance-criteria check (this round)

| AC | Status | Note |
|---|---|---|
| PR-S4NPCWFIX-001 fully closed (file and register consistent: gate, source, items 1/2/5, status PROPOSED) | MET | P5–P8; content error in item 1 raised as -007 |
| N-01, N-02 recorded APPROVED (a) | MET | DECISIONS N table; DR-079 status |
| R1 (a) recorded in OI-206 | MET | P2 |
| R2 (a): the nine OIs re-gated to S5 planning, nothing else | MET | P3; diff of Open_issues touches exactly those nine plus OI-206, OI-207 |
| R3 (a): new OI-207, gate S5 | MET | P4 |
| ADR status words match register; no duplicate IDs | MET | runs 4, 7 |
| Records-only commit with the DR-087 checks in its message | MET | run 0; `e9c2056` message quotes both checks |

## Validation-claims check

The fix round claims only the two records checks; both reproduce (914 passed; dashboard exit 0). No test, simulation
or physical validation is claimed for the record changes.

## Items the reviewer could not verify

- That the owner's end-of-task card answers were exactly "all (a)": I see only the record in `DECISIONS.md`
  (`9629346`, written by the authoring session), not the owner's own message.
- The DB API tests (KB-1…KB-3, KB-5) were not re-run in this round; nothing they exercise changed since r1.

## Decisions the reviewer believes need the owner

1. **PR-S4NPCWFIX-007, when to correct the DR-079 item 1 sentence.** (a) Recommended: one more records-only commit on
   this branch before the PR is opened ("`methods.npc` 1.3.0 (only `loss.switching_npc3l` 2.0.0)"). Impact: DR-079 goes
   to S4-REVIEW round 2 correct. (b) Leave it to S4-REVIEW round 2. Impact: the stage reviewer finds it again.
2. **PR-S4NPCWFIX-008, OI-134 (b) (freeze listing of UNKNOWN generated coordinates), still gated "S4".** (a)
   Recommended: re-gate to "S5 planning" like the nine of R2, records only (in this PR or in S4-REVIEW round 2 records).
   Impact: no OPEN issue passes its gate unnoticed at S4 exit. (b) Decide it at S4 exit as its own question. (c) Leave
   it. Impact: an OPEN issue with a passed gate.
3. **PR-S4NPCWFIX-010, register test gaps.** (a) Recommended: add both checks (full gate string, unique IDs) to the
   OI-195 test-maintenance task. (b) Leave as is; reviewers keep checking by hand.
