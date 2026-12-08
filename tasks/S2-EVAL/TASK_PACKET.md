# S2-EVAL — Production constraint evaluator (task packet, rev 0.2)

| Field | Value |
|---|---|
| Stage | S2 |
| Origin | S2 plan rev 0.2 §2 row 4 (`tasks/S2-entry/S2_PLAN_AND_PACKET.md`); DR-050 (owner 2026-12-07: PEEP's own evaluator, starting from `spikes/gd01/engine_a` + `spikes/gd01/common`); owner answers of 2026-12-07 in `tasks/GD-01/DECISIONS.md` (decisions 3 and 4) |
| Needs | GD (passed), S2 start (done), UI-01 (merged) |
| Author / review | Claude; independent Claude review; Codex at the S2 stage review |
| Status | APPROVED (owner, 2026-12-08, `DECISIONS.md`; DR-053) |

## 1. What it delivers (plain words)

The calculation engine that checks design rules. A rule such as "the switch's voltage rating, derated, must be above the DC
bus voltage plus overshoot" is stored as a neutral expression tree (OD-01a). The evaluator reads that tree, takes the
parameter values of a design (with their units and UNKNOWN states), and answers **PASS / FAIL / UNKNOWN / ERROR / NOT_APPLICABLE /
REJECTED** with the margin, the governing operating point and a trace. S2-METH (the first method, `dc.min_voltage_2l`)
and S2-RUN (calculation runs) build on it.

## 2. Scope

| Item | Source | What is built |
|---|---|---|
| Production evaluator | DR-050 | `src/peep/analysis/evaluator/` from the A spike and its shared type-check, behind the I-6 port (`analysis/ports.py`); `evaluator_v0` kept only as long as S1 code needs it, then removed |
| Role-union scope selector | Owner 2026-12-07, decision 3 | Rule scope may name several roles ("switches or clamps"); TC-04 vectors extended to clamps; AST schema `contracts/` change |
| Evaluation conventions | GD01-N-01…N-14 (owner Q-1 below) | Become the evaluator's written contract and tests |
| Governing context | RC-072 (owner Q-3) | Field in the I-6 result |
| Error codes | G-5, GD01-N-08, RC-070 (owner Q-2) | Division by zero / undefined role / barrier inconsistency; unknown-function code |
| Margins | G-3, GD01-N-05, GD01-N-14 (owner Q-4) | Margin definition for absolute, relative and set comparisons |
| Safety proof | CP §2.4; DR-050 consequences | GD-01 fuzz (10,000 ASTs), limits (depth 32, 2,000 nodes, CPU budget) and audit-hook (no file/network) tests kept as regression tests |
| Speed | DR-050 (target, not a gate) | Binding conversion once per run, compiled closures; measured and reported against 100,000 checks/s |
| Lockfile section E | DR-050 | Pins the evaluator version |

**Not in scope:** the method package and resolution (S2-METH), runs and evidence (S2-RUN), any UI (the evaluator has no
screen of its own; rule results appear in the UI with S2-METH/S2-RUN, UI-02), DR-015 fidelity levels (before S2-METH).

## 3. Acceptance

1. The full GD-01 corpus (245 cases incl. the 94 CP §2.6 vectors) passes through the production evaluator; the K3 truth
   table fixture matches 100 %; results are identical on every run.
2. Fuzz 10,000 ASTs: no exception escapes; no file or network access (audit hook); limits enforced with their codes.
3. TC-01…TC-05 pass, TC-04 also on clamps via the role-union selector.
4. The I-6 contract change (governing context) is in `contracts/` and `ports.py` with a test; error codes in
   `contracts/errors/error_codes.json`; every NEW item listed with its owner decision.
5. Speed measured on the 13 GD-01 expressions and reported (median checks/s); not a pass/fail gate.
6. `pytest -q` (with DB), ruff, CI green; independent review until ACCEPT.

Estimated effort: about 1.5–2 days including review.

## 4. Proposed conventions GD01-N-01…N-14 (for Q-1)

| Item | Proposal, plain words |
|---|---|
| N-01 | How parameter values are looked up: `<parameter>@<element>`; inside "for each object" the current object's path is used |
| N-02 | Value kinds the engine accepts: number, yes/no, choice, list of choices, quantity with unit, interval, UNKNOWN, status |
| N-03 | Meaning of the structure functions (objects in a stage, children, port, net, assigned type, barrier crossing) |
| N-04 | "Largest/smallest over" works over the operating envelope or over a set; "exists" = the set is not empty |
| N-05 | Margin for ≥: left − right; for ≤: right − left; in the rule's declared unit; none for set comparisons (see Q-4) |
| N-06 | A rule that fails the type check is REJECTED before anything is evaluated |
| N-07 | Governing operating point reported (field per Q-3) |
| N-08 | Error codes where the sources name none (per Q-2); upstream states keep their own code |
| N-09 | Largest/smallest/count over an empty set → ERROR (nothing to decide over) |
| N-10 | Modulation factor for SPWM with 3rd harmonic = 1/√2, grouped with SVPWM as WP4A §11.4 does |
| N-11 | Test tolerances per unit (V, A 1e-9; s 1e-15; Hz 1e-6; dimensionless 1e-12) |
| N-12 | Time budget checked every 256 steps; limits depth 32 and 2,000 nodes |
| N-13 | `OUT_OF_MODEL_RANGE` accepted as a result code (it is a status name not yet in the catalogue; added to the catalogue) |
| N-14 | TC-03/TC-04 written back in the WP4A form `v_block_rated · k_v ≥ stress + overshoot`, so the margin is in device volts as WP4A means it (see Q-4) |

## 5. Owner questions

See the question card of the chat; answers are recorded in `DECISIONS.md`.
