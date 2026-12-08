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
