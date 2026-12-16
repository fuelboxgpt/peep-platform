# ADR-089 — Naming taxonomy from PH-05, dual-mode compliance profiles, quality-first model routing

| Field | Value |
|---|---|
| Status | APPROVED (owner, 2026-12-15 19:51 IST: Q-1…Q-5 all (a), V-model stage labels V-REQ…V-SYS; §6) |
| Owner | Owner |
| Source / where specified | Owner request of 2026-12-15 (S5 entry preparation); T.2 OD-TEN-4 and RK-17 (`docs/architecture/src/T_governance.md`); DR-061 (independent reviews); DR-074 (task process from S4); DR-087 (tests before commit); `.claude/agents/*.md` |
| Closure gate | PH-05 entry (S5 entry) |
| Register row | `ADR-089` in `register_data.ADR` (first decision under the ADR scheme; drafted as "ADR-059", renumbered by Q-1) |

## 1. Context

1. Work items today carry increment-prefixed IDs: phases `S0`…`S9` (Part S), tasks `tasks/<ID>/` such as `S4-NPCW`,
   `CL-07`, `OPS-CI-FAST`; decisions `DR-nnn` (last DR-088); open issues `OI-nnn`; reconciliation rows `RC-nnn`;
   review findings `PR-<task>-nnn` (CRITICAL / MAJOR / MINOR / OBSERVATION); builder notes `<TASK>-N-nn`.
   These IDs do not say which phase, product or standard process a work item serves, which is needed once ISO 26262
   and Automotive SPICE work products are traced.
2. Some existing names overlap with the new scheme and must not be read as it: `TC-04`, `TC-05` are WP4A topology
   check rules (Part F), not test cases; `REQ-…` is already the requirement key in schema `req`
   (`src/peep/revision/requirements.py`, pattern `^REQ-[A-Z0-9][A-Z0-9_.-]{0,62}$`, DR-059 item 2).
3. PEEP must serve general industrial power electronics (UPS) and safety-related automotive products (Modular BMS,
   Smart Fast Charger) in one codebase, without forcing automotive process overhead onto the UPS.
4. Single-user self-approval already exists: OD-TEN-4 (APPROVED 2026-12-05) allows `SELF_APPROVED` under rule V.4, and
   RK-17 says `SELF_APPROVED` never satisfies an independent-review gate.

## 2. Decision 1 — ID taxonomy for all work from PH-05

Effective for every new item created from PH-05 entry. `NNN` means at least three digits, zero-padded
(`\d{3,}`), so a 1000th item does not break the pattern.

| Item | Pattern | Regular expression | Example |
|---|---|---|---|
| Phase | `PH-<NN>-<SHORT>` | `^PH-\d{2}-[A-Z][A-Z0-9]{1,7}$` | `PH-05-GOV` |
| Work package | `WP-<PHASE>-<NNN>-<TOPIC>` | `^WP-\d{2}-\d{3,}-[A-Z0-9]+(-[A-Z0-9]+)*$` | `WP-05-001-RBAC` |
| Requirement | `REQ-<SCOPE>-<NNN>` | `^REQ-(PLT\|BMS\|CHG\|UPS)-\d{3,}$` | `REQ-BMS-014` |
| Decision | ID `ADR-<NNN>`, file `ADR-<NNN>-<SLUG>.md` | ID `^ADR-\d{3,}$`, file `^ADR-\d{3,}(-[A-Z0-9]+)+\.md$` | `ADR-089`, `ADR-089-NAMING-AND-DUAL-MODE.md` |
| Review | `REV-<WP_ID>-R<N>` | `^REV-WP-\d{2}-\d{3,}-[A-Z0-9-]+-R\d+$` | `REV-WP-05-001-RBAC-R1` |
| Finding | `FND-<NNN>` + severity `Blocker` / `Major` / `Minor` | `^FND-\d{3,}$` | `FND-003` |
| Test case | `TC-<SCOPE>-<NNN>` | `^TC-(PLT\|BMS\|CHG\|UPS)-\d{3,}$` | `TC-PLT-120` |
| Evidence | `EVD-<NNN>` | `^EVD-\d{3,}$` | `EVD-0042` |

Rules:

- `<PHASE>` in a work-package ID is the two-digit phase number (`WP-05-…` belongs to `PH-05-…`).
- PH numbers continue the S numbering: the phase the roadmap calls S5 is `PH-05`, S6 is `PH-06`, and so on (Q-2).
  `PH-<NN>` names **roadmap phases only** — never a V-model stage (§2a).
- Requirement scopes: `PLT` platform, `BMS` Modular BMS, `CHG` Smart Fast Charger, `UPS` UPS. A new scope needs an ADR.
  New keys still satisfy the existing `req` key pattern, so no contract or migration change is needed for them.
- `FND-NNN` is numbered **within one review document**, starting at `FND-001`; it is cited globally as
  `REV-…-R<N>#FND-003`. Per-document numbering lets parallel worktrees review without sharing a counter.
- Severity: `Blocker` = acceptance criterion failed, engineering error, or a Mode B independence/trace rule broken;
  `Major` = material gap or inconsistency; `Minor` = local defect or note. A review reaches gate status PASS only with
  0 Blocker and 0 Major.
- `TC-<SCOPE>-<NNN>` never takes the form `TC-<digits>`, so the WP4A rule names `TC-01`…`TC-05` stay unambiguous.
- Decisions: `ADR-<NNN>` and `DR-<NNN>` share **one number space**; an ADR never reuses a DR number (checked by
  `tests/contracts/test_registers_in_sync.py`). Existing DRs keep their IDs and remain valid references; new decisions
  from PH-05 are filed as `docs/adr/ADR-<NNN>-<SLUG>.md` and as a row with ID `ADR-<NNN>` in
  `docs/architecture/registers/register_data.py` (CLAUDE.md rule unchanged). The file repeats its row's status and
  closure gate, as DR files do.
- Builder notes (`<TASK>-N-nn`), open issues (`OI-nnn`) and reconciliation rows (`RC-nnn`) keep their schemes.

## 2a. V-model stage labels (owner, 2026-12-15)

The seven V-model levels are **stages of every work package**, not roadmap phases, and carry their own labels:

| Label | Stage | Verified by / verifies |
|---|---|---|
| `V-REQ` | Requirements | verified by `V-SYS` |
| `V-ARCH` | Architecture | verified by `V-INT` |
| `V-DESIGN` | Detailed design | verified by `V-UNIT` |
| `V-IMPL` | Implementation | — |
| `V-UNIT` | Unit verification | verifies `V-DESIGN` |
| `V-INT` | Integration verification | verifies `V-ARCH` |
| `V-SYS` | System validation | verifies `V-REQ` |

Pattern `^V-(REQ|ARCH|DESIGN|IMPL|UNIT|INT|SYS)$`. A work package in phase `PH-05` can sit at any stage `V-REQ`…`V-SYS`;
the two are never written in each other's form (no `PH-01-REQ`, no `V-05`). The orchestrator's V-model diagram
(`tools/orchestrator/index.html`) uses these labels.

## 3. Decision 2 — `legacy_id` backward compatibility (nothing is renamed)

No file, branch, commit message, register ID, database key or test name of S0–S4 is renamed. The new IDs are
**aliases**; the old ID stays the primary key of every existing record.

| Legacy scheme | New scheme | Mapping rule |
|---|---|---|
| `S0`…`S4` (phases) | `PH-00-SPIKE`, `PH-01-SKEL`, `PH-02-FLOW`, `PH-03-COUPLE`, `PH-04-GEN` | Fixed table; `legacy_id` = `S0`…`S4` |
| `S5`…`S9` (planned phases) | `PH-05`…`PH-09` with a short code chosen at phase entry | Phase entry sets the short code |
| `tasks/<ID>/` (e.g. `S4-NPCW`, `CL-07`, `UI-01`) | `WP-<NN>-<NNN>-<TOPIC>` | Only when a new item cites it; `<NN>` = phase the task closed in, `<NNN>` in merge order of its pull request |
| `DR-nnn` | stays `DR-nnn` | Shared number space with `ADR-nnn` |
| `PR-<task>-nnn` (CRITICAL / MAJOR / MINOR / OBSERVATION) | `FND-nnn` (Blocker / Major / Minor) | CRITICAL → Blocker, MAJOR → Major, MINOR → Minor, OBSERVATION → Minor with "Required fix: none" (Q-3) |
| `REVIEW_claude_<ID>_rN.md` | `REV-<WP_ID>-R<N>.md` | Old files stay; tools read both |
| `REQ-…` keys in schema `req` | `REQ-<SCOPE>-<NNN>` | Old keys stay valid (the column pattern accepts both) |
| `TC-01`…`TC-05` (WP4A rules) | unchanged | Not test cases; no mapping |

Where the mapping lives (built in a PH-05 work package, not in this record):

- `docs/architecture/registers/register_data.py` gains one new list `LEGACY_MAP = [(legacy_id, new_id, kind, note)]`.
  The positional tuples of `RECON`, `ADR`, `OPEN`… are **not** widened, so the register generator and xlsx keep working.
- `tools/dashboard/status.py` keeps the `S0`…`S9` keys of `PHASES` and `TARGET`; it shows the PH label next to them.
- A contract test checks that every `new_id` matches its pattern and every `legacy_id` exists.

## 4. Decision 3 — dual-mode compliance profiles

A compliance profile is chosen per **product variant** and governs every design revision of that variant.

- Storage: column `compliance_profile text NOT NULL DEFAULT 'GENERAL_PE' CHECK (compliance_profile IN
  ('GENERAL_PE','AUTOMOTIVE_ISO26262_ASPICE'))` on `ws.product_variant`, added by a forward-only migration in
  `migrations/sql/` with its Alembic wrapper in `migrations/versions/` (next free number at build time). Every
  existing variant becomes `GENERAL_PE`, so S0–S4 behaviour and all golden vectors are unchanged.
- Pinning: the profile in force is written into the revision's lockfile at freeze (section A header, DR-009). The
  lockfile is CONTENT under `platform.tr3_mutability`, so a frozen revision replays under the profile it was frozen
  with, even if the variant's profile changes later.
- Changing a variant's profile affects only revisions created afterwards. `GENERAL_PE → AUTOMOTIVE_ISO26262_ASPICE`
  is an ordinary audited change; the reverse needs an owner decision record (Q-4 (a)).

### Mode A — `GENERAL_PE` (default; UPS)

- The S0–S4 workflow as built: DRAFT → IN_REVIEW → FROZEN (WORKING / RELEASE), DR-017.
- Self-approval allowed under OD-TEN-4 / V.4 (`SELF_APPROVED`), with RK-17 unchanged: a self-approval is shown as
  such and never satisfies a gate that the task brief marks as needing independent review.
- Downstream edits after an upstream change are flagged by the impact engine (staleness) but do not block a WORKING
  freeze beyond what S2–S4 already enforce.
- Reviews: DR-061 task reviews (`.claude/agents/task-reviewer.md`) as today.

### Mode B — `AUTOMOTIVE_ISO26262_ASPICE` (Modular BMS, Smart Fast Charger)

- **V-model gates.** Each work product sits at a V-model level (system / hardware / software requirement,
  architecture, detailed design, unit, integration, qualification). A RELEASE freeze needs every gate of the
  revision's scope closed by a Human Gate sign-off.
- **Safety classification.** Each safety requirement carries `asil` ∈ {`QM`, `ASIL_A`, `ASIL_B`, `ASIL_C`, `ASIL_D`};
  an item developed out of context carries `seooc = true` and its recorded assumptions of use, each traced to the
  requirement it supports.
- **ASPICE process groups.** Work products are tagged with the process group `SYS`, `HWE` or `SWE` and its base
  practice. The version is the one the owner named (Automotive SPICE 4.1, Q-5 (a): confirmed against the published PAM before the package is authored); process and base-practice identifiers
  are taken from the published PAM when the `aspice` standard package is authored, never from this record.
- **I3 independence.** `Author != Reviewer` for every review, and `Author != Safety approver` for every safety work
  product, checked in the database (insert-time check on the approval record), not only in the UI. `SELF_APPROVED`
  is refused. The independence degree and the work products that need it come from the `iso26262` standard package
  (ISO 26262-2, confirmation measures), authored from the licensed text with clause and edition recorded
  (CLAUDE.md: standard clause values are never invented).
- **Bidirectional trace.** Every requirement traces up to its source and down to design and to at least one
  `TC-<SCOPE>-<NNN>`; every test case traces to evidence `EVD-<NNN>` from a run. Gaps are reported per gate.
- **Suspect-link locks.** When an upstream item changes, every trace link from it is marked `is_suspect`, built on
  the existing impact engine. A suspect link blocks the RELEASE freeze until a reviewer other than the changer
  re-confirms or re-traces it; the confirmation is an append-only audit record.
- **Standard packages.** `iso26262` and `aspice` are versioned knowledge packages pinned in lockfile section A like any
  other package (exact package IDs follow the package naming check of `wp2.package_version`).

## 5. Decision 4 — quality-first model routing

Every work package names its `model_tier` in its brief. The tier follows the engineering rigour of the work, never
cost; when two tiers fit, take the higher one.

| Tier | Work |
|---|---|
| `opus` | Database schema, triggers and migrations; RBAC, RLS and tenancy; state machines (lifecycle, gates, suspect links); core architecture; Mode A builds and task reviews (as today, `builder.md`, `task-reviewer.md`) |
| `fable` | Safety engineering: HARA, FMEDA and other safety arithmetic, SEooC assumptions; power-electronics physics and methods; stage planning and stage reviews (as today); **every Mode B independent (I3) review** |
| `sonnet` | Contract-bound work only: CRUD endpoints, JSON standard-package content, schemas, test suites, UI components — when the brief names the contract or schema file it implements. No named contract → `opus` |

- A reviewer's tier is never below the author's; Sonnet work is reviewed by Opus or Fable.
- Opus and Fable rank as the same tier for "reviewer tier >= author tier": an Opus review of Fable-authored work, and the reverse, is valid (owner answer A-15, `tasks/PH-05/OWNER-ANSWERS-R1.md`, 2026-12-16).
- An independent review always runs in a fresh session with no authoring context (skill `peep-i3-reviewer`).
- The tier and the actual model used are both recorded; the orchestrator (`tools/orchestrator/`) reads the actual
  model from the session transcripts, so a mismatch is visible.

## 6. Owner decisions (2026-12-15 19:51 IST: "Approved … With all decisions approved")

Every question was answered with its recommended option (a); the V-model label rule (§2a) was added with the answers.

| # | Question (plain language) | Options (recommended first) | Impact |
|---|---|---|---|
| Q-1 → **(a) ADR-089** | This record was requested as "ADR-059", but decision DR-059 (requirements and allocations, APPROVED 8 Dec) already uses number 059. Which number should this record have? | (a) renumber to the next free number, ADR-089, and rename the file; (b) keep ADR-059 and let ADR and DR be separate series | (b) means "059" can mean two different decisions in reviews and chats |
| Q-2 → **(a) yes, S5 → PH-05** | Should the new phase numbers simply continue the old ones (S5 → PH-05)? | (a) yes; (b) restart at PH-00 for the new scheme | (b) would make PH-00…PH-04 mean two things |
| Q-3 → **(a) Minor** | Old reviews have a fourth severity, OBSERVATION. The new scheme has three. | (a) map it to Minor with "no fix required"; (b) add a fourth severity `Observation` | (b) changes the requested taxonomy |
| Q-4 → **(a) owner decision record** | May a product variant be switched from automotive (Mode B) back to general (Mode A)? | (a) only with an owner decision record; (b) never; (c) freely | Affects audit trail for BMS / charger |
| Q-5 → **(a) confirm 4.1 against the PAM** | Automotive SPICE version: you named 4.1. | (a) confirm 4.1 against the published PAM before the package is authored; (b) use 4.0 | Package content and process IDs |

## 6a. Owner answers after review r1 (2026-12-15 22:25 IST: "1a 2a 3a 4a")

Asked by the independent review `tasks/PH-05-GOV/REVIEW_claude_PH-05-GOV_r1.md`; recorded word for word in
`tasks/PH-05-GOV/DECISIONS.md`. They add to §8; nothing in §2–§5 changes.

| # | Question (plain language) | Answer | Where applied |
|---|---|---|---|
| 1 | How is this task's approval recorded? | (a) `DECISIONS.md` and a result report, as for every task | `tasks/PH-05-GOV/` |
| 2 | May the orchestrator create and remove task worktrees and branches, or only show them? | (a) keep as built, say so here | §8 "Worktrees and branches" |
| 3 | How strict is the release sign-off? | (a) strict: latest review, ACCEPT/PASS verdict, Mode B refused when the author cannot be checked | §8 "Human Gate sign-off"; `tools/orchestrator/server.py` |
| 4 | May the builder commit on its own task branch without asking each time? | (a) yes; push, pull request and merge need the owner | §8 "Who may commit"; skill `peep-vmodel-author` |

## 7. Alternatives considered

- Rename all S0–S4 IDs in place — rejected: breaks links in 88 decision records, reviews, commit history and tests.
- One global `FND` counter — rejected: needs a shared counter across parallel worktrees.
- A compliance profile per project or per revision — rejected: the variant is the unit that is certified; per
  revision would let one variant mix rules.
- Route by cost (Sonnet first) — rejected: owner rule that usage savings must not lower review or code quality.

## 8. Consequences

- PH-05 entry starts with three work packages: `LEGACY_MAP` and its contract test; the `compliance_profile`
  migration and lockfile pin (Mode A default, golden vectors unchanged); the Mode B approval/independence and
  suspect-link rules with their database tests.
- Skills `.claude/skills/peep-vmodel-author/` and `.claude/skills/peep-i3-reviewer/` apply this record.
- The local orchestrator `tools/orchestrator/` (127.0.0.1:8090) shows worktrees, transcript-based delivery metrics,
  review findings and Human Gate sign-offs; it never signs in to anything and never approves.
- **Worktrees and branches (owner answer Q2 a, §6a).** `tools/orchestrator/` creates and removes local task worktrees
  (`wt-<name>` under the worktree root) and creates the local task branch a new worktree is checked out on. It never
  removes a worktree with force (git refuses one with uncommitted or untracked changes), never deletes a branch, and
  never commits, pushes, opens a pull request or merges.
- **Who may commit (owner answer Q4 a, §6a).** A builder agent may commit autonomously on its own `task/*` branch
  (tests before every commit, DR-087). Push, pull request and merge to `main` require human approval: only the
  owner approves them, and only the owner merges.
- **Human Gate sign-off (owner answer Q3 a, §6a).** The orchestrator records an APPROVE only when the **latest**
  review round of the work package (the caller cannot choose another) carries an explicit accepting verdict (`PASS`,
  `ACCEPT` or `ACCEPT_WITH_OBSERVATIONS`) and 0 open Blocker / Major findings. In Mode B it also needs the task
  folder (a linked worktree) and a recorded author who is not the signer; if either cannot be verified the sign-off is
  refused. The sign-off log is a local convenience record, not audit evidence: the Mode B approval record of §4
  lives in the database (PH-05 work package).

## 9. Evidence

`docs/architecture/src/T_governance.md` (OD-TEN-4, RK-17); `docs/adr/DR-059.md`; `src/peep/revision/requirements.py`;
`migrations/sql/0001_platform_ws_wp2_baseline.sql` (`ws.product_variant`, `platform.tr3_mutability`);
`tasks/templates/REVIEW_TEMPLATE.md`; `tests/contracts/test_registers_in_sync.py`; `.claude/agents/builder.md`, `task-reviewer.md`, `stage-planner.md`,
`stage-reviewer.md`; `tasks/HANDOFF.md` (next free DR-089).
