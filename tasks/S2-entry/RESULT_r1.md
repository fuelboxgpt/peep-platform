# S2-entry — result round 1 (answer to `PREREVIEW_claude_r1.md`)

| Field | Value |
|---|---|
| Author | Claude (Opus 5.5), 2026-12-06 |
| Branch / commits | `task/S2-entry`: fixes in 0417960; owner approval of plan rev 0.2 and this report in the next commit |
| Review r1 verdict | REWORK_REQUIRED (2 MAJOR, 7 MINOR, 3 OBSERVATION) |
| Suite | Local `PEEP_REQUIRE_DB=1 pytest -q`: **764 passed**; `ruff check src tests migrations tools` clean. CI: see the run on this report's commit (cited in the PR) |

| Finding | Response | Fix |
|---|---|---|
| PR-S2E-001 MAJOR (local credential undefined) | ACCEPTED; put to the owner | Owner chose "Install key + launcher" (DECISIONS.md). DR-051 records it; erratum RC-081 records that N.2/N.3 OIDC applies to the OIDC mode only; packet §3 and criterion 6 now name the credential (install key in the Windows profile, DPAPI CurrentUser; one-time login link; HttpOnly SameSite=Strict session), the refusal code (`FORBIDDEN`; the catalogue has no separate unauthenticated code) and the tests. OD-TEN-2 row states the credential. The API agent was told before it built the identity code. |
| PR-S2E-002 MAJOR (S2-entry items missing) | ACCEPTED; put to the owner | New packet §2a. Owner: OD-12 APPROVED (PE designer, WF-05/06); OD-LIB-1 deferred to S5; DR-015 deferred to S2-METH start; DR-036 deferred to S5; OI-041 deferred to multi-user mode. Register rows and DR-036.md updated (gates keep "Rev 3.x planned S2 entry" as history). |
| PR-S2E-003 MINOR (N.2 conventions untested) | ACCEPTED | Criterion 11: `/api/v1`, ETag/If-Match → 409 REVISION_CONFLICT, Idempotency-Key → 422 IDEMPOTENCY_KEY_REUSED, RFC 9457 Problem Details (`code`, `correlation_id`, `field_errors`), cursor pagination, `{value, unit}`; each with positive and negative tests. |
| PR-S2E-004 MINOR (PT-09 / worksheet wording) | ACCEPTED | Criterion 5: "bind-address check"; PT-09 stays the owner's LAN scan. Criterion 8: F.11 counts through the API; PT-03 pending until S2-RUN. |
| PR-S2E-005 MINOR (Q-1…Q-3 not in registers) | ACCEPTED | DR-051 (register + `docs/adr/DR-051.md`); erratum RC-080 for R.2. |
| PR-S2E-006 MINOR (times; CL-04b/GD-01 DECISIONS claim) | ACCEPTED | DECISIONS.md rewritten: commit times are the upper bounds (before 15:09, before 15:21, before 18:40 — corrected in round 2, PR-S2E-101; the first version of this line said "after 18:45", which was wrong); the wrong "about 15:50" is called out. The claim now says the packet answers are recorded in each task's own DECISIONS.md on its branch (GD-01: 707779b; CL-04b: being written by its agent). |
| PR-S2E-007 MINOR (handoff stale) | ACCEPTED | `tasks/HANDOFF.md` updated (current state, decisions, 764 tests, dashboard generator path, usage-limit note). |
| PR-S2E-008 MINOR (status.py numbers) | ACCEPTED | CL-11d 617; S1-R "#13"; CL-11e "#10 #11"; S1-CX "#15 #16" with PR #17 shown as waiting for the owner; gate GD "1 of 2" (OD-01a belongs to GA). |
| PR-S2E-009 MINOR (status.py stale / inconsistent) | ACCEPTED | Decisions and task rows refreshed; rule stated in the docstring ("info" = OBSERVATION; re-check rounds count only findings still open or new) and applied (CL-11a r2, CL-11c r4, CL-11e r2, r3 now 1); CL-01-02 packet rounds added (r1: 5 MAJOR, 2 MINOR; r2: 1 MAJOR still open, P-004); S2-entry pre-review r1 added. |
| PR-S2E-010 OBS (pins weak) | ACCEPTED | New `test_register_rows_state_the_owner_choice` (12 cases) pins the chosen option by text, incl. RC-062, RC-080, RC-081, DR-051. Revert check: OD-TEN-1 "Docker Desktop" → "Podman Desktop" fails (3 failed); restored, 55 passed. |
| PR-S2E-011 OBS (re-approval; GE source) | ACCEPTED | GE now cited from S1 Rev 0.2 §9.1 (EWO repo source PDF) with its items Q-12, Q-13, Q-17, OD-06. Plan rev 0.2 put to the owner: **approved** (DECISIONS.md). |
| PR-S2E-012 OBS (status.py docstring / statuses) | ACCEPTED | Docstring states PLAN_START day 0 = 5 Dec; CL-04b and GD-01 now IN_REVIEW in TASKS (matches ACTIVE in GRAPH). Unused week fields kept (harmless). |

## Author self-check (tasks/README.md)

1. **Requirements vs sources.** Every packet change traced to the finding and to N.2, N.3, N.7, V.4, V.6, S1 Rev 0.2 §9.1; the two decisions only the owner could make were put to him before changing the packet.
2. **Claims vs code.** Register rows, DR-051.md, DR-036.md and the generated files re-read; `build_registers.py` reproduces them (sync tests pass).
3. **Tests through the real path.** Pins run against `register_data.py` and the regenerated files; revert check above.
4. **Owner decisions word for word.** Card option labels and descriptions copied into DECISIONS.md; DR-051 decision text quotes the credential description.
5. **Sweep.** All register rows gated "S2 entry" handled (OD-12, OD-LIB-1, OI-041, DR-015, DR-036; DR-051 is new and closes at S2 entry); status.py numbers re-checked against the reviewer's merge-by-merge counts.
