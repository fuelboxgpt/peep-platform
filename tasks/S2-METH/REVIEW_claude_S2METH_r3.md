# S2-METH — independent review r3 (Claude, short check)

| Field | Value |
|---|---|
| Task | S2-METH, PR #28, branch `task/S2-METH`, head 381a920 (code at 877aae9; response `RESULT_r3.md`) |
| Runs | `tests/analysis tests/contracts tests/api`: **1030 passed**. `tests/db/test_s2meth_api.py tests/db/test_ui01b_api.py` with PostgreSQL: **37 passed**. `ruff check src tests tools`: clean. Working tree clean afterwards |
| CI | **877aae9: push and pull_request runs both `success`** (jobs `test`, `ui` and `stack`, the last including Playwright). 381a920 (a records-only commit) was still in progress when I wrote this |
| Probes | Run in a throw-away copy of the repository, deleted afterwards. Two mutations: (1) section C left out of `lockfile_hash`; (2) the conflict filter in `_methods` removed |

**Verdict: ACCEPT**

## 1. r2 findings

| ID | Status | Evidence |
|---|---|---|
| PR-S2METH-011 | **VERIFIED_CLOSED** | `ci.yml:72` now compares the count with `ls packages/fixtures/*@*.json \| wc -l` (9). CI on 877aae9 is green in all three jobs. The e2e change (`ui/e2e/workspace.spec.ts`) expects exactly two `topo.inverters` rows (2.3.0, 2.4.0) and the `methods.modulation` row. That is correct for the shipped set of nine and still checks the packages page |
| PR-S2METH-012 | **VERIFIED_CLOSED** | `test_lockfile_hash_covers_section_c` recomputes the hash on the same header with C filled and with C emptied. ✔ With C left out of `lockfile_hash`, the test now **fails** |
| PR-S2METH-013 | **VERIFIED_CLOSED** | `_methods` withholds a key@version whose visible rows have more than one `method_hash`. N-30 copies with an equal hash are unaffected. Resolution uses `_methods`, so a withheld method is also unresolvable. ✔ The new test publishes TENANT first, then SYSTEM, and **fails** when the filter is removed. Recorded as S2M-N-19 |
| PR-S2METH-014 | **VERIFIED_CLOSED** (residual NOTE -016) | `foreign_imports` (an AST check against `sys.stdlib_module_names`, relative imports included) runs inside `verify_kernel`, so it applies at load, at freeze and in the frozen-kernel test. A negative test covers a peep import, a relative import and a third-party import. The shipped kernel passes |
| PR-S2METH-015 | **VERIFIED_CLOSED** | The role tests probe SELECT, DELETE and INSERT/UPDATE per role. `_denied` accepts only `InsufficientPrivilege`, or a PortError whose text says "permission denied" |

`tests/db/test_ui01b_api.py::test_element_list_of_unknown_revision_is_not_found` has a changed assertion. It now checks that tenant B (no packages) sees the same parameter-definition list as tenant C (no packages). This removes the dependence on test order, since S2-METH tests now publish SYSTEM `params.core`. It is still meaningful for "A's tenant packages do not leak to B", but weaker: if tenant packages leaked to every tenant, B and C would both see A's rows and still be equal. The topology assertion beside it, and the RLS tests r06/r10, still cover isolation (NOTE -017).

## 2. New findings

| ID | Sev | File:line | Observation | Suggested change (non-blocking) |
|---|---|---|---|---|
| PR-S2METH-016 | NOTE | `src/peep/analysis/methods/base.py` (`foreign_imports`) | The check is static. A kernel can still reach non-stdlib code through stdlib dynamic loading, e.g. `importlib.import_module("peep…")` or `__import__`. ✔ Such a file gives `foreign_imports == []`. Kernels are reviewed in-repo files, so the risk is low | Optionally refuse `importlib`, `__import__`, `exec` and `eval` in kernel files, or state in S2M-N-14 that review covers dynamic loading |
| PR-S2METH-017 | NOTE | `tests/db/test_ui01b_api.py:78-79` | The B == C comparison would not catch a global tenant-package leak (see above) | Also assert that A's list has rows absent from B's, e.g. `set(ids(A)) - set(ids(B))` is not empty |

## 3. Acceptance (TASK_PACKET rev 0.2.1 §4)

| # | Result |
|---|---|
| 1 Golden vectors | Met |
| 2 Manifest schema, load checks | Met (port and object-type checks listed as S2M-N-15) |
| 3 Resolution, DRAFT only, C valid and hashed, empty plan unchanged | Met (hash test now effective) |
| 4 TC-05 five states and cross-check | Met |
| 5 RLS / module ownership / role tests | Met |
| 6 pytest with DB, ruff, CI, stack test, review | Met (CI green on 877aae9; review ACCEPT) |

Open owner items: S2M-N-01 to S2M-N-19 (owner card). Nothing in the records is marked APPROVED without the owner.
