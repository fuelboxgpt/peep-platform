# PH-05-STAGE-R2-FIX1 — decisions

## Owner answer (2026-12-18, cloud chat, PR #105 card)

PR #105's CI: the full test suite passed; the browser test `ph05.spec.ts` "Mode B SEooC: a child draft of a former
SEooC …" failed twice in a row (also after a re-run). Cause (older code, S1): creating a child draft runs one
SERIALIZABLE transaction (`RevisionServiceImpl.create_draft`) whose audit event updates the tenant's
`platform.audit_chain_head`; while other tests wrote in the same tenant, its three immediate tries all met
`could not serialize access due to concurrent update` and the route answered `REVISION_CONFLICT`. On `main` (0725bd3)
the same test passed with another timing. Question: how to handle it? **Answer: "Fix it in this PR"** (recommended
option: a short random wait between tries and a few more tries, a test, one independent review round).

| ID | Decision (plain words) | Options (chosen first) | Impact | Status |
|---|---|---|---|---|
| N-01 | **The child-draft copy retries up to 6 times, waiting 50 ms × 2^attempt × a random factor 0.5–1.5 between tries** (in all at least about 0.78 s, on average about 1.55 s, at most about 2.3 s when every try fails; `COPY_ATTEMPTS`, `COPY_BACKOFF_S`, `_copy_backoff` in `src/peep/revision/service.py`). | (a) backoff with jitter, 6 tries (chosen); (b) more immediate tries; (c) take the audit-chain lock first, a larger change to the audit design | A child draft started while others write in the same tenant waits a moment instead of failing; a lasting conflict still answers `REVISION_CONFLICT` (unchanged code). No contract or migration change. | APPROVED as built (owner A-65, 2026-12-18 19:20 IST, card option "Approve as built") |

Task review r4 (ACCEPT_WITH_OBSERVATIONS) found the average wrong in the first wording (said 0.8 s) and showed with a
probe that the backoff gets a copy through bursts of other writes in the tenant (old: 2 of 12, new: 12 of 12) but not a
steady writer committing about as often as one copy takes (both 0 of 6). If CI stays red, the next option is to write
the draft's audit row first in the copy (review r4 002), which needs an owner decision.

