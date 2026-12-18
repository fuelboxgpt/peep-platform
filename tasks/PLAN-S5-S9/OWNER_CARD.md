# Owner card — PLAN-S5-S9 (questions to answer before building)

Plain-words questions; recommended option first. Answers go to each task's `DECISIONS.md` and the register (next
free owner answer: A-66). Only questions that block building are listed. Questions marked **day 0** block the four
work packages that start first.

## General

**G-1 (day 0).** About 30 open engineering items from S3/S4 (rectifier and T-type losses, battery checks, DC-DC
dual-active bridge, inductor drop term, topology upgrade, reuse-library rules …) are not in the S5–S9 roadmap. What
do we do with them?
- a) Keep them out of S5–S9; list them as a backlog after S9 (Recommended) — S5–S9 stays at about 8 working days.
- b) Add a fifth chat for them now — more parallel work, more merges and review load; end date at risk.
- c) Pick a few now (you name them) — each adds about 0.3–0.5 day to stream A.

**G-2 (day 0).** The roadmap says each stage starts only after a 20-field specification of every micro-module (about
60) is approved. Do we write them?
- a) No: the short task briefs stand in for them; recorded as a departure (Recommended) — saves about 1.5 days.
- b) Yes, all of them before building — about 1.5 days on Opus before any code; you review 60 specs.
- c) Only for the high-risk packages (schematic sync, allocation, PCB, AI) — about 0.5 day.

**G-3 (day 0).** Screens in the web app for the new modules (BOM, schematic, firmware, simulation, tests, release)?
- a) One read-only page per module, built inside each task (Recommended) — keeps the "working web UI" rule; about
  +0.2 day per task.
- b) No screens in S5–S9; one UI task after S9 — fastest now; you see results only through the API and the dashboard.
- c) Full editing screens per module — about +0.6 day per task; end date moves into January.

**G-4 (day 0).** Which product is the reference for S6–S9 (schematic, MCU allocation, release), and what if your real
data are not here in time?
- a) The 2-level three-phase inverter, built on FIXTURE data; a stage whose real-world input is missing closes
  CONDITIONAL, as S3 did (Recommended) — no waiting; the gate closes later when data arrive.
- b) The 3-level NPC inverter, same FIXTURE rule — more PWM channels and checks; slightly more work in S7.
- c) Wait for real data before each stage exit — exits move to whenever the data arrive.

**G-5.** Task names: keep the plan names (S6-BOM, S7-ALLOC, …) or rename them to the WP-NN-NNN scheme of the PH-05
naming decision?
- a) Keep the plan names; record them as aliases in the legacy map (Recommended) — no renaming work.
- b) Rename to WP-NN-NNN — matches the naming rule exactly; one records task to rename branches and files.

## Stream A — integration gateway, hardening, migration, change control

**A-1.** Migration of the old parameter keys and status words (OD-05): the old WP3 catalogue and WP13 data are not in
the repository. What do we migrate?
- a) You send the old export by 22 Dec; we migrate it and keep unmatched keys as UNRESOLVED (Recommended).
- b) Build the mapping and its tests on a FIXTURE set made only of the key names written in the architecture; real
  data later — S5 closes CONDITIONAL.
- c) Drop the migration (no old data will ever be imported) — S5 scope shrinks by 1.2 days; record it as a decision.

**A-2 (day 0).** The tool gateway can run tools only on this PC, or also on remote agent machines (with certificates).
- a) This PC only now; remote agents and job signing wait for the multi-user setup (Recommended) — saves about a day.
- b) Build remote agents now — about +1 day and new security work.

**A-3.** Where are the speed benchmarks (S5 exit numbers) measured?
- a) On your Windows PC with the normal Docker install (Recommended) — the numbers match what you use.
- b) On the cloud CI machine — repeatable, but not your real machine.

**A-4.** Engineering change requests need a change board to accept them. You work alone in the general mode.
- a) In the general mode you may accept your own change requests; in the automotive mode a second person must
  (Recommended) — same rule as today's approvals.
- b) Always a second person — changes wait for someone else.

## Stream B — BOM, operations, PCB, release

**B-1 (day 0 for S5-OPS).** Security hardening and hosting for S5.
- a) Harden what this single-user PC install uses: encrypted backups, audit-chain check, no secrets in logs, export
  rules, the two open component-database gaps; company login (OIDC), MFA and key vaults wait for the multi-user server
  (Recommended).
- b) Full company-grade security now (OIDC login, MFA, vault) — about +2 days; needs an identity provider.

**B-2.** The availability target (99.5 % a month) cannot be measured in two weeks on one PC.
- a) Record it as "designed for, not measured" with a deferral to the first server deployment (Recommended).
- b) Run a 7-day uptime log on your PC — S5 exit waits about a week.

**B-3 (day 0).** BOM decisions: BOM kinds ENGINEERING / PROTOTYPE / RELEASED (AS_BUILT later), effectivity and
alternates as the architecture says; and which exports?
- a) Approve as written; CSV export only now (Recommended) — IPC-2581 and ERP exports later.
- b) Approve as written plus IPC-2581 BOM export — about +0.5 day.
- c) Simplify: one BOM kind only — less work, but release and prototype rules cannot be checked.

**B-4.** PCB creepage and clearance distances come from a standard's tables (never invented). Commutation-loop
targets: computed from the template or declared?
- a) You give the table values from your licensed standard copy by 26 Dec; until then FIXTURE rows and the result
  "input missing"; loops declared in the topology template (Recommended).
- b) No creepage table in S8: every boundary reports "input missing"; loops declared — the S8 PCB check stays
  incomplete.
- c) Loops derived automatically from the cells — more work and a new model question.

**B-5.** Signing firmware and release packages happens outside PEEP (in a company signing service). You have none.
- a) PEEP records a signing request and a signature you paste or upload; no keys ever in PEEP (Recommended).
- b) A FIXTURE signer for tests only; real signing later — release is "unsigned" until then.

## Stream C — schematic, KiCad, MCU allocation

**C-1 (day 0).** Approve the schematic decisions as written: PEEP makes scaffolds only (never full designs); PEEP owns
names, nets and parts while KiCad owns drawing geometry; 3-way merge with every lossy field reported; KiCad 8+ first.
- a) Approve all four as written (Recommended).
- b) Approve, but KiCad 9 only — fewer formats to support.
- c) Change one (tell us which) — that task waits for the new text.

**C-2.** How are KiCad files read?
- a) PEEP reads the KiCad text files itself; KiCad's own ERC report is made on your PC and uploaded (Recommended) — no
  KiCad in the CI image.
- b) Install KiCad's command-line tool in CI and run ERC there — about +0.5 day and a larger CI image.

**C-3.** MCU pin allocation as a constraint search with a minimal conflict list and a 10-second limit (DR-026).
- a) Approve as written (Recommended).
- b) Use a ready-made solver library (OR-tools) — faster for big cases, a new dependency and licence check.

## Stream D — MCU catalogue, firmware builds, simulation, V&V, AI

**D-1 (day 0).** Which two MCU families are catalogued first? Real values come only from your datasheets.
- a) ST STM32G4 and TI C2000 F28003x — common in power converters (Recommended).
- b) ST STM32G4 and ST STM32H7 — one vendor, simpler data import.
- c) Your choice (name them).

**D-2.** First automated simulation tool (the manual import path comes in every option).
- a) ngspice — free, runs in CI without a licence (Recommended).
- b) PLECS — closest to power-electronics practice; needs your licence on the machine that runs it.
- c) LTspice — free, Windows only; does not run in CI.
- d) Manual import only — fastest; no automated runs.

**D-3.** AI features (requirement and datasheet extraction, impact explanation, review checklist): which model and
which data may leave your PC?
- a) Build all four with a recorded test provider now; switch on a real provider (e.g. the Claude API) only for
  projects you mark as allowed, with no customer data sent until you decide the data boundary (Recommended).
- b) Use a local model only — no data leaves; weaker results; needs a local GPU/CPU setup.
- c) Defer AI to after S9 — S9 shrinks by 1.3 days; the S9 exit has no AI part.

## Owner answers (2026-12-18 ~19:45 IST, chat card, all the recommended option)

| No. | Question | Answer |
|---|---|---|
| A-66 | G-1 S3/S4 carry-over items | Backlog after S9 (listed, not built in S5–S9) |
| A-67 | G-2 20-field micro-module specs | Skip; the briefs stand in; departure recorded |
| A-68 | G-3 screens | One read-only page per module, built inside each task |
| A-69 | G-4 reference product | 2-level inverter on FIXTURE data; stages close CONDITIONAL until real data |
| A-70 | A-2 tool gateway | Tools run on this PC only; remote agents later |
| A-71 | B-3 BOM | DR-023 APPROVED as written; CSV export only |
| A-72 | C-1 schematic records | DR-021, DR-022, DR-024, DR-025 APPROVED as written |
| A-73 | D-1 MCU families | STM32G4 + TI C2000 F28003x; owner sends datasheets and errata by 22 Dec |

| A-74 | G-5 task names | Keep the plan names (S6-BOM, …); recorded as aliases in the legacy name map (2026-12-18 ~21:10 IST) |
| A-75 | C-2 KiCad files and ERC | PEEP reads KiCad text files itself; ERC report made on the owner's PC and uploaded; no KiCad in CI (2026-12-18 ~21:10 IST) |
| A-76 | S7-CAT review FND-001 | Build the read-only MCU catalogue page inside S7-CAT now (A-68 applies) |
| A-77 | S7-CAT N-01 storage | Keep devices, silicon revisions and errata inside the versioned MCU_CATALOGUE package (RC-236) |
| A-78 | S6-BOM OI-251 alternates in Mode B | Author check now; independent second-person approval required at release (S9-REL) — SUPERSEDED by A-84 |
| A-79 | S6-BOM OI-252 lifecycle waiver | No end date for now; insert-only lifecycle history |
| A-80 | Plan task names in the ID map | Plan names are IDs of their own (LEGACY_MAP kind plan_task); no WP numbers |
| A-81 | S6-INTEG N-01 job states | Architecture N.6 names: COMPLETED; BLOCKED with reason BLOCKED_TOOL_UNAVAILABLE |
| A-82 | S6-INTEG cancel before running | Allowed from QUEUED, VALIDATING, READY and RUNNING; recorded departure from N.6 |
| A-83 | S6-INTEG extra routes, python-multipart | Keep both |
| A-84 | S6-BOM OI-251 (replaces A-78) | Mode B: alternate approved by an APPROVER who did not add it; Mode A unchanged |
| A-85 | S6-BOM lifecycle waiver rights | Mode B: APPROVER only; Mode A: anyone |
| A-86 | S6-BOM main part changes | Approved alternates go back to UNAPPROVED (kept) |
| A-87 | S6-SCH XG-1 timing | Reported at WORKING freeze, blocks at RELEASE; PROTOTYPE freeze class left open |
| A-88 | S6-SCH XG-1 scope | Once an electrical design exists, every power topology net must be realised |
| A-89 | S6-BOM CSV for Excel | BOM CSV export starts with a UTF-8 byte-order mark |
| A-90 | S6-INTEG N-19 blocked jobs | BLOCKED is final; a new job is submitted once the tool is installed |
| A-91 | S6-BOM copied alternate approvals | In a child draft a copied approval counts only if it meets the child's mode rule; else UNAPPROVED |
| A-92 | S6-BOM N-14 approver role | Mode B: APPROVER alone may approve an alternate (this action only) |
| A-93 | S6-SCH N-20 net names | "/" allowed in schematic net names (KiCad hierarchy, topology names) |
| A-94 | Bad text in requests (all modules) | One small separate task OPS-STRICT-TEXT after the S6 PRs: shared request base refuses NUL / unpaired surrogates with a catalogued code; one sweep test |
| A-95 | S6-BOM role check on copy | APPROVER role judged at copy time; approvals of a person who lost the role lapse in new Mode B drafts |
| A-96 | S6-SCH SC-03 nets without a domain | Report UNKNOWN ("nets without a power domain"), never a pass |

Still open (asked before each package starts): A-1, A-3, A-4, B-1, B-2, B-4, B-5, C-3, D-2, D-3.
Register rows for the approved DR-021…025 are updated in each stream's first pull request. Next free answer: A-97.
