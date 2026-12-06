# CL-07b + DEP-01 — Owner decisions

Times: the git time of the commit that first records this file is the upper bound of the answer time (as in
`tasks/S2-entry/DECISIONS.md`).

## 2026-12-07 — question cards in the Claude session (questions OQ-1…OQ-9 and NEW items N-97…N-109 of `RESULT_r1.md`)

The questions are summarised from `RESULT_r1.md` §5–§6, as put on the cards. The answers are recorded word for word
(option chosen, then the card's text for that option).

| Item | Question as asked (summary) | Decision (option chosen, word for word) |
|---|---|---|
| OQ-1 ETag/If-Match | N.2 `ETag`/`If-Match` with 409 REVISION_CONFLICT cannot be served with the S1 services (no revision token): add a version per revision and an expected-token check on every write, or defer | **"Add it in S2 with the UI (Recommended)"** — "A small change to the S1 services (a version number per revision) in UI-01, when two browser tabs could collide." |
| OQ-4 knowledge packages | How do knowledge packages get into the local stack (N.2 has no publication route)? | **"Install step loads them (Recommended)"** — "The installer publishes the packages shipped with PEEP; a command-line tool reloads them after updates. Small task before UI-01." Recorded as a follow-up task, not built in this branch. |
| OQ-8 not signed in | Refusal without a session: keep 403 FORBIDDEN, or add a 401 UNAUTHENTICATED code? | **"Add 401 UNAUTHENTICATED (Recommended)"** — "Clearer for the UI: 401 = sign in again, 403 = not allowed. One new catalogue code." Implemented in this branch (round 2). |
| N-97…N-109 | Approve the 13 NEW items of `RESULT_r1.md` §5? | **"Approve all 13 (Recommended)"** — "Recorded as approved; the reviewer's fixes (lock the docs page, strict address check, origin check on buttons, test every route without sign-in, reinstall warning) are applied before the PR." N-97…N-109: APPROVED (owner, 2026-12-07). This covers OQ-6 (the additive `set_parameters`, N-103). |
| OQ-2, OQ-3, OQ-5, OQ-7, OQ-9 | Accept the agent's handling of these questions? | **"Accept the agent's handling (Recommended)"** — "OQ-2 and OQ-9 are added in UI-01; OQ-3 arrives with the envelope generator in S3; the OQ-5 exceptions are recorded as accepted; OQ-7 waits for multi-user mode (OI-041)." |

Follow-ups created by these answers: OQ-1 (revision version + If-Match) and OQ-2/OQ-9 (idempotency on other writes;
revision and parameter reads) in UI-01; OQ-4 package loading as a small task before UI-01; OQ-3 with the envelope
generator in S3; OQ-7 with multi-user mode (OI-041).
