# UI-01 — owner decisions

Question card on 2026-12-08 (about 01:15 IST), answers word for word:

| Question | Answer |
|---|---|
| Q-1 Split the first web UI into two pieces (UI-01a foundation and workspace pages; UI-01b engineering pages)? | **"Two pieces (Recommended)"** — "UI-01a first, merged, then UI-01b" |
| Q-2 How the web page is delivered on the owner's PC | **"Same address (Recommended)"** — "API serves the page at 127.0.0.1:8080; one container" |
| Q-3 API additions N-111…N-118 as listed in TASK_PACKET.md §3 | **"Approve all (Recommended)"** — "N-111…N-118 as written" |

Consequences: TASK_PACKET.md becomes rev 0.2, APPROVED. N-111…N-118 are APPROVED (owner, 2026-12-08). UI-01a is built
first on branch `task/UI-01a`; UI-01b follows after UI-01a is merged.

## 2026-12-08 (about 01:45 IST) — question card after the UI-01a independent review, round 1

| Question | Answer |
|---|---|
| Should a refused freeze raise the design's version (PR-UI01A-002)? | **"No, only real changes (Recommended)"** — "A refused freeze checks the version but does not raise it; only a passed freeze does" |
| Is If-Match compulsory? | **"Optional for now (Recommended)"** — "The web page always sends it; revisit when multi-user mode comes" |
| Confirm moving "the UI's own conflict handling (409 → message and reload)" to UI-01b (PR-UI01A-003)? | **"Confirm the move (Recommended)"** — "Conflict message and reload are built in UI-01b with the editing screens" |

Consequences: freeze compares If-Match and raises the version only when it passes; If-Match stays optional (no new
error code); TASK_PACKET.md §2 as edited on `task/UI-01a` is confirmed by the owner (rev 0.2.1).
