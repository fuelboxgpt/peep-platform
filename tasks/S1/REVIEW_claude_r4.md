# Pre-review (step 6a) — S1-R — round 4 (final check after round 3, owner decision)

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (did not write the code or the round 3 fixes) |
| Date | 2026-12-06 |
| Reviewed branch / commit | `task/S1-R` / **`1ae22b6`** (fresh clone in `/tmp/peep-r4`); diff `c965ef1..1ae22b6` |
| Scope | Final check after round 3, owner decision ("short fix pass, then one quick check by a fresh reviewer"). Not a full review. |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/S1/DECISIONS.md` (Round 3 section); `tasks/S1/REVIEW_claude_r3.md` (PR-S1-201…208); `tasks/S1/RESULT_r3.md`; `git diff c965ef1 1ae22b6`; for context `validation.py` `run_checks`, `structure.py` `bind_ports`/`_unify`/`_normalise_unified_net`/`declare_not_connected`, `revision/service.py` `_evaluate`/`_p3` |
| Verdict | **REWORK_REQUIRED** (narrow: one MINOR regression, PR-S1-301; everything else closed) |

## Validation run

- `pytest -q` with `PEEP_REQUIRE_DB=1` (PostgreSQL 16): **708 passed** (62 s). Matches RESULT_r3. `ruff check src tests migrations`: clean.
- Each new test against its fix, reverted in my clone and restored with `git checkout`:

| Fix reverted | Test | Result |
|---|---|---|
| PR-S1-201: both refresh lines removed from `declare_not_connected` | `test_201_…` | Fails |
| PR-S1-201: only `_refresh_connection_findings` removed (sys refresh kept) | `test_201_…` | Fails |
| PR-S1-201: only the extra **sys** refresh removed (stage refresh kept) | whole DB suite | **Nothing fails** (392 passed); see PR-S1-303 |
| PR-S1-202 (a): the min-triple `UPDATE` removed | `test_202_…` | Fails |
| PR-S1-202 (b): `bind:` filter removed from `serialise` | `test_202_…` | Fails |
| PR-S1-202 (b): `bind:` filter removed from `open_findings` (P5) only | `test_s1_rework.py` + `test_revision.py` | **Nothing fails** (91 passed); see PR-S1-303 |
| PR-S1-203: `_replay_only("create_system_root")` removed | `test_203_…pins_are_replay_only…` | Fails |
| PR-S1-203: key/package/version match removed (`WHERE o.id = %s` only) | `test_203_…pins_are_replay_only…` | Fails |
| PR-S1-203/106: pin dropped from the replay call (`service.py:470`) | `test_203_the_verification_replay_passes_the_pinned_root_type` | Fails |
| PR-S1-207: `AND NOT qd.optional` removed | `test_207_…` | Fails (`test_n96` still passes, as expected) |
| PR-S1-208: `0008_wp5_revision_grant.sql` emptied (`SELECT 1;`) | `test_004_…[peep_wp5-wp2.design_revision]` | Fails |

## Closure of round-3 items (state at `1ae22b6`)

| ID | Sev. (r3) | Closure | Evidence |
|---|---|---|---|
| PR-S1-201 | MINOR | **CLOSED** | `declare_not_connected` now refreshes `sys` and the stage-scope CV-02/PORT_UNBOUND findings, as `bind_ports` does. `test_201` (NC-then-bind vs bind-then-NC: no stored CV-02, equal `serialise`) fails when the stage refresh is removed. The only writers that can clear CV-02/PORT_UNBOUND are `bind_ports` and `declare_not_connected` (no unbind or un-declare operation exists in `structure.py`). The extra sys refresh is harmless but unproved (PR-S1-303). |
| PR-S1-202 | MINOR | **CLOSED as decided** (same fingerprint in either order, proved by `test_202`; both halves proved by revert) — **but the fix brings in PR-S1-301 and PR-S1-302** | `_normalise_unified_net` runs for every touched net of every binding (each touched net holds at least one terminal of the binding's port A, so the `if not rows: return` exit is never taken for them), and all merges happen inside `_unify` for nets that are then touched. The min is order-free: an intermediate unified net holds the min of its set, which is itself one of the original triples, and markers are re-pointed to the final net, so the result is the min over all original stage nets. |
| PR-S1-203 | MINOR | **CLOSED** | Guard, match and replay pin each proved by revert (table above). |
| PR-S1-204 | OBS | Open, accepted and recorded in RESULT_r3 | Copy verification still does not see markers. |
| PR-S1-205 | OBS | Resolved at `c965ef1` | — |
| PR-S1-206 | OBS | **CLOSED** | `test_revision.py:480` now says markers are left out (N-95); the 0006 comment says N-90 is approved (comment-only change in an applied migration; no SQL change). |
| PR-S1-207 | MINOR | **CLOSED** (wording matches the owner's round 3 answer) | The covering port must be required (`NOT qd.optional`). `test_207` (FIXTURE inverter 2.3.1, stage gates optional) reports the 6 position GATE ports and fails on revert. |
| PR-S1-208 | OBS | **CLOSED** | Migration 0008 (`SET ROLE peep_owner; REVOKE SELECT ON wp2.design_revision FROM peep_wp5`), forward-only, chained `0007 → 0008`; `test_004` case fails when 0008 is emptied. |

## New findings

| ID | Severity | Location | Finding | Concrete failure scenario | Recommended correction |
|---|---|---|---|---|---|
| PR-S1-301 | MINOR (regression of this diff) | `revision_port.py` `serialise` and `open_findings` (`run_scope NOT LIKE 'bind:%'`); `validation.py` CV-03; DR-049 item 5 | **Leaving `bind:` scopes out of the content and P5 hides domain clashes that the sys run does not report.** DR-049 item 5 assumes that "the sys run reports the same conflicts from the final structure". That is true for CV-04 (computed from net templates), but not for CV-03. The sys CV-03 compares each *terminal's* stated domain with the net's domain. It skips terminals with no stated domain. The binding-time CV-03 compares the two *nets'* domains. No DC-link fixture terminal states a domain, so on DC-link nets the binding-time CV-03 is the only report of a domain clash. After this diff that report is kept only in the `bind:` log, which nothing reads. | Probe (temporary test, removed; run at `1ae22b6` and with `src` from `c965ef1`). FIXTURE copy of `topo.dclinks` (1.0.7, variant `2w_np`) whose only change is that the net domains are swapped (P→`DC_RAIL_NEG`, N→`DC_RAIL_POS`) and the `potential`s are removed. `dclink[1]` = `dcl/2w`, `dclink[2]` = `dcl/2w_np`, bind the two `DC_2W` ports, `validate_structure`. Both commits store two `bind:` CV-03 ERRORs (`sys#pos[dclink-1-DC_2W]`, `sys#neg[…]`). The sys run reports only `CV-03 INFO` (no ERROR, no CV-04). **At `c965ef1`, P5 lists both CV-03 ERRORs. At `1ae22b6`, P5 lists nothing**, `serialise` holds nothing, and `validate_structure` returns nothing. A WORKING freeze record of a design whose positive rail is joined to a net of the negative-rail domain shows no finding. | Make the sys run report the conflict from the final structure, without depending on order. For example, in `run_checks`, report CV-03 (ERROR) for a net whose kept row and merged markers (`merged_into = net`) disagree on `domain_kind`. Consider the same for `expected_potential`/`isolation_group`. Then the `bind:` log can stay out of the content. Or keep the `bind:` findings in P5/content in an order-free form (for example the set of code + final net path). Add this case to `test_202` or a new test, and assert the ERROR in `validate_structure` and in P5. Correct the premise in DR-049 item 5. |
| PR-S1-302 | OBSERVATION | `structure.py` `_normalise_unified_net` (min key over the whole triple) | **The whole-triple lexicographic min can drop a non-null attribute, including on a net with no conflict.** The key compares domain first, then potential (non-null before null), then group. Triples are taken whole, not field by field. (a) In the PR-S1-301 probe, the unified `pos` net became (`DC_RAIL_NEG`, potential NULL), although it holds the plain DC-link's P rail. It was (`DC_RAIL_POS`, `P`) before. (b) A non-conflicting case, same domain: (`D`, `P`, NULL) vs (`D`, NULL, `HI`) gives (`D`, `P`, NULL) (checked with the key function). The isolation group `HI` is lost, and CV-10 (`ga and gb and ga != gb`) then skips this net. The old code kept the kept net's triple, which also lost one side, so this is not new in kind. The result is now order-free, as the owner asked, but it is not the best triple. | Code reading and probe (a); key function evaluated for (b). I could not build (b) from the fixture packages within this check. | Merge field by field (the single non-null value when the members agree, otherwise a deterministic pick plus the finding from PR-S1-301), or record the whole-triple rule as an accepted limitation. |
| PR-S1-303 | OBSERVATION | `tests/db/test_s1_rework.py`; `revision/service.py:375-377` | Two parts of the diff have no test. (1) The `bind:` filter in `open_findings` (P5): reverting it leaves `test_s1_rework.py` and `test_revision.py` green. (2) The extra `sys` refresh in `declare_not_connected`: reverting it leaves the whole DB suite green. (2) does no harm: stored `sys` is then simply current, and P3 compares stored with fresh. But the `_p3` docstring is now out of date. It says that structure writes other than `bind_ports` and `validate_structure` do not refresh the report, and `declare_not_connected` now does. | Revert runs (table above). | Add a P5 assertion to `test_202` (or to the PR-S1-301 test). Update the `_p3` docstring. Optionally assert that P3 passes after NC declarations without `validate_structure`. |
| PR-S1-304 | OBSERVATION (status wording) | `docs/adr/DR-049.md` item 5 and header; register row | The owner's round 3 answer on PR-S1-202 is "Yes, same fingerprint" (the outcome). DR-049 item 5 also records the mechanism as APPROVED: the min triple, and `bind:` left out of the content **and of P5**, with a stated reason that PR-S1-301 shows is false. The owner did not choose a mechanism, so recording it under APPROVED goes slightly beyond the answer. This is the same pattern for which round 3 kept N-96 PROPOSED. Minor staleness: the DR-049 "Source" row still says "(round 2)" and REVIEW_r2, and the title is still "S1 round 2 decisions". | Text cited. | Keep item 5 as "owner: same fingerprint (APPROVED); mechanism: implementation choice". Correct the reason after PR-S1-301 is fixed. Add round 3 to the Source row. |

## Other checks (no finding)

- **Min rule on non-conflicting nets with equal triples**: the min of equal triples is that triple, so such nets are unchanged. The golden worksheets and the D-006 test (no conflict) pass. The rule runs before `_refresh_stage_hashes` in `bind_ports`, so the stage hashes (which include `domain_kind`/`expected_potential`) are pinned after the change. Markers keep their own triples. `element_port` resolves marker lookups to `merged_into` and is not affected.
- **P3**: it reads only `run_scope = 'sys'`, so leaving out `bind:` does not change it. The extra sys refresh in `declare_not_connected` keeps stored = fresh. The verification replay runs the same operations, so the replayed content matches.
- **Migration 0008**: grant change only, no table or data change. The header gives the compatibility class (CONTRACT) and says forward-only. The `downgrade` raises an error. It applies cleanly on the test databases (fresh, migrated to head).

## Status check (CLAUDE.md "nothing is APPROVED unless the owner approved it")

- DECISIONS.md, Round 3: short fix pass then quick check; N-96 APPROVED with the "only if stage port required" wording; PR-S1-202 "same fingerprint"; PR-S1-208 "remove now".
- DR-049 (header: APPROVED, items 1–3 round 2, items 4–6 round 3), the register row in `register_data.py`, `T_governance.md`, `PEEP_Registers.xlsx` (read with openpyxl) and RESULT_r3 agree with each other and with the card. N-96 item 4 carries the round 3 wording, which matches the owner's answer.
- Nothing is marked APPROVED without an owner answer, except the mechanism detail in DR-049 item 5 (PR-S1-304).
- HANDOFF §4/§5 is updated. It still lists as open the decision times and the GC-07 line (honest; not checked further).

## Items the reviewer could not verify

- Whether other codes reported only at binding time are hidden by leaving out `bind:` scopes. `_unify` emits only CV-03 and CV-04. I showed that CV-04 survives (`test_202`) and that CV-03 does not (PR-S1-301).
- A fixture-built case of PR-S1-302 (b) (a power net with a potential merged with a group-carrying net of the same domain).
- 0008 on a database that holds data, or under a non-superuser migration login.
- The owner's question card itself (I saw only its transcription in DECISIONS.md); GitHub CI.

## Outcome

**REWORK_REQUIRED (narrow).** PR-S1-201, 203, 206, 207 and 208 are fixed as claimed and as the owner decided, each proved by revert. PR-S1-202 reaches the owner's goal (same fingerprint in either order, proved). But leaving `bind:` findings out of the content and P5 removes the only report of a domain clash between joined nets whose terminals state no domain (PR-S1-301, a regression in this diff, shown on the DC-link fixtures). The fix is small: report the clash from the final structure in the sys run, and test it in `validate_structure` and P5. PR-S1-302 to 304 are observations. The owner may instead merge with PR-S1-301 recorded as a known issue. That is the owner's decision, not the reviewer's.

## Reviewer housekeeping

- The temporary probe `tests/db/test_zz_probe_r4.py` (and its bytecode) was deleted. Every revert was restored with `git checkout 1ae22b6 -- src migrations`. The clone's working tree is clean apart from this file.
- The probes used the per-session test databases of `tests/db/conftest.py`, which are dropped at teardown. I created no scratch database. The `peep_test_*` (created 2026-12-05/06 before this check), `peep_try` and `peep_entity_check` databases existed before, and I left them alone.
- Nothing committed or pushed. `/home/claude/peep-platform` not touched. No manufacturer data or standard values used. The probe package is a FIXTURE copy of the suite's `topo.dclinks`.
