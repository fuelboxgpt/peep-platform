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

## 2026-12-08 (about 02:20 IST) — question card at the start of UI-01b (three NEW read-only items)

| Question | Answer |
|---|---|
| N-119: each item of the element list (`GET /revisions/{id}/elements`) also carries its path and type (fields added, nothing removed) | **"Approve N-119 (Recommended)"** — "Add path and type to each element in the list" |
| N-120: read-only list of the topologies in the loaded packages with the options each needs, from the packages' own content only (UNKNOWN where a package defines nothing) | **"Approve N-120 (Recommended)"** — "New read-only topology list from the loaded packages" |
| N-121: read-only list of the parameter definitions from the loaded packages (name, where it applies, unit, value forms, contexts, behaviour) | **"Approve N-121 (Recommended)"** — "New read-only list of parameter definitions" |

N-119, N-120 and N-121: APPROVED (owner, 2026-12-08).

## 2026-12-08 (about 02:35 IST) — question card during UI-01b (passkey)

| Question | Answer |
|---|---|
| Passkeys work only on a named address (localhost), not on 127.0.0.1: defer, or move PEEP to localhost now? | **"Defer the passkey (Recommended)"** — "UI-01b without the passkey; build it when PEEP gets a proper named address (HTTPS / multi-user step). Windows user + install key stay the lock." |

Recorded as DR-052 (amends DR-051 item 3). N-118 is withdrawn from UI-01b.

## 2026-12-08 (about 03:00 IST) — question card after the UI-01b independent review, round 1

| Question | Answer |
|---|---|
| N-122: read-only list of the design's stages with their counts (F.11), shown on the structure page and checked in the browser test (PR-UI01B-001) | **"Approve N-122 (Recommended)"** — "Read-only stage list with counts; shown on the page and tested" |
| System-root types inferred in the topology list (COMPOSITE, not a topology root, not a slot child) until packages declare them (PR-UI01B-008) | **"Accept the rule (Recommended)"** — "Keep it, documented as inferred; revisit when packages declare root types" |
| The page creates only the DESIGN_WIDE context in UI-01b (PR-UI01B-012) | **"Accept for UI-01b (Recommended)"** — "Envelope / operating-point screens with the S2 run work (UI-02)" |

N-122: APPROVED (owner, 2026-12-08).
