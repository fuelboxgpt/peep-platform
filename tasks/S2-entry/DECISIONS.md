# S2 entry — Owner decisions

Times: the git time of the commit that first recorded an answer is its upper bound (as DCP-001 §10 did for GC-07).
The earlier version of this file gave "about 15:10" and "about 15:50" IST; 15:50 was later than its own recording
commit (77ac217, 15:21:03), so it was wrong (PR-S2E-006).

## 2026-12-06 — question cards in the Claude session, answered before 15:09 IST (recorded in 50daff6, 15:09:05)

**Context.** S1 stage checkpoint passed (Codex round 2 ACCEPT, `tasks/S1/REVIEW_codex_r2.md`). Asked what to do next,
the owner chose all four options: start S2 (API + first web UI), refresh the dashboard, the engine comparison (GD-01)
and the record clean-up (CL-04b). S2 needs two open decisions first.

| Item | Question as asked (summary) | Decision (option chosen) |
|---|---|---|
| Next work | Record clean-up (CL-04b); engine comparison (GD-01); start S2 (API + first web UI); refresh the dashboard | **All four** |
| OD-TEN-1 container runtime on the owner's PC | Podman Desktop (recommended); Docker Desktop; decide after a trial | **Docker Desktop**. Licence as stated on the card and checked against Docker's pricing FAQ: free (Docker Personal) for a company with fewer than 250 employees and less than US$10M annual revenue; a paid licence is needed if the firm passes either limit. PT-01…PT-09 (V.6) are still to be run on the owner's PC. |
| OD-TEN-2 local UI authentication | Windows user + optional passkey (recommended); Windows user only; Windows user + password | **Windows user + optional passkey**: signed in as the Windows user automatically; a passkey (Windows Hello) can be turned on as an extra lock. The UI and API stay bound to 127.0.0.1. |

Recorded in `docs/architecture/registers/register_data.py` (OD-TEN-1, OD-TEN-2 rows; erratum RC-062 for V.13) and
pinned in `tests/contracts/test_registers_in_sync.py`.

## 2026-12-06 — task packets, question cards answered before 15:21 IST (recorded in 77ac217, 15:21:03)

| Item | Question as asked (summary) | Decision (option chosen) |
|---|---|---|
| CL-04b and GD-01 packets | Approve both, start now (Recommended); Approve CL-04b only; Approve GD-01 only; Show me the packets first | **Approve both, start now (Recommended)**. The answers to each packet's questions are recorded in that task's own `DECISIONS.md` on its branch (`task/CL-04b`, `task/GD-01`) |
| S2 first-build packet rev 0.1 (`S2_PLAN_AND_PACKET.md`) | Approve, start the API now (Recommended); Show me the plan first | **Approve, start the API now (Recommended)**: API and local stack first, web UI right after; each reviewed by an independent Claude agent before the owner's merge |
| Q-1 web UI technology | TypeScript + React (Recommended); Server-rendered pages (Python) | **TypeScript + React (Recommended)**: matches R.2 (row "Frontend: TypeScript + React (PROPOSED)" now approved; DR-051, erratum RC-080) |
| Q-2 API style | Follow the architecture exactly (Recommended); Adjust where tools prefer it | **Follow the architecture exactly (Recommended)**: same addresses as Part N.2, including action routes such as `POST /revisions/{id}:submit` (DR-051) |
| Q-3 passkey | In the first web UI, off by default (Recommended); Later | **In the first web UI, off by default (Recommended)** (DR-051) |

## 2026-12-06 — open points from the independent packet review (PR-S2E-001, PR-S2E-002), question card answered before 18:40 IST (recorded in 0417960, 18:40:25)

| Item | Question as asked (summary) | Decision (option chosen) |
|---|---|---|
| Local credential (PR-S2E-001) | Install key + launcher (Recommended); Local-only, no key; Passkey always required | **Install key + launcher (Recommended)**: "At install a secret key is saved in your Windows profile (encrypted to your account). A 'PEEP' shortcut opens the browser with a one-time link that sets a session. Other accounts can't read the key. Passkey stays an optional extra lock." (DR-051; N.2/N.3 OIDC applies to the OIDC mode only, erratum RC-081) |
| OD-12 first user and workflow | PE designer (Recommended); System architect; Defer to UI-02 | **PE designer (Recommended)**: screens built around designing a power stage (WF-05/06): structure, parameters, calculations, freeze |
| OD-LIB-1 vocabulary governance | Defer to library work (Recommended); Controlled vocabulary now; Free text with synonyms | **Defer to library work (Recommended)**: nothing in the API or first UI uses library vocabulary; decided before the reuse library is built (S5) |
| DR-015, DR-036, OI-041 | Defer each to where it's used (Recommended); Decide them now | **Defer each to where it's used (Recommended)**: DR-015 (fidelity levels) before the first method package (S2-METH); DR-036 (reuse rules) before the reuse library (S5); OI-041 (organisation role mapping) when multi-user mode comes. Each stays a proposal until then. |

Recorded in `register_data.py` (OD-12, OD-LIB-1, OI-041, DR-015, DR-036, OD-TEN-2 rows; new DR-051; errata RC-080,
RC-081), `docs/adr/DR-051.md`, `docs/adr/DR-036.md`, and pinned by text in `tests/contracts/test_registers_in_sync.py`.
The packet changes these answers cause are in `S2_PLAN_AND_PACKET.md` revision 0.2, which goes back to the owner for
approval (PR-S2E-011).

## 2026-12-06 — S2 plan revision 0.2, question card answered before 18:43 IST (recorded in 03bb8cc, 18:43:42)

| Item | Question as asked (summary) | Decision (option chosen) |
|---|---|---|
| `S2_PLAN_AND_PACKET.md` revision 0.2 | Approve revision 0.2 (Recommended); Show me the plan first | **Approve revision 0.2 (Recommended)**: sign-in by install key + launcher (FORBIDDEN on refusal); tests for the N.2 conventions; S2-entry items decided or deferred as above; PT-09 stays the owner's LAN check; PT-03 pending until S2-RUN |

## 2026-12-06 — DR-035, question card answered before the commit that adds this section (review r2, PR-S2E-103)

| Item | Question as asked (summary) | Decision (option chosen) |
|---|---|---|
| DR-035 applicability criteria C1–C9 in K3 (reuse library) | Defer to reuse library work (Recommended); Decide it now | **Defer to reuse library work (Recommended)**: stays a proposal; decided before the reuse library is built (S5), together with DR-036 |

Recorded in `register_data.py` (DR-035 row), `docs/adr/DR-035.md`, packet §2a, and pinned in
`tests/contracts/test_registers_in_sync.py`. Time correction (PR-S2E-101): the §3 and §4 headings earlier said
"about 18:45" and "after 18:45", later than their recording commits; they now give the commit times as upper bounds.
