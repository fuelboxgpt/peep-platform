"""Writes the PEEP progress dashboard data files.

Edit the tables below as work moves, then rerun: python3 status.py <out_dir>
Upload the JSON files to the dashboard artifact (one asset each) and point datasets/<id>.source.url at them.
Sources (fuelboxgpt/peep-platform): docs/architecture/src/S_roadmap.md (phases S0-S9, windows, exit gates),
docs/architecture/src/T_governance.md (OD-LIB / OD-TEN "needed by"), docs/decisions/DCP-001 (gates GA-GD),
S1 Rev 0.2 section 9 (gates GE, GF), git merge history, tasks/*/REVIEW_*, PREREVIEW_*, RESULT_*, DECISIONS.md.
Day 0 of the 30-day plan is 2026-12-05 (PLAN_START); Part S windows are kept as text. Months convert at 4.345 weeks.
Review counts: one column per severity; "info" counts OBSERVATION findings; a re-check round counts findings still
open or new in that round (closed ones are not counted again).
Kept in the repository (tools/dashboard/) since 2026-12-06 so it survives workspace resets.
"""
import json
import sys
from pathlib import Path

ME = Path(__file__).read_text(encoding="utf-8")
STEPS = ["Build", "Independent review", "Rework", "Your decisions", "Your merge"]
PLAN_START = "2026-12-05"  # day 0 of the 30-day plan (owner target: everything within one month)
M = 4.345  # weeks per month
TESTS_S4PLAN = 3169  # full suite on the S4-PLAN tree, 12 Dec: 3169 passed, 267 skipped
TESTS_S4LDR = 3182  # full suite on task/S4-LDR f92c15f, 13 Dec: 3182 passed, 267 skipped

# id, name, planned window (Part S text), start_wk, end_wk (None = not stated), depends_on, exit gate, status, scope, order
PHASES = [
    ("S0", "Contracts and spikes", "weeks 1–4, overlaps S1", 0, 4, "", "GA: S1-blocking decisions closed", "DONE",
     "Done: decisions DCP-001, machine contracts (CL-07), container runtime (Docker Desktop), engine comparison GD-01 with your engine decision (PEEP evaluator, DR-050, 7 Dec)", 1),
    ("S1", "Walking skeleton: 2L structure, parameters, lifecycle", "weeks 2–12", 1, 12, "S0", "GB–GD of S1 Rev 0.2; GC before exit", "DONE",
     "Done 6 Dec: database baseline, topology knowledge, 2L instantiation and port binding, parameters, WORKING freeze, structure-hash replay. Codex stage review accepted (round 2)", 2),
    ("S2", "First engineering flow", "weeks 10–20", 9, 20, "S1", "XS2: requirement → run → evidence → freeze", "DONE",
     "Full constraint evaluator (OD-01b), method package dc.min_voltage_2l with lockfile C, TC-05 with five result states, one CalculationRun, evidence, assessment, RELEASE freeze, replay with integrity check; plus REST API and first web UI (your decision of 5 Dec)", 3),
    ("S3", "Coupled engineering model", "weeks 18–36", 17, 36, "S2", "Review Gate 2 (REV §14)", "DONE",
     "Built and merged 10 Dec (PR #37): methods in dependency order, component library with lockfile D, impact engine, device losses, magnetics, generated operating points, electro-thermal solver, component selection, one integrated stack; stage review r2 ACCEPT. Conditional exit approved by you 10 Dec (Q-6 a); Review Gate 2 waits for calibration data (OD-13), an agreed tolerance and real datasheets. FIXTURE devices only", 4),
    ("S4", "Generalisation: NPC, rectifier, split link", "after S3 (duration not stated)", 36, None, "S3", "NFR-010: new topologies without core code change", "IN_PROGRESS",
     "dcl.split, inv.npc3l, T-type and rectifier packages, DC_BUS_3W, NP-balance method; NPC counts 22/114/12+24/102/14", 5),
    ("S5", "Hardening and migration", "parallel with S4 (duration not stated)", 36, None, "S3", "NFR-004…NFR-007 measured and met", "NOT_STARTED",
     "Replay test across a runtime upgrade (lockfile E itself built in S2-REL, DR-062), legacy WP3/WP13 migration (OD-05 decided before S5), benchmarks B-01…B-05, backup and restore drill, security hardening", 6),
    ("S6", "BOM and schematic", "months ~9–15", round(9 * M), round(15 * M), "S3, S4", "XG-1 and XG-2 on the reference product", "NOT_STARTED",
     "BOM module, electrical design repository, scaffold generator, KiCad adapter with 3-way sync, semantic checks SC-01…SC-10", 7),
    ("S7", "MCU, firmware and HW↔FW trace", "months ~13–20", round(13 * M), round(20 * M), "S6", "XG-3 and XG-4", "NOT_STARTED",
     "MCU catalogue, pin/peripheral allocation solver, BSP configuration generator, toolchain registry, CI build ingestion, timing budgets", 8),
    ("S8", "Simulation, verification and PCB constraints", "months ~15–24", round(15 * M), round(24 * M), "S3, S6", "G-07/G-08 rows VALIDATED (L5)", "NOT_STARTED",
     "Simulation templates and correlation, test plans and measurement ingestion, PCB constraint compiler and manufacturing package", 9),
    ("S9", "Release governance, AI and scale", "months 24+", round(24 * M), None, "S8", "First product revision released through PEEP", "NOT_STARTED",
     "Release service and release BOM, AI use cases behind evaluation gates, change control, multi-product scale", 10),
]

# 30-day plan (owner target 2026-12-05): phase -> (start_day, end_day, target text). Day 0 = 5 Dec 2026, day 30 = 4 Jan 2027.
TARGET = {
    "S0": (0, 3, "5–8 Dec"), "S1": (0, 6, "5–11 Dec"), "S2": (5, 11, "10–16 Dec"), "S3": (10, 17, "15–22 Dec"),
    "S4": (14, 19, "19–24 Dec"), "S5": (14, 21, "19–26 Dec"), "S6": (17, 24, "22–29 Dec"), "S7": (20, 26, "25–31 Dec"),
    "S8": (22, 28, "27 Dec–2 Jan"), "S9": (25, 30, "30 Dec–4 Jan"),
}

# Actual dates (day numbers as in TARGET; end inclusive). Source: merge times of the pull requests (IST).
# phase -> (actual_start_day, actual_end_day or None while running, forecast_end_day or None = keep the plan, text)
# S0: first merge PR #1 5 Dec, last S0 item GD-01 (PR #19) 7 Dec 00:36. S1: first merge PR #6 5 Dec; exit review accepted
# (PR #17) 6 Dec; last S1 item CL-04b (PR #20) 7 Dec. S2: S2-entry (PR #18) merged 6 Dec. Phases not started: forecast = plan.
ACTUAL = {
    "S0": (0, 2, None, "5–7 Dec (1 day early)"),
    "S1": (0, 2, None, "5–7 Dec; exit review accepted 6 Dec (4 days early)"),
    "S2": (1, 5, None, "started 6 Dec (4 days early); PR #35 merged 9 Dec, screens UI-02 (PR #36) merged 10 Dec; S2 exit declared by you 10 Dec (6 days early)"),
    "S3": (4, 5, None, "started 9 Dec, merged 10 Dec 11:05 (PR #37), 12 days early; conditional exit approved 10 Dec; Review Gate 2 waits for calibration data"),
    "S4": (5, None, None, "started 10 Dec; S4-QC merged 11 Dec (PR #39); S4-LOUT done 11 Dec (PR #41); S4 stage plan merged 13 Dec (PR #43, #44); T2 drawing and N1 formula approved by you 13 Dec; S4-LDR loader fix merged 13 Dec (PR #46); OPS-CI-FAST merged 13 Dec (PR #47); S4-TOPO merged 13 Dec (PR #49, with CI fixes); S4-NP merged 14 Dec (PR #51, records PR #52); S4TOPO-N-01…03 and S4NP-N-01…05 approved as built; S4-NPCW pre-build Q1–Q7 all (a) 14 Dec; S4-NPCW merged 14 Dec (PR #53, with CI fix 1, records PR #54); S4-REC pre-build Q1–Q7 all (a) 14 Dec; S4-REC merged 14 Dec (PR #55, with CI fix 1); S4-VAR pre-build Q1–Q8 all (a) 14 Dec; S4-VAR merged 14 Dec (PR #57, N-02 records PR #58; T-type TC-04: your answer option 1, OI-178); S4VAR-N-01, N-03…05, S4NPCW-N-01…05 and S4REC-N-01…04 open; OPS-CI-TIMEOUT merged 14 Dec (PR #60, DR-088; S4-VAR records PR #59); S4-BAT merged 14 Dec (PR #62, DR-082, with the 3-way CI split; PR #60 records PR #61); S4BAT-N-01…05 and OPSCIT-N-01…03 approved as built 14 Dec 20:01 IST (DR-088 ACCEPTED); S4-DCDC merged 14 Dec (PR #64, G-06 boost + FIXTURE buck, DR-083, DAB to OI-186; S4-BAT records PR #63); S4DCDC-N-01…05 approved as built 14 Dec ~20:45 IST (DR-083 ACCEPTED); S4-FIX pre-build 1a–8a and SR-1…3 (a) 14 Dec 21:01 IST; S4NPCW-N, S4REC-N, S4VAR-N approved as built; S4-FIX built 15 Dec by the builder agent (full suite green), independent task-reviewer r1 ACCEPT_WITH_OBSERVATIONS; S4-FIX merged 15 Dec (PR #66); S4FIX-N-01…08 approved as built 15 Dec (OI-153 closed); next: S4-REVIEW stage review in a new chat"),
}

# item, phase, what code can deliver by the target, what needs real-world input (and from whom)
BLOCKERS = [
    ("Device loss and thermal calibration data (OD-13)", "S3", "Methods G-01…G-12 implemented and checked against the 36 worksheet golden vectors",
     "Acceptance 'within validation tolerance against calibration data' needs real datasheet or measured data (you / suppliers)"),
    ("Component data, about 20 devices", "S3", "Component library, read-through, lockfile D, selection logic; FIXTURE devices for tests",
     "Real manufacturer values must come from datasheets (never invented); I can ingest them from public datasheets you approve"),
    ("MCU catalogue, at least 2 families", "S7", "Catalogue model, allocation solver, BSP generator, tested on FIXTURE devices",
     "Pin and peripheral data and errata from the vendors' datasheets (sourced, per family)"),
    ("Reference power-stage schematic", "S6", "KiCad adapter, 3-way sync and semantic checks, tested on a generated design",
     "A real KiCad design to prove round-trip fidelity (you)"),
    ("HIL timing test on a reference board", "S7", "Timing budget service and test harness", "Hardware; Part S allows a documented deferral"),
    ("Model validation to VALIDATED (L5)", "S8", "Correlation and acceptance workflow, measurement ingestion",
     "Measurements on real hardware"),
    ("First product revision released through PEEP", "S9", "Release service, release BOM, effectivity, signing hook",
     "A real product and an external signing service"),
    ("PEEP running on your PC (PT-01…PT-09)", "S2", "Docker Compose stack and written install steps",
     "You install Docker Desktop and run the nine checks on your PC (install, restart, backup, sleep, network scan)"),
]

# task, title, phase, track, state, step (index into STEPS; 5 = done), prs, tests at hand-over, depends_on, waiting_on, scope, order
TASKS = [
    ("CL-01-02", "Reuse library (Part U) and tenancy (Part V)", "S0", "Architecture", "MERGED", 5, "#1", 66, "", "",
     "Rev 3.1 delta: reuse library and tenancy / Windows-local-first deployment", 1),
    ("CL-03-06", "Decision closure pack DCP-001", "S0", "Architecture", "MERGED", 5, "#2 #3", 66, "CL-01-02", "",
     "Gates GA–GC decisions, OD-01 split, disagreement-register dispositions, document precedence", 2),
    ("CL-07", "S0/S1 machine contracts", "S0", "Contracts", "MERGED", 5, "#4 #5", 236, "CL-03-06", "",
     "JSON schemas, error catalogue, path parser, canonical JSON, K3 truth table, port interfaces", 3),
    ("CL-11a", "Database baseline: tenancy, registry, revisions", "S1", "S1 build", "MERGED", 5, "#6", 368, "CL-07, GA", "",
     "Migration 0001: roles, RLS, entity registry, design revisions, packages, lockfile A, audit chain, triggers", 4),
    ("CL-11b", "Topology knowledge tables and package loader", "S1", "S1 build", "MERGED", 5, "#8", 459, "CL-11a", "",
     "Migration 0002: 15 WP4A knowledge tables, package format, loader, hashes; N-30…N-43 approved", 5),
    ("CL-11c", "Design structure, instantiation and port binding", "S1", "S1 build", "MERGED", 5, "#7", 560, "CL-11b", "",
     "F-S1 oracle reproduced exactly; binding with net unification; CV-01…CV-12; evaluator v0; lockfile A/B", 6),
    ("CL-11d", "Parameters and operating contexts", "S1", "S1 build", "MERGED", 5, "#9", 617, "CL-11c, GB", "",
     "params.core definitions, ENV-INV-001 contexts, the full S1 parameter set, Pint units, AI proposals and human adoption, values follow merged nets (GC-03)", 7),
    ("CL-11e", "Revision lifecycle and WORKING freeze", "S1", "S1 build", "MERGED", 5, "#10 #11", 648, "CL-11c, CL-11d", "",
     "Submit/return/reject, lockfile header and hash, WORKING freeze with P1–P6 stored, content hash, verify by re-instantiation, revision copy", 8),
    ("S1-R", "S1 rework: fixes from the independent review of all S1 code", "S1", "S1 build", "MERGED", 5, "#13", 709, "CL-11e", "",
     "Independent Claude review r1–r4: every finding fixed or accepted; owner decisions in three rounds; merged 6 Dec", 9),
    ("S1-records", "S1 record corrections (decision times, GC-07 record, stage-end Codex loop)", "S1", "S1 build", "MERGED", 5, "#14", 709, "S1-R", "",
     "Corrected decision records after the S1-R merge", 10),
    ("S1-CX", "Fixes for the Codex S1 stage review", "S1", "S1 build", "MERGED", 5, "#15 #16 #17", 749, "S1-records", "",
     "Codex r1: 2 minor (stale decision records) fixed with a sweep; register sync test; OD-05 deferred to S5; Codex r2 ACCEPT; S1 checkpoint passed", 11),
    ("S2-entry", "S2 start: your setup decisions and the S2 plan", "S2", "S2 build", "MERGED", 5, "#18", 777, "S1-CX", "",
     "OD-TEN-1/2, DR-051, OD-12, S2-entry items deferred, S2 plan rev 0.2, dashboard generator", 12),
    ("CL-04b", "WP4A change sheet and Appendix A corrections", "S1", "Architecture", "MERGED", 5, "#20", 1649, "CL-03-06", "",
     "Change sheet CS-001 (W-01…W-21, C-01…C-08) with tests; Appendix A corrections; errata RC-063…069. D-07 closed except W-16/P-01/P-02; D-16 partly closed", 13),
    ("GD-01", "OD-01 engine comparison (custom vs CEL) for gate GD", "S0", "Architecture", "MERGED", 5, "#19", 1568, "CL-07", "",
     "245-case corpus incl. the 94 S1 vectors; both engines pass all gates; your decision: PEEP evaluator (DR-050)", 14),
    ("CL-07b", "REST API and local Docker stack", "S2", "S2 build", "MERGED", 5, "#21", 1704, "S2-entry", "Your PT checks on Windows (install guide)",
     "REST API (N.2 routes), install key + launcher sign-in, 401 when not signed in, OpenAPI, Docker app on 127.0.0.1, install guide (PowerShell not tested on Windows)", 15),
    ("PKG-01", "Load knowledge packages at install", "S2", "S2 build", "MERGED", 5, "#23", 1812, "CL-07b", "",
     "Install loads the 6 shipped packages (all FIXTURE-labelled); reload command; GET /packages with FIXTURE flag (N-110 approved); start with a warning when a package cannot load (your rule); 5 independent review rounds", 16),
    ("FV-01", "Fixed internal values in paths (D-09 enforcement)", "S2", "Architecture", "PLANNED", 0, "", None, "CL-04b", "Before S4",
     "Packages declare canonical index values; display names become labels only (your decision, 7 Dec)", 19),
    ("LC-01", "Dispositions for capabilities weakened since v2.3", "S2", "Architecture", "PLANNED", 0, "", None, "CL-04b", "With CL-08",
     "Cybersecurity, standards, segmentation, ER-001…012, BOM phase move: keep / defer / drop for your decision; closes D-16", 20),
    ("UI-01a", "Web UI part 1: page, sign-in, projects to designs, packages banner, FIXTURE badge", "S2", "S2 build", "MERGED", 5, "#25", 1568, "CL-07b, PKG-01", "",
     "Web page at 127.0.0.1:8080 (React + TypeScript, served by the API); projects → designs pages; design list/read (N-111, N-112); version + If-Match edit check (N-115); FIXTURE flag (N-116); packages banner; 2 independent review rounds, ACCEPT_WITH_OBSERVATIONS", 17),
    ("UI-01b", "Web UI part 2: structure, parameters, freeze, lockfile", "S2", "S2 build", "MERGED", 5, "#26", 1590, "UI-01a", "",
     "Structure builder and tree with stage counts, DESIGN_WIDE parameter grid, submit/return/reject/freeze with P1–P6, lockfile show/verify, conflict message; reads N-113, N-114, N-119…N-122; passkey deferred (DR-052)", 18),
    ("S2-EVAL", "Production rule evaluator (from the GD-01 winner)", "S2", "S2 build", "MERGED", 5, "#27", 1970, "GD, UI-01", "",
     "Compiled engine behind I-6; margins and governing context (DR-053); role-union selector, TC-04 on clamps; EXPR_ARITHMETIC_ERROR; 245-case corpus, fuzz 10,000; median 105,758 checks/s with prepared bindings; 3 independent review rounds, ACCEPT; S2E-N-01…11 approved (DR-054)", 19),
    ("S2-METH", "First method package: dc.min_voltage_2l, resolution, lockfile C, TC-05", "S2", "S2 build", "MERGED", 5, "#28", 2127, "S2-EVAL", "",
     "Method package format (D.3.1), fidelity L0–L6 (DR-015), methods.modulation@1.0.0, topo.inverters@2.4.0 + TC-05, params.core@1.1.0, analysis plan chosen per design, resolution pinned in lockfile C, API only (DR-055); frozen kernel files; 3 independent review rounds, ACCEPT; S2M-N-01…19 approved (DR-056)", 20),
    ("S2-RUN-a", "Requirements and allocations (DIRECT, DERIVED) compiled to rule instances", "S2", "S2 build", "MERGED", 5, "#29", 2180, "S2-METH", "",
     "req.requirement (WP2), req.requirement_allocation + wp5.constraint_instance (WP5); DIRECT to STAGE rules, DERIVED generated checks on method outputs; stale allocations block the freeze, UNKNOWN shown as notes; 8 API routes; 2 independent review rounds, ACCEPT; S2R-N-01…13 approved (DR-059)", 21),
    ("S2-RUN-b", "One calculation run, stored results, assessment, evidence", "S2", "S2 build", "MERGED", 5, "#30", 2221, "S2-RUN-a", "",
     "wp5.calculation_run, run_output, constraint_result; wp2.artifact, evidence, assessment_record; methods per operating point with kernel re-check, TC-05 results with margin and governing point, FEASIBLE/INCOMPLETE/INFEASIBLE, content-addressed evidence, freeze names the latest run; 2 independent review rounds, ACCEPT; S2RB-N-01…12 approved (DR-060)", 22),
    ("S2-REL", "RELEASE freeze rules, runtime pins, switch-state checks, replay with integrity check", "S2", "S2 build", "MERGED", 5, "#32", 2278, "S2-RUN-b", "",
     "Lockfile section E (software versions, DR-062); WORKING reports P6–P7, RELEASE checks P1–P9 (always refused in S2: no waivers or verification plans yet); read-only RELEASE check; replay re-runs every run with pinned methods after full integrity check incl. method hashes, quarantine + security event on tamper; half-bridge interlock/transition checks (T2-23); screens; OI-067 closed; 3 independent review rounds, ACCEPT; S2REL-N-01…15 approved (DR-063)", 23),
    ("S2-ST", "Fixes for the whole-stage review of S2 (3 rounds)", "S2", "S2 build", "MERGED", 5, "#35", 2342, "S2-REL", "",
     "Stage review r1 (4 major) → fixed; r2 (1 new major: range check depended on the pinned package version) → fixed; r3 ACCEPT. Verdict INCOMPLETE per AIB §6.2, range checks, replay integrity, lock stages, evidence links, database guards", 23),
    ("UI-02", "Web UI part 3: requirements, allocations, plan, operating points, run, results, evidence, release check", "S2", "S2 build", "MERGED", 5, "#36", 2374, "S2-ST", "Merged 10 Dec; your answers UI02-N-01…25 still open (built to the recommended options)",
     "Screens for the S2 chain: INCOMPLETE → declare 6 terminals not connected → FEASIBLE → freeze → replay in the browser; review r1 REWORK (2 major) → fixed; r2 ACCEPT, 5 minor fixed", 24),
    ("S3-entry", "S3 plan, your S3 decisions, first S3 packet", "S3", "S3 build", "MERGED", 5, "#37", None, "S2-ST", "Your answers S3-Q1…Q6 (built to the recommended options meanwhile)",
     "Ten S3 tasks in order; real-world inputs named (calibration product, device datasheets, Gate 2 tolerance)", 25),
    ("S3-PLAN", "Methods run in dependency order + 11 scalar method packages", "S3", "S3 build", "MERGED", 5, "#37", 2526, "S3-entry", "Your answers N-01…N-13; PR after #35",
     "Planner 2.0.0 (dependency order, cycle refused, status propagation), currents, modulation index, DC-link ripple/ESR/hold-up/precharge, rectifier, efficiency; worksheet chain 146.44 A / 0.9036 / 82.75 A / 102.7 W; review r1 ACCEPT, r2 ACCEPT", 26),
    ("S3-COMP", "Component library, lockfile section D, read-through", "S3", "S3 build", "MERGED", 5, "#37", 2616, "S3-PLAN", "Your answers C-01…C-16; 4 minor review points being fixed",
     "Parts, datasheet facts with test conditions, curves without extrapolation, assignment with parallel count, pinned in lockfile D and checked on replay, blocking-voltage check on six switches, FIXTURE devices; r1 REWORK (3 major) → fixed", 27),
    ("S3-IMP", "Impact engine v1: which results a change makes out of date", "S3", "S3 build", "MERGED", 5, "#37", 2658, "S3-PLAN, S3-COMP", "Your answers I-01…I-07 (review r2 ACCEPT)",
     "Per-result out-of-date flags by input fingerprints (incl. component assignments), impact summary on save, preview route; r1 REWORK (1 major) → fixed; stacked on S3-COMP", 28),
    ("S3-LOSS", "Device losses: waveform, conduction and switching losses", "S3", "S3 build", "MERGED", 5, "#37", 2773, "S3-COMP", "Your answers L-01…L-13 (review r2 ACCEPT)",
     "Waveform, conduction and switching losses per switch and diode from curves in lockfile D; closed forms agree within 0.02 %; T_j never defaulted; position and stage totals", 29),
    ("S3-MAG", "Magnetics methods", "S3", "S3 build", "MERGED", 5, "#37", 2732, "S3-COMP", "Your answers M-01…M-11 (review r2 ACCEPT; minors go into the integration step)", "G-10 core loss and winding methods with FIXTURE cores", 30),
    ("S3-INT", "Integration: one stack, one merged topology and parameter version", "S3", "S3 build", "MERGED", 5, "#37", 3025, "S3-THERM, S3-MAG, S3-ENV", "Merged 10 Dec in PR #37", "Merge all S3 branches; single topo.inverters / params.core version carrying every S3 binding (OI-097)", 30),
    ("S3-ENV", "Generated operating points (envelope corners)", "S3", "S3 build", "MERGED", 5, "#37", 2733, "S3-PLAN", "Your answers E-01…E-18 (review r3 ACCEPT; minors go to the stage-review fixes)", "Envelope corners, grids and named points with stable keys; runs over the generated set (worksheet: 30 points, 139.12 / 146.44 / 154.58 A); UNKNOWN bounds never defaulted", 31),
    ("S3-THERM", "Thermal network and electro-thermal solver groups", "S3", "S3 build", "MERGED", 5, "#37", 2814, "S3-LOSS", "Your answers T-01…T-11 (review r2 ACCEPT; 4 minor go to the stage-review fixes)", "Losses and junction temperature solved together (SG-ET): worksheet TV-G08-001 converges in 11 iterations (T_j 118.3 C); not converged = INCOMPLETE, never FEASIBLE; T_j-limit rules", 32),
    ("S3-SEL", "Component selection", "S3", "S3 build", "MERGED", 5, "#37", 3114, "S3-INT", "Merged 10 Dec; your answers SEL-01…12 still open", "Candidate parts checked and ranked", 33),
    ("S3-ST", "Fixes for the whole-stage review of S3 (2 rounds)", "S3", "S3 build", "MERGED", 5, "#37", 3114, "S3-SEL", "Your answers to stage questions Q-2…Q-7 (built to the recommended options)",
     "Stage review r1 (2 major) → fixed: verdict INCOMPLETE for any result that is not OK (your S2ST-N-12), flux-limit rule, envelope staleness, refused hand-made links; r2 ACCEPT. Merged with UI-02 on 10 Dec", 34),
    ("S3-records", "Your 10 Dec answers written into the records (DR-074) + S4 working process (agent definitions, checks before hand-over)", "S3", "S3 build", "MERGED", 5, "#38", 676, "S3-ST", "Merged 10 Dec in PR #38",
     "Records only, no product code: DR-065…074, DR-014, DR-033 APPROVED; OI-069 to S5; builder / task-reviewer (Opus), stage-planner / stage-reviewer (Fable); full suite run once", 35),
    ("S4-QC", "Calculation runs stop writing parameter packages into the lockfile (your Q-C b)", "S4", "S4 build", "MERGED", 5, "#39", 3153, "S3-records", "Merged 11 Dec in PR #39; your answers Q1–Q4, N-01/02, DR-075 approved",
     "A run no longer changes the lockfile or edit counter; submit and allocations still record packages; draft run notes each newer range not yet recorded. Review r1 2 minor fixed, r2 ACCEPT; new open items OI-152, OI-153", 36),
    ("S4-LOUT", "Output inductor connected into the AC path in a new topology version 1.14 (your Q-7 a)", "S4", "S4 build", "MERGED", 5, "#41", 3169, "S4-QC", "Done 11 Dec, PR #41 (you are merging it; treated as merged); your answers Q1–Q4, N-01, DR-076 approved",
     "Topology 1.14: inductor between each leg midpoint and the AC output; no 'not connected' findings at the inductor; magnetics results unchanged; old designs untouched. Review r1 ACCEPT with observations; new open items OI-154 (switch-case terminals), OI-155 (loader order), OI-156 (phase letter check)", 37),
    ("OPS-LF", "LF line endings on every checkout (.gitattributes) + Windows guide note", "S4", "S4 build", "MERGED", 5, "#40", None, "", "Merged 11 Dec in PR #40",
     "Operations only: keeps LF line endings so package hashes match on Windows", 38),
    ("OPS-CI", "One CI run per change; records-only pull requests run contract tests and golden vectors", "S4", "S4 build", "MERGED", 5, "#42", None, "OPS-LF", "Merged 11 Dec in PR #42",
     "Operations only: CI workflow; no product code", 39),
    ("S4-PLAN", "S4 stage plan + briefs S4-TOPO and S4-NP; your card answered 12 Dec (all recommended)", "S4", "S4 build", "MERGED", 5, "#43 #44", TESTS_S4PLAN, "S4-LOUT", "Merged 13 Dec (PR #43 then #44); T2 and N1 approved by you 13 Dec",
     "Records only: S4 plan (10 tasks, register ranges DR-077…085), briefs S4-TOPO and S4-NP with your answers, plan review r1 ACCEPT_WITH_FIXES (all fixed), T2/N1 proposal (PROPOSED). Dashboard and handoff updated", 40),
    ("S4-LDR", "Loader fix OI-155: two-pass loading of package types (your S4-TOPO Q3 a)", "S4", "S4 build", "MERGED", 5, "#46", TESTS_S4LDR, "S4-PLAN", "Merged 13 Dec in PR #46",
     "Two-pass package projection in src/peep/knowledge/loader.py only; a missing terminal row is refused with PACKAGE_SCHEMA_INVALID and a path (Q2 a); DR-084 PROPOSED, OI-155 closure PROPOSED. Review r1 ACCEPT_WITH_OBSERVATIONS (1 minor fixed, 5 observations; 002 and 004 tightened). Your answers Q1–Q3 and S4LDR-N-01 all (a)", 41),
    ("OPS-CI-FAST", "Faster CI and local checks: records-only changes skip the full suite; parallel tests (pytest-xdist)", "S4", "S4 build", "MERGED", 5, "#47", None, "OPS-CI", "Merged 13 Dec in PR #47 (merge commit)",
     "Operations only: wider records-only scope (tools/dashboard, *.md, *.svg), pytest -n auto with roles created once, records-only local rule (DR-087, OI-202). Review r1 in the Duet chat ACCEPT_WITH_FIXES: PR-OPSCIF-001, -002 fixed, 003–005 observations. Registers rebuilt on main after PR #46", 44),
    ("S4-TOPO", "Diode-clamped NPC and split DC link as packages (one core line: CLAMP_PATH, your answer 1b)", "S4", "S4 build", "MERGED", 5, "#49", None, "S4-LDR", "Merged 13 Dec in PR #49 (merge commit), with CI fixes 1 and 2 (system-root list, your option 1)",
     "topo.cells 1.5.0 (pos.clamp, cell.npc3l), topo.inverters 2.15.0 (inv.npc3l/diode_clamped 1.0.0), topo.dclinks 1.2.0 (dcl/split 1.0.0, DC_3W + DC_2W), params.core 1.7.0; F.14 counts 22/114/12+24/102/14 by hand and through the API; DR-077 PROPOSED, OI-157…159. Review r1 in the Duet chat (not independent, your answer 4a) ACCEPT_WITH_OBSERVATIONS: 001 fixed, 002–004 observations. Builder proposals S4TOPO-N-01…03 for your card", 42),
    ("S4-NP", "3-level methods: minimum DC voltage, NPC blocking (TC-04), neutral-point balance (TC-08)", "S4", "S4 build", "MERGED", 5, "#51", None, "S4-TOPO", "Merged 14 Dec in PR #51 (merge commit); N-01…05 approved as built",
     "params.core 1.8.0, methods.npc 1.0.0 (dc.min_voltage_3l, stress.blocking_npc, np.balance_3l), topo.inverters 2.16.0 (inv.npc3l/diode_clamped 1.1.0: TC-04 on 12 switches, npc.tc04_clamp on 6 clamps, TC-05, TC-08 HARD); three new frozen kernels, no core change; NPC reference design FEASIBLE; DR-078 PROPOSED. Review r1 in the Duet chat (not independent) ACCEPT_WITH_OBSERVATIONS: 4 observations. Builder proposals S4NP-N-01…05 approved by you 14 Dec", 43),
    ("S4-NPCW", "NPC current waveforms, losses, junction temperatures and DC-link ripple", "S4", "S4 build", "MERGED", 5, "#53", 766, "S4-NP", "Merged 14 Dec in PR #53 (merge commit, with CI fix 1); S4NPCW-N-01…05 approved as built 14 Dec 21:01 IST",
     "params.core 1.9.0 (21 definitions), methods.npc 1.1.0 (wave.npc3l_carrier_based, loss.conduction_npc3l, loss.switching_npc3l, loss.position_total_npc3l, thermal.foster_network_npc3l, ripple.dc_current_3l), topo.inverters 2.17.0 (inv.npc3l/diode_clamped 1.2.0: T_j limits on switches, diodes and clamps, TC-06); six new frozen kernels, no core change; OI-159 closed by slot path (DR-079 PROPOSED); OI-167 DISCRETE, OI-168 TC-06 not instantiable; NPC chain FEASIBLE with SG-ET converged. Review r1 in the Duet chat (not independent) ACCEPT_WITH_OBSERVATIONS", 44),
    ("S4-REC", "Six-pulse diode bridge rectifier stage and the AFE minimum-voltage method", "S4", "S4 build", "MERGED", 5, "#55", 900, "S4-NPCW", "Merged 14 Dec in PR #55 (merge commit, with CI fix 1); S4REC-N-01…04 approved as built 14 Dec 21:01 IST",
     "params.core 1.10.0 (5 definitions), methods.rectifier 1.1.0 (rec.six_pulse_* 1.1.0 on the rectifier stage with the frozen kernels, rec.afe_boost 1.0.0 unbound), topo.rectifiers 1.0.0 (cell.diode_leg, rec.b6.stage, rec.b6/diode 1.0.0, HARD rule rec.tc01_dc_out); no code; DR-080 PROPOSED; OI-172…175 opened; FIXTURE params.core copies moved to 1.99.x. Review r1 in the Duet chat (not independent) ACCEPT_WITH_OBSERVATIONS", 45),
    ("S4-VAR", "Active NPC and common-emitter T-type legs with their DC-link checks", "S4", "S4 build", "MERGED", 5, "#57", 735, "S4-REC", "Merged 14 Dec in PR #57 (merge commit; N-02 records PR #58); S4VAR-N-01, N-03…05 approved as built 14 Dec 21:01 IST",
     "topo.cells 1.6.0 (cell.anpc3l, cell.ttype3l), topo.inverters 2.18.0 (inv.npc3l/active_npc 1.0.0: TC-04 on 18 switches, TC-05, TC-08; inv.ttype3l/common_emitter 1.0.0: TC-05, TC-08), params.core 1.11.0 (16 stage definitions), methods.npc 1.2.0 (3L methods on both stages with the frozen kernels; stress.blocking_ttype 1.0.0 on one new frozen kernel); DR-081 PROPOSED; OI-177…180 opened. Review r1 in the Duet chat (not independent) ACCEPT_WITH_OBSERVATIONS", 46),
    ("OPS-CI-TIMEOUT", "CI fails fast: a 300 s per-test limit, timeout-minutes on every job, slowest-tests list", "S4", "S4 build", "MERGED", 5, "#60", 741, "OPS-CI-FAST", "Merged 14 Dec in PR #60 (merge commit); OPSCIT-N-01…03 approved as built 14 Dec 20:01 IST; DR-088 ACCEPTED; 3-way test sharding added with S4-BAT (PR #62)",
     "pytest-timeout 300 s per test (no method pinned), timeout-minutes scope 5 / test 45 / ui 20 / stack 30, --durations=20 in run_tests.sh, no sharding (sharding came later, PR #62); DR-088 ACCEPTED; new contract test with a real hung test. Review r1 in the Duet chat (not independent) ACCEPT_WITH_OBSERVATIONS", 47),
    ("S4-BAT", "G-05 battery energy, autonomy and constant-power discharge on a FIXTURE battery string", "S4", "S4 build", "MERGED", 5, "#62", 777, "S4-VAR", "Merged 14 Dec in PR #62 (merge commit) with the 3-way CI split (ci / test about 10 min) and two nested-run shard fixes; S4BAT-N-01…05 approved as built 14 Dec 20:01 IST",
     "topo.storage 1.0.0 (pos.battery, bat/string 1.0.0 with one DC_BUS_2W port and the HARD rule bat.autonomy_vs_backup), params.core 1.12.0 (20 bat.string.* definitions), methods.battery 1.0.0 (bat.energy_nominal, bat.autonomy, bat.cp_discharge_ecm) on three new frozen kernels; DR-082 PROPOSED until the stage review; OI-182…185 opened. Review r1 in the Duet chat (not independent) ACCEPT_WITH_OBSERVATIONS", 48),
    ("S4-DCDC", "G-06 DC-DC: boost (Rev 3.0, TV-G06-001) and FIXTURE buck CCM methods on topo.dcdc 1.0.0", "S4", "S4 build", "MERGED", 5, "#64", 806, "S4-BAT", "Merged 14 Dec in PR #64 (merge commit, main e21a5ce); S4DCDC-N-01…05 approved as built 14 Dec ~20:45 IST; DR-083 ACCEPTED",
     "topo.dcdc 1.0.0 (pos.dc_inductor, dcdc.boost.stage, dcdc.buck.stage, topologies dcdc/boost and dcdc/buck), params.core 1.13.0 (22 dcdc.* definitions), methods.dcdc 1.0.0 (dcdc.boost_ccm, dcdc.buck_ccm FIXTURE) on two new frozen kernels; DAB deferred (OI-186); OI-187 opened; DR-083 ACCEPTED. Review r1 in the Duet chat (not independent) ACCEPT_WITH_OBSERVATIONS", 49),
    ("S4-FIX", "S4 carry-overs: rule selects positions by slot (T-type TC-04), stale runs not current, index domain, test isolation, no topology names in src/", "S4", "S4 build", "MERGED", 4, "#66", 822, "S4-DCDC", "Merged 15 Dec in PR #66 (merge commit, main cf442ae); independent review r1 ACCEPT_WITH_OBSERVATIONS; S4FIX-N-01…08 approved as built 15 Dec; DR-086 PROPOSED until the stage review",
     "slot key in the rule selector (no contract change), topo.inverters 2.19.0 (inv.ttype3l/common_emitter 1.1.0: TC-04 inner, ttype.tc04_outer outer), params.core 1.14.0; OI-152 run currency in the run port; OI-156 PATH_NOT_FOUND; r03/r04/r06 independent (serial 6 to 3); copper area by output name; DR-086 PROPOSED; OI-152, -153, -156, -178, -202 closed (PROPOSED); OI-194, OI-195 opened", 50),
    ("OPS-OI196", "Change-set contract tests ignore merge commits (OI-196)", "S4", "S4 build", "MERGED", 5, "#68", 822, "S4-FIX", "Merged 15 Dec in PR #68 (main c817884); independent review r1 ACCEPT_WITH_OBSERVATIONS; OI-196 closed; review questions Q1 (a) CI full history, Q2 (a) into the OI-195 task",
     "--no-merges in the git log call of all nine S4 change-set tests; no code, package, contract or migration change", 99),
    ("OPS-CI-HIST", "Change-set tests run in CI (full history, fail instead of skip); two Windows-only test fixes", "S4", "S4 build", "IN_REVIEW", 4, "#69", 3625, "OPS-OI196", "Built 15 Dec; full suite and PR CI green (nine change-set tests ran on all three shards); independent review r1–r3 ACCEPT_WITH_OBSERVATIONS (MINOR 001, 007 fixed; 011 your call); waiting for your merge",
     "ci.yml test job fetch-depth 0 + PEEP_REQUIRE_HISTORY=1; tests/contracts/_history.py; newline/tab/quote file-name cases skipped on Windows; .as_posix() in the change-sheet index test", 100),
    ("CL-08", "Product cybersecurity and standards placeholders", "S2", "Architecture", "PLANNED", 0, "", None, "", "",
     "Scope to be fixed in its task packet", 17),
    ("CL-09", "Requirement traceability and dependency register", "S2", "Architecture", "PLANNED", 0, "", None, "CL-04b", "",
     "Requirement-level traceability (D-20), external dependency register (D-21)", 18),
]

# id, needed before, items, approved, total, status, open items
GATES = [
    ("GA", "S1 schema and instantiation", "Entity registry, mutability, RLS, copy, lifecycle, evaluator v0, precedence, stack, modules", 9, 9, "PASSED", ""),
    ("GB", "S1 parameter work", "Unit library, value state, DESIGN_WIDE, reverse-path option", 4, 4, "PASSED", ""),
    ("GC", "S1 exit", "Lockfile C, sys root, net identity, GATE ports, TH_CASE, freeze roles, dcl.2w oracle, unbound ports, analysis plan", 9, 9, "PASSED", "S1 stage review accepted by Codex, 6 Dec"),
    ("GD", "S2 evaluator", "OD-01c comparison plan, OD-01b engine (OD-01a belongs to GA)", 2, 2, "PASSED", "Passed 7 Dec: PEEP evaluator (DR-050)"),
    ("GE", "S2 exit", "Source of v_dc, method package ID, writes during IN_REVIEW, runtime pins", 4, 4, "PASSED", "Passed 10 Dec: S2 exit declared by you"),
    ("GF", "Battery increment / S5", "OD-05 register, Q-14…Q-16, CP §6 change note, release-record typing", 0, 4, "NOT_PREPARED", "Prepared before S5 (OD-05 deferred to S5 on 6 Dec)"),
]

# id, title, raised in, status, needed by, urgency (NOW / NEXT / LATER / DONE), count
DECISIONS = [
    ("D-1", "Stage review: seven planned S2 tests were not built. Build the cheap three now, move four to S3 in writing (recommended and built)", "S2 stage review", "APPROVED", "—", "DONE", 1),
    ("D-2", "Stage review: when is a design FEASIBLE? Follow the source: INCOMPLETE with an unresolved analysis or open structure findings (recommended and built)", "S2 stage review", "APPROVED", "—", "DONE", 1),
    ("D-3", "Stage review: check stored results and the evidence file on every replay; mismatch = tampering (recommended and built)", "S2 stage review", "APPROVED", "—", "DONE", 1),
    ("D-4", "Stage review: out-of-range inputs refused at entry and the rule becomes ERROR (recommended and built); OI-064, OI-066 to S3", "S2 stage review", "APPROVED", "—", "DONE", 1),
    ("D-5", "Stage review: keep the API (token in the header); impact summary comes with S3 (recommended)", "S2 stage review", "APPROVED", "—", "DONE", 1),
    ("D-6", "Stage review: screens for the S2 chain (UI-02) before or after the S2 exit", "S2 stage review", "APPROVED", "—", "DONE", 1),
    ("D-7", "Stage review: rewrite the workflow file and review template without Codex (recommended and built)", "S2 stage review", "APPROVED", "—", "DONE", 1),
    ("S2ST-N", "My S2 fix proposals S2ST-N-01…12 (lock stages, range adoption, replay of old designs, …) — all built to the recommended option", "S2 stage review", "APPROVED", "—", "DONE", 12),
    ("Q-B/Q-C", "Stage review r3: database-level erase of a run with no recorded verdict (Q-B); runs recording packages without a new edit counter (Q-C)", "S2 stage review r3", "APPROVED", "—", "DONE", 2),
    ("UI02-N", "Screen proposals UI02-N-01…25 (run list, not-connected declaration, milestone control, 'done' meaning, freeze headline tone, …) — built and merged", "UI-02", "APPROVED", "—", "DONE", 25),
    ("S3PLAN-N", "S3 planner proposals N-01…N-13 (missing producer = entered value or UNKNOWN, out-of-model-range keeps the verdict, …)", "S3-PLAN", "APPROVED", "—", "DONE", 13),
    ("S3COMP-C", "Component library proposals C-01…C-17 (FIXTURE only, manual entry, section D content, equal current sharing, ESR conditions, …)", "S3-COMP", "APPROVED", "—", "DONE", 17),
    ("S3IMP-I", "Impact engine proposals I-01…I-07 (live report, cache table, preview, freeze rule unchanged, old runs, later staleness kinds)", "S3-IMP", "APPROVED", "—", "DONE", 7),
    ("S3-Q", "S3 start: calibration product (OD-13), real devices, parallel devices (OD-08), solver groups (DR-014), stale results (DR-033), datasheet entry, task order", "S3-entry", "APPROVED", "—", "DONE", 7),
    ("S3LOSS-L", "Device loss proposals L-01…L-13 (T_j never defaulted, curves not extrapolated, …)", "S3-LOSS", "APPROVED", "—", "DONE", 13),
    ("S3MAG-M", "Magnetics proposals M-01…M-11", "S3-MAG", "APPROVED", "—", "DONE", 11),
    ("S3THERM-T", "Thermal proposals T-01…T-11 (not converged = INCOMPLETE, T_j-limit rules, …)", "S3-THERM", "APPROVED", "—", "DONE", 11),
    ("S3ENV-E", "Generated operating point proposals E-01…E-18", "S3-ENV", "APPROVED", "—", "DONE", 18),
    ("S3SEL", "Component selection proposals SEL-01…SEL-12", "S3-SEL", "APPROVED", "—", "DONE", 12),
    ("S3ST-Q", "S3 stage review questions Q-2…Q-7 (flux-limit rule, envelope staleness, hand-made links, operating-point leftovers, conditional exit, output inductor terminals)", "S3 stage review", "APPROVED", "—", "DONE", 6),
    ("S2-EXIT", "Declare the S2 exit (checkpoint GE): everything merged incl. the screens", "S2", "APPROVED", "—", "DONE", 1),
    ("S2-QC", "S2 follow-up task building your answer Q-C (b): first task of S4 (your decision 10 Dec)", "S2 stage review r3", "APPROVED", "—", "DONE", 1),
    ("S3-Q7", "Output inductor: connect it in a new topology version (your decision 10 Dec, Q-7 a); a small task in S4", "S3 stage review", "APPROVED", "—", "DONE", 1),
    ("MODE-1012", "Usage saving: a new chat per task, dashboard refreshed at task end, Opus instead of Fable", "owner, 10 Dec", "APPROVED", "—", "DONE", 3),
    ("T2-N1", "T2 (active NPC and T-type structure, counts, interlocks: T2-1…T2-5) and N1 (neutral-point ripple formula, Pou et al. 2005: N1-1…N1-4) — approved by you 13 Dec", "S4-PLAN", "APPROVED", "—", "DONE", 9),
    ("S4LDR-Q", "S4-LDR loader fix: register numbers, typed refusal for a missing terminal, the S4-LOUT order test — all (a), 13 Dec 01:33 IST", "S4-LDR", "APPROVED", "—", "DONE", 3),
    ("S4LDR-N", "S4-LDR builder proposal S4LDR-N-01 (lasting 'only the loader changed' check) — (a) as built, 13 Dec 17:57 IST", "S4-LDR", "APPROVED", "—", "DONE", 1),
    ("OPSCIFAST-Q", "OPS-CI-FAST: records-only scope, parallel tests in CI, records-only local rule — all (a), 13 Dec 01:33 IST", "OPS-CI-FAST", "APPROVED", "—", "DONE", 3),
    ("OPSCIF-N", "OPS-CI-FAST builder proposals OPSCIF-N-01…N-07 (run_tests.sh, role lock, serial marks, rename-safe scope, records PR lint, scope job, any *.md) — all (a), 13 Dec 17:57 IST", "OPS-CI-FAST", "APPROVED", "—", "DONE", 7),
    ("MERGE-S4LDR", "PR #46 (S4-LDR) merged by you 13 Dec with a merge commit", "S4-LDR", "APPROVED", "—", "DONE", 1),
    ("S4TOPO-PB", "S4-TOPO pre-build: clamp role line in the core (1b), NP_SENSE left out (2a), guard over S4-TOPO: commits (3a), build and review in the chat (4a) — 13 Dec 21:08 IST", "S4-TOPO", "APPROVED", "—", "DONE", 4),
    ("S4TOPO-N", "S4-TOPO builder proposals S4TOPO-N-01…03 (ten full prohibited vectors, new versions hold only the new topologies, position class in the slot label)", "S4-TOPO", "APPROVED", "(a) as built", "DONE", 3),
    ("MERGE-S4TOPO", "PR #49 (S4-TOPO) merged by you 13 Dec with a merge commit, after CI fixes 1 and 2", "S4-TOPO", "APPROVED", "—", "DONE", 1),
    ("S4NP-PB", "S4-NP pre-build: rules in inv.npc3l 1.1.0 (1a), TC-04 uses the entered ΔV_np,max (2a), OI-159 to S4-NPCW (3a), OI-157 to S4 exit (4a), tests read the newest params.core (5a) — 14 Dec 00:39 IST", "S4-NP", "APPROVED", "—", "DONE", 5),
    ("S4NP-N", "S4-NP builder proposals S4NP-N-01…05 (C_np on DC_IN, clamp rule key, V_dc,lo in the NP model, TC-08 by allocation, one NP limit per design)", "S4-NP", "APPROVED", "(a) as built", "DONE", 5),
    ("MERGE-S4NP", "PR #51 (S4-NP) merged by you 14 Dec with a merge commit", "S4-NP", "APPROVED", "—", "DONE", 1),
    ("S4NPCW-PB", "S4-NPCW pre-build Q1–Q7 all (a): six methods, OI-159 closed by slot path, new NPC kernels, SPWM PD only, co-packed only, T_j rules + TC-06 in 1.2.0, build and review in the chat — 14 Dec 01:49 IST", "S4-NPCW", "APPROVED", "—", "DONE", 7),
    ("S4NPCW-N", "S4-NPCW builder proposals S4NPCW-N-01…05 (operating point inside the methods, DISCRETE as OI-167, TC-06 not instantiable as OI-168, E_sw not split, which analyses are required)", "S4-NPCW", "APPROVED", "(a) as built", "DONE", 5),
    ("MERGE-S4NPCW", "PR #53 (S4-NPCW) merged by you 14 Dec with a merge commit", "S4-NPCW", "APPROVED", "—", "DONE", 1),
    ("S4REC-PB", "S4-REC pre-build Q1–Q7 all (a): diode bridge only in topo.rectifiers, AFE method unbound, six-pulse 1.1.0 on the stage, root unchanged, HARD rule rec.tc01_dc_out, no losses, build and review in the chat — 14 Dec 03:28 IST", "S4-REC", "APPROVED", "—", "DONE", 7),
    ("S4REC-N", "S4-REC builder proposals S4REC-N-01…04 (rule limit from a requirement, diode positions take no component as OI-172, AFE input definition, overlap method required)", "S4-REC", "APPROVED", "(a) as built", "DONE", 4),
    ("MERGE-S4REC", "PR #55 (S4-REC) merged by you 14 Dec with a merge commit, after CI fix 1", "S4-REC", "APPROVED", "—", "DONE", 1),
    ("S4VAR-PB", "S4-VAR pre-build Q1–Q8 all (a): structure and DC-link checks, S5/S6 CONTROLLED_SWITCH, two new stages in topo.inverters 2.18.0, 3L methods on both stages, stress.blocking_ttype, new stage definitions, N1 on the T-type, build and review in the chat — 14 Dec 13:59 IST", "S4-VAR", "APPROVED", "—", "DONE", 8),
    ("S4VAR-N", "S4-VAR builder proposals S4VAR-N-01…05 (PROHIBITED rows break an interlock, T-type TC-04 option, active clamps by label, O_UL one branch per direction, T-type hazard names)", "S4-VAR", "APPROVED", "(a) as built; N-02 option 1", "DONE", 5),
    ("S4VAR-N02", "S4-VAR T-type TC-04: option 1, no TC-04 on the T-type for now, OI-178 for S4-FIX — your answer 14 Dec 15:22 IST", "S4-VAR", "APPROVED", "option 1", "DONE", 1),
    ("MERGE-S4VAR", "PR #57 (S4-VAR) and PR #58 (N-02 records) merged by you 14 Dec with merge commits", "S4-VAR", "APPROVED", "—", "DONE", 1),
    ("OPSCIT-Q", "OPS-CI-TIMEOUT pre-build Q1–Q5 all (a): 300 s per test, job limits 5/45/20/30, durations list, no sharding, build in the chat — 14 Dec 16:18 IST", "OPS-CI-TIMEOUT", "APPROVED", "—", "DONE", 5),
    ("OPSCIT-N", "OPS-CI-TIMEOUT builder proposals OPSCIT-N-01…03 (no timeout method pinned, committed hang test, limit covers fixtures)", "OPS-CI-TIMEOUT", "APPROVED", "(a) as built", "DONE", 3),
    ("MERGE-OPSCIT", "PR #60 (OPS-CI-TIMEOUT, with the S4-VAR records) merged by you 14 Dec with a merge commit; PR #59 merged the S4-VAR records too", "OPS-CI-TIMEOUT", "APPROVED", "—", "DONE", 1),
    ("S4BAT-PB", "S4-BAT pre-build Q1–Q8 all (a): G-05 now and G-06 as S4-DCDC, FIXTURE bat.string in topo.storage 1.0.0, three methods, HARD autonomy rule from a MIN requirement, k factors required, linear OCV, FIXTURE design through the API, build and review in the chat — 14 Dec 17:01 IST", "S4-BAT", "APPROVED", "—", "DONE", 8),
    ("S4BAT-N", "S4-BAT builder proposals S4BAT-N-01…05 (DC_LINK filing, MODEL_NOT_APPLICABLE for POWER_NOT_DELIVERABLE, 67.45 vs 67.5 min, no assignable battery component, backup time on the stage)", "S4-BAT", "APPROVED", "(a) as built", "DONE", 5),
    ("MERGE-S4BAT", "PR #62 (S4-BAT, with the 3-way CI sharding and the PR #60 records) merged by you 14 Dec with a merge commit; PR #61 merged the PR #60 records", "S4-BAT", "APPROVED", "—", "DONE", 1),
    ("S4DCDC-PB", "S4-DCDC pre-build: Q1 b (boost + FIXTURE buck, DAB to OI-186), Q2–Q8 a — 14 Dec 20:13 IST", "S4-DCDC", "APPROVED", "—", "DONE", 8),
    ("S4DCDC-N", "S4-DCDC builder proposals S4DCDC-N-01…05 (FIXTURE buck, CCM test by ripple fraction, no assignable DC inductor, FLOATING low rail, reverse_path_impl needed)", "S4-DCDC", "APPROVED", "(a) as built", "DONE", 5),
    ("MERGE-S4DCDC", "PR #64 (S4-DCDC) merged by you 14 Dec with a merge commit; PR #63 merged the S4-BAT records", "S4-DCDC", "APPROVED", "—", "DONE", 1),
    ("S4FIX-PB", "S4-FIX pre-build Q1–Q8 all (a) and S4-REVIEW SR-1…3 (a) — 14 Dec 21:01 IST", "S4-FIX", "APPROVED", "—", "DONE", 11),
    ("S4FIX-N", "S4-FIX builder proposals S4FIX-N-01…08 (T-type rule keys, refuse an empty slot list, R11 equivalent, evaluator objects() ignores slot, field wording, index check in the shared lookup, a_cu binding half tested directly, six more order-dependent tests OI-195)", "S4-FIX", "APPROVED", "(a) as built", "DONE", 8),
    ("MERGE-S4FIX", "PR #66 (S4-FIX) merged by you 15 Dec with a merge commit", "S4-FIX", "APPROVED", "—", "DONE", 1),
    ("OI196-WHEN", "OI-196 fixed before S4-REVIEW as its own small task — 15 Dec ~02:05 IST", "OPS-OI196", "APPROVED", "(a) fix first", "DONE", 1),
    ("MERGE-OI196", "PR #68 (OPS-OI196) merged by you 15 Dec; OI-196 closed", "OPS-OI196", "APPROVED", "—", "DONE", 1),
    ("OI196-Q", "OPS-OI196 review questions: Q1 (a) CI checks out full history so the change-set tests run; Q2 (a) silent skips and subject-only matching go into the OI-195 test-maintenance task — 15 Dec 03:29 IST", "OPS-OI196", "APPROVED", "(a), (a)", "DONE", 2),
    ("CIHIST-GO", "Build OPS-CI-HIST now, including the two Windows test fixes — 15 Dec 03:37 IST", "OPS-CI-HIST", "APPROVED", "yes", "DONE", 1),
    ("CIHIST-011", "PR-OPS-CI-HIST-011: a named skip marker (e.g. @requires_git) passes the CI skip check — carry to the OI-195 task (recommended) or fix now", "OPS-CI-HIST", "PENDING", "—", "NOW", 1),
    ("MERGE-CIHIST", "Merge PR #69 (OPS-CI-HIST) with a merge commit", "OPS-CI-HIST", "PENDING", "—", "NOW", 1),
    ("MERGE-STATUS-S4DCDC", "PR #65 (S4-DCDC records, S4-FIX card) merged by you 14 Dec", "S4-DCDC", "APPROVED", "—", "DONE", 1),
    ("OPSCIF-FIX", "OPS-CI-FAST review fixes PR-OPSCIF-001, -002 — OK given 13 Dec 18:33 IST, built", "OPS-CI-FAST", "APPROVED", "—", "DONE", 2),
    ("MERGE-47", "Merge PR #47 (OPS-CI-FAST) into main (merge commit) — merged by you 13 Dec", "OPS-CI-FAST", "APPROVED", "—", "DONE", 1),
    ("MERGE-44", "PR #43 (dashboard) and PR #44 (S4 stage plan) merged by you 12–13 Dec with merge commits", "S4-PLAN", "APPROVED", "—", "DONE", 2),
    ("S4PLAN-Q", "S4 card: S4-TOPO Q1–Q8, S4-NP Q1–Q6, S-1 — all recommended options (a), 12 Dec 20:28 IST", "owner, 12 Dec", "APPROVED", "—", "DONE", 15),
    ("STATUS-MERGE", "status/s2-stage-review: merge into main (your answer 12 Dec 20:28 IST) — PR #43 opened", "owner, 12 Dec", "APPROVED", "—", "DONE", 1),
    ("S4LOUT-Q", "S4-LOUT: one inductor position for 3 phases; old designs untouched; selection rule kept; stage plan after the merge; loader workaround N-01; records incl. DR-076", "owner, 11 Dec", "APPROVED", "—", "DONE", 6),
    ("MERGE-41", "PR #40 (line endings) merged; PR #41 (S4-LOUT) treated as merged; next: S4 stage plan (stage planner) in a new chat", "S4-LOUT", "APPROVED", "—", "DONE", 1),
    ("MERGE-38", "PR #38 (records + S4 process) and PR #39 (S4-QC) merged; next task S4-LOUT in a new chat", "S4-QC", "APPROVED", "—", "DONE", 1),
    ("S4QC-Q", "S4-QC: run note per unrecorded newer range; draft follows the newest package (also when it loosens a range); note text kept; N-01, N-02, DR-075", "owner, 10 Dec", "APPROVED", "—", "DONE", 1),
    ("MERGE-36-37", "PR #36 (UI-02) and PR #37 (whole S3) merged", "10 Dec", "APPROVED", "—", "DONE", 2),
    ("S2-PLAN-0.2", "Revised S2 plan rev 0.2 (sign-in key, N.2 conventions, S2-entry items)", "S2-entry review", "APPROVED", "—", "DONE", 1),
    ("PACKETS", "Task packets CL-04b, GD-01 and S2 rev 0.1 approved, with your answers", "6 Dec", "APPROVED", "—", "DONE", 3),
    ("DR-051", "S2 first-build choices: React UI, N.2 routes, passkey in UI-01, install key + launcher sign-in", "S2-entry", "APPROVED", "—", "DONE", 4),
    ("OD-12", "First user: PE designer (WF-05/06)", "S2-entry", "APPROVED", "—", "DONE", 1),
    ("S2-DEFER", "Deferred to where used: DR-015 (S2-METH), DR-035 and DR-036 (S5), OI-041 (multi-user)", "S2-entry", "DEFERRED", "Where each is used", "LATER", 4),
    ("OD-01b", "Constraint evaluation engine: PEEP's own evaluator (DR-050)", "GD-01", "APPROVED", "—", "DONE", 1),
    ("GD01-OWNER", "CP human-review steps replaced by your rule; TC-04 role union and 14 conventions go to the S2 evaluator task", "GD-01", "APPROVED", "—", "DONE", 3),
    ("CL04B-OWNER", "Clean-up answers: fixed path values later; lost-capabilities follow-up; DR-002 note; RC-063 and exact k_mod approved; interlocks interim", "CL-04b", "APPROVED", "—", "DONE", 6),
    ("CL07B-OWNER", "API answers: N-97…N-109 approved; 401 UNAUTHENTICATED; edit check and extra reads in UI-01; packages loaded at install (follow-up)", "CL-07b", "APPROVED", "—", "DONE", 5),
    ("MERGE-20-21", "PR #20 (CL-04b) and PR #21 (API) merged", "7 Dec", "APPROVED", "—", "DONE", 2),
    ("PKG01-OWNER", "Package loading: start now; load them marked FIXTURE; start with a warning on failure; N-110 approved", "PKG-01", "APPROVED", "—", "DONE", 4),
    ("UI-01-PLAN", "Web UI plan: two pieces, served on the same address, N-111…N-118 approved", "UI-01", "APPROVED", "—", "DONE", 3),
    ("UI01A-OWNER", "UI-01a review answers: refused freeze does not raise the version; If-Match optional for now; plan edit confirmed (rev 0.2.1)", "UI-01a", "APPROVED", "—", "DONE", 3),
    ("MERGE-25", "PR #25 (UI-01a web UI part 1) merged", "8 Dec", "APPROVED", "—", "DONE", 1),
    ("MERGE-26", "PR #26 (UI-01b web UI part 2) merged", "8 Dec", "APPROVED", "—", "DONE", 1),
    ("UI01B-OWNER", "UI-01b answers: N-119…N-122 approved; passkey deferred (DR-052, OI-062); inferred root types accepted; DESIGN_WIDE-only for now", "UI-01b", "APPROVED", "—", "DONE", 7),
    ("S2EVAL-PLAN", "S2-EVAL plan approved; conventions GD01-N-01…N-14; EXPR_ARITHMETIC_ERROR; governing_context field; margin definitions (DR-053)", "S2-EVAL", "APPROVED", "—", "DONE", 4),
    ("S2EVAL-OWNER", "S2-EVAL answers: k_v = 0 gives FAIL in the WP4A form; governing context rule (branch tracking with S2-RUN); lockfile E with OD-06; S2E-N-02…10 approved (DR-054)", "S2-EVAL", "APPROVED", "—", "DONE", 11),
    ("MERGE-27", "PR #27 (S2-EVAL production rule evaluator) merged", "8 Dec", "APPROVED", "—", "DONE", 1),
    ("S2METH-PLAN", "S2-METH plan approved; fidelity levels L0–L6 (DR-015); ship method, topology 2.4.0 and parameter 1.1.0 packages; engineer picks the analyses; API only (DR-055)", "S2-METH", "APPROVED", "—", "DONE", 4),
    ("S2METH-OWNER", "S2-METH answers: method rules, resolution and pinning, rule/data details, API and hashes approved (DR-056)", "S2-METH", "APPROVED", "—", "DONE", 19),
    ("MERGE-28", "PR #28 (S2-METH first method package) merged", "8 Dec", "APPROVED", "—", "DONE", 1),
    ("S2RUN-PLAN", "S2-RUN plan: two PRs; DIRECT/DERIVED meanings; results stay in the run; evidence in the database (DR-057)", "S2-RUN", "APPROVED", "—", "DONE", 4),
    ("S2RUNA-OWNER", "S2-RUN-a answers: ownership kept as built (WP2/WP5, MOD-03 mismatch recorded); requirement fields, allocation rules, records and checks approved (DR-059)", "S2-RUN", "APPROVED", "—", "DONE", 13),
    ("S2RUNB-OWNER", "S2-RUN-b answers: run ownership kept as built (WP5 runs, WP2 evidence; S1/packet mismatches recorded); run rules, verdict and freeze link approved; S2 gaps accepted (DR-060)", "S2-RUN", "APPROVED", "—", "DONE", 12),
    ("S2REL-OWNER", "S2-REL answers: proposals S2REL-N-01…15 approved; DIRECT values stay in the run until write-back (Q-18), OI-067 closed; replay stores one report; source differences RC-084…086 accepted (DR-063)", "S2-REL", "APPROVED", "—", "DONE", 4),
    ("MERGE-32", "PR #32 (S2-REL) merged", "9 Dec", "APPROVED", "—", "DONE", 1),
    ("OD-06", "Runtime pins (lockfile E): pin software versions now, container ID as information; replay on newer software runs and reports; S2-REL as one PR (DR-062)", "S2-REL", "APPROVED", "—", "DONE", 3),
    ("GE-ANSWERS", "Checkpoint GE: Q-12 v_dc entered now, method in S3; Q-13 closed; Q-17 runs allowed in review; OD-06 at S2-REL (DR-058)", "S2-RUN", "APPROVED", "—", "DONE", 4),
    ("MERGE-23", "PR #23 (PKG-01 package loading) merged", "7 Dec", "APPROVED", "—", "DONE", 1),
    ("OD-LIB-1", "Function and port-type vocabulary governance: deferred to library work", "CL-01-02", "DEFERRED", "S5 entry", "LATER", 1),
    ("OD-TEN-1", "Container runtime on your PC: Docker Desktop", "CL-01-02", "APPROVED", "—", "DONE", 1),
    ("OD-TEN-2", "Local UI sign-in: Windows user + optional passkey", "CL-01-02", "APPROVED", "—", "DONE", 1),
    ("OD-05", "Legacy WP3 key mapping: deferred to S5 (stays a proposal)", "S1-CX", "DEFERRED", "S5 entry", "LATER", 1),
    ("NEXT-6DEC", "Next work after S1: all four (S2, dashboard, GD-01, CL-04b)", "owner card", "APPROVED", "—", "DONE", 1),
    ("GC-07", "dcl.2w structure oracle (stays FIXTURE until a sourced one exists)", "CL-03-06", "APPROVED", "—", "DONE", 1),
    ("OD-TEN-4", "Self-approval in single-user mode: V.4 SELF_APPROVED rule", "CL-01-02", "APPROVED", "—", "DONE", 1),
    ("S1-R", "Decisions on the S1 review findings in three rounds (merged markers, P4, optional ports, module ports, tenant links, N-96, same fingerprint, WP5 grant)", "S1 review", "APPROVED", "—", "DONE", 14),
    ("N-90…N-96", "My proposals in S1-R", "S1-R", "APPROVED", "—", "DONE", 7),
    ("CODEX-LOOP", "Stage-end Codex review loop (fix branch, Claude check, Codex re-check, max 3 rounds); replaced 9 Dec by STAGE-REVIEW", "owner card", "APPROVED", "—", "DONE", 1),
    ("REVIEW", "Review strategy: independent Claude per task, Codex once per phase; author self-check (stage part replaced 9 Dec by STAGE-REVIEW)", "owner card", "APPROVED", "—", "DONE", 2),
    ("STAGE-REVIEW", "Stage reviews by a separate independent Claude agent instead of Codex, from S2 on; same loop: fix branch, self-check, re-review, max 3 rounds, then the owner decides (DR-061)", "owner, 9 Dec", "APPROVED", "—", "DONE", 1),
    ("OD-LIB-2", "Minimum block maturity per freeze class", "CL-01-02", "PENDING", "S5 entry", "LATER", 1),
    ("OD-LIB-3", "Library roles: block owner, reviewer, approver", "CL-01-02", "PENDING", "S5 entry", "LATER", 1),
    ("OD-TEN-3", "Export archive format", "CL-01-02", "PENDING", "Before the first cloud step", "LATER", 1),
    ("OD-LIB-4", "Public library operation", "CL-01-02", "PENDING", "S9", "LATER", 1),
    ("DCP-001", "Gate items GA, GB, GC (all but GC-07)", "CL-03-06", "APPROVED", "—", "DONE", 21),
    ("N-01…N-14", "Contract rules", "CL-07", "APPROVED", "—", "DONE", 14),
    ("N-15…N-29", "Database rules", "CL-11a", "APPROVED", "—", "DONE", 15),
    ("N-75…N-89", "Lifecycle rules from CL-11e", "CL-11e", "APPROVED", "—", "DONE", 15),
    ("N-60…N-74, N-86, N-87", "Parameter rules from CL-11d", "CL-11d", "APPROVED", "—", "DONE", 17),
    ("N-44…N-59", "Structure rules (N-56: dcl.2w port named DC_2W as in S1)", "CL-11c", "APPROVED", "—", "DONE", 16),
    ("N-30…N-43", "Topology knowledge rules (N-40 recorded as a deviation from WP4A §16.3)", "CL-11b", "APPROVED", "—", "DONE", 14),
]

# id, label, kind (task / gate / decision / milestone / input), status (DONE / ACTIVE / BLOCKING / CONDITIONAL / PLANNED), depends_on, phase
# S2–S9 rows are phase work packages from Part S (not yet task packets); IN-* rows are real-world inputs
GRAPH = [
    # S0 / S1 detail (tasks with task packets)
    ("CL-01-02", "CL-01-02 Reuse + tenancy", "task", "DONE", "", "S0"),
    ("CL-03-06", "CL-03-06 Decisions DCP-001", "task", "DONE", "CL-01-02", "S0"),
    ("CL-07", "CL-07 Contracts", "task", "DONE", "CL-03-06", "S0"),
    ("GD-01", "GD-01 Engine comparison", "task", "DONE", "CL-07", "S0"),
    ("GA", "GA Gate", "gate", "DONE", "CL-03-06", "S1"),
    ("GB", "GB Gate", "gate", "DONE", "CL-03-06", "S1"),
    ("CL-04b", "CL-04b WP4A change sheet", "task", "DONE", "CL-03-06", "S1"),
    ("CL-08", "CL-08 Cybersecurity (follow-up, moved from S1)", "task", "PLANNED", "", "S2"),
    ("CL-11a", "CL-11a DB baseline", "task", "DONE", "CL-07, GA", "S1"),
    ("CL-11b", "CL-11b Topology knowledge", "task", "DONE", "CL-11a", "S1"),
    ("CL-11c", "CL-11c Structure", "task", "DONE", "CL-11b", "S1"),
    ("CL-11d", "CL-11d Parameters", "task", "DONE", "CL-11c, GB", "S1"),
    ("CL-11e", "CL-11e Lifecycle + freeze", "task", "DONE", "CL-11c, CL-11d", "S1"),
    ("GC-07", "GC-07 dcl.2w structure (approved)", "decision", "DONE", "", "S1"),
    ("GC", "GC Gate", "gate", "DONE", "GC-07", "S1"),
    ("CL-09", "CL-09 Traceability (follow-up, moved from S1)", "task", "PLANNED", "CL-04b", "S2"),
    ("S1-R", "S1-R Fixes from the independent S1 review", "task", "DONE", "CL-11e, GC", "S1"),
    ("S1REV", "S1-REVIEW Codex stage review of all S1 (merged)", "task", "DONE", "S1-R", "S1"),
    ("S1X", "S1 exit", "milestone", "DONE", "S1REV", "S1"),
    # S2 (phase work packages from Part S; split into task packets when S2 starts)
    ("OD-01b", "OD-01b Engine: PEEP evaluator (approved)", "decision", "DONE", "GD-01", "S2"),
    ("GD", "GD Gate", "gate", "DONE", "OD-01b", "S2"),
    ("OD-TEN-1", "OD-TEN-1 Container runtime: Docker Desktop (approved)", "decision", "DONE", "", "S2"),
    ("OD-TEN-2", "OD-TEN-2 UI sign-in: Windows user + passkey (approved)", "decision", "DONE", "", "S2"),
    ("OD-TEN-4", "OD-TEN-4 Self-approval rule (approved)", "decision", "DONE", "", "S2"),
    ("S2-ENTRY", "S2-ENTRY Setup decisions and S2 plan", "task", "DONE", "S1X, OD-TEN-1, OD-TEN-2", "S2"),
    ("S2", "S2 start", "milestone", "DONE", "S2-ENTRY, GD", "S2"),
    ("CL-07b", "CL-07b REST API and local stack", "task", "DONE", "S2-ENTRY", "S2"),
    ("PKG-01", "PKG-01 Packages loaded at install", "task", "DONE", "CL-07b", "S2"),
    ("UI-01a", "UI-01a Web UI part 1", "task", "DONE", "CL-07b, PKG-01, OD-TEN-1, OD-TEN-2", "S2"),
    ("UI-01", "UI-01b Web UI part 2", "task", "DONE", "UI-01a", "S2"),
    ("S2-EVAL", "S2-EVAL Full constraint evaluator", "task", "DONE", "S2, GD", "S2"),
    ("S2-METH", "S2-METH Method dc.min_voltage_2l, lockfile C", "task", "DONE", "S2-EVAL", "S2"),
    ("S2-RUN", "S2-RUN Calculation run, evidence, assessment", "task", "DONE", "S2-METH", "S2"),
    ("S2-REL", "S2-REL RELEASE freeze and replay check", "task", "DONE", "S2-RUN, OD-TEN-4, OD-06", "S2"),
    ("GE", "GE Gate (S2 exit decisions)", "gate", "DONE", "S2-RUN", "S2"),
    ("S2REV", "S2-REVIEW stage review of all S2, 3 rounds, accepted (DR-061)", "task", "DONE", "S2-REL", "S2"),
    ("S2-ST", "S2-ST Fixes for the stage review (PR #35 merged)", "task", "DONE", "S2REV", "S2"),
    ("UI-02", "UI-02 Screens for the S2 chain (merged PR #36)", "task", "DONE", "S2-ST", "S2"),
    ("D-S2ST", "Your answers D-1…D-7, S2ST-N, Q-B, Q-C (answered 9 Dec)", "decision", "DONE", "S2REV", "S2"),
    ("S2X", "S2 exit (requirement → run → evidence → freeze)", "milestone", "DONE", "S2-REL, S2REV, S2-ST, D-S2ST, GE, UI-01", "S2"),
    # S3
    ("IN-CAL", "IN-CAL Calibration data (OD-13; you or suppliers)", "input", "PLANNED", "", "S3"),
    ("IN-COMP", "IN-COMP Datasheets for about 20 devices", "input", "PLANNED", "", "S3"),
    ("D-S3Q", "Your answers S3-Q1…Q7 (approved 10 Dec)", "decision", "DONE", "", "S3"),
    ("S3-PLAN", "S3-PLAN Methods in dependency order, 11 scalar methods (merged)", "task", "DONE", "S2-ST", "S3"),
    ("S3-COMP", "S3-COMP Component library, lockfile D (merged)", "task", "DONE", "S3-PLAN", "S3"),
    ("S3-IMP", "S3-IMP Impact engine v1 (merged)", "task", "DONE", "S3-COMP", "S3"),
    ("S3-LOSS", "S3-LOSS Device losses (merged)", "task", "DONE", "S3-COMP", "S3"),
    ("S3-MAG", "S3-MAG Magnetics methods (merged)", "task", "DONE", "S3-COMP", "S3"),
    ("S3-ENV", "S3-ENV Generated operating points (merged)", "task", "DONE", "S3-PLAN", "S3"),
    ("S3-THERM", "S3-THERM Thermal and solver groups (merged)", "task", "DONE", "S3-LOSS", "S3"),
    ("S3-INT", "S3-INT Integration into one stack (merged)", "task", "DONE", "S3-THERM, S3-MAG, S3-ENV, S3-IMP", "S3"),
    ("S3-SEL", "S3-SEL Component selection (merged)", "task", "DONE", "S3-INT", "S3"),
    ("S3REV", "S3-REVIEW stage review accepted; PR #37 merged 10 Dec", "task", "DONE", "S3-IMP, S3-ENV, S3-SEL", "S3"),
    ("S3M", "S3 built and merged (PR #37, conditional exit)", "milestone", "DONE", "S3REV", "S3"),
    ("D-S3ST", "Your answers: S3 stage questions and all S3 task lists (approved 10 Dec)", "decision", "DONE", "", "S3"),
    ("S3X", "S3X Review Gate 2: conditional, waiting for real data (calibration data OD-13, agreed tolerance, real datasheets)", "milestone", "CONDITIONAL", "S2X, S3M, D-S3Q, D-S3ST, IN-CAL, IN-COMP", "S3"),
    # S4
    ("S4-QC", "S4-QC Runs stop writing packages into the lockfile (Q-C b)", "task", "DONE", "S3M", "S4"),
    ("S4-LOUT", "S4-LOUT Output inductor connected in a new topology version (Q-7 a)", "task", "DONE", "S3M", "S4"),
    ("S4-PLAN", "S4-PLAN Stage plan + briefs S4-TOPO / S4-NP (merged PR #44)", "task", "DONE", "S4-LOUT", "S4"),
    ("D-S4PLAN", "Your S4 card answers (all recommended, 12 Dec)", "decision", "DONE", "", "S4"),
    ("D-T2N1", "D-T2N1 T2 drawing and N1 formula approved by you (13 Dec)", "decision", "DONE", "S4-PLAN", "S4"),
    ("D-S4LDR", "D-S4LDR Your card answers on the S4-LDR brief and S4LDR-N-01 (all a, 13 Dec)", "decision", "DONE", "S4-PLAN", "S4"),
    ("S4-LDR", "S4-LDR Loader fix OI-155 (two-pass loading; merged PR #46)", "task", "DONE", "S4-PLAN, D-S4PLAN, D-S4LDR", "S4"),
    ("OPS-CI-FAST", "OPS-CI-FAST Faster CI: records-only scope, parallel tests (PR #47)", "task", "DONE", "S4-PLAN", "S4"),
    ("S4-TOPO", "S4-TOPO Diode-clamped NPC + split DC link as packages (merged PR #49)", "task", "DONE", "S4-LDR", "S4"),
    ("S4-NP", "S4-NP 3L methods: min DC voltage, TC-04, NP balance TC-08 (merged PR #51)", "task", "DONE", "S4-TOPO, D-T2N1", "S4"),
    ("S4-NPCW", "S4-NPCW NPC losses, thermal and ripple (merged PR #53)", "task", "DONE", "S4-NP", "S4"),
    ("S4-REC", "S4-REC Rectifier packages, G-02 complete (merged PR #55)", "task", "DONE", "S4-TOPO", "S4"),
    ("S4-VAR", "S4-VAR Active NPC and T-type (to the T2 drawing; merged PR #57)", "task", "DONE", "S4-NP, D-T2N1", "S4"),
    ("OPS-CI-TIMEOUT", "OPS-CI-TIMEOUT CI time limits: 300 s per test, job limits (DR-088; merged PR #60)", "task", "DONE", "OPS-CI-FAST", "S4"),
    ("S4-BAT", "S4-BAT Battery methods G-05 (DR-082; merged PR #62)", "task", "DONE", "S4-TOPO", "S4"),
    ("S4-DCDC", "S4-DCDC DC-DC methods G-06 (DR-083 ACCEPTED; merged PR #64)", "task", "DONE", "S4-BAT", "S4"),
    ("S4-FIX", "S4-FIX Carry-overs OI-152, OI-153, OI-156, OI-178, test isolation, vsi2l strings (DR-086; merged PR #66)", "task", "DONE", "S4-PLAN", "S4"),
    ("OPS-OI196", "OPS-OI196 Change-set tests ignore merge commits (OI-196; merged PR #68)", "task", "DONE", "S4-FIX", "S4"),
    ("OPS-CI-HIST", "OPS-CI-HIST Change-set tests run in CI; Windows test fixes (PR #69)", "task", "IN_PROGRESS", "OPS-OI196", "S4"),
    ("S4REV", "S4-REVIEW stage review (DR-061)", "task", "IN_PROGRESS", "S4-NPCW, S4-REC, S4-VAR, S4-BAT, S4-DCDC, S4-FIX, OPS-OI196, OPS-CI-HIST", "S4"),
    ("S4X", "S4 exit (new topologies without code change, NFR-010)", "milestone", "PLANNED", "S4REV, S4-LOUT, S4-QC", "S4"),
    # S5
    ("OD-LIB-1", "OD-LIB-1 Your decision: vocabulary governance (deferred to S5)", "decision", "BLOCKING", "", "S5"),
    ("OD-LIB-2", "OD-LIB-2 Your decision: block maturity", "decision", "BLOCKING", "", "S5"),
    ("OD-LIB-3", "OD-LIB-3 Your decision: library roles", "decision", "BLOCKING", "", "S5"),
    ("OD-TEN-3", "OD-TEN-3 Your decision: export format", "decision", "BLOCKING", "", "S5"),
    ("OD-05", "OD-05 Your decision: legacy key map (deferred to S5)", "decision", "BLOCKING", "", "S5"),
    ("GF", "GF Gate (battery increment)", "gate", "PLANNED", "S3X, OD-05", "S5"),
    ("S5-LOCKE", "S5-LOCKE Lockfile E, runtime pins", "task", "PLANNED", "S3X, GF", "S5"),
    ("S5-MIG", "S5-MIG Legacy WP3/WP13 migration", "task", "PLANNED", "S3X, OD-TEN-3, OD-05", "S5"),
    ("S5-HARD", "S5-HARD Benchmarks, backup drill, hardening", "task", "PLANNED", "S3X, CL-08, OD-LIB-1, OD-LIB-2, OD-LIB-3", "S5"),
    ("S5X", "S5 exit (performance and safety targets met)", "milestone", "PLANNED", "S5-LOCKE, S5-MIG, S5-HARD", "S5"),
    # S6
    ("IN-SCH", "IN-SCH A real KiCad reference design (you)", "input", "PLANNED", "", "S6"),
    ("S6-BOM", "S6-BOM BOM module", "task", "PLANNED", "S3X, S4X", "S6"),
    ("S6-EDR", "S6-EDR Design repository, scaffold generator", "task", "PLANNED", "S6-BOM", "S6"),
    ("S6-KICAD", "S6-KICAD KiCad 3-way sync, checks SC-01…10", "task", "PLANNED", "S6-EDR, IN-SCH", "S6"),
    ("S6X", "S6 exit (XG-1, XG-2)", "milestone", "PLANNED", "S6-KICAD", "S6"),
    # S7
    ("IN-MCU", "IN-MCU MCU vendor datasheets (2 families)", "input", "PLANNED", "", "S7"),
    ("IN-HIL", "IN-HIL Reference board for timing test", "input", "PLANNED", "", "S7"),
    ("S7-MCU", "S7-MCU MCU catalogue, pin allocation solver", "task", "PLANNED", "S6X, IN-MCU", "S7"),
    ("S7-BSP", "S7-BSP BSP generator, toolchains, CI builds", "task", "PLANNED", "S7-MCU", "S7"),
    ("S7-TIME", "S7-TIME Timing budgets", "task", "PLANNED", "S7-BSP, IN-HIL", "S7"),
    ("S7X", "S7 exit (XG-3, XG-4)", "milestone", "PLANNED", "S7-TIME", "S7"),
    # S8
    ("IN-MEAS", "IN-MEAS Measurements on real hardware", "input", "PLANNED", "", "S8"),
    ("S8-SIM", "S8-SIM Simulation templates, correlation", "task", "PLANNED", "S3X, S6X", "S8"),
    ("S8-VER", "S8-VER Test plans, measurement ingestion", "task", "PLANNED", "S8-SIM, IN-MEAS", "S8"),
    ("S8-PCB", "S8-PCB PCB constraints, manufacturing package", "task", "PLANNED", "S6X", "S8"),
    ("S8X", "S8 exit (models VALIDATED)", "milestone", "PLANNED", "S8-VER, S8-PCB", "S8"),
    # S9
    ("OD-LIB-4", "OD-LIB-4 Your decision: public library", "decision", "BLOCKING", "", "S9"),
    ("IN-PROD", "IN-PROD A real product and signing service", "input", "PLANNED", "", "S9"),
    ("S9-REL", "S9-REL Release service, release BOM", "task", "PLANNED", "S8X, S7X", "S9"),
    ("S9-AI", "S9-AI AI use cases behind evaluation gates", "task", "PLANNED", "S8X", "S9"),
    ("S9-CHG", "S9-CHG Change control, multi-product, library", "task", "PLANNED", "S9-REL, OD-LIB-4", "S9"),
    ("S9X", "S9 exit (first product released through PEEP)", "milestone", "PLANNED", "S9-REL, S9-AI, S9-CHG, IN-PROD", "S9"),
]

# task, round label, reviewer, critical, major, minor, info, verdict, seq
REVIEWS = [
    ("CL-01-02", "Packet Codex r1", "Codex", 0, 5, 2, 0, "REWORK_REQUIRED", 0.1),
    ("CL-01-02", "Packet Codex r2", "Codex", 0, 1, 0, 0, "REWORK_REQUIRED", 0.2),
    ("CL-01-02", "Codex r1", "Codex", 0, 5, 0, 0, "REWORK_REQUIRED", 1),
    ("CL-01-02", "Codex r2", "Codex", 0, 0, 0, 0, "HUMAN_DECISION_REQUIRED", 2),
    ("CL-03-06", "Codex r1", "Codex", 0, 1, 1, 0, "REWORK_REQUIRED", 3),
    ("CL-03-06", "Codex r2", "Codex", 0, 1, 0, 0, "REWORK_REQUIRED", 4),
    ("CL-03-06", "Codex r3", "Codex", 0, 0, 0, 0, "ACCEPT_WITH_OBSERVATIONS", 5),
    ("CL-07", "Codex r1", "Codex", 0, 5, 1, 0, "REWORK_REQUIRED", 6),
    ("CL-07", "Codex r2", "Codex", 0, 1, 0, 0, "REWORK_REQUIRED", 7),
    ("CL-07", "Codex r3", "Codex", 0, 0, 0, 0, "ACCEPT_WITH_OBSERVATIONS", 8),
    ("CL-11a", "Pre-review r1", "Independent Claude", 0, 6, 10, 5, "REWORK_REQUIRED", 9),
    ("CL-11a", "Codex r1", "Codex", 0, 3, 1, 0, "REWORK_REQUIRED", 10),
    ("CL-11a", "Codex r2", "Codex", 0, 0, 0, 1, "HUMAN_DECISION_REQUIRED", 11),
    ("CL-11b", "Pre-review r1", "Independent Claude", 1, 7, 9, 4, "REWORK_REQUIRED", 12),
    ("CL-11b", "Codex r1", "Codex", 0, 3, 0, 1, "REWORK_REQUIRED", 13),
    ("CL-11b", "Codex r2", "Codex", 0, 0, 0, 0, "ACCEPT_WITH_OBSERVATIONS", 13.5),
    ("CL-11c", "Codex r1", "Codex", 0, 4, 0, 0, "REWORK_REQUIRED", 14),
    ("CL-11c", "Codex r2", "Codex", 0, 1, 0, 0, "REWORK_REQUIRED", 15),
    ("CL-11c", "Codex r3", "Codex", 0, 0, 0, 0, "HUMAN_DECISION_REQUIRED", 16),
    ("CL-11c", "Codex r4", "Codex", 0, 0, 0, 1, "ACCEPT_WITH_OBSERVATIONS", 17),
    ("CL-11d", "Codex r1", "Codex", 2, 3, 1, 0, "REWORK_REQUIRED", 18),
    ("CL-11e", "Codex r1", "Codex", 3, 3, 1, 0, "REWORK_REQUIRED", 19),
    ("CL-11d", "Codex r2", "Codex", 0, 0, 1, 0, "HUMAN_DECISION_REQUIRED", 20),
    ("CL-11e", "Codex r2", "Codex", 0, 1, 0, 1, "REWORK_REQUIRED", 21),
    ("CL-11d", "Codex r3", "Codex", 0, 0, 0, 0, "ACCEPT_WITH_OBSERVATIONS", 22),
    ("CL-11e", "Codex r3", "Codex", 0, 0, 0, 1, "ACCEPT", 23),
    ("S1", "Claude review r1 (all S1)", "Claude agent", 0, 4, 10, 3, "REWORK_REQUIRED", 24),
    ("S1-R", "Claude review r2", "Independent Claude", 0, 1, 5, 5, "REWORK_REQUIRED", 25),
    ("S1-R", "Claude review r3", "Independent Claude", 0, 0, 4, 4, "REWORK_REQUIRED", 26),
    ("S1-R", "Claude review r4", "Independent Claude", 0, 0, 1, 3, "REWORK_REQUIRED", 27),
    ("S1", "Codex stage review r1", "Codex", 0, 0, 2, 0, "ACCEPT_WITH_OBSERVATIONS", 28),
    ("S1-CX", "Pre-review r1", "Independent Claude", 0, 1, 5, 3, "REWORK_REQUIRED", 29),
    ("S1-CX", "Claude review r2", "Independent Claude", 0, 0, 3, 0, "ACCEPT_WITH_OBSERVATIONS", 30),
    ("S1", "Codex stage review r2", "Codex", 0, 0, 0, 0, "ACCEPT", 31),
    ("S2-entry", "Pre-review r1", "Independent Claude", 0, 2, 7, 3, "REWORK_REQUIRED", 32),
    ("S2-entry", "Claude review r2", "Independent Claude", 0, 0, 4, 3, "ACCEPT_WITH_OBSERVATIONS", 33),
    ("GD-01", "Pre-review r1", "Independent Claude", 0, 0, 5, 9, "ACCEPT_WITH_OBSERVATIONS", 34),
    ("CL-04b", "Pre-review r1", "Independent Claude", 0, 1, 3, 6, "REWORK_REQUIRED", 35),
    ("CL-07b", "Pre-review r1", "Independent Claude", 0, 0, 4, 8, "ACCEPT_WITH_OBSERVATIONS", 36),
    ("CL-04b", "Claude review r2", "Independent Claude", 0, 0, 0, 4, "ACCEPT_WITH_OBSERVATIONS", 37),
    ("PKG-01", "Pre-review r1", "Independent Claude", 1, 1, 4, 5, "REWORK_REQUIRED", 38),
    ("PKG-01", "Claude review r2", "Independent Claude", 0, 0, 4, 2, "REWORK_REQUIRED", 39),
    ("PKG-01", "Claude review r3", "Independent Claude", 0, 2, 1, 2, "REWORK_REQUIRED", 40),
    ("PKG-01", "Claude review r4", "Independent Claude", 0, 0, 2, 0, "REWORK_REQUIRED", 41),
    ("PKG-01", "Claude review r5", "Independent Claude", 0, 0, 0, 1, "ACCEPT_WITH_OBSERVATIONS", 42),
    ("UI-01a", "Pre-review r1", "Independent Claude", 0, 0, 6, 6, "ACCEPT_WITH_OBSERVATIONS", 43),
    ("UI-01a", "Claude review r2", "Independent Claude", 0, 0, 0, 2, "ACCEPT_WITH_OBSERVATIONS", 44),
    ("UI-01b", "Pre-review r1", "Independent Claude", 0, 1, 6, 5, "REWORK_REQUIRED", 45),
    ("UI-01b", "Claude review r2", "Independent Claude", 0, 1, 0, 2, "REWORK_REQUIRED", 46),
    ("UI-01b", "Claude review r3", "Independent Claude", 0, 0, 1, 4, "ACCEPT_WITH_OBSERVATIONS", 47),
    ("UI-01b", "Claude review r4", "Independent Claude", 0, 0, 0, 2, "ACCEPT_WITH_OBSERVATIONS", 48),
    ("S2-METH", "Claude review r1", "Independent Claude", 0, 1, 6, 3, "ACCEPT_WITH_CHANGES", 52),
    ("S2-METH", "Claude review r2", "Independent Claude", 0, 1, 3, 1, "ACCEPT_WITH_CHANGES", 53),
    ("S2-METH", "Claude review r3", "Independent Claude", 0, 0, 0, 2, "ACCEPT", 54),
    ("S2-RUN-b", "Claude review r1", "Independent Claude", 0, 2, 5, 3, "REWORK_REQUIRED", 57),
    ("S2-RUN-b", "Claude review r2", "Independent Claude", 0, 0, 0, 3, "ACCEPT", 58),
    ("S2-REL", "Claude review r1", "Independent Claude", 0, 1, 6, 5, "REWORK_REQUIRED", 59),
    ("S2-REL", "Claude review r2", "Independent Claude", 0, 0, 1, 2, "ACCEPT", 60),
    ("S2-REL", "Claude review r3", "Independent Claude", 0, 0, 0, 0, "ACCEPT", 61),
    ("S2 stage", "Stage review r1", "Independent Claude", 0, 4, 7, 1, "REWORK_REQUIRED", 62),
    ("UI-02", "Claude review r1", "Independent Claude", 0, 2, 8, 3, "REWORK_REQUIRED", 63),
    ("S2 stage", "Stage review r2", "Independent Claude", 0, 1, 3, 2, "REWORK_REQUIRED", 64),
    ("S3-PLAN", "Claude review r1", "Independent Claude", 0, 0, 4, 4, "ACCEPT", 65),
    ("S2 stage", "Stage review r3", "Independent Claude", 0, 0, 3, 2, "ACCEPT", 66),
    ("S3-COMP", "Claude review r1", "Independent Claude", 0, 3, 8, 5, "REWORK_REQUIRED", 67),
    ("UI-02", "Claude review r2", "Independent Claude", 0, 0, 5, 3, "ACCEPT", 68),
    ("S3-PLAN", "Claude review r2", "Independent Claude", 0, 0, 0, 2, "ACCEPT", 69),
    ("S3-IMP", "Claude review r1", "Independent Claude", 0, 1, 4, 3, "REWORK_REQUIRED", 70),
    ("S3-COMP", "Claude review r2", "Independent Claude", 0, 0, 4, 2, "ACCEPT", 71),
    ("S3-IMP", "Claude review r2", "Independent Claude", 0, 0, 1, 1, "ACCEPT", 72),
    ("S3-LOSS", "Claude review r1", "Independent Claude", 0, 1, 3, 2, "REWORK_REQUIRED", 73),
    ("S3-COMP", "Claude review r3", "Independent Claude", 0, 0, 0, 1, "ACCEPT", 74),
    ("S3-MAG", "Claude review r1", "Independent Claude", 0, 2, 5, 2, "REWORK_REQUIRED", 75),
    ("S3-ENV", "Claude review r1", "Independent Claude", 0, 1, 6, 2, "REWORK_REQUIRED", 76),
    ("S3-LOSS", "Claude review r2", "Independent Claude", 0, 0, 1, 1, "ACCEPT", 77),
    ("S3-THERM", "Claude review r1", "Independent Claude", 0, 1, 5, 2, "REWORK_REQUIRED", 78),
    ("S3-MAG", "Claude review r2", "Independent Claude", 0, 0, 4, 2, "ACCEPT", 79),
    ("S3-ENV", "Claude review r2", "Independent Claude", 0, 2, 5, 2, "REWORK_REQUIRED", 80),
    ("S3-THERM", "Claude review r2", "Independent Claude", 0, 0, 4, 2, "ACCEPT", 81),
    ("S3-ENV", "Claude review r3", "Independent Claude", 0, 0, 3, 2, "ACCEPT", 82),
    ("S3 stage", "Stage review r1", "Independent Claude", 0, 2, 5, 3, "REWORK_REQUIRED", 83),
    ("S3-SEL", "Claude review r1", "Independent Claude", 0, 2, 4, 5, "REWORK_REQUIRED", 84),
    ("S3 stage", "Stage review r2 (incl. S3-SEL r2)", "Independent Claude", 0, 0, 1, 3, "ACCEPT", 85),
    ("S2-RUN-a", "Claude review r1", "Independent Claude", 0, 1, 5, 4, "REWORK_REQUIRED", 55),
    ("S2-RUN-a", "Claude review r2", "Independent Claude", 0, 0, 0, 4, "ACCEPT", 56),
    ("S2-EVAL", "Claude review r1", "Independent Claude", 0, 4, 8, 6, "ACCEPT_WITH_CHANGES", 49),
    ("S2-EVAL", "Claude review r2", "Independent Claude", 0, 0, 4, 1, "ACCEPT_WITH_CHANGES", 50),
    ("S2-EVAL", "Claude review r3", "Independent Claude", 0, 0, 0, 1, "ACCEPT", 51),
    ("S4-PLAN", "Claude review r1 (plan; verdict ACCEPT_WITH_FIXES)", "Independent Claude", 0, 1, 5, 4, "ACCEPT_WITH_CHANGES", 86),
    ("S4-LDR", "Claude review r1", "Independent Claude", 0, 0, 1, 5, "ACCEPT_WITH_OBSERVATIONS", 87),
    ("OPS-CI-FAST", "Claude review r1 (in the Duet chat, no sub-agent; verdict ACCEPT_WITH_FIXES)", "Claude (Duet chat)", 0, 0, 2, 3, "ACCEPT_WITH_CHANGES", 88),
    ("S4-TOPO", "Claude review r1 (in the Duet chat, not independent, your answer 4a)", "Claude (Duet chat)", 0, 0, 0, 4, "ACCEPT_WITH_OBSERVATIONS", 89),
    ("S4-NP", "Claude review r1 (in the Duet chat, not independent, as for S4-TOPO)", "Claude (Duet chat)", 0, 0, 0, 4, "ACCEPT_WITH_OBSERVATIONS", 90),
    ("S4-NPCW", "Claude review r1 (in the Duet chat, not independent, your answer Q7 a)", "Claude (Duet chat)", 0, 0, 0, 5, "ACCEPT_WITH_OBSERVATIONS", 91),
    ("S4-REC", "Claude review r1 (in the Duet chat, not independent, your answer Q7 a)", "Claude (Duet chat)", 0, 0, 0, 4, "ACCEPT_WITH_OBSERVATIONS", 92),
    ("S4-VAR", "Claude review r1 (in the Duet chat, not independent, your answer Q8 a)", "Claude (Duet chat)", 0, 0, 0, 5, "ACCEPT_WITH_OBSERVATIONS", 93),
    ("OPS-CI-TIMEOUT", "Claude review r1 (in the Duet chat, not independent, your answer Q5 a)", "Claude (Duet chat)", 0, 0, 0, 3, "ACCEPT_WITH_OBSERVATIONS", 94),
    ("S4-BAT", "Claude review r1 (in the Duet chat, not independent, your answer Q8 a)", "Claude (Duet chat)", 0, 0, 0, 5, "ACCEPT_WITH_OBSERVATIONS", 95),
    ("S4-DCDC", "Claude review r1 (in the Duet chat, not independent, your answer Q8 a)", "Claude (Duet chat)", 0, 0, 0, 5, "ACCEPT_WITH_OBSERVATIONS", 96),
    ("S4-FIX", "Independent task-reviewer agent r1 (no authoring context, DR-061)", "Claude task-reviewer", 0, 0, 1, 8, "ACCEPT_WITH_OBSERVATIONS", 97),
    ("OPS-OI196", "Independent task-reviewer agent r1 (no authoring context, DR-061)", "Claude task-reviewer", 0, 0, 0, 5, "ACCEPT_WITH_OBSERVATIONS", 98),
    ("OPS-CI-HIST", "Independent task-reviewer agent r1", "Claude task-reviewer", 0, 0, 1, 5, "ACCEPT_WITH_OBSERVATIONS", 99),
    ("OPS-CI-HIST", "Independent task-reviewer agent r2 (after fix 079c581)", "Claude task-reviewer", 0, 0, 1, 3, "ACCEPT_WITH_OBSERVATIONS", 100),
    ("OPS-CI-HIST", "Independent task-reviewer agent r3 (after fix 45999a9)", "Claude task-reviewer", 0, 0, 1, 1, "ACCEPT_WITH_OBSERVATIONS", 101),
]


def progress(phase, status):
    """Percent complete of a phase: 100 when DONE; otherwise the share of the phase's tasks in GRAPH that its exit
    milestone (Sx exit) needs, directly or through other items, that are DONE. Follow-ups outside that chain do not count."""
    if status == "DONE":
        return 100, None, None
    deps = {r[0]: [d.strip() for d in r[4].split(",") if d.strip()] for r in GRAPH}
    rows = {r[0]: r for r in GRAPH}
    exit_id = phase + "X"
    if exit_id not in rows:
        return 0, 0, 0
    seen, stack = set(), list(deps[exit_id])
    while stack:
        n = stack.pop()
        if n in seen or n not in rows:
            continue
        seen.add(n)
        stack.extend(deps[n])
    work = [rows[n] for n in seen if rows[n][2] == "task" and rows[n][5] == phase]
    done = sum(1 for r in work if r[3] == "DONE")
    # Partial credit for tasks under way (owner, 9 Dec: show S3 progress while it runs): a task with a TASKS row counts
    # by its workflow step (Build 0.1 while building, review 0.4, rework 0.5, your decisions 0.8, your merge 0.9).
    credit = {0: 0.1, 1: 0.4, 2: 0.5, 3: 0.8, 4: 0.9}
    step = {t[0]: (t[4], t[5]) for t in TASKS}
    score = 0.0
    for r in work:
        if r[3] == "DONE":
            score += 1
        elif r[0] in step and step[r[0]][0] in ("IN_PROGRESS", "IN_REVIEW"):
            score += credit.get(step[r[0]][1], 0)
    return (round(100 * score / len(work)) if work else 0), done, len(work)


def write(out, name, cols, rows, extra_meta=()):
    data = {"rows": [dict(zip(cols, r, strict=True)) for r in rows],
            "meta": [{"label": "status.py", "value": ME, "type": "code", "lang": "python"}, *extra_meta]}
    (out / name).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    phase_rows = []
    for p in PHASES:
        a_start, a_end, f_end, a_text = ACTUAL.get(p[0], (None, None, None, ""))
        pct, done, total = progress(p[0], p[7])
        forecast = a_end if a_end is not None else (f_end if f_end is not None else TARGET[p[0]][1])
        phase_rows.append((p[0], p[1], p[2], *TARGET[p[0]], a_start, a_end, forecast, a_text or "not started", pct, done, total, *p[5:]))
    write(out, "phases.json", ["phase", "name", "original_window", "start_day", "end_day", "target", "actual_start_day", "actual_end_day",
                               "forecast_end_day", "actual", "pct", "done_items", "total_items", "depends_on", "exit_gate", "status", "scope", "order"],
          phase_rows, [{"label": "Plan start", "value": PLAN_START},
                       {"label": "Basis", "value": "start_day/end_day/target: plan (owner's 30-day goal). actual_*: merge dates. forecast_end_day: actual end, else the plan end. pct: progress(). original_window: Part S plan of record, which assumed a team of 4–6"}])
    write(out, "tasks.json", ["task", "title", "phase", "track", "state", "step", "prs", "tests", "depends_on", "waiting_on", "scope", "order"],
          TASKS, [{"label": "Steps", "value": " → ".join(STEPS)}])
    write(out, "gates.json", ["gate", "needed_before", "items", "approved", "total", "status", "open_items"], GATES)
    write(out, "decisions.json", ["item", "title", "raised_in", "status", "needed_by", "urgency", "count"], DECISIONS)
    # The map colours DONE / ACTIVE / BLOCKING / CONDITIONAL / PLANNED (CONDITIONAL: passed in part, waiting for real
    # data; S3 Review Gate 2, owner 11 Dec). IN_PROGRESS rows were drawn as plain "planned" boxes all
    # through S3 (found 10 Dec); translate here so a task under way always shows as in progress.
    graph_rows = [(*r[:3], "ACTIVE" if r[3] == "IN_PROGRESS" else r[3], *r[4:]) for r in GRAPH]
    write(out, "graph.json", ["id", "label", "kind", "status", "depends_on", "phase"], graph_rows)
    write(out, "blockers.json", ["item", "phase", "code_delivers", "needs"], BLOCKERS)
    write(out, "reviews.json", ["task", "round", "reviewer", "critical", "major", "minor", "info", "verdict", "seq"], REVIEWS)
