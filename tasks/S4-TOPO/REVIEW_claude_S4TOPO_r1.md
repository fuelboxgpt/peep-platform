# S4-TOPO — review, round 1

**Not independent.** Owner answer 4a (2026-12-13): the builder and the reviewer are the same Claude in the same chat,
one after the other. Read this as a careful second pass, not as the DR-074 independent review.

Checked: the four package files against F.14 and the brief; the builder; the one core line; both test files; the
records. Method: read every file of the change set, re-derive the F.14 counts by hand, mutate the core line.

**Verdict: ACCEPT_WITH_OBSERVATIONS**

| ID | Severity | Finding | Action |
|---|---|---|---|
| PR-S4TOPO-001 | Observation | The clamp-assignment path had no test in the first draft of `test_s4topo_api.py`; a test was added and fails with the CLAMP_PATH line removed | fixed in round 1 |
| PR-S4TOPO-002 | Observation | The KB-3 rail check (`len(nets[n]) >= 5`) is loose; the per-leg assertions above it carry the real check | none |
| PR-S4TOPO-003 | Observation | A two-level inverter on DC_2W of the split link leaves the NP rail with only the capacitor terminals; no finding flags it. Electrically fine (NP is the capacitor midpoint), but OI-158 should consider it | recorded under OI-158 |
| PR-S4TOPO-004 | Observation | The full suite was not run locally (owner instruction); CI must pass before merge | CI on the PR |
