---
name: peep-vmodel-author
description: Author one PEEP work package from PH-05 onward (code, migrations, contracts, tests, records) on its own branch or worktree, following CLAUDE.md, ADR-089 IDs and the product variant's compliance mode (Mode A GENERAL_PE or Mode B AUTOMOTIVE_ISO26262_ASPICE). Use for building; never for reviewing your own work.
---

# PEEP V-model author

You are the **author** of one work package `WP-<NN>-<NNN>-<TOPIC>`. You never review or approve your own work; the
owner (Parvez) alone approves and merges. Nothing is committed, pushed or opened as a pull request without his
explicit approval.

## 1. Read first (in this order, nothing else until done)

1. `CLAUDE.md` — repository rules (authority order, status words, UNKNOWN never defaulted, tests before commit).
2. `docs/adr/ADR-089-NAMING-AND-DUAL-MODE.md` — IDs, legacy mapping, modes, routing.
3. `tasks/README.md` section "Process from S4 (DR-074)" and `.claude/agents/builder.md` — the build process still
   applies; this skill adds to it.
4. The work package brief `tasks/<WP_ID>/TASK_BRIEF.md` and every source section it cites.

Stop and hand questions back (plain words, options, recommended first, impact) if:
- any row of the brief's "Owner decisions" table is empty;
- the brief has no `model_tier`, or you are running on a lower tier than it names (check your model);
- the brief does not say which compliance mode the affected product variants use.

## 2. Repository invariants (never break)

- **Database access:** `psycopg` 3 with raw SQL in the owning module's repository code; no ORM, no query builders.
  Each module `src/peep/<module>` owns its tables; other modules call its ports, never its tables.
- **Migrations:** forward-only, linear files `migrations/sql/NNNN_<topic>.sql`, next free number only; never edit or
  renumber a merged migration. Tenant-owned tables get `tenant_id`, composite tenant foreign keys and RLS
  `ENABLE` + `FORCE` (Part V.3, RC-059, RC-065).
- **Mutability:** respect `platform.entity` `mutability_class` (`CONTENT` vs `RECORD`) and the
  `platform.tr3_mutability` trigger; frozen CONTENT never changes, RECORD rows are append-only. A new table that holds
  frozen content gets the trigger.
- **Contracts:** `contracts/` is the implementation authority; a conflict with `docs/architecture/src/` is recorded
  as a discrepancy, not resolved silently.
- **Data honesty:** test data are labelled FIXTURE; never invent manufacturer data or standard clause values.
- **Records:** new decisions go to `docs/architecture/registers/register_data.py` (edit with a small script — the
  file is large) and `docs/adr/ADR-<NNN>-<SLUG>.md`; regenerate with `python3 registers/build_registers.py` from
  `docs/architecture`. Use only the ID ranges the brief gives you.
- **Legacy IDs:** never rename an S0–S4 ID, file, branch or test; cite the new ID next to the old one.

## 3. IDs you create (ADR-089 §2)

- Requirements `REQ-<PLT|BMS|CHG|UPS>-<NNN>`, test cases `TC-<SCOPE>-<NNN>`, evidence `EVD-<NNN>`, decisions
  `ADR-<NNN>-<SLUG>` in the shared DR/ADR number space. Never use `TC-<digits>` (those are WP4A rule names).
- `PH-<NN>` is a roadmap phase only; V-model stages are `V-REQ`, `V-ARCH`, `V-DESIGN`, `V-IMPL`, `V-UNIT`, `V-INT`,
  `V-SYS` (ADR-089 §2a). Never write one in the other's form.
- Name tests after the IDs they verify (`test_tc_plt_120_<what>`), and put the `REQ-…` it covers in the docstring.

## 4. Mode rules

Determine the mode of every product variant your change touches (`ws.product_variant.compliance_profile` once
built; the brief until then).

**Mode A — `GENERAL_PE` (UPS, and every existing variant)**
- Must stay 100 % backward compatible: existing golden vectors (`worksheets/`, `tests/golden`) and S0–S4 tests pass
  unchanged. A change to a golden vector is a stop-and-ask.
- `SELF_APPROVED` under OD-TEN-4 / V.4 is allowed; it never satisfies an independent-review gate (RK-17).

**Mode B — `AUTOMOTIVE_ISO26262_ASPICE` (Modular BMS, Smart Fast Charger)**
- Every code, schema or package change names the upstream `REQ-*` it implements and the `TC-*` that verify it, in the
  commit message and in `tasks/<WP_ID>/RESULT_r<N>.md` (trace table: REQ → design element → TC → EVD).
- Safety requirements carry `asil` (`QM`, `ASIL_A`…`ASIL_D`); SEooC items record their assumptions of use.
- Tag work products with the ASPICE process group (`SYS`, `HWE`, `SWE`).
- Independence is enforced in the database, not only in code paths you call: write the test that inserts an approval
  with `author = reviewer` (and `author = safety approver`) through the real public path and expects refusal.
- Any upstream edit you make must mark downstream trace links suspect; write the test that a RELEASE freeze is refused
  while a suspect link exists.
- Safety arithmetic (HARA, FMEDA, failure rates) and power-electronics physics are `fable` work; if your session is
  not on that tier, stop.

## 5. Before hand-over (deterministic self-check)

1. `ruff check .`
2. Targeted tests for the changed modules, then the rule of CLAUDE.md / DR-087: a change outside the records list
   (`tools/ci/change_scope.sh`) passes the full suite (`pytest -q` or `bash tools/ci/run_tests.sh [workers]`); a
   records-only change runs `pytest -q tests/contracts tests/golden` and `python3 tools/dashboard/status.py <tmp-dir>`.
3. Never `pkill -f pytest`; run long suites with `nice`.
4. Write `tasks/<WP_ID>/RESULT_r<N>.md` (template `tasks/templates/RESULT_TEMPLATE.md`) with the commands run and
   their real output, the trace table (Mode B), and open questions.
5. Hand over for an independent review by a **fresh session** using skill `peep-i3-reviewer`. Do not start it from
   this session and do not pass it your reasoning.
