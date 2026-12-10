# Review — S3-MAG — DELIVERABLES — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Claude Opus 5.5), no part in the authoring; task review per DR-061; 2026-12-09 |
| Reviewed branch / commit | `task/S3-MAG` at `c5e5614` (task diff `git diff e5be6d3..c5e5614`) |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/S3-MAG/TASK_PACKET.md`, `RESULT_r1.md`, `DECISIONS.md` (M-01…M-10); `docs/adr/DR-070.md`; `register_data.py` rows RC-106…108, OI-097…101, DR-070; `tasks/S3-entry/S3_PLAN_AND_PACKET.md` row 6; Rev 3.0 `G_methods.md` G-09, G-10, G-11; `D_methods_framework.md` D.2, D.3.1, D.11.3, D.13, D.14.3; `F_topology.md` F.12; `H_components_bom.md` H.2, H.5, H.7; `worksheets/peep_methods.py` (G-09…G-11 functions), `worksheets/run_worksheets.py` (G-09, G-11 blocks); the four kernels; `packages/fixtures/params.magnetics@1.0.0.json`, `methods.magnetics@1.0.0.json`, `topo.inverters@2.10.0.json`; `tools/packages/build_s3mag_packages.py` (header, constants); `src/peep/design_model/assignments.py`; `tests/analysis/methods/test_s3mag_methods.py`; `tests/db/test_s3mag_api.py`; `tests/db/api_support.py`, `tests/contracts/test_shipped_packages.py` (diff); `packages/components/fixture_devices.json` (cores); for item 6: `topo.inverters` 2.6.0/2.7.0/2.8.0, `params.core` 1.4.0/1.5.0/1.6.0, `api_support.py` and the test fixtures that publish `topo.inverters` on `task/S3-LOSS` `03dbfb5`, `task/S3-THERM` `002942f`, `task/S3-IMP` `ffacf78` |
| Outcome | **REWORK_REQUIRED** — two MAJOR findings (PR-S3MAG-001, -002): two kinds of physically meaningless result are reported with status OK. Both are cheap to fix. The rest of the work is sound: every worksheet and Part G number re-derives, replay and tamper detection work, and older designs are undisturbed. |

## Summary in plain words

The four methods compute what Part G says. I recomputed every example number myself from the G-09…G-11 text, with my
own numerical iGSE integral: they match. The core search picks CORE-C and rejects CORE-A and CORE-B for window use, as
in the G-10 table. The filter gives 1299.5 Hz, 3.764 A and −43.6 dB. Replay reproduces. Every tampering I tried after a
freeze is caught: a core fact, an assignment swapped or deleted, a section D pin swapped. Designs frozen on the older
packages (an S2-REL design, an S3-PLAN chain and an S3-COMP design with six pinned switches) keep their lockfile hash,
content hash and replay hash after the new packages are published.

Two things must be fixed before acceptance:

1. **Filter at resonance (PR-S3MAG-001).** The method is meant to refuse a filter whose resonance equals the output
   frequency (acceptance criterion 5). Through the API it does not: the check tests for exact floating-point equality,
   which a value entered in µF never reaches. The result is a gain of 9.0·10¹⁴ with status OK. Near f_sw it reports
   +180 dB "attenuation", also OK.
2. **The real inductor is never checked (PR-S3MAG-002).** The core-loss and copper-loss methods analyse whatever core
   and turns are entered at `l_out`. They do not compare its peak flux with the entered flux limit. CORE-A with 29 turns
   (peak flux 2.34 T, nearly twice the 1.2 T limit) and CORE-C with 3 turns (11.3 T, P_core 3274 W) both come out OK.

Smaller points: when no core is feasible the result is "OK" with no finding (003). Entered limits have no range check,
so a fill factor typed as 40 instead of 0.4 silently changes the chosen core (004). The candidate-core positions put
catalogue parts into the design's component list and release checks; that is a departure from H.5 and needs a precise
RC row (005). Some version statements are wrong (006). Some role and binding tests are missing (007).

## Validation runs (quoted)

All runs: `PEEP_TEST_DSN="host=/tmp/pg5558 port=5558 user=postgres dbname=postgres"`, `PEEP_REQUIRE_DB=1`, on an
exported copy of `c5e5614` in `/tmp/rev-mag/mag/` (the worktree was not touched except for this file). Probe file:
`tests/db/test_zz_mag_probes.py` in that copy. After the mutation runs, `md5sum -c` of every mutated file showed no
difference from the export.

**V1. New and changed tests, lint, OpenAPI** (full suite not rerun; author: 2,697 passed + 267 skipped):

```
$ pytest -q tests/analysis/methods/test_s3mag_methods.py tests/db/test_s3mag_api.py \
            tests/contracts/test_shipped_packages.py tests/contracts/test_registers_in_sync.py
178 passed in 40.83s
$ ruff check src tests tools                    All checks passed!
$ python3 -m peep.api.openapi --check           openapi: up to date
```

**V2. Regression subset on the S3-MAG tree** (`api_support.PACKAGES` changed, so every DB test publishes the three new
packages):

```
$ pytest -q tests/db/test_s2rel_api.py tests/db/test_s3plan_api.py tests/db/test_s3comp_api.py tests/db/test_s2meth_api.py
120 passed in 331.50s
```

**V3. Independent derivation from the G-text** (`/tmp/rev-mag/calc/derive.py`, standard library only; my own
midpoint integral of |cos θ|^α and my own central-difference iGSE integral over 100,000 samples, not the kernel's
closed form):

```
I_rms 146.4427  Î_fund 207.1012  ΔI_pp 39.0625  Î 226.6325  A_p,req 5.9265e-06 m⁴
∫|cos|^α numeric 3.4878035319   closed form 3.4878035319
CORE-A N=57 win=2.9812 B̂=1.1928 P_core(closed)=27.9177 P_core(numeric)=27.9171 (rel −2.0e-05) P_cu=198.147 ΔT=56.516 → window
CORE-B N=38 win=0.9937 B̂=1.1928 P_core=46.5295 / 46.5286 P_cu=158.518 ΔT=36.908 → window   Steinmetz sine 51.0789 = iGSE sine 51.0789
CORE-C N=29 win=0.6741 B̂=1.1722 P_core=63.1995 / 63.1983 P_cu=134.416 ΔT=27.666 l_g=7.0455 mm l_g/√A_e=0.1575
                                                                                   Steinmetz sine 69.3788 = iGSE sine 69.3788
chosen CORE-C
G-11: V_ph 239.600  f_r 1299.495 Hz  I_C 3.76363 A (50 Hz) 4.51636 A (60 Hz)  gain 1.0014826 / 1.0021364  −43.556 dB
```

The API run (probe p1) gives the same numbers to all printed digits: `c3_p_core 63.1995285773769`,
`p_core_sine 69.37883418493801`, `r_dc 0.006267788890302681`, `p_cu 134.41560822583853`, `f_res 1299.4946687227937`,
`i_c 3.763633680786002`, `gain_fout 1.0014826356142108`, `atten_fsw_db −43.556333538720004`.

- **iGSE closed form.** The kernel's P = V_e·k_i·(2·f_sw)^α·ΔB^β is exact for the symmetric triangle; my numerical
  integral agrees to 2·10⁻⁵ (limited by my sampling). For a sine, my numerical iGSE equals Steinmetz exactly.
- **Steinmetz for a sine, and RC-106.** 69.38 W is CORE-C (N = 29, B̂_r = 0.1010 T); 51.08 W is CORE-B (N = 38,
  B̂_r = 0.1028 T). Both satisfy "iGSE equals Steinmetz for a sinusoid". The G-09 text gives the number without naming
  the core; the worksheet checks the chosen core. RC-106 reads this correctly, and carrying both as SRC vectors is the
  narrowest choice. It is really an under-specified example rather than a conflict, but recording it as CONFLICT does
  no harm.
- **G-10 table P_core.** The table's 46.6 W and 63.3 W are the worksheet's sampled integral (1000 points with repeated
  end points: 46.577 W, 63.264 W). The exact values are 46.53 W and 63.20 W. The kernel is exact, and the author
  allows for this in the vector tolerance and source text. There is no RC row for it (PR-S3MAG-008).
- **Winding loss** R_dc = 6.2678 mΩ, P_cu = 134.42 W: matches G-09 R(T) with α_Cu 0.00393 and the worksheet's ρ_Cu,20.
- **Core choice with rejections** as above, equal to the G-10 table and D.14.3.
- **LC filter** 1299.5 Hz, 3.764 A, −43.6 dB: equal.

**V4. Acceptance criteria through the API** (probes p1–p9):

```
p1 chain: choice 3, rejects [1, 1, 0], all statuses OK (values in V3)
p2 l_out = CORE-A, N = 29:  core_loss OK (P_core 90.48 W, b_ripple 0.202 T), winding OK; choice still 3; no finding
   B̂ = L·Î/(N·A_e) = 2.344 T against the entered B_max 1.2 T
   N = 3 on CORE-C:  core_loss OK, P_core 3274.1 W, b_ripple 0.977 T; B̂ = 11.33 T             (PR-S3MAG-002)
p3 dt_max 20 K: choice 0.0, status OK, findings: only the usual COVERAGE note                    (PR-S3MAG-003)
p4 C at exact resonance with f_out (entered in µF): gain_fout 9.007e14 OK, margin_low −450 Hz OK
   C·(1 + 1e-9): gain 1.0e9 OK;  C·1.001: gain 1000 OK
   f_r ≈ f_sw: atten_fsw_db +180.0 OK, margin_high −8000 Hz OK                                     (PR-S3MAG-001)
p5 candidates (CORE-C, —, —): choice None, UNKNOWN_INPUT                                          (M-03, see below)
p6 one entered value left out → only the methods that need it become UNKNOWN_INPUT, never defaulted:
   gap_ratio_max / fill_max / dt_max / b_max → OUTPUT_INDUCTOR_DESIGN UNKNOWN_INPUT, others OK
   f_out → OUTPUT_FILTER UNKNOWN_INPUT;  n_turns → CORE_LOSS and WINDING_LOSS UNKNOWN_INPUT
   entry accepted (200): k_u 40, fill_max 85, gap_ratio_max −1, b_max −1 T, t_winding −300 °C, n_turns 2.5
   k_u = 40 through a run: choice 1 (CORE-A), c1_window 0.0298, status OK                       (PR-S3MAG-004)
p7 tamper after freeze, each in its own tenant:
   l_out core fact (CORE-C v_e)        409 LOCKFILE_INTEGRITY_FAILURE  section D …/l_core_3 and …/l_out content
   assignment swapped (l_core_1)       409 LOCKFILE_INTEGRITY_FAILURE  content_hash differs from a recomputation
   assignment deleted (l_core_2)       409 LOCKFILE_INTEGRITY_FAILURE  content_hash differs …
   section D pin swapped (l_out)       409 LOCKFILE_INTEGRITY_FAILURE  lockfile_hash and content_hash differ
p8 INDUCTOR part: at l_out 200; at l_core_1 422 COMPONENT_ROLE_MISMATCH; at S_hi 422
   release-check P1 of the chain design: 'COMPONENT NOT APPROVED_FOR_DESIGN: FIXTURE-MFR:FIXCOREA#A at
   sys/inverter[1]/l_core_1 (FIXTURE data)' and the same for l_core_2, l_core_3
   component-assignments: l_core_1..3 role CORE_CANDIDATE, l_out OUTPUT_INDUCTOR, multiplicity 1, fixture True
   lockfile D: l_core_1, l_core_2, l_core_3, l_out                                                (PR-S3MAG-005)
p9 two operating points (OP2: V_dc 600 V, PF 0.8): OP1 choice 3 OK; OP2 choice 0 OK (c3 rejected for window)
```

**V5. Older pinned designs, with data written by the older code.** A new database `peep_rvmag_oldpin` was filled by
the S3-COMP tree `e5be6d3` (no S3-MAG packages): an S2-REL frozen revision with a run, an S3-PLAN frozen chain, and an
S3-COMP TC-03 design with six FIXTURE IGBT modules assigned, run and frozen. Each was replayed. The S3-MAG tree then
published `params.magnetics` 1.0.0, `methods.magnetics` 1.0.0 and `topo.inverters` 2.10.0 into the same tenant, and
verified and replayed all three through `RevisionServiceImpl` as the app login:

```
892bca7c (S2-REL)  verify True True True True | replay REPRODUCED | same run hashes: True   (d3ee9764…, unchanged since round 1 of S3-COMP)
3c2505e5 (S3-PLAN) verify True True True True | replay REPRODUCED | same run hashes: True
93d1745d (S3-COMP) verify True True True True | replay REPRODUCED | same run hashes: True   (section D component hashes ok)
content_hash unchanged: True (all three); lockfile_hash equal to the lockfile header written before: True (all three)
```

**V6. Planted defects.** 22 defects, each alone. Kernel defects were followed by a rebuild of the packages with the
author's builder, so that the kernel hashes match (the builder computes DERIVED expectations from the worksheet, not
from the kernel). Then `tests/analysis/methods/test_s3mag_methods.py` and `tests/db/test_s3mag_api.py` were run with
`-x` (`/tmp/rev-mag/mutm/run.py`):

| ID | Defect | Result | Failing test |
|---|---|---|---|
| Ka | choice ignores the temperature rejection | caught | package load (vectors) |
| Kb | fringing flag on any candidate, not the chosen one | caught | package load |
| Kc | no feasible core → last candidate chosen | caught | package load |
| Kd | window use without k_u | caught | package load |
| Ke | gap ratio l_g/A_e instead of l_g/√A_e | caught | package load |
| Kf | turns rounded instead of ceiling | caught | package load |
| Kg | fringing flag never raised | caught | package load |
| Kh | resonance guard removed | caught | package load (TV-G11-S3M-F04; kernel only, see 001) |
| Ki | upper margin against f_sw, not f_sw/2 | caught | package load |
| Kj | capacitor current from V_LL | caught | package load |
| Kk | attenuation 0.04 dB off | caught | package load |
| Kl | no-load gain 0.04 % off | caught | package load |
| Km | iGSE with B_pk in place of ΔB | caught | package load |
| Kn | non-integer turns accepted (core loss) | caught | package load |
| Ko | winding resistance not temperature-corrected | caught | package load |
| Kp | Steinmetz sine output = iGSE triangle output | caught | package load |
| Pc | winding-temperature input declared in K instead of °C | caught | `test_the_magnetics_chain_runs_through_the_api_and_gives_the_worksheet_values` |
| Pa | slot `l_out` given role CORE_CANDIDATE (an INDUCTOR part is then refused) | **missed** | — |
| Pb | CORE_CANDIDATE accepts INDUCTOR and FILM_CAPACITOR | **missed** | — |
| Pd | OUTPUT_INDUCTOR refuses INDUCTOR | **missed** | — |
| Pe | topology 1.10.0 loses the existing DC_LINK_ESR_LOSS binding | **missed** | — |
| Pf | a validity range with no source added to `pos.core_candidate.r_th_sa` | **missed** (only a review can find an invented attribute; low value) | — |

The vectors are strong: every kernel defect fails at package load. The gaps are in the role table and the topology
version (PR-S3MAG-007).

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| PR-S3MAG-001 | MAJOR | `src/peep/analysis/methods/kernels/filter_lc_standalone_v1_0_0.py` `_gain` (`return None if d == 0 else 1.0 / d`); AC 5 | The resonance guard tests `1 − ω²LC == 0` exactly. Through the API, C is entered in µF and converted, so the product is never exactly 1. A filter resonant at f_out gives gain 9.0·10¹⁴ with status OK, and one resonant at f_sw gives +180 dB "attenuation", OK. AC 5 ("f_r = f_out gives MODEL_NOT_APPLICABLE") holds only for the hand-built kernel vector TV-G11-S3M-F04, not on the public path. The negative margins are outputs, but nothing turns them into a finding (OI-100). | V4 p4; V6 Kh is caught only by the kernel vector | Replace the equality by a declared numerical tolerance, for example MODEL_NOT_APPLICABLE when \|1 − (f/f_r)²\| ≤ 1e-6 at f_out or f_sw, and state it in the manifest's `numerical_policy` (a numerical choice, PROPOSED, not engineering data). Add an API test that enters C in µF at the exact resonance and expects MODEL_NOT_APPLICABLE. The method is not on `main`, so 1.0.0 can be corrected in place (rebuild with the builder). | — | NEW |
| PR-S3MAG-002 | MAJOR | `mag_core_loss_igse_v1_0_0.py`, `mag_winding_loss_v1_0_0.py`, their manifests; `DECISIONS.md` M-04; OI-098 | The inductor actually built (core at `l_out`, entered N and A_cu) is never compared with any limit or with the core search. Its peak flux B̂ = L·Î/(N·A_e) is not computed. CORE-A with N = 29 runs at 2.34 T against the entered B_max of 1.2 T; CORE-C with N = 3 runs at 11.3 T with P_core 3274 W. Both are reported OK, with no finding, while the core search in the same run chose CORE-C with 29 turns. G-10 item 9 (B̂ ≤ B_max) and G-09 item 9 (B_peak ≤ B_sat·margin) are constraints; CLAUDE.md says out-of-validity results are reported, never extrapolated silently. B_sat and the Steinmetz domain are missing from the data (OI-098), but B_max is entered in the same stage. M-04 does not state this consequence. | V4 p2 | (1) Give `mag.core_loss_igse` the peak current (I_rms at AC_OUT plus ΔI_pp/2, as `mag.inductor_design` does) and the entered `l_f_b_max`. Output `b_pk`, and give OUT_OF_MODEL_RANGE with the values kept when b_pk > B_max. Or add a HARD topology constraint `pos.inductor.b_pk ≤ inv.vsi2l.stage.l_f_b_max`. (2) Add to M-04 that the inductor at `l_out` is not tied to the chosen core, and either report a finding when the `l_out` core or N differs from candidate `choice` and `c{choice}_n`, or state it as an accepted gap. (3) API test: CORE-A with N = 29 at `l_out` → flagged. Correct 1.0.0 in place (not on `main`). | — | NEW |
| PR-S3MAG-003 | MINOR | `mag_inductor_design_v1_0_0.py` (`choice` 0, status OK); topology 1.10.0 | When no candidate meets the limits, the design result is `choice = 0` with status OK and no finding, so the run looks clean. The choice is also made per operating point (OP1 chooses CORE-C, OP2 none) with no verdict over the envelope. H.5 asks for "all HARD PASS in all required contexts" for a selected part. | V4 p3, p9 | Add a HARD rule `inv.vsi2l.stage.l_f_core_choice ≥ 1` in every required context (with OI-100's rule package), or a finding from the method when choice = 0. State in M-03 that the choice is per context and that a single core for the envelope is not yet chosen. | — | NEW |
| PR-S3MAG-004 | MINOR | `packages/fixtures/params.magnetics@1.0.0.json` (no `validity` on entered definitions) | Entered limits and design values accept meaningless numbers: k_u = 40 (percent typed as a number) gives window use 0.03, chooses CORE-A, status OK. fill_max 85, negative gap-ratio limit, negative B_max, −300 °C and N = 2.5 are accepted at entry; some only fail later inside a kernel. | V4 p6 | Declare validity ranges for the bounds that follow from the definitions themselves (no engineering data invented): 0 < k_u ≤ 1, 0 < fill_max ≤ 1, gap_ratio_max > 0, b_max > 0, j_rms > 0, dt_max > 0, t_winding > −234.4 °C (where 1 + α_Cu(T − 20) > 0), n_turns ≥ 1, a_cu > 0, l_f > 0, c_f > 0, f_out > 0. Add one entry test that expects PARAM_RANGE_VIOLATION. | — | NEW |
| PR-S3MAG-005 | MINOR | RC-108; `DECISIONS.md` M-02; OI-101; topology 1.10.0 slots `l_core_1…3` | Representing the catalogue as three candidate positions is a departure from H, not only a gap. H.5 says "Candidate evaluation never mutates the design revision" (scratch evaluation scope), and H.7 builds the BOM from the structure. The consequences can be seen today: the candidate cores are pinned in lockfile section D, listed as component assignments, and listed by release-check P1/P5 as "COMPONENT NOT APPROVED_FOR_DESIGN". With real cores, every catalogue entry would have to be APPROVED_FOR_DESIGN before release. No BOM exists yet (S6), so no fake part reaches a BOM today; the FIXTURE cores are flagged FIXTURE. RC-108 calls this a GAP and cites only G-10 and D.14.3. | V4 p8; H.5, H.7 | Make RC-108 (or a new RC row) a CONFLICT that cites H.5 "Scratch evaluation scope" and H.7, and lists the three consequences (section D pins, release-check findings, BOM exclusion). Put the same consequences on owner card M-02, and in OI-101 add release-check exclusion of role CORE_CANDIDATE next to the BOM exclusion. | — | NEW |
| PR-S3MAG-006 | MINOR | DR-070 item 1; OI-097; `TASK_PACKET.md` risk 1; `RESULT_r1.md` §5, §7 | The statement "2.8.x/1.8.x and 2.9.x/1.9.x are used by test fixtures" is half wrong. No test on any S3 branch publishes `topo.inverters` 2.8.x or topology 1.8.x. The fixtures use 2.9.0/1.9.0 (`test_s2meth_api`), 2.9.5/1.9.5 and 2.9.9/1.9.9 (`test_s2st_api`), a tenant-scoped 2.9.0 under another key (`test_knowledge`), and `topo.dclinks` 1.9.0 (`test_s3comp_api`). OI-097's merge action is also incomplete (see "Integration" below). | `git grep` over `c5e5614`, `03dbfb5`, `002942f`, `ffacf78` | Reword the four places: only 2.9.x/1.9.x are taken by fixtures. In OI-097, name the merged content listed below and say that the merged number must skip 2.9.x (next free: `topo.inverters` 2.11.0 / topology 1.11.0). | — | NEW |
| PR-S3MAG-007 | MINOR | `tests/db/test_s3mag_api.py`, `tests/analysis/methods/test_s3mag_methods.py` | Planted defects in the role table and the topology version survive. Pa: `l_out` given role CORE_CANDIDATE. Pb: CORE_CANDIDATE accepts INDUCTOR and FILM_CAPACITOR. Pd: OUTPUT_INDUCTOR refuses INDUCTOR. Pe: topology 1.10.0 loses an existing binding (DC_LINK_ESR_LOSS). The tests only try an IGBT module at a candidate position and a core at a switch. | V6 | API test: an INDUCTOR part is accepted at `l_out` and refused at `l_core_k`; a FILM_CAPACITOR is refused at both. Package test: every binding, slot and constraint of topology 1.5.0 (`topo.inverters` 2.6.0) is present unchanged in 1.10.0. That test also protects the merged version of OI-097. | — | NEW |
| PR-S3MAG-008 | OBSERVATION | Registers; vocabulary `steinmetz_k` | (a) The G-10 table's P_core values (46.6 W, 63.3 W) carry the worksheet's sampling error (+0.1 %); the exact iGSE gives 46.53 W and 63.20 W. The author handles this correctly in the vector tolerance, but the authority's table and the exact method differ without a register row. (b) The Steinmetz k is stored without a unit (`""`), so its convention (W/m³ with f in Hz and B in T) is not machine-checked. A datasheet k in mW/cm³ or kW/m³ would be read 1000× wrong without notice. | V3 | (a) Add a sentence to RC-106, or a new RC row: "G-10 table P_core values come from the worksheet's sampled integral; exact values 27.92 / 46.53 / 63.20 W". (b) Note the k unit convention in OI-098, or give the vocabulary key a declared unit convention, before real cores (S3-Q2). | — | NEW |
| PR-S3MAG-009 | OBSERVATION | `DECISIONS.md` M-03, M-07 | (a) M-03 is stricter than D.14.3 ("stops at the first core meeting all hard limits"): with CORE-C first and positions 2 and 3 empty, the result is UNKNOWN_INPUT, although the procedure would stop at the first candidate. This is conservative and stated in the card ("a missing one means unknown"), so it is acceptable, but the card should say that it departs from the stopping rule. (b) M-07 reads R_th,sa as TYP, while C-15 (a) of S3-COMP reads thermal resistance (R_th,jc) as MAX. The card should say that this is an exception to C-15, or recommend (b). | V4 p5 | Wording in M-03 and M-07 only. | — | NEW |

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1 Manifests, frozen kernels, SRC + DERIVED vectors, loader refuses wrong vector / hash | MET | V1; V6: every kernel defect fails at package load |
| 2 iGSE closed form vs numerical; iGSE(sine) = Steinmetz | MET | V3 (my own integration, rel 2·10⁻⁵); 69.38 W and 51.08 W re-derived |
| 3 Core search, rejections, order, none feasible → 0 | MET | V3, V4 p1, p3, p9; "none feasible" is silent (003) |
| 4 Fringing flag OOMR, values kept | MET | author API test; V6 Kb, Kg |
| 5 Filter values; f_r = f_out → MODEL_NOT_APPLICABLE | **PARTIAL** | values MET (V3); the resonance case only in the kernel, not through the API (001) |
| 6 Read-through, UNKNOWN_INPUT, MISSING_COMPONENT_DATA, never defaulted | MET | V4 p6; author test; entered values unchecked (004) |
| 7 Older designs undisturbed | MET | V5 (S2-REL, S3-PLAN and S3-COMP revisions written by the older code) |
| 8 API chain in dependency order with worksheet values | MET | V4 p1 |
| 9 Replay; tampered core fact; changed assignment | MET | V4 p7 (four tamper kinds) |
| 10 pytest, ruff, OpenAPI | MET (subset) | V1, V2; full suite not rerun |
| 11 RESULT with checklist, self-check, mutation check | MET | version statements partly wrong (006) |

## Data handling (item 3)

- **FIXTURE only, labelled.** The cores are S3-COMP's FIX-CORE-A/B/C, with values equal to the worksheet catalogue,
  FIXTURE manufacturer and flag; the evidence of a run shows `fixture: true`, DATASHEET provenance and the section D
  hash. No new component data were added.
- **Nothing invented.** The kernels use G-09's α_Cu, the worksheet's ρ_Cu,20 and μ₀, all named in the docstrings. The
  gap-ratio limit (M-05) and the design limits (M-06) are entered values with no default; leaving one out gives
  UNKNOWN_INPUT for exactly the methods that need it (V4 p6). The 0.1 limit appears only in tests, labelled FIXTURE.
- **UNKNOWN propagates** (V4 p6; author test with an empty candidate, a missing Steinmetz fact and an unknown PF).
- **Out of validity.** The fringing flag works. **M-08 judgement:** not checking the Steinmetz frequency, flux and
  temperature domain is an acceptable recorded gap: the data carry no domain, the gap is in each manifest, OI-098 is
  gated before real cores, and the cores are FIXTURE. It is *not* acceptable that physically impossible inputs give OK
  where the platform already has the means to see it: the flux against the entered B_max (002) and the filter at
  resonance (001).

## Model fit (item 4)

M-01 (methods at the inverter stage) is a faithful reading of F.12 ("shared via port AC_OUT"). M-02/M-03 (catalogue as
three positions) is a pragmatic workaround for a framework that reads parts only at positions. It is not a faithful
reading of H: H.5 keeps candidate evaluation out of the design revision. It needs a CONFLICT row (005). It puts no
fake part into a BOM today, because no BOM exists. But it does put candidate parts into section D and release checks,
and would put them into the S6 BOM unless the role is excluded (OI-101).

## Effect on existing behaviour (item 5)

- Older pinned designs: undisturbed (V5), including a section D design written by S3-COMP code.
- S2, S3-PLAN and S3-COMP replays: unchanged (V2, V5; the S2-REL golden hash `d3ee9764…` is reproduced).
- Replay reproduces and tampering is detected for core facts, assignments and pins (V4 p7).
- WP4A role table: the change only adds two roles (OUTPUT_INDUCTOR, CORE_CANDIDATE); the three existing roles are
  unchanged. No other S3 branch edits `assignments.py`, so it merges cleanly. The new roles' accept and refuse
  behaviour is only partly tested (007).

## Integration (item 6, OI-097)

Versions on each branch (blob comparison on `03dbfb5` S3-LOSS, `002942f` S3-THERM, `ffacf78` S3-IMP, `c5e5614` S3-MAG):

| Package | S3-LOSS | S3-THERM | S3-MAG | Test fixtures |
|---|---|---|---|---|
| `topo.inverters` (topology `inv.vsi2l/3w`) | 2.7.0 (1.6.0) | 2.7.0 (1.6.0) and 2.8.0 (1.7.0) | 2.10.0 (1.10.0) | 2.9.0 (1.9.0), 2.9.5 (1.9.5), 2.9.9 (1.9.9); tenant-scoped 2.9.0 under another key |
| `params.*` | `params.core` 1.5.0 (77 definitions) | `params.core` 1.5.0 and 1.6.0 (84, a superset of 1.5.0) | `params.magnetics` 1.0.0 (54, new package) | `params.core` 1.9.9 (S2-ST) |
| `methods.*` | `methods.losses` 1.0.0 | `methods.losses` 1.0.0, 1.1.0; `methods.thermal` 1.0.0 | `methods.magnetics` 1.0.0 | — |

- **No two branches use the same version number for different content.** Shared versions (2.6.0, 2.7.0, `params.core`
  1.4.0 and 1.5.0) have identical blobs on every branch that carries them. **S3-THERM's 2.8.0 does not collide with any
  test fixture**: no test publishes 2.8.x or topology 1.8.x (PR-S3MAG-006).
- **No definition key collides:** `params.magnetics` shares no key with `params.core` 1.4.0, 1.5.0 or 1.6.0, so it can
  stay a separate package. Only the `params.core` line needs one merged version, and 1.6.0 already contains 1.5.0.
- **A merged single `topo.inverters` version** (2.11.0 / topology 1.11.0 is the next free number, since 2.9.x is taken
  by fixtures) must contain, on top of 2.6.0 / topology 1.5.0:
  - from S3-LOSS and S3-THERM: `SWITCHING_LOSS` (`loss.switching_generic ^1.1`); `DEVICE_LOSS_TOTALS`
    (`loss.position_total ^1.1`); `CONDUCTION_LOSS` changed from the capability `loss.conduction` to
    `loss.conduction_generic ^1.1`; `DEVICE_CURRENT_WAVEFORMS` changed from `wave.2l_carrier_based ^2.0` to `^1.0`;
  - from S3-THERM: `JUNCTION_TEMPERATURE` (`thermal.foster_network ^1.0`) and the constraints `thermal.tj_limit_t` and
    `thermal.tj_limit_d`;
  - from S3-MAG: `OUTPUT_FILTER`, `OUTPUT_INDUCTOR_DESIGN`, `OUTPUT_INDUCTOR_CORE_LOSS`, `OUTPUT_INDUCTOR_WINDING_LOSS`;
    object types `pos.inductor` and `pos.core_candidate`; and slots `l_out`, `l_core_1…3` on `inv.vsi2l.stage`;
  - the existing TC-03 constraint and all other 2.6.0 bindings unchanged.

  Note that the `DEVICE_CURRENT_WAVEFORMS` and `CONDUCTION_LOSS` candidates of 2.10.0 differ from 2.7.0/2.8.0. The
  merge must take S3-LOSS's, not S3-MAG's.
- **Textual merge conflicts to expect:** `tests/db/api_support.py` PACKAGES (each branch appends lines), the count in
  `tests/contracts/test_shipped_packages.py` (23 on S3-LOSS and S3-MAG, 27 on S3-THERM; merged 30 before the merged
  version), and the registers.
- **Migration 0016:** S3-LOSS, S3-THERM and S3-IMP carry the old 0016 (blob `e579e66`); S3-MAG carries the fixed one
  (`1f09e8f`, S3-COMP round 2). See the S3-COMP round-3 review, V5.

## Owner cards and register rows (item 7): faithful and narrowest?

| ID | Verdict |
|---|---|
| M-01 | Faithful (F.12). |
| M-02 | Pragmatic but a departure from H.5 and H.7: needs a CONFLICT row and its consequences on the card (005). |
| M-03 | Acceptable, conservative. Stricter than the D.14.3 stopping rule; say so (009). The choice is per operating point (003). |
| M-04 | Built as stated, but the consequence (an unchecked inductor gives OK) is missing; see 002. |
| M-05 | Faithful: an entered limit, never defaulted. The measure l_g/√A_e is the author's reading of "relative to the core cross-section", correctly marked PROPOSED. |
| M-06 | Faithful; ranges missing (004). |
| M-07 | An exception to C-15 (a) for thermal resistance that is not stated (009). |
| M-08 | Acceptable as a recorded gap for the Steinmetz domain; the flux check against B_max is a defect (002). |
| M-09 | Faithful (G-10 example uses R_dc). |
| M-10 | Faithful; note that f_out is DESIGN_WIDE only, so the 50/60 Hz comparison of G-11 and P.6.6 takes two revisions. |
| RC-106 | Correct reading (V3); really an under-specified example. |
| RC-107 | Narrowest stand-in. |
| RC-108 | Under-states the departure (005). |

## Validation-claims check

RESULT_r1 claims 15/15 mutants caught; my 16 kernel mutants agree that the vectors are strong. The claims "AC 5 MET"
(true only at kernel level, 001) and "2.8.x used by test fixtures" (false, 006) are not supported. The full-suite count
was not re-run, as instructed; V1 and V2 pass.

## Items the reviewer could not verify

- The full suite (2,697 + 267) on this tree; only the files in V1 and V2.
- Behaviour after the S3 merge (no merged topology exists); item 6 is from package and test contents.
- Concurrency of runs and freezes with the new positions (code reading only).

## Decisions the reviewer believes need the owner

- **M-02 / RC-108:** accept candidate-core positions in the design structure, with the H.5 conflict, section D pins and
  release-check findings recorded, or wait for S3-SEL.
- **M-08 narrowed:** is a flux check against the entered B_max (002) the right stand-in until B_sat and the Steinmetz
  domain are in the data?
- **PR-S3MAG-001 tolerance:** the numerical tolerance for "at resonance" is a numerical-policy value; the owner should
  see it.
- M-01…M-10 otherwise as listed in `DECISIONS.md` (all PROPOSED).
