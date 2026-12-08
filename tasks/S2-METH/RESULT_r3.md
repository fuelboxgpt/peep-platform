# S2-METH — result report r3 (response to REVIEW_claude_S2METH_r2)

| Field | Value |
|---|---|
| Review answered | `REVIEW_claude_S2METH_r2.md` (ACCEPT_WITH_CHANGES; 1 MAJOR, 3 MINOR, 1 NOTE; r1 MAJOR closed) |
| Tests | `pytest -q` with DB: 2127 passed, 267 skipped; ruff clean; CI to be green on the pushed commit before r3 |

| ID | Sev. | Disposition | Change |
|---|---|---|---|
| PR-S2METH-011 | MAJOR | **Fixed** | CI `stack` job compares the reload's ALREADY_PUBLISHED count with the number of files in `packages/fixtures` (was a fixed 6). My miss in r1: I updated the smoke test and the install guide but not this workflow line |
| PR-S2METH-012 | MINOR | **Fixed** | `test_lockfile_hash_covers_section_c`: same header, C filled vs C emptied — the hash must differ (the old test compared two submits, which always differ by `generated_at`) |
| PR-S2METH-013 | MINOR | **Fixed** | When the same method version exists as a TENANT and a SYSTEM row with different content (the order the publication-time check cannot see under RLS), neither is offered or resolvable; test publishes TENANT first, SYSTEM second. New item S2M-N-19 |
| PR-S2METH-014 | MINOR | **Fixed** | `verify_kernel` parses the kernel file and refuses imports outside `sys.stdlib_module_names` (relative imports included): at load, at freeze and in the frozen-kernel test; negative test with a peep, a relative and a third-party import |
| PR-S2METH-015 | NOTE | **Fixed** | Role tests probe SELECT, DELETE and INSERT/UPDATE and accept only a permission error |

Also: `tests/db/test_ui01b_api.py::test_element_list_of_unknown_revision_is_not_found` assumed no SYSTEM `params.core` exists; it now compares with a third tenant without packages (both see only SYSTEM copies), so it no longer depends on test order.

## NEW item added in r3

| ID | What | Proposal |
|---|---|---|
| S2M-N-19 | TENANT and SYSTEM copies of one method version with different content | Neither is used (not listed, not resolvable) until one is removed or a new version is published |

CI after the count fix showed a second step failing: the browser test (`ui/e2e/workspace.spec.ts`) expected one
`topo.inverters` row on the packages page; there are two now (2.3.0 and 2.4.0). It now expects both and the method
package. CI on 877aae9: all jobs green (test, ui, stack incl. Playwright).

## Addendum after REVIEW_claude_S2METH_r3 (ACCEPT)

| ID | Sev. | Disposition | Change |
|---|---|---|---|
| PR-S2METH-016 | NOTE | **Fixed** | Kernel files may not use dynamic loading either: `importlib`, `__import__`, `exec`, `eval`, `compile` are refused by the same check (test added) |
| PR-S2METH-017 | NOTE | **Fixed** | The isolation test also asserts that tenant A sees its own topology 1.3.0 |
