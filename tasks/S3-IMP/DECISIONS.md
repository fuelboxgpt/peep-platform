# S3-IMP — decisions for the owner (all PROPOSED)

> **Owner answers 2026-12-10:** I-01…I-07 APPROVED as built. Recorded on `task/S3-records` (DR-074).

Design record: `docs/adr/DR-067.md`. Register rows: DR-067, RC-096, RC-097, OI-082, OI-083; OI-072 CLOSED — PROPOSED;
RC-088 updated. DR-033 (staleness by fingerprints) itself is still your question S3-Q4: this task is built to its
recommended option.

Plain names: a *result* is one calculated value (for example the line current at operating point 2) or one design-check
outcome; *stale* means the design has changed since that result was calculated, in something the result used.

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| I-01 | **What the "impact" link of a parameter save points to.** The architecture example links to a stored impact report. There is no change-management module yet | (a) a live report of the revision (`GET /revisions/{id}/impact`), computed when asked; (b) store a report per save now | **(a) built** (RC-096) | (b): a new stored record per save | APPROVED 2026-12-10 (owner, as built) |
| I-02 | **The staleness cache.** The text asks for a "materialised view". Built as an ordinary table keyed by a fingerprint of the design's current state, refreshed on each parameter save, never used to answer the API | (a) as built; (b) also answer from the cache when it matches (faster, but other kinds of edits do not refresh it yet) | **(a) built** (RC-097) | (b): wire every edit type as a change event first | APPROVED 2026-12-10 (owner, as built) |
| I-03 | **The "what would this change make stale" question** takes path, definition and operating point, not the new value. If you later save the same value, nothing becomes stale | (a) as built (upper bound); (b) also take the new value and compare | **(a) built** | (b): the preview reads the value to compare | APPROVED 2026-12-10 (owner, as built) |
| I-04 | **A run is "current" for the freeze only when nothing at all changed** (S2 rule, unchanged), even if no result used the changed value | (a) keep the S2 rule for the freeze; (b) let the freeze accept a run whose results are all current | **(a) built** | (b): the freeze uses per-result staleness | APPROVED 2026-12-10 (owner, as built) |
| I-05 | **Older runs** (before this task) have no fingerprints: all their results are stale as soon as anything changes, and the report says INCOMPLETE | (a) as built; (b) refuse to report them | **(a) built** | — | APPROVED 2026-12-10 (owner, as built) |
| I-06 | **Kinds of change not traced per result yet**: structure, component assignments, software versions, evidence and approvals (OI-082) | (a) later stages; (b) now | **(a)** | (b): more S3 work | APPROVED 2026-12-10 (owner, as built) |
| I-07 | **Old results and the "complete" mark (review PR-S3IMP-006, with I-05).** A design that still holds a calculation made before this update will always show its impact report as "incomplete", even after new calculations. Later, an incomplete report is meant to stop a change request from being closed | (a) as built: every calculation of the design counts; (b) count only the latest calculation of the design (old ones are still listed as "no fingerprints") | **(a) built**; the reviewer suggests asking | (b): one line in the report's completeness rule | APPROVED 2026-12-10 (owner, as built) |
