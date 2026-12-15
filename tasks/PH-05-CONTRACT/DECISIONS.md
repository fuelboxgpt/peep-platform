# PH-05-CONTRACT — owner decisions

## 2026-12-16 — ADR-090 owner card (owner answer in chat, word for word in substance)

| # | Question | Answer |
|---|---|---|
| Q-1 | Product variant as home of `compliance_profile` and `asil_level` | Yes (matches ADR-089) |
| Q-2 | `SEooC` as an `asil_level` value | Yes, approved for PH-05 |
| Q-3 | Direct suspect marking only | Yes: direct 1-hop marking (only links starting directly from the changed item), no transitive cascade |
| Q-4 | 501 placeholder routes on `main` | Yes, until WT-1 and WT-2 merge |

ADR-090 → APPROVED. Builder notes PH05C-N-01 (= Q-3) and PH05C-N-05 (= Q-4) approved with it; PH05C-N-02…N-04 are
covered by ADR-090 items 3 and 5.

## 2026-12-16 — closeout instructions

- Do not run slow tests locally for this records commit; full verification is Linux CI on PR #75.
- Once PR #75 CI is green: merge PR #75 into `main`, pull `main`, delete `task/PH-05-CONTRACT`.
- Create the integration branch `dev/PH-05` from `main` and push it; create worktrees off `dev/PH-05`:
  `C:\PEEP\worktrees\wt-1` (`task/WT-1-CORE`), `wt-2` (`task/WT-2-STANDARDS`), `wt-3` (`task/WT-3-UI`).
  These branch names replace the `task/WP-05-00n-*` names first proposed in the stage plan.
