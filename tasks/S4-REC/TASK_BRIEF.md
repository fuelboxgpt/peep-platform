# S4-REC — six-pulse diode bridge rectifier stage (DR-080)

Stage S4, task after S4-NPCW in `tasks/S4-entry/S4_PLAN.md` §3. Depends on S4-NPCW (merged, PR #53). Reserved IDs:
DR-080, OI-172…176, RC-172…176; no migration.

## Goal

A passive three-phase diode bridge as a design stage, with the G-02 DC output voltage computed on the stage and a
HARD rule that the DC output is at least the required minimum DC voltage. The active front end is a method only.

## Scope (pre-build card Q1–Q7, all (a), owner 2026-12-14 03:28 IST)

1. Topology `rec.b6/diode` 1.0.0 only, in the new package `topo.rectifiers` 1.0.0 with its own `cell.diode_leg`.
2. `rec.afe_boost` 1.0.0 as a method only, not bound to any topology.
3. `rec.six_pulse_diode` and `rec.six_pulse_with_overlap` 1.1.0 on the rectifier stage, reusing the frozen kernels;
   1.0.0 stays for the S3 placement.
4. `sys.product_root` 1.0.0 unchanged; the rectifier's AC terminals are not required.
5. One HARD rule `rec.tc01_dc_out`: V_d at DC_OUT ≥ v_dc_lo at DC_OUT, each context.
6. No diode losses or thermal.
7. Build and review in this chat one after the other (review not independent); full suite in CI only. Also move the
   test-only FIXTURE `params.core` 1.9.x copies above the new 1.10.0.

## Files

- `tools/packages/build_s4rec_packages.py` → `params.core@1.10.0`, `methods.rectifier@1.1.0`, `topo.rectifiers@1.0.0`
- `tests/contracts/test_s4rec_packages.py`, `tests/db/test_s4rec_api.py`
- `tests/db/api_support.py` (PACKAGES), `tests/contracts/test_shipped_packages.py` (count 47)
- FIXTURE version bumps in `tests/db/test_s3env_api.py`, `test_s3imp_api.py`, `test_s3st_api.py`, `test_s4lout_api.py`,
  `test_s2st_api.py`
- No file under `src/`, `migrations/` or `contracts/` (guard test on commits with subject `S4-REC:`).
