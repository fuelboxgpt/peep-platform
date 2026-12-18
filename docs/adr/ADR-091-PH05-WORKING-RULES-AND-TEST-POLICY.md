# ADR-091 — Working rules and test policy from PH-05: integration branch per phase, agent merges task branches, CI is the full-suite run

| Field | Value |
|---|---|
| Status | APPROVED (owner, 2026-12-16, stated in chat: the six working rules of §2 B, and "yes, CI is enough" to the test policy of §2 C; recorded from `tasks/HANDOFF.md` section 0-now parts B and C, whose wording is the owner's words condensed. Whether this record states them correctly is for the owner to confirm; see §4. **Confirmed 2026-12-17: the owner answered "Yes" to OWNER-ANSWERS-R1 A-13 (the record states the six working rules and the test policy as meant); note added by PH-05-STAGE-R1-FIX1, stage review R1 FND-013 b**) |
| Owner | Owner |
| Source / where specified | Owner statements in chat of 2026-12-16 (PH-05 wave built, reviews and merges pending), condensed in `tasks/HANDOFF.md` 0-now parts B and C; `tasks/PH-05/STAGE_PLAN.md` (3); ADR-089 §6a and owner answer Q4 a; DR-087 and owner answer OPS-CI-FAST Q3 a; DR-061 (independent reviews) |
| Amends | `tasks/PH-05/STAGE_PLAN.md` (3) ("owner approves PR and merge" per task); ADR-089 owner answer Q4 a (push, pull request and merge need the owner; applies now to `main` only); DR-087 (full suite locally before every code commit) |
| Closure gate | Merge of this record into `dev/PH-05` |
| Register row | `ADR-091` in `register_data.ADR` |

## 1. Context

PH-05 runs three worktrees in parallel on one integration branch, `dev/PH-05`. The stage plan and ADR-089 ask the owner
to approve every task pull request and merge, and DR-087 asks for the full suite on the author's computer before every
code commit. On the owner's Windows computer the full suite is not practical: one run stopped at about 66 % after 55
minutes (HANDOFF D-8). On 2026-12-16 the owner stated, in chat, new working rules and accepted CI as the full-suite
run. Until this record they existed only in `tasks/HANDOFF.md`.

## 2. Decision

### B. Working rules (owner, 2026-12-16, condensed)

1. **One integration branch per phase** (`dev/PH-05`). It is merged into `main` only when the phase is complete, **by
   the owner**.
2. **One branch per task.** A task branch is merged into the integration branch **by the agent**, once the task is
   complete, independently reviewed and tested. No owner approval per task merge.
3. **Independent review and merge happen by default**, started by the agent in a fresh agent or session; the owner is
   not asked first. Author ≠ reviewer stays (DR-061, I3).
4. **Models** are chosen per task (ADR-089 (5)); the agent proposes or picks.
5. **Parallel wherever files do not overlap.**
6. **Sessions stay short:** one task per session. When a session grows long, the agent writes the handoff section anew
   and suggests a new chat. Every session follows this.

What the owner still decides: merging `dev/PH-05` into `main`, decisions on scope, standards and safety content,
anything marked APPROVED, contract amendments, and every UNKNOWN.

### C. Test policy (owner, 2026-12-16: "yes, CI is enough"; amends DR-087)

| When | What runs | Where |
|---|---|---|
| While building, before each commit | ruff, and the test files of the task's own area | local |
| Records-only commit (records list of `tools/ci/change_scope.sh`) | as today: `pytest -q tests/contracts tests/golden`, `python3 tools/dashboard/status.py <tmp-dir>` | local / CI |
| Pull request into `dev/PH-05` | **the full suite** | CI on GitHub |
| `dev/PH-05` into `main` at phase end | full suite again, plus the stage review | CI |

The commit message says which tests ran. CI on the pull request into the integration branch is the full-suite run;
no test is dropped or skipped by this record.

## 3. Alternatives considered

Keep DR-087 unchanged (a full local run before every commit; impractical on the owner's computer, D-8); owner approval
of every task merge (ADR-089 Q4 a as written); one branch for the whole phase without task branches.

## 4. Owner decisions

- Recorded as stated: the six working rules of §2 B and the answer "yes, CI is enough" of §2 C, both in chat on
  2026-12-16. This record was written from the condensed wording in `tasks/HANDOFF.md`, not from a new owner answer.
- Open for the owner: confirm that §2 B and §2 C state the rules as meant (a one-line yes closes it).

## 5. Evidence

`tasks/HANDOFF.md` section 0-now parts B and C; `tasks/PH-05/WT-4-RESULT.md` (D-8); `CLAUDE.md` rule "Tests before
every commit"; `docs/adr/DR-087.md`.
