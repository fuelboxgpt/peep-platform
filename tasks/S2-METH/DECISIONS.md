# S2-METH — owner decisions

Asked by question card, 2026-12-08 (IST). Answers are the owner's own; every option chosen was the recommended one.

| # | Question | Answer | Recorded as |
|---|---|---|---|
| Q-1 | Approve the S2-METH plan (TASK_PACKET rev 0.1) and the fidelity levels L0–L6 (DR-015: L0 requirement check, L1 analytical, L2 averaged, L3 component-level, L4 dynamic, L5 switching simulation, L6 hardware/measured; every method and result carries one) | **Approve both** | DR-015 APPROVED; DR-055 item 1 |
| Q-2 | Ship `methods.modulation@1.0.0`, `topo.inverters@2.4.0` (binding DC_LINK_MIN_VOLTAGE + TC-05) and `params.core@1.1.0` (TC-05 inputs), FIXTURE-flagged; method status DRAFT until the owner publishes | **Ship all three** | DR-055 item 2 |
| Q-3 | The analysis plan is the engineer's explicit list of analyses per design revision; an empty list gives an empty lockfile section C (GC-01) | **Engineer picks** | DR-055 item 3 |
| Q-4 | API only in S2-METH; screens for analyses and resolutions in UI-02 | **API now, screens in UI-02** | DR-055 item 4 |

## Second card — NEW items S2M-N-01…19 (2026-12-08, after review r3 ACCEPT)

| # | Question (grouped) | Answer | Recorded as |
|---|---|---|---|
| Q-5 | Method code and versions: S2M-N-13 (one package per method version), -14 (frozen stdlib-only kernel file per method version, fingerprint checked at load, freeze and run), -16 (publishing = new package version after the owner's decision), -19 (differing TENANT/SYSTEM copies withheld) | **Approve** | DR-056 item 1 |
| Q-6 | Resolution and pinning: S2M-N-01 (three D.11.1 modes in section C), -02 (section C entry: stage::analysis, method@version, fingerprint), -04 (highest version in range; range syntax), -05 (DRAFT methods for WORKING; RELEASE needs PUBLISHED), -07 (P1 fails on unresolved analysis or C mismatch), -09 (engineer selection recorded with the user), -12 (AI may not change the plan; applicability evaluated by the planner; capability candidates match nothing yet), -18 (section A keeps a removed analysis' package) | **Approve** | DR-056 item 2 |
| Q-7 | Rule and data: S2M-N-03 (TC-05 without applicability; NOT_APPLICABLE via corpus copy), -10 (four FIXTURE definitions, binds, headroom in kernel), -11 (codes UNKNOWN_INPUT, INVALID_INPUT), -15 (port names checked when S2-RUN gathers inputs), -17 (OUT_OF_MODEL_RANGE value kept from S2-RUN on) | **Approve** | DR-056 item 3; OI-065, OI-066 |
| Q-8 | API and hashes: S2M-N-06 (plan in the content hash only when not empty), -08 (four routes) | **Approve** | DR-056 item 4 |
