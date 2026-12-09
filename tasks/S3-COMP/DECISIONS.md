# S3-COMP — decisions for the owner

**Status of every row: PROPOSED — built to the recommended option, pending owner answer.** Nothing here is approved.
Design record: `docs/adr/DR-066.md`. Register rows: DR-066, RC-093, RC-094, RC-095, OI-070 (now BUILT, PROPOSED),
OI-076, OI-077, OI-078, OI-079, OD-08 (status note).

Plain names: a *component revision* is one datasheet edition of one part; a *fact* is one number from the datasheet
(for example "rated blocking voltage 1200 V"); an *assignment* says "this part sits at this position of the design";
*lockfile section D* is the list of assigned parts with a fingerprint of their data; *read-through* means a calculation
reads the number from the assigned part instead of a value someone typed in.

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| C-01 | **Real devices (S3-Q2).** | (a) FIXTURE devices only now; (b) you upload datasheets now | **(a) built**: seven FIXTURE devices from the worksheet models, fictitious maker "FIXTURE-MFR", part numbers starting "FIX-"; never approvable for design | (b): you upload PDFs; I enter values with page numbers; you verify each | |
| C-02 | **How are datasheet values entered (S3-Q5)?** | (a) by a person through the API, then reviewed; (b) AI extraction now | **(a) built**: every entered value starts as "review required"; only a person can mark it "verified from datasheet"; the value must name its datasheet page | (b): the AI extraction and its double-check come with S9 (OI-077) | |
| C-03 | **What section D of the lockfile holds** (RC-093). The contract says "path + package version", the data chapter says "datasheet hash" | (a) path, part reference `maker:MPN#revision`, number of parallel parts, fingerprint of all the part's data; (b) as the contract text | **(a) built**; the contract file was changed and the difference recorded | (b): the fingerprint would cover the PDF only, not the entered numbers | |
| C-04 | **Status steps of a datasheet value** (RC-095) | (a) "review required" → "verified from datasheet" (a person) → "characterised" (with lab evidence); the whole part is "approved for design" when all its values are verified; reviews only after the part's data is locked; (b) other steps | **(a) built**. "Unparsed" and "extracted" belong to automatic extraction, not built. FIXTURE parts can never be approved | (b): different transitions in one table | |
| C-05 | **Curves** (RC-094). The text says files (Parquet) and three interpolation kinds | (a) curves stored as rows in the database, straight-line interpolation in x or in log x, no extrapolation unless the curve declares it; (b) files and spline interpolation | **(a) built**; a point outside the curve gives "out of model range" and no number | (b): an artefact store and a spline method | |
| C-06 | **Parallel devices (OD-08, S3-Q3).** | (a) a count on the assignment ("3 × this part"), current shared equally; (b) one object per device | **(a) built**: a value can say how parallel parts combine — capacitance and current rating add up, resistance (ESR) divides, a voltage rating stays per part | (b): per-device objects; uneven sharing possible; many more objects | |
| C-07 | **Which part may sit at which position** (OI-078) | (a) a fixed table: switch positions take IGBT/MOSFET types, diode positions take diodes, the capacitor bank takes capacitors; (b) a topology rule (TC-07) | **(a) built** as a code table | (b): moves into the topology package with TC-07 | |
| C-08 | **A position with no part, or a part without the needed value** | (a) no part → "unknown" (as the text's own example for TC-03); a part without the value → "missing component data"; never a default; (b) both "unknown" | **(a) built** | (b): the run would not say that the part's data is incomplete | |
| C-09 | **How a calculation reaches a position's part data** (OI-074, OI-076) | (a) a method input may bind `child:cap_bank` (a position below the stage, D.3.2); (b) only the stage and its ports | **(a) built**; a wrong child name is not refused yet, the input is then "unknown" with a finding (OI-076) | (b): component data only reachable by rules | |
| C-10 | **Does the run's plan list section D?** The previous task suggested a plan format 3 | (a) no: every read-through value carries the part reference and fingerprint in the run's input record, which already decides "current or stale" and replay; plan stays format 2; (b) plan format 3 | **(a) built**: no change to plan versions; older runs replay as before | (b): a plan format 3 and its replay branch | |
| C-11 | **TC-03 on each switch (P-16, OI-070)** | (a) the topology's rule is placed once per switch position (six results, each with its own margin); (b) one rule over all switches (one result) | **(a) built**: `topo.inverters` 2.6.0 with TC-03; placing it is an explicit step (`POST /revisions/{id}/rule-instances`) | (b): one result; a failing switch is visible only in the trace | |
| C-12 | **TC-03 inputs** | (a) entered: highest DC voltage at the DC input, derating factor k_v (0 < k_v ≤ 1) and overshoot voltage at the stage; the rated voltage is read from the part; (b) a derating rule package (`rules.derating`) | **(a) built** in `params.core` 1.4.0 (closes the range part of OI-063 for k_v) | (b): k_v comes from a published derating rule with its source | |
| C-13 | **Edit check on library data** | (a) every change of a part revision raises its version; a request may send `If-Match: "comp-<n>"`; (b) no check | **(a) built** | (b): last write wins | |
| C-14 | **Database migration number** (OI-079) | 0016 now, after 0014; 0015 is reserved for the parallel S3-PLAN fix | **0016**; when 0015 merges, one line (`down_revision`) changes | — | |

## Not decided here

S3-Q1 (calibration product), S3-Q4 (DR-014, DR-033), S3-Q6, S3-Q7 are unchanged by this task.
