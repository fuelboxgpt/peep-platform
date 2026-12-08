# S2-REL — owner decisions

Asked by question cards, 2026-12-09 (IST). Answers are the owner's own.

## Runtime pins and plan card

| # | Question | Answer | Recorded as |
|---|---|---|---|
| Q-1 | Runtime pins (OD-06, lockfile section E): when should PEEP start recording which software versions produced each frozen design's numbers? Options: A pin versions now (recommended; container ID as information only); B defer to S5; C container ID only | **A: Pin versions now** (recommended) | DR-062 item 1; OD-06 APPROVED; RC-008 |
| Q-2 | If A: when a frozen design is replayed on newer PEEP software than it was pinned with, what should happen? Options: run and report (recommended; list differences, pass only on matching hashes or tolerance); refuse replay | **Run and report** (recommended) | DR-062 item 2 |
| Q-3 | Approve the S2-REL plan: two pull requests (a: RELEASE freeze rules P7–P9, runtime pins, switch-state checks, OI-067; b: replay with integrity checks, quarantine, tamper tests, XS2 end-to-end test, screens)? Options: approve as written (recommended); approve, one single PR; change something | **Approve, one single PR** | DR-062 item 3 |
