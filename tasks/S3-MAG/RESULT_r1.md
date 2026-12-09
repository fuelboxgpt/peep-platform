# S3-MAG — result report, round 1

| Field | Value |
|---|---|
| Author | Claude, 2026-12-09 |
| Branch / base | `task/S3-MAG`, stacked on `task/S3-COMP` `e5be6d3` |
| Status | Claims of the author, not approval. Every decision PROPOSED (`DECISIONS.md` M-01…M-10, DR-070) |
| Register | DR-070; RC-106, RC-107, RC-108; OI-097…OI-101 (OI-095/096 were used by the S3-COMP round-2 fixes on the base) |
| Migration | none (no schema change) |
| Tests | see §5 |

## 1. What was built

| Item | Files |
|---|---|
| Kernels (frozen, standard library only) | `src/peep/analysis/methods/kernels/mag_core_loss_igse_v1_0_0.py`, `mag_winding_loss_v1_0_0.py`, `mag_inductor_design_v1_0_0.py`, `filter_lc_standalone_v1_0_0.py` |
| Packages (generated deterministically by `tools/packages/build_s3mag_packages.py`) | `packages/fixtures/params.magnetics@1.0.0.json` (54 definitions, 14 read-through), `methods.magnetics@1.0.0.json` (4 methods, 40 vectors), `topo.inverters@2.10.0.json` (topology `inv.vsi2l/3w` 1.10.0) |
| Component roles | `src/peep/design_model/assignments.py` ROLE_TYPES: OUTPUT_INDUCTOR, CORE_CANDIDATE |
| Test publication | `tests/db/api_support.py` PACKAGES (+3), `tests/contracts/test_shipped_packages.py` (count 23) |
| Tests | `tests/analysis/methods/test_s3mag_methods.py` (kernel and package, 67 cases), `tests/db/test_s3mag_api.py` (HTTP + PostgreSQL, 8 tests) |
| Records | `tasks/S3-MAG/TASK_PACKET.md`, `DECISIONS.md`, this file; `docs/adr/DR-070.md`; registers rebuilt |

## 2. Acceptance criteria → tests

| AC | Status | Test(s) |
|---|---|---|
| 1 Manifests, frozen kernels, SRC + DERIVED vectors; loader refuses wrong vector / kernel hash | MET | `test_s3mag_methods.py::test_the_package_loads_with_every_vector_checked_and_refuses_a_wrong_vector_or_kernel_hash`, `test_every_package_vector_passes_through_the_kernel[*]` (40), `test_every_method_has_source_and_derived_vectors_and_a_negative_vector`, `test_the_package_needs_the_magnetics_definitions`; publication in every DB test stack (loader runs all vectors) |
| 2 iGSE closed form vs numerical; iGSE(sine) = Steinmetz | MET | `test_the_igse_closed_form_equals_a_numerical_integration_and_steinmetz_for_a_sinusoid[4 points]` (independent NumPy integration, rel 1e-4), `test_tv_g09_001_values_of_the_worksheet_and_of_part_g` (69.38 W, 51.08 W, worksheet 63.26 W) |
| 3 Core search: CORE-C, every rejection recorded, order decides, none feasible → 0 | MET | `test_the_core_search_chooses_core_c_and_records_every_rejection_as_the_worksheet`, `test_each_hard_limit_rejects_with_its_own_code_and_the_order_decides`, `test_no_feasible_core_is_not_flagged_and_records_every_rejection`; API: `test_the_magnetics_chain_runs_through_the_api_and_gives_the_worksheet_values`, `test_no_feasible_core_records_every_rejection_and_the_catalogue_order_decides` |
| 4 Fringing flag OUT_OF_MODEL_RANGE, values kept | MET | `test_the_fringing_flag_keeps_every_value[4]`; API `test_the_fringing_flag_keeps_the_values_and_marks_the_design_out_of_model_range` |
| 5 Filter: TV-G11-001 and G-11 example; f_r = f_out → MODEL_NOT_APPLICABLE | MET | `test_the_g11_example_values`, `test_the_filter_equals_the_complex_transfer_function[3]`, vector TV-G11-S3M-F04; API chain test |
| 6 Read-through provenance; unassigned → UNKNOWN_INPUT; missing fact → MISSING_COMPONENT_DATA; never defaulted | MET | API `test_an_unassigned_candidate_or_a_missing_core_fact_is_never_defaulted`, chain test (DATASHEET source with section D hash); kernel `test_a_missing_value_of_any_candidate_withholds_the_choice` |
| 7 Older pinned designs undisturbed | MET | API `test_publishing_the_s3mag_packages_does_not_disturb_a_revision_pinned_to_the_old_versions`; `test_no_existing_definition_is_redefined_and_read_throughs_name_vocabulary_facts` |
| 8 API chain in dependency order with worksheet values | MET | API `test_the_magnetics_chain_runs_through_the_api_and_gives_the_worksheet_values` |
| 9 Replay reproduces; tampered core fact detected; changed assignment changes inputs | MET | API `test_replay_reproduces_and_a_tampered_core_fact_is_detected`, `test_a_changed_assignment_changes_the_inputs_of_the_next_run` |
| 10 pytest, ruff, OpenAPI | MET | §5 |
| 11 This report | MET | — |

## 3. Requirement checklist (cited source rules → implementation → test, or gap)

| Source rule | Implementation | Test / gap |
|---|---|---|
| G-09 item 5 inputs B(t), f, V_core, k, α, β → P_core | `mag_core_loss_igse` (B(t) = triangular ripple of the G-10 example) | chain test; vectors TV-G09-*; general B(t) series: **gap**, stated in the manifest assumptions (packet scope "Out") |
| G-09 iGSE formula with k_i | closed form, `k_i` via Γ | `test_the_igse_closed_form_…` |
| G-09 Steinmetz sine | output `p_core_sine` | TV-G09-001, TV-G09-001-TXT |
| G-09 item 9 B_peak ≤ B_sat(T)·margin; item 10 OUT_OF_MODEL_RANGE outside the coefficient domain | not checked (no domain or b_sat in the data) | **gap → OI-098**, owner card M-08 |
| G-09 winding loss R_dc(T), α_Cu = 0.00393 | `mag_winding_loss` | `test_the_winding_loss_is_the_worksheet_dc_copper_loss` (ratio 1 + 0.00393·80) |
| G-09 R_ac (Dowell) | not built | **gap → OI-099**, M-09 |
| G-10 A_p ≥ L·Î·I_rms/(k_u·B_max·J); N = ⌈L·Î/(B_max·A_e)⌉; l_g ≈ μ₀N²A_e/L | `mag_inductor_design` | worksheet comparison rel 1e-12; TV-G10-S3M-D02 (7.046 mm, 5.93e-6 m⁴) |
| G-10 item 5 outputs incl. rejected cores with reasons | per-candidate outputs + `reject_code` at each candidate position | API chain test (definition `pos.core_candidate.reject_code`) |
| G-10 item 9 window ≤ 0.85, B̂ ≤ B_max, ΔT ≤ limit | codes 1, 2, 4 | `test_each_hard_limit_…` (window, ΔT); flux code: unreachable by construction of N (see §6) |
| G-10 item 4 fringing → OUT_OF_MODEL_RANGE | gap-ratio limit (entered) | `test_the_fringing_flag_keeps_every_value` |
| G-10 example table (N, window, B̂, P_core, P_cu, ΔT; CORE-C chosen) | — | TV-G10-S3M-D01/D01P, TV-G09-002; API chain test |
| D.14.3 steps 1–6, stopping rule, record every rejected core | `_core`, `choice = first feasible`; all candidates evaluated | `test_each_hard_limit_rejects_with_its_own_code_and_the_order_decides` |
| G-11 f_r, I_C, G(jω) | `filter_lc_standalone` | `test_the_filter_equals_the_complex_transfer_function` |
| G-11 item 9 10·f_out < f_r < f_sw/2 | two margin outputs | vectors F03, F05; rule package: **gap → OI-100** |
| G-11 item 4 load damping | not modelled (no-load, undamped) | stated in the manifest; packet scope "Out" |
| G-11 item 13 config.output_frequency | entered `port.ac_3ph.f_out` | RC-107; M-10 |
| F.12 OUTPUT_FILTER at the 2L inverter, via AC_OUT | topology 1.10.0 binding | `test_publishing_the_s3mag_packages_…` (candidates) |
| D.11.3 UNKNOWN / ERROR / OOMR propagation | framework (S3-PLAN) + kernels | API never-defaulted test, fringing test |
| CLAUDE.md: no invented manufacturer data; FIXTURE labelled; UNKNOWN never defaulted; module ownership | FIXTURE cores of S3-COMP read through MOD-07's port; entered limits; no table read across modules | tests above; no `comp.*` access outside `peep.components` |

## 4. Entered values without a source (PROPOSED, never defaulted)

B_max, J, k_u, window-use limit (G-10's own 0.85 rule, still entered), ΔT limit, winding temperature, gap-ratio limit
(no source at all; FIXTURE 0.1 in the tests), L, C, N, A_cu, f_out. The example numbers in the tests are the worksheet's
(FIXTURE); the gap-ratio limit 0.1 is the author's FIXTURE choice (M-05).

## 5. Test results

- `tests/analysis/methods/test_s3mag_methods.py`: 67 passed. `tests/db/test_s3mag_api.py`: 8 passed.
- Full `PEEP_REQUIRE_DB=1 pytest -q`: **2697 passed, 267 skipped** (base after S3-COMP round 2: 2621 passed, 267 skipped; +76). A first full run had one failure: `test_s2meth_api.py::test_auto_single_candidate_and_engineer_selection` publishes a FIXTURE `topo.inverters` 2.9.0 itself (PACKAGE_IMMUTABLE); the S3-MAG topology was renumbered to 2.10.0 / topology 1.10.0 (2.9.x / topology 1.9.x are published by test fixtures (2.9.0, 2.9.5, 2.9.9; no fixture uses 2.8.x or 1.8.x); the round-1 text also named 2.8.x, which was wrong: PR-S3MAG-006) and the suite rerun (self-finding CL-S3MAG-001).
- `ruff check src tests migrations tools spikes`: all checks passed. `python3 -m peep.api.openapi --check`: up to date.

## 6. Mutation check (`/tmp/s3mag-mut/mut.py`; each mutant alone, packages rebuilt with the builder so kernel hashes match, targeted tests run, sources and packages restored and checked by md5)

```
K1 iGSE (2f)^a -> f^a                  CAUGHT  (package load: vectors fail)
K2 k_i without 2^(b-a)                 CAUGHT  (package load)
K3 last feasible core                  CAUGHT  (package load)
K4 window limit ignored                CAUGHT  (package load)
K5 fringing flag on candidate 1        CAUGHT  test_the_fringing_flag_keeps_every_value
K6 flagged values dropped              CAUGHT  test_the_fringing_flag_keeps_every_value
K7 R(T) from 25 °C                     CAUGHT  (package load)
K8 V_ph = V_LL                         CAUGHT  (package load)
K9 gain 1 + ω²LC                       CAUGHT  (package load)
K10 ΔT without P_core                  CAUGHT  (package load)
P1 candidate accepts IGBT_MODULE       CAUGHT  test_a_core_cannot_sit_at_a_switch_position_…
P2 a_w read as TYP                     CAUGHT  API chain test (MISSING_COMPONENT_DATA)
P3 candidate 2 bound to position 1     CAUGHT  API chain test (run fails)
P4 OUTPUT_FILTER binding dropped       CAUGHT  old-pin test (analyses of topology 1.10.0)
P5 l_out reads a candidate's data      CAUGHT  changed-assignment test
```

15 of 15 caught. Known untestable branch: reject code 2 (B̂ > B_max) cannot occur, because N is the flux-limited
ceiling; it is kept as defence in depth for G-10 item 9 and has no test.

## 7. Author self-check (tasks/README.md, five points)

1. Every packet requirement was checked against its source text (G-09 items 4, 5, 9–11; G-10 items 4, 5, 9, 11 and the
   example; G-11 items 4, 5, 9, 11, 13 and the example; D.14.3; F.12). Requirements that cannot be met from the sources
   are owner questions (M-05, M-08, M-09, M-10), not silent gaps; the gaps in §3 are each an OI and an owner card.
2. Every claim and NEW item in this report was checked against the code and the tests named.
3. Tests go through the real paths: package load (`semantic_errors`), the kernels via their entry, and HTTP +
   PostgreSQL runs, freeze and replay; each key test fails without its implementation (§6).
4. Owner decisions applied word for word: S3-Q1 (a)/S3-Q2 (a) FIXTURE only; C-15 rule (designators declared, exactly
   one fact); D.11.3 OOMR keeps values; UNKNOWN never defaulted.
5. Sweeps: version collisions — every new version checked against S3-LOSS's branch (`params.core` 1.5.0,
   `topo.inverters` 2.7.0/topology 1.6.0 avoided; OI-097) and against the versions test fixtures publish (2.9.x; corrected, PR-S3MAG-006;
   CL-S3MAG-001); "newest package" constants in tests — none depend on the new
   packages (`params.core` stays newest at 1.4.0 on this branch; `test_shipped_packages` count updated); role table —
   the two new roles are the only magnetics roles.

## 8. Not done, and why

- Steinmetz domain and B_sat checks (OI-098), Dowell R_ac (OI-099), the G-11 constraint as a rule (OI-100), the
  inductor's connection into the AC path and BOM exclusion of candidate positions (OI-101): need data, geometry inputs
  or later stages; each is an owner card or OI.
- `mag.transformer_design`, `filter.lcl_grid`: not in the packet row.
- Calibration against measured inductor losses: S3-Q1.
