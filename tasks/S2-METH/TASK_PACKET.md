# S2-METH — First method package: `dc.min_voltage_2l` (task packet, rev 0.2.1)

| Field | Value |
|---|---|
| Stage | S2 |
| Origin | S2 plan rev 0.2 §2 row 5 (`tasks/S2-entry/S2_PLAN_AND_PACKET.md`): "`dc.min_voltage_2l` (G-04) with resolution and lockfile section C; TC-05 with all five result states"; DR-015 deferred to this task's start (owner, 2026-12-06) |
| Needs | S2-EVAL (merged, PR #27) |
| Author / review | Claude; independent Claude review; Codex at the S2 stage review |
| Status | APPROVED (owner, 2026-12-08, `DECISIONS.md`; DR-055) |

## 1. What it delivers (plain words)

PEEP's first real engineering calculation, run the way every later one will run. The method `dc.min_voltage_2l`
answers "what is the lowest DC-link voltage that can still make the required AC output?" (G-04:
V_dc,min = 2√2 · V_LL,req / (√3 · m_max), m_max 1 for SPWM, 2/√3 for SVPWM / SPWM with 3rd harmonic). Around it:

- a **method package** format (the D.3.1 manifest), so methods are versioned, typed knowledge like topologies;
- **method resolution**: for each analysis the design asks for, PEEP records which method answers it and why
  (FIXED_BY_TOPOLOGY / AUTO_SINGLE_CANDIDATE / ENGINEER_SELECTED, D.11.1), and pins it in **lockfile section C**;
- the **TC-05 rule** (DC link sufficient for linear modulation) checked with the S2-EVAL engine in all five result
  states, and cross-checked against the method's own answer.

Running it as a stored CalculationRun with evidence is the next task (S2-RUN).

## 2. Sources

Part G G-04 (equations, errors, vectors TV-G04-001/-002/-N1, fidelity L1); Part D D.3 (manifest), D.5 (K3), D.11.1
(resolution), D.11.3 (status propagation); M_data `wp5.method_version`, `wp5.method_resolution`,
`wp2.lockfile_method_pin`; `contracts/schemas/domain/lockfile.schema.json` section C; GC-01 / D-2 (empty C valid when
the plan is empty; RELEASE needs a complete plan); F_topology TC-05 and RC-031 (exact k_mod); worksheets
`peep_methods.vdc_min_2l` (golden vectors, CLAUDE.md).

## 3. Scope

| # | Item | What is built |
|---|---|---|
| 1 | Fidelity levels (DR-015) | L0 requirement check … L6 hardware (B_concepts; Part D) as an enum in contracts; every method manifest and every method output carries one |
| 2 | Method package format | `contracts/schemas/domain/method_package.schema.json`: D.3.1 subset needed now (method key, version, status, kind, fidelity, applies_to, typed inputs/outputs with binding, applicability AST, assumptions, validity domain, numerical policy, test vectors, implementation = in-repo Python module + source SHA-256). Loader publishes `package_type METHOD` like the other packages (lockfile A) |
| 3 | Method `dc.min_voltage_2l@1.0.0` | Package `methods.modulation@1.0.0` (shipped, FIXTURE-flagged like all shipped packages). Kernel `peep.analysis.methods.modulation`: vectorised over contexts; UNKNOWN input → UNKNOWN_INPUT (never defaulted); unsupported modulation → MODEL_NOT_APPLICABLE (TV-G04-N1); V_LL ≤ 0 or headroom < 0 → PARAM_RANGE_VIOLATION; fidelity L1; golden vectors TV-G04-001/-002/-N1 from `worksheets/` |
| 4 | Knowledge additions (Q-2) | `topo.inverters@2.4.0`: inverter topology gains the analysis binding `DC_LINK_MIN_VOLTAGE` → `dc.min_voltage_2l ^1.0` and the TC-05 rule; `params.core@1.1.0`: TC-05 inputs (V_LL,req at the AC port, headroom, V_dc,lo at the DC port; existing keys reused: `port.ac_3ph.v_ll_rms`, `inv.vsi2l.stage.modulation`) |
| 5 | Resolution + analysis plan (Q-3) | Migration 0010: `wp5.method_version`, `wp5.method_resolution`, `wp5.analysis_request` (the plan) and `wp2.lockfile_method_pin`; resolver per D.11.1; resolutions only in DRAFT (edit check N-115 applies); lockfile section C = the pins of the plan; WORKING freeze accepts an empty plan (GC-01), a plan with an unresolved binding fails freeze with METHOD_BINDING_UNRESOLVED |
| 6 | API (Q-4) | `GET /methods` (catalogue); `GET/PUT /revisions/{id}/analyses` (the plan, each analysis with its resolution); `POST /revisions/{id}/analyses:resolve` (stage path and analysis in the body, since an analysis key alone is not unique across stages); lockfile view shows section C (existing UI shows it with no UI change). Rev 0.2.1: the separate `method-resolutions` list is folded into `GET …/analyses` (S2M-N-08) |
| 7 | TC-05 | All five states (PASS, FAIL, UNKNOWN, ERROR, NOT_APPLICABLE); cross-check: TC-05 PASS ⇔ min V_dc,lo ≥ V_dc,min(method) on the same inputs, the method's V_dc,min already including the headroom (rev 0.2.1 correction: rev 0.1 multiplied by (1 + headroom) a second time) |

**Not in scope:** CalculationRun, run storage and evidence (S2-RUN); requirement allocations — V_LL,req is a design
parameter here and becomes an allocated requirement in S2-RUN; `dc.min_voltage_3l`, `mod.index`; method signing
(wheel hashes); new UI screens (UI-02); RELEASE freeze rules (S2-REL).

## 4. Acceptance

1. TV-G04-001 (677.69 V SPWM), -002 (586.89 V SVPWM), -N1 (MODEL_NOT_APPLICABLE) through the shipped package and the
   kernel, within the worksheet tolerance (0.01 V); the worksheets stay green.
2. Manifest schema with valid/invalid examples; the shipped package validates; its dimensional signature is checked at
   load (V_dc,min [V] from V_LL [V], headroom [1]).
3. Resolution: FIXED_BY_TOPOLOGY for the inverter; AUTO_SINGLE_CANDIDATE and ENGINEER_SELECTED / METHOD_BINDING_UNRESOLVED
   covered with test packages (FIXTURE); resolution refused outside DRAFT; lockfile section C validates against the
   schema and its hash changes when a pin changes; WORKING freeze with an empty plan still passes (S1 tests unchanged).
4. TC-05 in all five states; method/rule cross-check on the TC-05 corpus vectors.
5. RLS: WP5 owns its tables; other modules use its port (CLAUDE.md); module-role tests.
6. `pytest -q` (with DB), ruff, CI, the Docker stack test green; independent review until ACCEPT.

Estimated effort: about 2–3 days including review.

## 5. Risks

- The knowledge additions (item 4) are engineering content; the formula and k_mod values are from G-04 / RC-031 (SRC),
  but the packages ship FIXTURE-flagged like the existing ones, and no manufacturer data is involved.
- Topology and parameter package version bumps re-run the package publication; existing designs keep their pinned
  2.3.0 / 1.0.0 (lockfile A) and are unaffected unless re-instantiated.

## 6. Owner questions

See the question card of the chat; answers are recorded in `DECISIONS.md`.
