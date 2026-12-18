# PLAN-S5-S9 — one stage plan for S5, S6, S7, S8 and S9

Status: PROPOSED (stage-planner on Opus, 2026-12-18). Nothing here is APPROVED until the owner answers
`OWNER_CARD.md`. Authority: Rev 3.0 `docs/architecture/src/S_roadmap.md` §S.3 S5–S9 and Parts H, I, J, K, L, O.14, P,
Q, R; `contracts/` for implementation. Process: `tasks/README.md` "Process from S4" and "Model routing and fast
reviews"; checklist `tasks/LESSONS.md` (LS-01…LS-21). Owner frame (18 Dec): 4 parallel builder chats, finish by
31 Dec, no change of quality rules, one review round unless MAJOR/CRITICAL.

## 1. Ground rules for every work package (WP)

- Built on **FIXTURE** data until the real input in §4 arrives; every FIXTURE row is labelled FIXTURE. No invented
  manufacturer data, standard clause values, MCU register data or creepage tables. A missing real input gives
  UNKNOWN / a refusal code, never a default (LS-10).
- Brief = `briefs/<ID>.md`; the builder copies it to `tasks/<ID>/TASK_BRIEF.md` on its branch and records the owner
  answers in `tasks/<ID>/DECISIONS.md` before code.
- Shared tests are written first (they fail or skip), go through the HTTP API or the service with the real database.
- Each new module writes only its own schema (`bom.*`, `sch.*`, `fw.*`, `pcb.*`, `sim.*`, `vv.*`, `integ.*`, `chg.*`,
  `ai.*`) and reads other modules through their ports (CLAUDE.md).
- Every new table: tenant column, RLS, grants, a second-tenant test (LS-04). Every new write path: a two-caller test
  (LS-13). Every freeze-relevant content table: included in the revision content hash and copied to the child draft
  (LS-03).
- Effort figures are working days for one chat incl. its one review round (S4 pace, re-estimated for the 18 Dec
  model routing).

## 2. Work packages in build order (IDs = `tools/dashboard/plan.json`)

D-n = earliest day after start (start = owner card answered, assumed 19–20 Dec). Risk/models per README table
(low = Sonnet+Sonnet, medium = Sonnet+Opus, high = Opus+Opus, stage = Fable).

| ID | Stream | Stage | Scope (micro-modules) | Depends on | Risk | Days | Earliest |
|---|---|---|---|---|---|---|---|
| S6-INTEG | A | S6 | Q.5 file pipeline; MM-16.01 tool registry, 16.02 capability matcher, 16.05 manual-import validator, 16.06 adapter SDK; `integ.tool*`, `integ.tool_execution`; MM-15.01 job record (NEW) | PLAN | high | 1.2 | D0–D1.2 |
| S6-SCH | C | S6 | MM-09.01–09.06, 09.08, 09.09: electrical design repository, symbols, refdes, connectivity, SC-01…SC-10, ERC ingestion, scaffold (DR-021), cross-probe; `comp.pin_map` (OI-150) | PLAN | high | 1.8 | D0–D1.8 |
| S6-BOM | B | S6 | MM-08.01–08.07 except the schematic rules: generator from assignments, effectivity, alternates, validator, diff, sourcing snapshot, CSV export; `comp.lifecycle_event` | PLAN | medium | 1.8 | D0–D1.8 |
| S7-CAT | D | S7 | MM-10.01 device catalogue + MM-04.09 package type (2 families, by silicon revision, errata); MM-10.09 toolchain registry (lockfile E link) | PLAN | low | 1.0 | D0–D1.0 |
| S5-REPLAY | A | S5 | Replay across a runtime upgrade (lockfile E, DR-062); OI-205 run-engine guard | S6-INTEG (lane order only) | high | 0.8 | D1.2–D2.0 |
| S7-BUILD | D | S7 | MM-10.10 CI build/test evidence ingestion, MM-10.06 timing/memory budgets (TB-01…10), MM-10.11 firmware release manifest | S7-CAT, S6-INTEG | low→**medium** | 1.0 | D1.2–D2.2 |
| S6-BOMSCH | B | S6 | MM-08.04 schematic rules: BOM ⇄ symbol instances (T-BOM-01, -02), XG-2 | S6-BOM, S6-SCH | medium | 0.5 | D1.8–D2.3 |
| S5-BENCH | A | S5 | B-01…B-05, NFR-004 load test, benchmark report; OI-145, OI-143, OI-195 | S5-REPLAY | low | 0.6 | D2.0–D2.6 |
| S5-OPS | B | S5 | Backup/restore drill (R.6, NFR-007), security hardening Q.2–Q.4 in the scope the owner picks; OI-050, OI-096, OI-151 | PLAN (moved to B) | medium | 1.0 | D2.3–D3.3 |
| S6-KICAD | C | S6 | MM-09.07 3-way sync (DR-024), KiCad adapter (DR-025) on the S6-INTEG SDK, lossy-field manifest, T-SCH-01…04, XG-1 | S6-SCH, S6-INTEG | high | 2.2 | D1.8–D4.0 |
| S8-SIM | D | S8 | MM-12.01–12.07 + MM-04.08: templates, scenarios, I-3 binder, one automated adapter (OD-SIM-1) + manual import, normaliser, validator, correlation | S7-BUILD, S6-INTEG | high | 1.8 | D2.2–D4.0 |
| S5-MIG | A | S5 | OD-05 legacy key register (E.13) as knowledge + import resolution; WP13 enum migration test | S5-BENCH, **OD-05 answer + legacy data** | high | 1.2 | D2.6–D3.8 |
| S5-REVIEW | A | S5 | Stage review, NFR-004…007 evidence | S5-MIG, S5-OPS, S5-BENCH, S5-REPLAY | stage | 0.4 | D3.8–D4.2 (Fable ≥ 22 Dec) |
| S6-REVIEW | C | S6 | Stage review, XG-1, XG-2 | S6-INTEG, S6-BOM, S6-BOMSCH, S6-KICAD | stage | 0.5 | D4.0–D4.5 |
| S8-VV | D | S8 | MM-13.01–13.09: plans, cases, benches, calibration, readiness gate, measurement ingestion, acceptance (guard band), deviations, coverage/RTM; XG-6 check | S8-SIM, S6-BOM | medium | 1.4 | D4.0–D5.4 |
| S7-ALLOC | C | S7 | MM-10.02 candidate evaluator, MM-10.03 CSP + MUS (DR-026), MM-10.08 BSP config generator, SC-07, XG-3, XG-4 | S7-CAT, S6-KICAD | high | 2.0 | D4.0–D6.0 |
| S8-PCB | B | S8 | MM-11.01–11.06: PCB record, stack-up, constraint compiler, creepage input resolver (DR-028), report ingestion, manufacturing package; XG-5 | S6-REVIEW | high | 1.5 | D4.5–D6.0 |
| S9-CC | A | S9 | WF-13 change requests (`chg.*`), G-CCB, G-CHG-VER; multi-product scale benchmark | S5-REVIEW, S6-REVIEW | low→**medium** | 1.0 | D4.5–D5.5 |
| S9-AI | D | S9 | MOD-17 UC-AI-1…4 as proposals only (DR-032), evaluation harness and gates (OD-AI-1), OI-077 | S8-VV (lane order), **OD-008 answer** | high | 1.3 | D5.4–D6.7 |
| S7-REVIEW | C | S7 | Stage review, XG-3, XG-4, HIL or deferral | S7-CAT, S7-BUILD, S7-ALLOC | stage | 0.4 | D6.0–D6.4 |
| S8-REVIEW | D | S8 | Stage review, XG-5, XG-6, G-07/G-08 matrix rows | S8-SIM, S8-VV, S8-PCB | stage | 0.5 | D6.0–D6.5 |
| S9-REL | B | S9 | MM-14.05 release service, release record, RELEASED BOM at release, effectivity, external signing request (DR-027, Q.6), XG gates wired into release | S8-PCB, S8-VV, S6-BOM | medium | 1.3 | D6.0–D7.3 |
| S9-REVIEW | B | S9 | Stage review: first product revision released with complete evidence | S9-REL, S9-CC, S9-AI | stage | 0.4 | D7.3–D7.7 |

Critical path: S6-SCH → S6-KICAD → S6-REVIEW → S8-PCB → S9-REL → S9-REVIEW ≈ 7.7 working days. With a 19–20 Dec start
and daily work this ends about 29 Dec, leaving two days of buffer for a MAJOR second round.

**Parallel at the start (day 0):** A S6-INTEG · B S6-BOM · C S6-SCH · D S7-CAT. All four only need this plan and the
owner card; nothing else is open on `main`.

## 3. Stage exit criteria (Rev 3.0 §S.3) and how each is reached

| Stage | Exit gate (roadmap) | Reached by | Real-world input; without it |
|---|---|---|---|
| S5 | NFR-004…NFR-007 measured and met | S5-BENCH (004, 005), S5-OPS (007 drill; 006 per owner card), S5-REPLAY, S5-MIG tests | Legacy WP3/WP13 data (OD-05); without it S5-MIG runs on a FIXTURE legacy set and the gate is CONDITIONAL |
| S6 | XG-1 and XG-2 pass on the reference product | S6-SCH (SC-04, XG-1 check), S6-KICAD (sync), S6-BOMSCH (XG-2) | A real KiCad schematic of the reference power stage; without it the gates pass on a FIXTURE KiCad design and the exit is CONDITIONAL (as S3) |
| S7 | XG-3, XG-4 pass; HIL timing test or documented deferral | S7-ALLOC (XG-3, XG-4), S7-BUILD (TB budgets, reproducible build) | Datasheets + errata for 2 MCU families; HIL board. Without them: FIXTURE devices, HIL deferral recorded |
| S8 | Validation-matrix rows G-07/G-08 VALIDATED (L5); simulated T_j correlates with G-08; one test execution traced in the RTM | S8-SIM (correlation), S8-VV (RTM, acceptance), S8-PCB (XG-5) | Calibration and measurement data (OD-13, Review Gate 2). Without them the rows stay below VALIDATED and the exit is CONDITIONAL |
| S9 | First product revision released through PEEP with complete evidence | S9-REL + S9-CC + S9-AI | A real product revision; without it a FIXTURE reference revision is released and the exit is CONDITIONAL |

The roadmap's phase-entry rule EC-1 (20-field specs approved for all micro-modules, §S.2, OI-060) is not met by this
plan; the briefs stand in for them. This is a departure, put to the owner (card G-2).

## 4. Real-world inputs (owner) — needed by

| Input | Used by | Needed by |
|---|---|---|
| OD-05 answer and the legacy WP3 catalogue / WP13 data (CP §4 register) — not in the repository | S5-MIG | 22 Dec |
| Datasheets + errata sheets, two MCU families, by silicon revision | S7-CAT (catalogue rows), S7-ALLOC | 22 Dec |
| A real KiCad (8+) project of the reference power stage / gate drive | S6-KICAD, S6-REVIEW | 23 Dec |
| Simulation tool decision (OD-SIM-1) and, for PLECS, a licence | S8-SIM | 22 Dec |
| IEC 60664-1 (or the edition you use) table values for creepage/clearance, from your licensed copy | S8-PCB | 26 Dec |
| Calibration + measurement data (one IGBT module, capacitor, core) | S8-VV, S8-REVIEW, S3 Review Gate 2 | 27 Dec |
| HIL reference board, or accept a deferral | S7-REVIEW | 27 Dec |
| AI data boundary (OD-008), labelled sets and thresholds (OD-AI-1) | S9-AI | 26 Dec |
| A real product revision to release | S9-REVIEW | 30 Dec |

## 5. Branches and merges

- Integration branches: `dev/S5` and `dev/S6` from `main` at start. `dev/S7` from `dev/S6` once S6-INTEG has merged
  into `dev/S6`; `dev/S8` from `dev/S7` likewise; `dev/S9` from `dev/S8` with `dev/S5` merged in.
- **Forward merges only:** `dev/S6 → dev/S7 → dev/S8 → dev/S9` (and `dev/S5 → dev/S9`) whenever a WP needs a merged
  WP of an earlier stage (e.g. S7-ALLOC needs S6-KICAD; S8-PCB needs S6-REVIEW). Never merge backwards; a stage-review
  fix is made on its own `dev/Sn` and merged forward.
- Task branch `task/<ID>` from its stage branch; PR into `dev/S<n>`; CI runs the full suite on that PR (ADR-091).
  The owner merges. After the stage review passes, PR `dev/S<n> → main` in order S5, S6, S7, S8, S9.
- One task PR merges at a time per integration branch; the next one rebases on it (or merges it in) before its CI.

## 6. Ownership — who writes what (zero overlap except §6.2)

### 6.1 Owned paths

| Stream | WPs | Writes only |
|---|---|---|
| A | S6-INTEG, S5-REPLAY, S5-BENCH, S5-MIG, S9-CC | `src/peep/integration/**` except `adapters/kicad/`; `integ.*` tables; `src/peep/revision/runtime.py` + replay code in `revision/service.py`; `tools/bench/**`, `tests/bench/**`; `src/peep/parameters/legacy*.py`, `packages/legacy/**`; `src/peep/workflow/change*.py`, `chg.*` |
| B | S6-BOM, S6-BOMSCH, S5-OPS, S8-PCB, S9-REL | `src/peep/bom/**`, `bom.*`; `src/peep/components/lifecycle.py` + `comp.lifecycle_event`; `tools/ops/**`, `docs/install/**`, `src/peep/identity/**` (hardening); `src/peep/pcb/**`, `pcb.*`; `src/peep/revision/release.py` + release hooks in the freeze path, `wp2.release_record` |
| C | S6-SCH, S6-KICAD, S7-ALLOC | `src/peep/schematic/**`, `sch.*`; `src/peep/components/pinmap.py` + `comp.pin_map`, `comp.footprint`; `src/peep/integration/adapters/kicad/**`; `src/peep/firmware/allocation*.py`, `bsp*.py`, `fw.peripheral_allocation`, `fw.pin_allocation`, `fw.bsp_config` |
| D | S7-CAT, S7-BUILD, S8-SIM, S8-VV, S9-AI | `src/peep/firmware/{catalogue,toolchain,build,budget,manifest}*.py`, the other `fw.*` tables; `packages/mcu/**`; `src/peep/simulation/**`, `sim.*`, `packages/simulation/**`; `src/peep/verification/**`, `vv.*`; `src/peep/ai/**`, `ai.*` |

UI (if the owner picks card G-3 a): each WP adds `ui/src/pages/<Module>.tsx` and `ui/src/components/<module>/*` only.

### 6.2 Shared files — rule: add, never reorder; on conflict keep both sides and regenerate

| File | Who edits | Conflict handling |
|---|---|---|
| `migrations/versions/*` | Each WP, file numbers from its reserved block (§7) | At merge time the PR sets `down_revision` to the current head of `dev/S<n>` and updates `tests/contracts/test_migration_heads.py` (one head) |
| `contracts/errors/error_codes.json` | Each WP appends its codes | Keep both; `pytest tests/contracts` |
| `contracts/openapi/peep-api.v1.json` | Generated | Never hand-merged: `python -m peep.api.openapi --write` after the merge, then `--check` |
| `src/peep/api/app.py` (router includes), `ui/src/api.ts`, `ui/src/App.tsx` routes | One added line/block per WP | Keep both |
| `tests/api/test_api_contract.py` ROUTE_MAP, `tests/db/api_support.py` PACKAGES | One block per WP | Keep both |
| Knowledge package-type list (`src/peep/knowledge/`) | S6-SCH (SYMBOL_LIBRARY), S7-CAT (MCU_CATALOGUE), S8-SIM (SIM_TEMPLATE) | Keep both; each type's loader in its own new file |
| `platform.entity_kind` rows | Inserted by each WP's own migration | No file conflict |
| `docs/architecture/registers/register_data.py` + `docs/adr/` | Each WP, in its own PR, only IDs from its block (§7) | Keep both; run `build_registers.py` and `tests/contracts/test_registers_in_sync.py` |
| `tools/dashboard/plan.json` | Lead only | — |

## 7. Reserved register IDs and migration numbers (no overlaps)

Current maxima on `main`: ADR/DR 095, OI-225, RC-208, migration 0031, owner answer A-65 (A-numbers stay with the lead).

| WP | ADR | OI | RC | Migrations |
|---|---|---|---|---|
| S6-INTEG | 096–097 | 226–230 | 209–211 | 0032–0033 |
| S5-REPLAY | 098–099 | 231–235 | 212–214 | 0034 |
| S5-BENCH | 100–101 | 236–240 | 215–217 | — |
| S5-MIG | 102–103 | 241–245 | 218–220 | 0035–0036 |
| S5-OPS | 104–105 | 246–250 | 221–223 | 0037 |
| S6-BOM | 106–107 | 251–255 | 224–226 | 0038–0039 |
| S6-BOMSCH | 108–109 | 256–260 | 227–229 | 0040 |
| S6-SCH | 110–111 | 261–265 | 230–232 | 0041–0042 |
| S6-KICAD | 112–113 | 266–270 | 233–235 | 0043–0044 |
| S7-CAT | 114–115 | 271–275 | 236–238 | 0045 |
| S7-ALLOC | 116–117 | 276–280 | 239–241 | 0046–0047 |
| S7-BUILD | 118–119 | 281–285 | 242–244 | 0048–0049 |
| S8-SIM | 120–121 | 286–290 | 245–247 | 0050–0051 |
| S8-VV | 122–123 | 291–295 | 248–250 | 0052–0053 |
| S8-PCB | 124–125 | 296–300 | 251–253 | 0054–0055 |
| S9-REL | 126–127 | 301–305 | 254–256 | 0056–0057 |
| S9-CC | 128–129 | 306–310 | 257–259 | 0058 |
| S9-AI | 130–131 | 311–315 | 260–262 | 0059–0060 |
| Stage reviews S5…S9 (fix rounds) | 132–136 | 316–325 | 263–267 | 0061–0065 |
| PLAN-S5-S9 (records of this plan) | 137 | — | — | — |

## 8. Open register rows gated at S5–S9 — disposition

| Rows | Goes to |
|---|---|
| OD-05 | S5-MIG (card A-1) |
| OD-R-1 hosting, OI-050, OI-096, OI-151 | S5-OPS (card B-1) |
| OI-205 | S5-REPLAY |
| OI-143, OI-145, OI-195 | S5-BENCH |
| OD-006 licence per tool | S6-INTEG (tool registry records the licence status; the audit itself is the owner's) |
| DR-021…DR-025, OI-150 | S6-SCH / S6-KICAD (card C-1) |
| DR-023 | S6-BOM (card B-3) |
| DR-026, DR-027, OD-009 | S7-ALLOC / S7-BUILD / S9-REL (cards C-3, B-5, D-1) |
| DR-028, OD-10 | S8-PCB (card B-4) |
| OD-SIM-1 | S8-SIM (card D-2) |
| DR-032, OD-008, OD-AI-1, OI-077 | S9-AI (card D-3) |
| OI-082, 086, 087, 131, 141, 142, 146, 157, 158, 167, 168, 172–175, 177, 179, 180, 182–187, 203, 204, 206, 207; OD-07, OD-09; DR-035…037, OD-LIB-1…3 | Not in S5–S9 roadmap scope: post-S9 engineering backlog (card G-1) |
| OD-LIB-4 | S9 gate stays; nothing to build |

## 9. Changes made to `tools/dashboard/plan.json` (roadmap wins)

1. New item **S6-INTEG** (lane A, S6, high, 1.2 d): MOD-16 and the Q.5 pipeline are S6/S5 roadmap scope and every import
   (KiCad, CI builds, simulation results, measurements, PCB reports) needs them; plan.json had no item for them.
2. New item **S6-BOMSCH** (lane B, S6, medium, 0.5 d): the H.10 BOM ⇄ schematic rules and XG-2 need S6-SCH's symbol
   instances; split out so S6-BOM can start on day 0.
3. **S5-OPS** moved to lane B; it no longer depends on S5-BENCH (backup and hardening do not need the benchmarks), only on PLAN and, for lane order, S6-BOMSCH; it fills lane B's
   wait for S6-REVIEW.
4. **S6-KICAD** depends on S6-INTEG; **S7-BUILD** on S6-INTEG; **S8-SIM** on S7-BUILD (lane order) and S6-INTEG instead
   of PLAN; **S8-VV** also on S6-BOM (XG-6); **S9-REL** also on S8-VV (release needs the XG-6 check); **S9-AI** on S8-VV
   instead of S8-REVIEW (the AI work needs no S8 result; saves 0.5 d on lane D); **S5-REVIEW** on all four S5 WPs;
   **S6-REVIEW** also on S6-INTEG and S6-BOMSCH.
5. **S7-BUILD** and **S9-CC** risk low → medium (reproducible-build and CR state-machine/gate logic; Opus review).
6. Lane names: B = "BOM, PCB, release, ops", C = "Schematic, KiCad sync, MCU allocation", A = "Integration gateway,
   hardening, migration, change control", D = "MCU catalogue, firmware builds, simulation, V&V, AI".
7. PLAN-S5-S9 note: briefs in `tasks/PLAN-S5-S9/`.

## 10. Briefs, reviews, card

- Briefs: `tasks/PLAN-S5-S9/briefs/<ID>.md` (18). Known bug types are LESSONS.md items with one shared test each.
- Stage reviews (S5-REVIEW … S9-REVIEW) have no brief: `stage-reviewer` on the stage's `dev/S<n>` against §3 of this
  plan and the roadmap stage row; ≥ 20 planted defects; findings fixed on `dev/S<n>` and merged forward.
- Owner questions: `tasks/PLAN-S5-S9/OWNER_CARD.md` (day-0 questions block the first four packages).
