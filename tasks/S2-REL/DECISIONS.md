# S2-REL — owner decisions

Asked by question cards, 2026-12-09 (IST). Answers are the owner's own.

## Runtime pins and plan card

| # | Question | Answer | Recorded as |
|---|---|---|---|
| Q-1 | Runtime pins (OD-06, lockfile section E): when should PEEP start recording which software versions produced each frozen design's numbers? Options: A pin versions now (recommended; container ID as information only); B defer to S5; C container ID only | **A: Pin versions now** (recommended) | DR-062 item 1; OD-06 APPROVED; RC-008 |
| Q-2 | If A: when a frozen design is replayed on newer PEEP software than it was pinned with, what should happen? Options: run and report (recommended; list differences, pass only on matching hashes or tolerance); refuse replay | **Run and report** (recommended) | DR-062 item 2 |
| Q-3 | Approve the S2-REL plan: two pull requests (a: RELEASE freeze rules P7–P9, runtime pins, switch-state checks, OI-067; b: replay with integrity checks, quarantine, tamper tests, XS2 end-to-end test, screens)? Options: approve as written (recommended); approve, one single PR; change something | **Approve, one single PR** | DR-062 item 3 |

## Result card (after review r3 ACCEPT)

| # | Question | Answer | Recorded as |
|---|---|---|---|
| R-1 | S2-REL proposals S2REL-N-01…15 (software receipt contents, P7 staleness incl. software, P8 SOFT failures block, P9 never passes in S2, permanent quarantine in S2, 'Partly replayed' outcome, read-only RELEASE check, switch checks API-only): approve? | **Approve all** (recommended) | DR-063 item 1 |
| R-2 | OI-067 / RC-082: a DIRECT requirement's value — keep using it inside each calculation run (parameter grid doesn't show it), or write it into the design's parameter list now as the AIB says? | **Keep until write-back** (recommended) | DR-063 item 2; OI-067 CLOSED; RC-082 |
| R-3 | RC-083: what should a replay store — one replay report (no new runs), or a new calculation run per replayed run marked 'replay of'? | **One replay report** (recommended) | DR-063 item 3; RC-083 |
| R-4 | RC-084, RC-085, RC-086 (section E table shape; 'Partly replayed' when a run can't be compared; quarantine only on replay, not on the plain Verify button): accept as recorded? | **Accept as recorded** (recommended) | DR-063 item 4 |
