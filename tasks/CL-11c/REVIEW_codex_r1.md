# Review — CL-11c — deliverables — round 1

| Field | Value |
|---|---|
| Reviewer | ChatGPT / Codex (GPT-6; 5 Dec 2026) |
| Reviewed branch / commit | `task/CL-11c` / `bb4a00295b068671e11f48ca621c3d2da561eadc` |
| Inputs read | `CLAUDE.md`; `tasks/README.md`; `tasks/templates/REVIEW_TEMPLATE.md`; `tasks/CL-11c/TASK_PACKET.md`; `tasks/CL-11c/RESULT_r1.md`; `docs/decisions/DCP-001_S1_Decision_Closure_Pack.md`; `migrations/sql/0003_wp4a_structure.sql`; `migrations/versions/0003_wp4a_structure.py`; `src/peep/analysis/evaluator_v0.py`; `src/peep/design_model/knowledge_view.py`; `src/peep/design_model/structure.py`; `src/peep/design_model/validation.py`; `src/peep/revision/lockfile.py`; both new fixture JSON files; `contracts/fixtures/k3_truth_table.json`; `contracts/fixtures/s1_inv_vsi2l_3w_oracle.json`; `contracts/errors/error_codes.json`; relevant DB, evaluator, and contract tests; scoped commit comparison `8bf5546..bb4a002`; commit `72199c6` (`tasks/README.md` owner-process decisions). |
| Outcome | REWORK_REQUIRED |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Prior ID | Closure |
|---|---|---|---|---|---|---|---|
| CX-CL-11c-D-001 | MAJOR | `src/peep/design_model/validation.py:189-193` | CV-12 rejects every net whose terminal/net domains include both NEUTRAL and PROTECTIVE_EARTH. The rule is explicitly “join only through a bonding object”; no bonding-object exception is checked. This reports an error for a permitted bonded connection as well as for an unbonded connection. The report also confirms there is no negative test for CV-12, so neither branch of the rule is demonstrated. | The condition tests only the two domain strings. The task’s R-10 requires CV findings and the result’s own gap table says CV-12 is untested. | Implement the source-defined bonding-object condition and add positive bonded and negative unbonded cases using a fixture that exercises both. If the source defines a different test for “through,” document that mapping explicitly. | — | NEW |
| CX-CL-11c-D-002 | MAJOR | `src/peep/design_model/structure.py:233-241`, `484-488`, `535-539`; `migrations/sql/0003_wp4a_structure.sql:217-236` | The section-B instantiated hash is computed during instantiate, before bindings, and `instantiated_hash` hard-codes `"port_bindings": []`. `bind_ports` changes net memberships, aliases, and paths but never refreshes the lockfile B hash. Thus the lockfile hash continues to describe the pre-binding graph after the design structure has changed. This undermines the stated binding/hash purpose of N-44 and makes the section-B pin stale after binding. | The F-S1 binding test checks merged nets and aliases but does not check the lockfile pin/hash after the bind. GC-03 calls for a canonical net identity for hashing and moves the topology into one net identity. | Define which structural state section B hashes, include the canonical bindings/unified graph, and update the pin in the same binding transaction; add a test that asserts a bind changes the hash and that equivalent copies yield the same hash. | — | NEW |
| CX-CL-11c-D-003 | MAJOR | `src/peep/design_model/structure.py:512-514, 526-533` | N-44’s canonical name uses the port path from `pa`, but `pa` is chosen by sorting random port UUIDs. UUID order can change when a revision is copied, so the chosen side-A path and resulting inter-stage net name can change for the same path-level design. Because net paths feed the instantiated hash, the new naming rule is not deterministic across copies as N-44 and R-12 require. | `bind_ports` canonicalizes by `str(r[0])` (UUID), then passes `pa[2]` to `_unify`; `_unify` embeds that path in the resulting net name. The test checks only that names start with `sys#`. | Select the name anchor by stable path/role data (or otherwise canonicalize independently of UUIDs), and test the same two paths with reversed/randomized IDs and input order. | — | NEW |
| CX-CL-11c-D-004 | MAJOR | `migrations/sql/0003_wp4a_structure.sql:163-173`; `src/peep/design_model/structure.py:514-523` | “Bound at most once” is not concurrency-safe. The unique constraints each cover only one endpoint column; a port may occur once in `port_a_id` and once in `port_b_id`. The trigger checks existing rows without locking either endpoint, and the service performs the same check before insert without locking. Two concurrent transactions can each pass the check and insert the same port on opposite sides. | The SQL comment specifically anticipates cross-side reuse, but its trigger is an unlocked `EXISTS` check. The DB test exercises only a sequential second bind. | Enforce the cross-column invariant atomically, for example with a normalized binding-endpoint table and unique key per port/revision, or serialize/lock both port rows in a stable order and add a concurrent regression test. | — | NEW |

## Acceptance-criteria check

| AC | Status (MET / PARTIAL / NOT_MET / NOT_VERIFIABLE) | Note |
|---|---|---|
| R-01 | MET | Instance tables use terminal index in terminal keys and composite references tie terminal definition to object type and rows to the revision/tenant. Scope review was static; database execution is represented by CI only. |
| R-02 | PARTIAL | Schema has entity triple FKs and registry-delete triggers. The named `test_r02_every_element_is_registered` asserts counts only for design objects, ports, and nets, not port bindings or NC declarations; the report overstates test coverage for all five kinds. |
| R-03 | MET | Migration applies CONTENT mutability triggers and ENABLE+FORCE RLS/tenant policies to the instance and lockfile-B tables; grants split WP4A instance writes from WP2 lockfile-B writes. CI is the execution evidence. |
| R-04 | MET | Evaluator tests use the K3 fixture, exercise all binary/not truth-table rows, unknowns, errors, limits, and determinism. |
| R-05 | MET | Instantiation expands slots and domains, gives UNKNOWN an UNDETERMINED result with findings only, and stores an idempotency record in the unit of work. The E/error applicability path is reported as an ERROR finding; it is not the UNKNOWN path required to produce UNDETERMINED. |
| R-06 | MET | Union-find merges template member sets and selects an anchor by hierarchy/path/name. |
| R-07 | MET | Port member paths are resolved and stage-owned plus position GATE ports are built; test asserts 8+6. |
| R-08 | MET | F-S1, F-S1-D and F-S1-2 tests compare counts/memberships against the supplied oracle. |
| R-09 | PARTIAL | Type compatibility, roles, flow and LCA unification are implemented and sequential cases are tested. D-003 and D-004 identify instability and an unenforced concurrent invariant. |
| R-10 | PARTIAL | CV checks persist findings and INFO for stated-data gaps. CV-12 is missing its negative test and its implementation misses the bonding-object exception (D-001). CV-09 currently emits an unconditional INFO referring to the CL-11b publication check; that delegation should remain traceable to the corresponding publication test. |
| R-11 | MET | NC declarations and both CV-02 cases are exercised. |
| R-12 | PARTIAL | UUID-free records are used, but bindings are omitted and the section-B hash is not refreshed on binding (D-002); N-44 also selects its naming side by UUID (D-003). |
| R-13 | PARTIAL | GC-02 root fixture matches the decision. `dcl/2w` is correctly marked PROPOSED, but the reported `DC_OUT` versus S1 `DC_2W` discrepancy remains an owner decision before treating it as source-aligned. |

## Validation-claims check

The result reports `pytest -q`: 551 passed, Ruff clean, and CI run 47513739462 passed. I verified that GitHub reports run 47513739462 as completed/successful for implementation commit `050fa04650c9bf69a98d7b5b840ada42ff1baf99`. I did not run `pytest -q` locally; this review environment exposed the repository through GitHub file/commit access, not a checkout with its PostgreSQL test service. The reviewed head `bb4a002` adds the result report after that implementation commit.

## Items the reviewer could not verify

- The independent Claude pre-review (workflow step 6a) has not run, as stated in RESULT_r1. This review does not substitute for or claim that independent pre-review.
- I could not independently inspect the full WP4A source text (§7.5, §16.3, §16.5) or the standalone DR-018/DR-019 source documents from the repository paths available. I checked the task packet, result, code, fixtures, DCP-001 closure text, and the cited S1 excerpts available in the repository context. Confirm the detailed rule wording against the controlled source before closure.
- No live PostgreSQL migration or concurrent binding test was run here; CI success is reported for the implementation commit as above.
- The behavior of section-B hashes after later CL-11e copy/freeze operations is outside this change and was not verified.

## Decisions the reviewer believes need the owner

- Resolve N-54’s restriction on same-direction IN/IN and OUT/OUT binding against the controlling port-flow rule; the implementation currently makes this a request refusal.
- Confirm the N-56 port name for the proposed `dcl.2w` fixture (`DC_OUT` versus S1’s `DC_2W`) before proposal approval.
- Confirm N-47’s package-default index-domain fallback where WP4A §16.5 says to resolve from configuration.
- Decide the final closure policy for CV-12 evidence if a bonding-object fixture cannot arrive before this task’s acceptance; the implementation defect in D-001 still needs correction.
