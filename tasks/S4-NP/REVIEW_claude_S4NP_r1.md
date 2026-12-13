# S4-NP — review, round 1

**Not independent.** As for S4-TOPO (answer 4a of 2026-12-13): the builder and the reviewer are the same Claude in the
same chat, one after the other. Read this as a careful second pass, not as the DR-074 independent review.

Checked: the three package files, the three kernels, the worksheet, the builder, all new and changed tests, the
records. Method: re-derive the TC-04 and TC-08 numbers by hand, compare the kernel with the numeric worksheet at nine
points, and read each changed older test.

**Verdict: ACCEPT_WITH_OBSERVATIONS**

| ID | Severity | Finding | Action |
|---|---|---|---|
| PR-S4NP-001 | Observation | An allocated NP requirement also sets ΔV_np,max for TC-04 (S4NP-N-05); the first draft of the test expected TC-04 to keep the entered value | test rewritten to the platform rule; asked on the card |
| PR-S4NP-002 | Observation | Runs on the NPC design list MISSING_COMPONENT_DATA findings for loss and thermal facts the FIXTURE parts lack; they do not change the assessment | none (S4-NPCW adds the 3L loss methods) |
| PR-S4NP-003 | Observation | `np.balance_3l` covers SPWM with phase disposition only; other modulations return MODEL_NOT_APPLICABLE, so TC-08 is not evaluated for them | by design (Q6 a) |
| PR-S4NP-004 | Observation | The full suite was not run locally (owner instruction); CI must pass before merge | CI on the PR |
