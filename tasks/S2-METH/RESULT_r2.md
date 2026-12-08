# S2-METH — result report r2 (response to REVIEW_claude_S2METH_r1)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_S2METH_r1.md` (ACCEPT_WITH_CHANGES; 1 MAJOR, 6 MINOR, 3 NOTE) |
| Tests | `pytest -q` with DB: 2125 passed, 267 skipped (engine-B spike); ruff clean |

## 1. Findings

| ID | Sev. | Disposition | Change |
|---|---|---|---|
| PR-S2METH-001 | MAJOR | **Fixed** | Kernels are now **frozen, self-contained files**, one per method version (`src/peep/analysis/methods/kernels/dc_min_voltage_2l_v1_0_0.py`, standard library only; `modulation.py` removed). The pin is the SHA-256 of that file's bytes, so it covers everything that runs and nothing else. `base.verify_kernel` re-checks it at load, **at freeze (P1)** through WP5's freeze findings, and is the hook S2-RUN calls before a run. A test fails if any shipped kernel file changes. Rule recorded as S2M-N-14 |
| PR-S2METH-002 | MINOR | **Fixed + listed** | A method version (key@version) already visible from another package, or with other content, is refused at load as PACKAGE_SCHEMA_INVALID (no raw UniqueViolation; a tenant cannot redefine or hide a SYSTEM method). The same package in the other scope (N-30 SYSTEM/TENANT copies) stays allowed. A later package cannot carry an unchanged method version: S2M-N-13 |
| PR-S2METH-003 | MINOR | **Fixed** | Candidate ranges validated at topology load (`x.y.z`, `^x.y`, `^x.y.z`); an invalid range met at resolution matches no candidate (METHOD_BINDING_UNRESOLVED, not HTTP 500) |
| PR-S2METH-004 | MINOR | **Partly fixed; rest listed** | Entry restricted to `peep.analysis.methods.kernels.<file>:compute`. Not checked at load, because the method package does not require the topology packages: port names in `bind` and the existence of `applies_to.object_type`. The object type is checked at resolution (the method must apply to the stage's root type); port names are not checked yet and will be when S2-RUN gathers inputs (S2M-N-15). `dimensional_signature` is descriptive text; dimensions are checked per input/output against the definitions (RESULT_r1 acceptance 2 wording corrected here). `status` in a package file is not policed by the loader: publishing is a new package version after an owner decision (S2M-N-16) |
| PR-S2METH-005 | MINOR | **Fixed; one part listed** | An upstream status on any input (modulation included) passes through; a modulation outside the manifest's values is INVALID_INPUT; a listed one without a closed form (DPWM60) stays MODEL_NOT_APPLICABLE. Keeping a value with an OUT_OF_MODEL_RANGE flag needs inputs that carry value and flag together; that input form comes with S2-RUN (S2M-N-17) |
| PR-S2METH-006 | MINOR | **Listed (discrepancy)** | `ON DELETE CASCADE` from section C to the registry is intended: removing an analysis or a resolution removes its pin in the same transaction; M_data has no cascade. Recorded in §2 |
| PR-S2METH-007 | MINOR | **Fixed** | New tests: module roles on the four tables (WP2/WP3/WP4A/AI refused on the WP5 plan tables; WP3/WP4A/WP5/AI refused on section C); lockfile hash changes with section C; re-resolution leaves one pin; resolve refused outside DRAFT; freeze refused when section C differs from the resolutions; freeze refused for a changed kernel file; one-package-per-method-version; bad candidate range at load; AI actor refused; RETIRED excluded; highest version in range; capability and bad-range candidates; five more load-check negatives (bind kind, applies_to, ENUM form, duplicate name, entry outside the kernels package, unknown kernel) |
| PR-S2METH-008 | NOTE | **Listed** | §2 |
| PR-S2METH-009 | NOTE | **Listed** | Section A only grows (a removed analysis leaves its method package pinned, also in child drafts); S2M-N-18 |
| PR-S2METH-010 | NOTE | **Fixed** | Entry pattern tightened; kernel lookup errors are load problems (`verify_kernel` returns them) |

## 2. Discrepancies against the architecture (recorded, not resolved)

- `wp2.lockfile_method_pin` has `ON DELETE CASCADE` to `platform.entity` (M_data: none) — PR-S2METH-006.
- D.11.1's "applicability is not F" filter is not applied at resolution; the planner evaluates it (D.11.2, S2-RUN) — S2M-N-12.
- `wp5.method_binding_def` (M_data) is not created: bindings stay in `wp4a.topology_revision.method_bindings` as the
  topology loader already stores them; `wp5.analysis_request` is new against M_data (DR-055 item 3).
- The TC-05 cross-check uses an 81-case generated grid plus the corpus TC-05-V5 vector, not all corpus TC-05 vectors
  (their bindings use the corpus parameter names, not the shipped ones).

## 3. NEW items added in r2 (owner card)

| ID | What | Proposal |
|---|---|---|
| S2M-N-13 | One package per method version | A method version is defined by one package (plus its N-30 copy in the other scope); a changed or moved method needs a new method version |
| S2M-N-14 | Frozen kernel files | One standard-library-only file per method version, never edited; the pin is the file's SHA-256, checked at load, freeze and run |
| S2M-N-15 | Port and object-type checks | Object type at resolution; port names when S2-RUN gathers inputs; neither at package load (the method package does not require topology packages) |
| S2M-N-16 | Publishing a method | DRAFT → PUBLISHED is a new package version after the owner's decision; the loader does not judge who decided |
| S2M-N-17 | OUT_OF_MODEL_RANGE inputs | Value kept with the flag from S2-RUN on, when inputs carry value and status together |
| S2M-N-18 | Section A after removing an analysis | Keeps the method package pinned (A only grows, as since S1) |
