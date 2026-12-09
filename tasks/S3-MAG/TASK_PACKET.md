# S3-MAG — task packet (magnetics and output filter: G-09, G-10, G-11)

| Field | Value |
|---|---|
| Task | S3-MAG: method packages for G-09 `mag.core_loss_igse`, `mag.winding_loss`, G-10 `mag.inductor_design` (core search over a FIXTURE catalogue, D.14.3) and G-11 `filter.lc_standalone`, reading FIXTURE core data from the component library (S3-COMP), attached to the inverter stage with new topology and parameter packages; chain through a real API run; replay and tamper detection |
| Packet status | Revision 0.1 **PROPOSED** (Claude, 2026-12-09). Not approved. Row 6 of `tasks/S3-entry/S3_PLAN_AND_PACKET.md`; built on the owner's instruction of 9 Dec to continue and collect all questions. Every open choice is built to the recommended option and stays PROPOSED (`DECISIONS.md` M-01…M-10, DR-070) |
| Branch | `task/S3-MAG`, stacked on `task/S3-COMP` (`e5be6d3`, which contains S3-PLAN and the S3-COMP review fixes). Not on S3-LOSS: no curve input is needed (core data are scalar facts) |
| Author / reviewer / approver | Claude / independent Claude agent (DR-061) / Owner |
| Sources | Rev 3.0 G_methods G-09 (items 1–11, Faraday, Steinmetz, iGSE, winding loss), G-10 (items 1–11, area product, turns, gap, example table, fringing flag), G-11 (items 1–13, f_r, I_C, G(jω), example); D_methods_framework D.2 (iterative procedure), D.3.1/D.3.2 (manifest, `child:` bind), D.4, D.11.3 (status), D.14.3 (core search); F_topology F.12 (OUTPUT_FILTER `filter.lc_standalone` shared via AC_OUT); H_components_bom H.2 (Magnetic row), H.7 example (L_OUT[A..C]); S_roadmap S.3 "S3"; worksheets `peep_methods.py` (G-09/G-10/G-11), `run_worksheets.py`, `results.md` (TV-G09-001, TV-G09-002, TV-G11-001, G09/G11 results); tasks/S3-COMP (FIXTURE cores FIX-CORE-A/B/C, read-through, `child:` bind, DR-066); tasks/S3-PLAN (planner, D.11.3 propagation) |

## 0. Review contract

As `tasks/README.md` (EWO §8.3). Independent review findings `PR-S3MAG-nnn`; author self-findings `CL-S3MAG-nnn`.

## 1. Scope

| In | Out (and where it goes) |
|---|---|
| `mag.core_loss_igse` 1.0.0: iGSE core loss of the output inductor on the triangular ripple flux of the G-10 example (closed form), plus the Steinmetz reference for a sinusoid of the same peak (TV-G09-001) | A general B(t) series input; DC-bias models (G-09 item 4); the Steinmetz validity-domain check — the core data carry no domain (OI-098) |
| `mag.winding_loss` 1.0.0: R_dc(T) and P_cu = I_rms²·R_dc (G-09, as the G-10 example) | R_ac by Dowell's method (G-09: a data or geometry requirement; OI-099) |
| `mag.inductor_design` 1.0.0: the D.14.3 procedure over three candidate cores in catalogue order: turns, gap, window use, iGSE core loss, copper loss, temperature rise; first feasible core chosen; every candidate's numbers and rejection code recorded as outputs; fringing flag OUT_OF_MODEL_RANGE (G-10 item 4) | `mag.transformer_design`; a distributed-gap or fringing correction; a catalogue of any length (three positions, M-03) |
| `filter.lc_standalone` 1.0.0: f_r, capacitor current, no-load gain at f_out, attenuation at f_sw, margins of the G-11 constraint 10·f_out < f_r < f_sw/2 | `filter.lcl_grid`; load damping; THD; a rule package evaluating the margins (OI-100); control-bandwidth interaction (G-14) |
| Packages: `params.magnetics` 1.0.0 (new PARAMETER package), `methods.magnetics` 1.0.0, `topo.inverters` 2.10.0 (topology `inv.vsi2l/3w` 1.10.0: output-inductor position `l_out`, candidate-core positions `l_core_1…3`, four analysis bindings) | Versions 2.7.0/2.8.0 of `topo.inverters` and new `params.core` versions (taken by S3-LOSS / S3-THERM in parallel; OI-097) |
| WP4A component-role table: OUTPUT_INDUCTOR and CORE_CANDIDATE accept MAGNETIC_CORE (and INDUCTOR for the output inductor) | Connection of the inductor into the AC path (nets; OI-101) |
| Chain through a real API run on the reference inverter with the FIXTURE cores assigned; replay; tamper detection; older pinned designs undisturbed | Calibration (S3-Q1); UI screens; selection service H.5 (S3-SEL) |

## 2. Acceptance criteria

1. Each of the four methods is a package method with a D.3 manifest, a frozen standard-library kernel with its pinned SHA-256, SRC vectors from the worksheets and Part G (TV-G09-001, TV-G09-002, TV-G11-001, the G-10 example table, the G-11 example) and DERIVED negative and boundary vectors with their sources; the loader runs every vector through its kernel and refuses a wrong vector or a changed kernel hash.
2. iGSE closed-form check: the kernel's closed form for the triangular flux equals a numerical iGSE integration of the same waveform within 1e-4; the iGSE of a sinusoid equals Steinmetz k·f^α·B̂^β (TV-G09-001: 69.38 W for CORE-C; Part G's 51.08 W for CORE-B).
3. `mag.inductor_design` over FIX-CORE-A/B/C in catalogue order chooses CORE-C (TV-G09-002) and records for every candidate N, window use, B̂, P_core, P_cu, ΔT and a rejection code (CORE-A and CORE-B: window use) equal to the G-10 table within its rounding; the stopping rule follows the catalogue order; no candidate feasible gives choice 0 with every rejection recorded.
4. G-10 item 4: when the chosen core's gap ratio l_g/√A_e exceeds the entered limit the result is OUT_OF_MODEL_RANGE with values kept (kernel and API run).
5. `filter.lc_standalone` gives TV-G11-001 f_r = 1299.5 Hz and the G-11 example I_C, gains and −43.6 dB; f_r = f_out gives MODEL_NOT_APPLICABLE.
6. Core data are read through from the cores assigned at `l_out` and `l_core_1…3` (DATASHEET provenance, section D content hash); an unassigned position gives UNKNOWN_INPUT; an assigned core without a needed fact gives MISSING_COMPONENT_DATA; nothing is defaulted. Every input without a source is an entered value, PROPOSED (`DECISIONS.md`).
7. Attachment: `topo.inverters` 2.10.0 (topology 1.10.0) and `params.magnetics` 1.0.0 change no existing definition, object type or binding of older versions; a revision built, run and frozen on the older packages keeps its lockfile, analyses and replay after the new packages are published.
8. A real API run on the reference inverter (topology 1.10.0) chains `ac.three_phase_current` → `mag.inductor_design`, `mag.core_loss_igse`, `mag.winding_loss`, `filter.lc_standalone` in dependency order and gives the worksheet values.
9. A frozen revision with the chain replays with identical output hashes; a core fact changed in the database after the freeze gives INTEGRITY_FAILURE and quarantine; a changed assignment makes the run's inputs differ.
10. `PEEP_REQUIRE_DB=1 pytest -q` and `ruff check src tests migrations tools spikes` pass; the OpenAPI file equals the served schema (no API change expected).
11. RESULT report with the requirement checklist, the 5-point self-check and a mutation check of key tests.

## 3. Risks

| Risk | Mitigation |
|---|---|
| Version collisions with parallel S3 tasks (`params.core` 1.5.0, `topo.inverters` 2.7.0 are S3-LOSS's) | New package `params.magnetics` instead of a `params.core` version; `topo.inverters` 2.10.0 / topology 1.10.0 leaves 2.7.0/2.8.0 to the parallel tasks (2.9.x / topology 1.9.x are published by test fixtures (2.9.0, 2.9.5, 2.9.9; no fixture uses 2.8.x or 1.8.x); corrected after review PR-S3MAG-006); the merged topology must carry all bindings (OI-097, lead at merge) |
| A catalogue in the product structure (candidate positions become BOM lines) | Positions typed `pos.core_candidate`, role CORE_CANDIDATE, labelled "design procedure, not a product part"; the BOM (S6) must exclude the role (M-02, OI-101) |
| One status per context for all outputs (D.4): a flagged chosen core flags every output | Stated; values kept (D.11.3) |
| Entered limits without source (gap-ratio limit) | Entered values, PROPOSED; never defaults (M-05) |
| The Steinmetz validity domain is not checked | Stated in each manifest's assumptions, OI-098; FIXTURE only (S3-Q1, S3-Q2) |
| Old revisions must replay | New package versions only; S2/S3 replay tests stay green; an explicit old-pin test (AC 7) |
