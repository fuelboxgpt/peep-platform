# UI-01 — owner decisions

Question card on 2026-12-08 (about 01:15 IST), answers word for word:

| Question | Answer |
|---|---|
| Q-1 Split the first web UI into two pieces (UI-01a foundation and workspace pages; UI-01b engineering pages)? | **"Two pieces (Recommended)"** — "UI-01a first, merged, then UI-01b" |
| Q-2 How the web page is delivered on the owner's PC | **"Same address (Recommended)"** — "API serves the page at 127.0.0.1:8080; one container" |
| Q-3 API additions N-111…N-118 as listed in TASK_PACKET.md §3 | **"Approve all (Recommended)"** — "N-111…N-118 as written" |

Consequences: TASK_PACKET.md becomes rev 0.2, APPROVED. N-111…N-118 are APPROVED (owner, 2026-12-08). UI-01a is built
first on branch `task/UI-01a`; UI-01b follows after UI-01a is merged.
