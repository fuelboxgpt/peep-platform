# S2-EVAL — owner decisions

Asked by question card, 2026-12-08 (IST). Answers are the owner's own; every option chosen was the recommended one.

| # | Question | Answer | Recorded as |
|---|---|---|---|
| Q-1 | Approve the S2-EVAL plan (TASK_PACKET rev 0.1) and the evaluation conventions GD01-N-01…N-14 as written in §4 | **Approve all** | DR-053 item 1; status of GD01-N-01…N-14: APPROVED |
| Q-2 | Error codes: new `EXPR_ARITHMETIC_ERROR` for division by zero, count over an undefined role and inconsistent barrier path; keep the catalogue's `EXPR_UNKNOWN_FUNCTION` and record the architecture text's `EXPR_UNKNOWN_OPERATOR` as a text difference (RC-070) | **New code + catalogue name** | DR-053 item 2; `contracts/errors/error_codes.json` |
| Q-3 | Add a `governing_context` field to the I-6 evaluation result (RC-072, contract change) | **Add the field** | DR-053 item 3; `contracts/`, `analysis/ports.py` |
| Q-4 | Margins: ≥ → left − right, ≤ → right − left in the rule's unit; relative margin = margin ÷ right side when the right side is not zero; no margin for set rules; TC-03/TC-04 in the WP4A form `v_block_rated · k_v ≥ stress + overshoot` (GD01-N-14) | **Approve** | DR-053 item 4 |

Already decided before this task (2026-12-07, `tasks/GD-01/DECISIONS.md`): engine A (DR-050); role-union scope selector with
TC-04 also on clamps; speed toward 100,000 checks/s as a target, not a gate.

## Second card — NEW items S2E-N-01…11 (2026-12-08, after review r3 ACCEPT)

| # | Question | Answer | Recorded as |
|---|---|---|---|
| Q-5 | S2E-N-04: in the WP4A form k_v = 0 gives FAIL (was ERROR via division by zero); margins in device volts (TC-03-V1 40 V → 20 V, TC-04-V1 200 V → 100 V); an impossible k_v is caught by the parameter range check | **Accept FAIL** | DR-054 item 1; OI-063 (k_v range check) |
| Q-6 | S2E-N-01: governing context = first envelope aggregation outside every lambda; none inside per-object/per-context lambdas (trace and `check_scope` carry them); known limit for non-deciding logic branches, branch tracking with S2-RUN evidence | **Accept, branch later** | DR-054 item 2; OI-064 |
| Q-7 | S2E-N-11: `EVALUATOR_VERSION` 1.0.0 now; lockfile section E built with OD-06 | **Version now, E with OD-06** | DR-054 item 3; RC-008 unchanged |
| Q-8 | S2E-N-02, -03, -05…-10 as proposed in RESULT_r1 §4 / RESULT_r2 §2 (with RESULT_r3 card texts) | **Approve all** | DR-054 item 4 |
