# Review — S1 (stage review: S0 + S1 incl. S1-R) — deliverables — round 1

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex, GPT-6, 2026-12-06 |
| Reviewed branch / commit | main / 57433078860dd01ee747521f873108d3e6295fa5 (requested short hash 5743307; local checkout unavailable, remote main verified) |
| Inputs read | CLAUDE.md; tasks/README.md; tasks/templates/REVIEW_TEMPLATE.md; docs/decisions/DCP-001_S1_Decision_Closure_Pack.md; docs/architecture/src/S_roadmap.md, E_parameters.md, F_topology.md, M_data.md, N_contracts.md, T_governance.md, V_tenancy_deployment.md; docs/architecture/registers/register_data.py; docs/adr/DR-002, DR-010, DR-011, DR-016, DR-017, DR-018, DR-019, DR-030, DR-031, DR-034…DR-049; task records and decisions for CL-01-02, CL-03-06, CL-07, CL-11a…CL-11e and S1; S1 reviews/prereviews/results r1…r4; implementation and evidence in src/peep (design_model, parameters, revision, identity, workspace, shared, db), migrations/sql/0001…0008 and migrations/versions, contracts (schemas, fixtures, errors), tests (contracts, analysis, db, golden), worksheets |
| Outcome | ACCEPT_WITH_OBSERVATIONS |

## Validation run

- Local git rev-parse HEAD: not run successfully; the supplied project directory is a ChatGPT project mirror, not a Git checkout. The GitHub main ref was verified as 57433078860dd01ee747521f873108d3e6295fa5.
- Local install, PEEP_TEST_DSN=… PEEP_REQUIRE_DB=1 python -m pytest -q, fallback pytest -q, and ruff check src tests migrations: NOT RUN. A temporary clone could not resolve github.com; no local PostgreSQL environment was available.
- CI for the exact reviewed commit: run 47576261003, Python 3.12.16 and PostgreSQL 16; editable install with dev extras succeeded; ruff check src tests migrations reported “All checks passed!”; required-database pytest -q reported **709 passed in 65.28s**, no failures or skips. This is CI evidence, not a local execution.

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-S1-D-001 | MINOR | docs/architecture/src/T_governance.md:81–82; docs/architecture/registers/register_data.py:30–31 | D-1 remains PROPOSED and D-2 TBD/open in the governance table and corresponding register rows, although the owner record closes the decisions. A gate reader can treat an already decided S1 scope as unresolved or reopen it. | DCP-001 §10 records GA-01…GA-09 approved and DR-018 approved; §9 says approved decisions are to be reflected in registers. DR-018 is APPROVED. DCP-001 §10 includes GC-01 among approved GC decisions; S1 implements section C as the empty-policy choice. The two stale rows contradict that record. | Reconcile D-1 and D-2 status/decision text and RC-025/RC-026 with the owner record; regenerate dependent register output without changing approved scope. Keep genuinely open engine choice OD-01b distinct. |  | NEW |
| CX-S1-D-002 | MINOR | docs/adr/DR-019.md:7; docs/architecture/src/T_governance.md:27; docs/architecture/registers/register_data.py:88 | DR-019 is approved, but its closure gate is still recorded as GB. This misroutes the audit trail for the binding/net-identity decision and can make gate reports disagree about where its approval was closed. | DCP-001 §5 identifies DR-019 with GC-03; §10 records DR-019 APPROVED under GC-01…GC-06 and states GC is complete. The ADR, architecture table and register instead label its closure gate GB. | Align the closure-gate metadata with DCP-001’s GC-03 record and regenerate the register. |  | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| A — S1 acceptance and F.11 2L oracle | MET | CI has all 709 tests passing. tests/db/test_structure.py::test_r08_f_s1_reproduces_the_oracle invokes the structure service through the database and checks 10 objects, 56 terminals, 5 power nets + 12 gate nets, 50 memberships, 6 unconnected TH_CASE terminals and 8 stage ports. S1-D and S1-U cases are also present. |
| B — GA-01 | MET | Approved in DCP-001 §10; registry/schema and lifecycle evidence is covered by tests/db/test_baseline.py. |
| B — GA-02 | MET | Approved in DCP-001 §10; owner decision is transcribed in the S0/S1 task decision records; lifecycle tests run in CI. |
| B — GA-03 | MET | Approved; entity identity and triple-FK coverage includes tests/db/test_baseline.py::test_r03_all_fks_between_tenant_owned_tables_include_tenant and negative cross-tenant/reference tests. |
| B — GA-04 | MET | Approved; typed registry behavior is covered by baseline tests, including kind and registration trigger checks. |
| B — GA-05 | MET | Approved; lifecycle and transition evidence is in tests/db/test_baseline.py; CI ran against PostgreSQL 16. |
| B — GA-06 | MET | DCP-001 approves DR-018/evaluator v0; the implemented subset is exercised by tests/analysis/test_evaluator_v0.py and applicability integration tests. Stale status text is finding D-001. |
| B — GA-07 | MET | Precedence choice approved as option C in DCP-001 §10 / DR-045; the governing source hierarchy is recorded. |
| B — GA-08 | MET | Approved in DCP-001 §10; associated S0 contract/schema work is included in the CI test suite. |
| B — GA-09 | MET | Approved in DCP-001 §10; scope is reflected in S0/S1 records. |
| B — GB-01 | MET | The 1,000-value performance test tests/db/test_parameters.py::test_r09_gb01_one_thousand_values_within_500_ms is present and included in CI. |
| B — GB-02 | MET | Approved in DCP-001 §10; lockfile and topology publication/pinning behavior is covered in DB tests. |
| B — GB-03 | MET | Explicit DESIGN_WIDE context row is implemented; parameter tests cover context behavior. |
| B — GB-04 | MET | Configuration ownership/refactor and WP3-owned persistence are covered in the S1 rework tests and CI. |
| B — GC-01 | MET | Approved choice is implemented; lockfile section C is represented with the approved empty-policy behavior in S1. D-2 status metadata is finding D-001. |
| B — GC-02 | MET | Approved; parameter/knowledge identity and publication rules are exercised in tests/db/test_knowledge.py and tests/db/test_parameters.py. |
| B — GC-03 | MET | Approved DR-019 behavior is implemented: LCA net naming and aliases; binding-order tests cover names, owners, aliases and hashes. Gate metadata discrepancy is finding D-002. |
| B — GC-04 | MET | Approved in DCP-001 §10; structural validation and binding checks are exercised by DB tests. |
| B — GC-05 | MET | Approved; topology applicability and switching-state behavior are represented in evaluator and structure tests. |
| B — GC-06 | MET | Author check is applied to submit/freeze paths; tests/db/test_revision.py::test_d002_gc06_author_alone_submits_and_freezes_working covers it. |
| B — GC-07 | MET | Owner approved the dcl.2w fixture and DC_2W naming. Fixture remains explicitly labelled FIXTURE until sourced WP4A data is supplied. |
| B — GC-08 | MET | Required/optional port policy is implemented: required ports are reported for WORKING and block RELEASE; stage-level gate wording follows N-96. Tests cover optional and required-port cases. |
| B — GC-09 | PARTIAL | The analysis/planner implementation is deferred to S2 by the roadmap; S1 records the decision/plan. No claim is made that the S2 planner is implemented in this phase. |
| B — GD-01a | MET | Approved evaluator interchange form; neutral AST and v0 applicability implementation are present. |
| B — GD-01b | PARTIAL | Engine selection remains open by owner decision. The comparison plan is recorded; no engine selection is asserted. |
| B — GD-01c | MET | Approved applicability scope is implemented for S1; full evaluation remains S2. |
| C — P-01 | MET | Baseline/public lifecycle integration coverage is present in tests/db/test_baseline.py; CI passed. |
| C — P-02 | MET | Baseline lifecycle/state-transition and freeze tests are present in tests/db/test_baseline.py and tests/db/test_revision.py; CI passed. |
| C — P-06…P-15 | MET | Parameter/value/context cases are in tests/db/test_parameters.py; topology/applicability/binding cases are in tests/db/test_structure.py; lockfile/revision and replay cases are in tests/db/test_revision.py. |
| C — N-01 | MET | Module write grants and module boundaries are checked by baseline/rework DB tests; migration 0007 narrows cross-module grants. |
| C — N-05 | MET | Covered by structure/binding tests and the F.11 oracle. |
| C — N-06 | MET | Covered by applicability/structure tests, including UNKNOWN behavior. |
| C — N-07 | MET | Error and findings behavior is exercised by evaluator and structure validation tests. |
| C — N-13 | MET | tests/db/test_parameters.py covers entity registration and the registered envelope case. |
| C — N-16 | MET | Registry/triple-FK and revision-copy tests exercise registration and copy behavior. |
| C — triple-FK negative tests | MET | tests/db/test_baseline.py::test_r03_all_fks_between_tenant_owned_tables_include_tenant and associated invalid-reference tests; included in required-DB CI. |

## Validation-claims check

The final S1-R result claims 709 passing tests and Ruff clean; CI run 47576261003 corroborates both on the exact reviewed commit with PostgreSQL 16 and no skips. RESULT_r4 names the public-path regression test test_301_a_domain_clash_through_a_binding_is_reported_by_the_system_run_and_listed_in_p5; the implementation and test are present. I could not independently perform the reported “test fails with its fix removed” reversions because there is no local checkout. Other NEW-item and prior-review closure claims were spot-checked against the current code, tests, owner records and results; they were not exhaustively mutation-tested.

## Items the reviewer could not verify

- Local HEAD and working-tree state: the project folder is not a Git checkout. Remote main was verified at the requested SHA.
- Local editable install, local Python/PostgreSQL versions, local pytest pass/skip count, and local Ruff run. CI evidence is reported above.
- Direct line-by-line conformance to the original S1 Rev 0.2, CP, AIB and WP4A source documents: those source documents are not present in the repository materials. This review compares the implementation with the in-repository architecture, DCP-001, task packets, owner decisions, tests and recorded source citations.
- Independent reproduction of empty-database migration application and individual test-fails-with-fix-removed claims.

## Decisions the reviewer believes need the owner

None. The two findings concern stale documentation/register metadata; the owner decision itself is explicit. GD-01b and the S2 deferrals remain as recorded owner/roadmap decisions, not requests for a new choice.
