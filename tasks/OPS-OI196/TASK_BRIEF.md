# OPS-OI196 — change-set contract tests must ignore merge commits (OI-196)

Owner answer 2026-12-15 ~02:05 IST: fix OI-196 **before** S4-REVIEW, as its own small task (option (a)).

## Problem
`tests/contracts/test_s4fix_packages.py::test_change_set_adds_packages_without_touching_published_ones_and_no_contract_or_migration`
picks the task's commits with `git log --grep=^S4-FIX:`. The PR #66 merge commit `cf442ae` matches too (its body is the
PR title "S4-FIX: …"), and `diff-tree -m` on that merge shows packages and `src/` together, so the packages-only
assertion fails in any checkout with full history. CI passes only because its checkout is shallow (the test skips).

## Change
Add `--no-merges` to the `git log` call. The same call is used by the change-set tests of all nine S4 package tasks
(`test_s4{bat,dcdc,fix,ldr,np,npcw,rec,topo,var}_packages.py`); the eight others pass today only because their merge
commits happen not to break their assertions. The same one-word change goes into all nine (same bug type, KB: a test
that inspects history must state which commits it means). No code, package, contract, migration or register change.

## Known bug type and shared test
KB: a history-reading test also reads merge commits. Shared test: the nine change-set tests themselves, run in a
**full-history** checkout (`git fetch --depth=400 origin main`, `rev-parse --is-shallow-repository` = false).
Planted check: a non-merge commit with subject `S4-FIX:` that adds a package file and changes `src/` must still fail
the S4-FIX test (the fix must not hide real mixed commits).

## Done when
The nine tests pass in a full-history checkout; the planted mixed commit still fails; full suite passes
(`tools/ci/run_tests.sh`); independent task-reviewer ACCEPT; OI-196 row marked fixed (PROPOSED closed, owner approves).
