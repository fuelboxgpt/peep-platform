# S4-DCDC review r1 — NOT INDEPENDENT (owner answer Q8 a: build and review in the same chat)

Verdict: **ACCEPT_WITH_OBSERVATIONS**

- NFR-010 / KB-8: the `S4-DCDC:` commit adds two files under `src/`, both new kernels; nothing under `migrations/` or
  `contracts/` (guard test).
- KB-1: `params.core` 1.13.0 only adds; every published file keeps its bytes.
- KB-5 / AC-7: kernels use the standard library only, hashes pinned; errors are catalogue codes.
- FIXTURE labelling: the buck method, its definitions' sources, the manifest label and DR-083 all say FIXTURE and
  "not Rev 3.0" (contract test).
- Figures: TV-G06-001 checked against the worksheet function on all six outputs; buck BU-02 worked by hand; buck
  volt-second balance checked in a test.
- Planted defects, each failing `tests/contracts/test_s4dcdc_packages.py`: (1) the RMS term /12 → /8 in the boost;
  (2) the buck CCM limit r ≥ 2 → r > 2; (3) the boost refusal V_out ≤ V_in → V_out < V_in. Each is caught first by
  the pinned kernel hash; the vector and refusal tests cover the same behaviour.

Observations: S4DCDC-N-01…05 in `DECISIONS.md`.
