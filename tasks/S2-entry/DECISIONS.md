# S2 entry — Owner decisions

## 2026-12-06 — question cards in the Claude session, answered about 15:10 IST

**Context.** S1 stage checkpoint passed (Codex round 2 ACCEPT, `tasks/S1/REVIEW_codex_r2.md`). Asked what to do next,
the owner chose all four options: start S2 (API + first web UI), refresh the dashboard, the engine comparison (GD-01)
and the record clean-up (CL-04b). S2 needs two open decisions first.

| Item | Question as asked (summary) | Decision (option chosen) |
|---|---|---|
| Next work | Record clean-up (CL-04b); engine comparison (GD-01); start S2 (API + first web UI); refresh the dashboard | **All four** |
| OD-TEN-1 container runtime on the owner's PC | Podman Desktop (recommended); Docker Desktop; decide after a trial | **Docker Desktop**. Licence as stated on the card and checked against Docker's pricing FAQ: free (Docker Personal) for a company with fewer than 250 employees and less than US$10M annual revenue; a paid licence is needed if the firm passes either limit. PT-01…PT-09 (V.11) are still to be run on the owner's PC. |
| OD-TEN-2 local UI authentication | Windows user + optional passkey (recommended); Windows user only; Windows user + password | **Windows user + optional passkey**: signed in as the Windows user automatically; a passkey (Windows Hello) can be turned on as an extra lock. The UI and API stay bound to 127.0.0.1. |

Recorded in `docs/architecture/registers/register_data.py` (OD-TEN-1, OD-TEN-2 rows; erratum RC-062 for V.13) and
pinned in `tests/contracts/test_registers_in_sync.py`.

## 2026-12-06 — S2 first build packet (`S2_PLAN_AND_PACKET.md`), question card answered about 15:50 IST

| Item | Question as asked (summary) | Decision (option chosen) |
|---|---|---|
| Packet (S2 start) | Approve, start the API now (Recommended); Show me the plan first | **Approve, start the API now (Recommended)**: API and local stack first, web UI right after; each reviewed by an independent Claude agent before the owner's merge |
| Q-1 web UI technology | TypeScript + React (Recommended); Server-rendered pages (Python) | **TypeScript + React (Recommended)**: matches R.2 (R.2 row "Frontend: TypeScript + React (PROPOSED)" is now approved by the owner for UI-01) |
| Q-2 API style | Follow the architecture exactly (Recommended); Adjust where tools prefer it | **Follow the architecture exactly (Recommended)**: same addresses as Part N.2, including action routes such as `POST /revisions/{id}:submit` |
| Q-3 passkey | In the first web UI, off by default (Recommended); Later | **In the first web UI, off by default (Recommended)** |

Also on 2026-12-06, about 15:30 IST: the owner approved the CL-04b and GD-01 task packets (recorded in each task's `DECISIONS.md`).
