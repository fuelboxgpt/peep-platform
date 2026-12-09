# S3-PLAN + S3-METH-A — task packet (several methods in dependency order; first scalar method packages)

| Field | Value |
|---|---|
| Task | S3-PLAN: a run executes every resolved method in dependency order. S3-METH-A: the scalar method packages without device data (G-01, G-02, G-03, G-04 `mod.index`, G-12) |
| Packet status | Revision 0.2 **PROPOSED** (Claude, 2026-12-09). Not approved. Refined from `tasks/S3-entry/S3_PLAN_AND_PACKET.md` §5 (revision 0.1). The owner asked on 9 Dec for all questions at once and for work to continue: every open choice is built to the recommended option and listed in `DECISIONS.md` |
| Branch | `task/S3-PLAN`, stacked on `task/S3-entry` (7eb14de), which is stacked on `task/S2-ST` |
| Author / reviewer / approver | Claude / independent Claude agent (DR-061) / Owner |
| Sources | Rev 3.0 D_methods_framework D.3 (manifest), D.11.2 (planning), D.11.3 (execution, status propagation); G_methods G-01, G-02, G-03, G-04, G-12; S_roadmap S.3 "S3"; worksheets (TV-G01…G04, results G03, G12); DR-054 item 2 (OI-064); DR-055, DR-056 (method packages; OI-066); DR-058 item 1 (Q-12); DR-062 (runtime pins, replay); `tasks/S2/RESULT_r1.md` (plan hash, `params.core` 1.2.0) |

## 0. Review contract

Outcomes, severities and closure values as in the EWO design §8.3 (`tasks/README.md`). Findings of the independent
review are numbered `PR-S3PLAN-nnn`; author self-findings `CL-S3PLAN-nnn`.

## 1. Scope

| In | Out |
|---|---|
| Planner: the method graph of a revision from its resolved analyses (lockfile C). An input whose definition is produced by another resolved method on the same bindable is an edge. Order by Tarjan + topological sort; ties by binding key | Solver groups (S3-THERM): every cycle is refused with `DEPENDENCY_CYCLE` naming its members; the planner keeps a seam for declared groups |
| The order is recorded in the plan document and the plan hash. The plan document is versioned, so revisions frozen before this task still replay (DR-062) | Capability-based candidate matching |
| Status propagation per D.11.3: UNKNOWN_INPUT; an upstream error or NOT_CONVERGED gives an error; OUT_OF_MODEL_RANGE keeps the value and is passed on as a warning (OI-066) | Component data (S3-COMP) |
| Deciding-branch record for the governing context (OI-064) | UI screens (UI-02 shows what the API returns) |
| Method packages, each with a manifest per D.3, a frozen standard-library kernel, vectors from `worksheets/` (SRC) and DERIVED negative vectors: G-01 `ac.three_phase_current`, `ac.three_phase_power`; G-04 `mod.index`; G-03 `dc.holdup`, `ripple.dc_current_2l`, `cap.esr_loss`, `dc.precharge`; G-02 `rec.six_pulse_diode`, `rec.six_pulse_with_overlap` (gives `port.dc_bus.v_dc`, Q-12); G-12 `eff.stage`, `eff.chain` | G-05, G-06, 3-level methods; `rec.afe_boost`, `eff.weighted`, `dc.min_voltage_3l` |
| New parameter definitions in a new `params.core` version; analysis bindings in new `topo.inverters` / `topo.dclinks` versions; revisions pinned to the old versions are not disturbed | Value transfer between stages along port bindings (OI-076) |

The nine draft kernels of `tasks/S3-entry/draft_kernels/` (G-01…G-04) are packaged unchanged; the two G-12 kernels are
new in this task.

## 2. Acceptance criteria

1. A run of the reference design with `ac.three_phase_current` → `mod.index` → `ripple.dc_current_2l` →
   `cap.esr_loss` resolved executes in dependency order whatever the binding-key order is (test with keys that sort
   against the dependency).
2. An undeclared cycle between two FIXTURE methods is refused with `DEPENDENCY_CYCLE`; no output is written.
3. Every worksheet vector TV-G01-001…005, -N1…N3, TV-G02-001…004, TV-G03-001…004, TV-G04 (`mod.index` 0.9036)
   passes through the kernel, through package load and through an API run.
4. The chained example equals the worksheet: 100 kW, 415 V, PF 0.95 → 146.44 A; V_dc 750 V → m 0.9036;
   I_C,rms 82.75 A; FIXTURE ESR 15 mΩ → 102.7 W.
5. UNKNOWN PF gives UNKNOWN_INPUT down the whole chain (never defaulted to 1.0, G-01 item 10); `m > 1` gives
   MODEL_NOT_APPLICABLE for the ripple closed form (G-03 item 10).
6. Replay of a frozen revision with the chain gives identical output hashes; the S2-ST integrity checks cover the new
   rows.
7. `PEEP_REQUIRE_DB=1 pytest -q` and ruff pass; the OpenAPI file equals the served schema.
8. RESULT report with the requirement checklist and the 5-point self-check; independent review until ACCEPT.

## 3. Risks

- The plan hash changes format: frozen revisions must still replay. Mitigation: the plan document is versioned and a
  run is replayed in its stored format; the planner version is a runtime pin (section E, DR-062).
- New `params.core` / topology package versions must not disturb revisions pinned to the old ones. Mitigation: no
  existing definition is changed; tested with a revision frozen before the new packages are published.
- No manufacturer data may be invented: every numeric input of the vectors that is not from the worksheets is labelled
  FIXTURE or DERIVED; ESR, source inductance and efficiencies are entered values.

## 4. Revision history

| Rev | Date | Change |
|---|---|---|
| 0.1 | 2026-12-09 | `tasks/S3-entry/S3_PLAN_AND_PACKET.md` §5 |
| 0.2 | 2026-12-09 | Own file; scope rows on plan versioning, the seam for solver groups and what is out (AFE, weighted efficiency, value transfer between stages); risks with mitigations. Acceptance criteria unchanged |
