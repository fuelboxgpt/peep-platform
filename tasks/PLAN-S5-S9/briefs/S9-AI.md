# S9-AI — AI use cases UC-AI-1…4 as proposals, behind evaluation gates

| Field | Value |
|---|---|
| Stage / stream | S9 / D |
| Branch | `task/S9-AI` from `dev/S9` after S8-VV merged |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 1.3 d |
| Reserved | ADR-130–131 · OI-311–315 · RC-260–262 · migrations 0059–0060 |
| Brief status | BLOCKED until card D-3 (data boundary and model provider) is answered |

## Goal
MOD-17: proposals that save engineering time without ever deciding (Q.8, DR-032). Each use case is switched on only
when its evaluation run meets the owner's threshold (OD-AI-1).

## Scope in (sources)
- Q.8 table: UC-AI-1 requirement extraction (source spans), UC-AI-2 datasheet parameter extraction (page refs; 100 %
  human review before APPROVED_FOR_DESIGN; OI-077 dual extraction of critical facts), UC-AI-3 impact-report explanation
  (faithfulness: no claim absent from the report), UC-AI-4 review checklist assistant.
- `ai.proposal`, `ai.prompt_template_version`, `ai.eval_run`; restricted DB identity that can only insert proposals
  (I-22); a proposal can never set approval (T-BOM-10, T-FW-14).
- Provider behind one interface; per card D-3 a recorded-response FIXTURE provider in tests; no customer data sent
  out until OD-008 is decided.
- Evaluation harness: labelled sets (FIXTURE until the owner's), metrics per Q.8, gate = threshold per use case;
  regression gating on model upgrade.

## Scope out
Autonomous edits; training; any write outside `ai.*` proposals.

## Files
`src/peep/ai/**`, routes `ai.py`, migrations 0059–0060 (incl. the restricted role), `tests/db/test_s9ai_*.py`,
`tests/fixtures/ai/*` (FIXTURE).

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 AI identity writes design data | LS-14 | `tests/db/test_s9ai_db.py::test_ai_role_cannot_write_outside_proposals` | SQL as AI role | permission denied on every non-`ai` table |
| KB-2 proposal promoted without human review | LS-14 | `tests/db/test_s9ai_api.py::test_proposal_cannot_approve_alternate_or_spec_fact` | API | refused |
| KB-3 use case enabled below threshold | LS-09 | `...::test_use_case_disabled_until_eval_passes` | API call to UC | refused with gate code |
| KB-4 model output with a value not in the source | LS-10 | `...::test_uc3_claim_absent_from_report_flagged` | UC-AI-3 with FIXTURE response | faithfulness failure recorded |
| KB-5 prompt injection from a document reaches a tool | LS-19 | `...::test_document_instructions_are_data` | UC-AI-1 on a FIXTURE spec with embedded instructions | only proposals, no other call |
| KB-6 data sent out against the boundary | LS-19 | `...::test_confidential_project_blocks_external_provider` | UC call on CONFIDENTIAL project | refused before any network call |

## Probes
P1, P2, P6, P8 (proposal → human accept → normal write path).

## Done when
1. Four use cases reachable, each behind its gate; eval report with metrics on the labelled (or FIXTURE) sets.
2. Six shared tests pass; planted defects KILLED; DR-032, OD-008, OD-AI-1, OI-077 rows from the owner answers.
