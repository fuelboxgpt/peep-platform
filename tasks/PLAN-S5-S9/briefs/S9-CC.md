# S9-CC — Engineering change (WF-13) and multi-product scale

| Field | Value |
|---|---|
| Stage / stream | S9 / A |
| Branch | `task/S9-CC` from `dev/S9` after S5-REVIEW and S6-REVIEW |
| Risk / build / review | medium / `builder-light` (Sonnet) / `task-reviewer` (Opus) · 1.0 d |
| Reserved | ADR-128–129 · OI-306–310 · RC-257–259 · migration 0058 |
| Brief status | DRAFT — needs card A-4 (who is the change board) |

## Goal
O.14 WF-13 complete: change request → impact preview → board triage with change class → DRAFT child revision →
re-established evidence → freeze. Plus the S9 "multi-product scale" benchmark.

## Scope in (sources)
- `chg.change_request` with transitions SUBMITTED → TRIAGED → ACCEPTED / REJECTED → IMPLEMENTED → CLOSED;
  `chg.impact_report` (RECORD) from the existing impact preview (P.4); change class per P.5 (CC-1…).
- Preconditions: base FROZEN or RELEASED. Failure rule: an impact report with an unresolved dependency cannot pass to
  IMPLEMENTED. Gates G-CCB (acceptance) and G-CHG-VER (affected evidence re-established or justified).
- Child revision through the existing `create_draft` (copy-on-write); compensation = child REJECTED.
- Events ChangeRequestAccepted, ImpactComputed through the outbox.
- Scale benchmark: FIXTURE set of 10 products × 5 revisions each (sizes stated in the report), reads p95 vs
  NFR-004; message broker only "if triggered" (R.2) — report whether the trigger is met, do not build one.

## Scope out
A broker; multi-site; notifications beyond the outbox event.

## Files
`src/peep/workflow/change*.py`, routes `changes.py`, migration 0058, `tools/bench/scale_*.py`,
`tests/db/test_s9cc_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 illegal transition accepted | LS-14 | `tests/db/test_s9cc_api.py::test_every_illegal_transition_refused` (parametrised) | PATCH state | coded refusal, DB check too |
| KB-2 IMPLEMENTED with unresolved impact | LS-09 | `...::test_unresolved_dependency_blocks_implemented` | PATCH | refused |
| KB-3 CR on a DRAFT base | LS-12 | `...::test_cr_needs_frozen_base` | POST | refused with code |
| KB-4 two triages at once | LS-13 | `...::test_concurrent_triage_one_wins` | parallel PATCH with If-Match | one 2xx, one 412/409 |
| KB-5 author approves own CR (Mode B) | LS-14 | `...::test_mode_b_ccb_not_requester` | PATCH accept | `APPROVAL_POLICY_VIOLATION` |
| KB-6 tenant leak | LS-04 | `...::test_second_tenant_cannot_read_cr` | GET | 404 |

## Probes
P3, P6, P8 (CR → child draft → impact-driven reruns → freeze).

## Done when
1. One CR walks the whole WF-13 path in a test; G-CCB and G-CHG-VER enforced.
2. Six shared tests pass; planted defects KILLED; scale report with measured numbers.
