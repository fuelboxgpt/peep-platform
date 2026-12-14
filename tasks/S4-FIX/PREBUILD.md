# S4-FIX pre-build check (S4 carry-overs, DR-086) — PROPOSED, waiting for the owner card

Written 2026-12-14 ~20:55 IST in a Claude Code session after PR #64 (S4-DCDC) merged, main `e21a5ce`. No code yet.
Register ranges reserved by `tasks/S4-entry/S4_PLAN.md` §4: **DR-086, OI-194…196, RC-194…196, migration 0029**.

## Scope (S4_PLAN row 9, plus OI-178 handed on by S4VAR-N-02)

| # | Item | What is wrong today (read on `e21a5ce`) | Where |
|---|---|---|---|
| F1 | **OI-178** rule selects positions by class | A rule's `scope_selector` filters by slot role only (`rule_instances.py:82` → `revision_port.objects_with_role`). Every gated switch is CONTROLLED_SWITCH, so TC-04 cannot give the T-type outer (S1, S4) and inner (S2, S3) switches different limits; TC-04 is off the T-type (owner answer S4VAR-N-02 option 1). F.14 names `position_class OUTER\|INNER`, but no package or contract field carries it | `src/peep/analysis/rule_instances.py`, `src/peep/design_model/revision_port.py`; `tools/packages/build_s4var_packages.py` (`TTYPE_TC04`) |
| F2 | **OI-152** run shown current with a stale rule result | `impact.py:356` sets `current` from the input and plan hashes only; the field description says a run with a stale result is never current; a WORKING freeze then accepts the run (`run_current = true`) | `src/peep/analysis/impact.py`; `src/peep/api/models.py:763`; `src/peep/revision/service.py` (freeze reads it) |
| F3 | **OI-153** pin loop untested with two parameter packages | `allocations.adopt_definitions` is only exercised with `params.core`; planted defects R11–R13 survived. `params.magnetics@1.0.0` is shipped and can be the second package | tests only (`src/peep/analysis/allocations.py:370` unchanged) |
| F4 | **OI-156** NOT_CONNECTED accepts an index outside the domain | `structure._terminal` (line 877) checks only that an index is present or absent, never its value (stores `l_out.A[D]`) | `src/peep/design_model/structure.py` |
| F5 | **PR-S4LOUT-006 / OI-202** test isolation | `tests/db/test_knowledge.py` r03, r04, r06 fail after `test_ui01b_api.py`; today they are marked `serial` (DR-087) | `tests/db/test_knowledge.py`; `tests/contracts/test_ops_ci_fast.py::test_exactly_the_six_serial_tests_are_marked` |
| F6 | **SG-7** `vsi2l` in `src/` | Code: `components/selection.py:370` reads definition `inv.vsi2l.stage.l_f_a_cu` (output `a_cu` of the G-10 method in `methods.magnetics@1.0.0`). Docstrings: `shared/ids.py:116`, `components/selection.py:33`, `design_model/catalogue.py:47`, `analysis/allocations.py:11` | those four files |
| F7 | Exit criterion 3 grep | `grep -r "npc3l\|vsi2l" src/` also hits six **frozen** NPC kernels in `src/peep/analysis/methods/kernels/` (allowed by S4-NP Q5); they cannot be edited | wording of S4_PLAN §6 criterion 3 |

## Owner card (recommended answer first)

| Q | Question | (a) recommended | (b) | (c) |
|---|---|---|---|---|
| Q1 | OI-178: how a rule picks T-type outer vs inner switches | A `slot` key in the existing selector filter, e.g. `{"role": "CONTROLLED_SWITCH", "slot": "S1,S4", "within": "stage"}` (the filter schema already allows extra string keys: **no contract or migration change**); two code files; then T-type TC-04 as two rules (outer V_dc,hi + V_os, inner V_dc,hi/2 + ΔV_np,max + V_os, the `stress.blocking_ttype` values) in new `topo.inverters` 2.19.0 (`inv.ttype3l/common_emitter` 1.1.0, 1.0.0 unchanged), in a separate packages-only commit | A `position_class` attribute on slots as F.14 writes it: contract change (`topology_package.schema.json`), migration 0029 (`slot_def` column), loader, selector | Keep OI-178 open to S5; T-type leaves S4 without TC-04 |
| Q2 | OI-152: a run with a stale rule result | `current = false` whenever any result of the run is stale (impact engine); a WORKING freeze then no longer accepts that run as current. Behaviour change, matches the documented field | Correct the field description only; behaviour stays | — |
| Q3 | OI-153: pin loop | Test only: a FIXTURE design whose rules read `params.core` and `params.magnetics` definitions; assert both packages pinned after an allocation; re-plant R11–R13 and show they now fail | Accept the gap; close OI-153 | — |
| Q4 | OI-156: out-of-domain index | Refuse with **PATH_NOT_FOUND** (already in `error_codes.json`, the code the OI names), one test per index position; rows already stored are left as they are (FIXTURE designs only) | Refuse with TERMINAL_NOT_FOUND (the code `_terminal` already uses) | Accept and report it in validation |
| Q5 | Test isolation (PR-S4LOUT-006) | Make r03/r04/r06 independent (own tenant / own package versions), remove their `serial` marks, serial count 6 → 3 in the contract test; closes OI-202 | Keep them serial; OI-202 stays to S5 entry | — |
| Q6 | `vsi2l` in `src/` | `selection.py` finds the copper area by the method **output name** `a_cu` in the same context, not by definition key; four docstrings get neutral examples; new contract test: no `vsi2l`/`npc3l`/`ttype3l` in `src/` outside frozen kernels | Docstrings only; keep the code line (exit criterion 3 fails) | — |
| Q7 | Exit criterion 3 wording | The grep excludes `src/peep/analysis/methods/kernels/` (frozen method code allowed by S4-NP Q5), recorded in DR-086 | Re-issue the six NPC kernels under neutral names (new `methods.npc` version; old files stay frozen, so the grep still hits them) | — |
| Q8 | Process | Build in this local Claude Code session (shared bug-type tests first, planted-bug check, **full suite** before the code commit since S4-FIX touches `src/`); then a truly independent review in a separate fresh session with no authoring context | Build and review in one chat (not independent, as S4-NP…S4-DCDC) | — |

## Stage questions for S4-REVIEW (answer now or at S4-REVIEW)

- **SR-1 Exit criterion 1.** Every S4 task from S4-NP to S4-DCDC was reviewed in the authoring chat (not independent).
  (a) the independent S4-REVIEW also reviews each S4 task's change set (one report, a section per task); (b) the owner
  accepts the chat reviews and the stage review alone is the independent check.
- **SR-2 Reviewer.** DR-061 and HANDOFF §8 say "No Codex: every review is a separate independent Claude agent".
  (a) a separate Claude session (`stage-reviewer` / `task-reviewer` agent, no authoring memory); (b) Codex, which
  needs DR-061 amended.
- **SR-3 WP4A test IDs (SG-4, IN-S4-01).** (a) map AT-02, AT-06, AT-17, NT-04, NT-05, NT-09…NT-11 as "not
  checkable" unless you supply the WP4A text; (b) you supply the text before S4-REVIEW.
- Owner answers still open before S4-REVIEW: S4NPCW-N-01…05, S4REC-N-01…04, S4VAR-N-01, N-03…05.

## File scope if all (a)

- `src/` (changed): `analysis/rule_instances.py`, `design_model/revision_port.py` (Q1); `analysis/impact.py`,
  `api/models.py` field text if needed (Q2); `design_model/structure.py` (Q4); `components/selection.py`,
  `shared/ids.py`, `design_model/catalogue.py`, `analysis/allocations.py` (docstring only) (Q6). No new `src/` file,
  no migration, no contract change.
- Packages: `tools/packages/build_s4fix_packages.py` (new); `packages/fixtures/topo.inverters@2.19.0.json` (new);
  `params.core@1.14.0.json` only if the T-type needs `k_v_block` (it was left out of 1.11.0 because no rule read it);
  `packages/fixtures/HASHES.json`; `tests/db/api_support.py` (PACKAGES); shipped-count test.
- Tests (new): `tests/contracts/test_s4fix_packages.py`, `tests/contracts/test_s4fix_no_topology_strings.py`,
  `tests/db/test_s4fix_api.py` (slot selector, T-type TC-04 both limits, OI-152 current/freeze, OI-153 two-package
  pins, OI-156 every index position). Changed: `tests/db/test_knowledge.py`, `tests/contracts/test_ops_ci_fast.py`,
  any test that expects the stale run as current.
- Records: `docs/adr/DR-086.md`, registers (OI-152, -153, -156, -178, -202 closed or updated; OI-194…196 if needed),
  `tasks/S4-FIX/{TASK_BRIEF,DECISIONS,RESULT_r1}.md`, S4_PLAN §6 criterion 3 note (Q7), HANDOFF, `status.py`.

## Known bug types (one shared test each, written before the code)

1. Slot filter matches a prefix or a nested slot (`S1` matching `S10` or `leg[a]/S1/...`).
2. Slot filter silently ignored on STAGE-scoped rules or on a role list (role-union selector).
3. `current` flips to false for a FAILED run or a run without fingerprints for the wrong reason.
4. Index check accepts a value of another domain with the same spelling, or rejects a valid one on 1.12.0/1.13.0 designs.
5. Isolation fix passes only in the default order (run r03/r04/r06 after `test_ui01b_api.py` and under xdist).
6. Copper-area lookup picks `a_cu` from another binding or context.
