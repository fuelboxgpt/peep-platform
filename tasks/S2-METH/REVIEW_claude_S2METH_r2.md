# S2-METH — independent review r2 (Claude)

| Field | Value |
|---|---|
| Task | S2-METH, PR #28, branch `task/S2-METH`, head **538a6c3** (answer to r1: `RESULT_r2.md`) |
| Reviewer | Claude, independent (did not write the code) |
| Runs | `tests/analysis tests/contracts tests/api`: **1029 passed**; `tests/db/test_s2meth_api.py tests/db/test_ui01b_api.py` with PostgreSQL: **36 passed**; `ruff check src tests tools`: clean; working tree clean afterwards (registers xlsx untouched) |
| CI | `538a6c3` pull_request run: **failure**, job `stack`, step "Run set -o pipefail" (`.github/workflows/ci.yml:72`). The push run was still in progress when I wrote this. The `stack` job has failed the same way on every branch commit since 01cf2b1. `main` is green |
| Probes | Run in throw-away copies of the repository, deleted afterwards. (1) A real edit of the frozen kernel file made after publication, then freeze. (2) Section C removed from `lockfile_hash`, then the new hash test run. (3) SYSTEM/TENANT method clash in both publication orders |

**Verdict: ACCEPT_WITH_CHANGES**

The r1 MAJOR finding (-001) is closed. The code changes are sound. CI on the branch is red because of this task (PR-S2METH-011), so acceptance 6 is not met. One new test does not catch the regression it is named for (-012). The fix for -002 leaves an order-dependent gap (-013).

## 1. Disposition of r1 findings

| ID | r1 sev | Status | Evidence |
|---|---|---|---|
| PR-S2METH-001 | MAJOR | **VERIFIED_CLOSED** | `kernels/dc_min_voltage_2l_v1_0_0.py` imports only `math`. Its `sha256sum` (37fa0b39…) equals the manifest pin. `ENTRY` (base.py:25) and the schema both restrict entries to `peep.analysis.methods.kernels.<file>:compute`. The pin is the file's bytes, and the file is self-contained, so imported helpers are no longer outside the hash. `verify_kernel` runs at load (catalogue.py) and at freeze P1 (`revision_port.plan_findings`). ✔ Real probe: after publication and submit, I appended `# edit` to the kernel file; freeze was refused with `409 FREEZE_POLICY_UNMET … P1: …: kernel file of … changed`. `test_frozen_kernels_match_every_shipped_manifest` fails if a shipped kernel file changes. The only remaining way for behaviour to change without the pin changing is a kernel importing non-stdlib code; the rule against that is not enforced (-014) |
| PR-S2METH-002 | MINOR | **VERIFIED_CLOSED, with a residual gap (→ -013)** | A same-scope clash and a SYSTEM-first clash are refused as PACKAGE_SCHEMA_INVALID ✔. The N-30 SYSTEM copy of the same package is allowed (`test_ui01b_api` passes). A later package version carrying the same method version is refused (test). Residual: if a TENANT package is published first, a SYSTEM package with the same key@version is still accepted (-013) |
| PR-S2METH-003 | MINOR | **VERIFIED_CLOSED** | `_RANGE` check at topology load (loader.py). `_candidates` maps a bad range to no candidate, giving METHOD_BINDING_UNRESOLVED instead of HTTP 500. Tests at both levels |
| PR-S2METH-004 | MINOR | **ACCEPTED_AS_LISTED** | Entry restriction is fixed. Port and object-type checks go to S2M-N-15, the signature wording is corrected, and method publication goes to S2M-N-16 |
| PR-S2METH-005 | MINOR | **VERIFIED_CLOSED** (OUT_OF_MODEL_RANGE value-keeping listed as S2M-N-17) | `_enum` passes upstream statuses through and returns INVALID_INPUT for values outside the manifest. DPWM60 still gives MODEL_NOT_APPLICABLE (TV-G04-N1 green). Covered by the 8-context status test |
| PR-S2METH-006 | MINOR | **ACCEPTED_AS_LISTED** | Recorded as a discrepancy in RESULT_r2 §2 |
| PR-S2METH-007 | MINOR | **VERIFIED_CLOSED except one test (→ -012)** | Module-role, re-resolve, resolve outside DRAFT, C-mismatch freeze, kernel-change freeze (monkeypatched; the real path I checked by probe), AI refusal, RETIRED exclusion, highest version in range, bad range, and the extra load negatives are all present and meaningful. `test_lockfile_hash_follows_section_c` is not (-012) |
| PR-S2METH-008 | NOTE | **ACCEPTED_AS_LISTED** | RESULT_r2 §2 |
| PR-S2METH-009 | NOTE | **ACCEPTED_AS_LISTED** | S2M-N-18 |
| PR-S2METH-010 | NOTE | **VERIFIED_CLOSED** | Entry pattern tightened. `verify_kernel` turns `KernelError`/`OSError`/`ImportError`/`ValueError` into load problems |

## 2. New findings

| ID | Sev | File:line | Defect | Failure scenario (✔ = verified) | Requested change |
|---|---|---|---|---|---|
| PR-S2METH-011 | MAJOR | `.github/workflows/ci.yml:72` | The `stack` job checks the shipped-set reload with `test "$(grep -c '^ALREADY_PUBLISHED' …)" = 6`. S2-METH ships 9 packages, and the task updated the smoke test, the unit test and the install guide but not this line. | ✔ The CI log for 538a6c3 shows 9 `ALREADY_PUBLISHED` lines, then exit code 1. The same failure has occurred on 01cf2b1, 6551969 and 538a6c3, so the branch has never had green CI since the shipped set grew. RESULT_r1/r2 and HANDOFF do not say so. Acceptance 6 ("CI, the Docker stack test green") is not met. | Change 6 to 9, or derive the count from `packages/fixtures`. Get a green CI run on the PR. |
| PR-S2METH-012 | MINOR | `tests/db/test_s2meth_api.py:279` | `test_lockfile_hash_follows_section_c` compares the lockfile hash of two submits. The header includes `generated_at` (lockfile.py:157-158), so the two hashes always differ, whether or not section C is hashed. | ✔ I changed `lockfile_hash` to leave section C out. The test (and `test_plan_resolve_pins_section_c_and_freeze_passes`) still passed. So no test catches section C dropping out of the hash (acceptance 3). | Assert on `lockfile.lockfile_hash(header, body)` with the same header and C = [] versus C = [pin]. Alternatively, recompute the hash from the returned document with C emptied and assert it differs. |
| PR-S2METH-013 | MINOR | `src/peep/analysis/methods/catalogue.py:157`; `plan.py:274` | The clash check runs under RLS. SYSTEM publication (`peep_release`) cannot see TENANT rows, and `UNIQUE NULLS NOT DISTINCT (tenant_id, …)` does not cover the case either. A tenant that publishes key@version first therefore keeps it, and a later SYSTEM definition with different content is accepted. `_methods` then prefers the tenant row, so the SYSTEM method is hidden. This contradicts RESULT_r2's "a tenant can neither redefine nor hide a SYSTEM method". | ✔ I published TENANT `test.x_first@1.0.0`, then SYSTEM `test.x_first@1.0.0` with different content. Both succeeded, and the tenant now sees two rows with different `method_hash`. In real use, a tenant pre-publishes a key@version that PEEP ships later, and FIXED_BY_TOPOLOGY resolutions in that tenant pick the tenant's manifest. | Either check across scopes (a SECURITY DEFINER lookup, or a unique index on `(method_key, semver)` that admits only identical `method_hash` copies), or make `_methods` and resolution refuse key@version when SYSTEM and TENANT hashes differ. Add a test for the tenant-first order, or record the limitation with S2M-N-13. |
| PR-S2METH-014 | MINOR | `src/peep/analysis/methods/base.py:1-6`; `kernels/__init__.py` | The guarantee that the hash covers everything that runs depends on kernel files importing only the standard library (S2M-N-14). Nothing checks that. | A future kernel file doing `from peep.analysis.methods.base import …` or `from peep.x import helper` would load and verify, while `helper` changes behaviour without the pin changing: the r1 defect returns. | At load (and in `test_frozen_kernels_match_every_shipped_manifest`), parse the kernel file with `ast` and refuse any import whose top-level module is not in `sys.stdlib_module_names`. |
| PR-S2METH-015 | NOTE | `tests/db/test_s2meth_api.py:257,269` | The role tests are named "reads and writes" but probe only `SELECT`. They also accept any `PortError` as a pass. | A grant of `INSERT`/`DELETE` to another module without `SELECT` would not be caught. My r1 probes showed DELETE is denied today. | Add an `INSERT` or `DELETE` probe per role, and expect `InsufficientPrivilege` only. |

## 3. No new defects found in the fixes otherwise

- The kernel matches G-04 and the worksheet. M_MAX is unchanged and the golden vectors are green.
- The `compute` signature is wrapped by `resolve_entry`, and `run_vector` still checks status and outputs.
- The loader's range check applies only to topology packages. Already-published packages are unaffected.
- The `plan_findings` kernel check reads the immutable manifest from `method_version` under `peep_wp5`.
- No stale references to the removed `modulation.py` remain.

## 4. Acceptance (TASK_PACKET rev 0.2.1 §4)

| # | Criterion | Result |
|---|---|---|
| 1 | Golden vectors | **Met** |
| 2 | Manifest schema, validation, dimensions at load | **Met** (wording corrected; port and object-type checks listed as S2M-N-15) |
| 3 | Resolution, DRAFT only, C valid and in the hash, empty plan unchanged | **Met in behaviour**. The hash test is ineffective (-012) |
| 4 | TC-05 five states and cross-check | **Met** (grid recorded as a discrepancy) |
| 5 | RLS / module ownership / module-role tests | **Met** (cascade recorded; -015 note) |
| 6 | pytest with DB, ruff, CI, stack test, review | **Not met**: CI `stack` job red (-011). Local suites and ruff are green |

## Requested before ACCEPT

PR-S2METH-011 (green CI on the PR). PR-S2METH-012 to -014 fixed, or for -013 recorded with S2M-N-13. -015 at the author's discretion.
