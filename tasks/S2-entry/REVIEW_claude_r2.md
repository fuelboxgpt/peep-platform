# Review: S2-entry, round 2 (independent Claude agent)

Committed by the author verbatim from the independent agent's report (the agent reviews only and does not commit).

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (step 6a). I did not write this work. |
| Date | 2026-12-06 |
| Branch / commit | `task/S2-entry` @ 03bb8cc (diff 77ac217..03bb8cc: 0417960, 03bb8cc) |
| Inputs read | CLAUDE.md; tasks/README.md; PREREVIEW_claude_r1.md; RESULT_r1.md; DECISIONS.md; the full diff; S2_PLAN_AND_PACKET.md rev 0.2; HANDOFF.md; register_data.py and the generated T/Appendix A/CSV files; docs/adr/DR-051.md, DR-036.md, DR-035.md; test_registers_in_sync.py; tools/dashboard/status.py; N_contracts.md N.2/N.3/N.7; V_tenancy_deployment.md V.4/V.5/V.6; R.2; DCP-001 §8; contracts/errors/error_codes.json; docker-compose.yml; S1 Rev 0.2 §9.1 (pdftotext, EWO baseline); PEEP_Registers_Rev3.0.xlsx (to check the "Rev 3.0/3.1 planned" history labels); `task/GD-01` (c96323f) and `task/CL-04b` (ef5ccbf) DECISIONS.md; PR list and CI runs via REST |
| Verdict | **ACCEPT_WITH_OBSERVATIONS**. All twelve r1 findings are closed or closed in substance. Four new MINOR findings should be fixed before the PR. 101, 102 and 104 are text fixes. 103 needs one owner answer, and it does not block CL-07b, DEP-01 or UI-01. |

## Validation run

| Check | Result |
|---|---|
| `PEEP_REQUIRE_DB=1 pytest -q` (own PostgreSQL 16, port 5549) | **764 passed** (61 s) |
| `ruff check src tests migrations tools` | All checks passed |
| `python3 registers/build_registers.py` (from docs/architecture) | Only `PEEP_Registers.xlsx` changed. Cell-by-cell comparison with HEAD: 0 differences in all 13 sheets, so only the save timestamp changed. Reverted. |
| CI | 03bb8cc: run 47653744204 `ci` success. The log shows "All checks passed!" and "764 passed". 0417960: run 47653414371 success. |
| `tools/dashboard/status.py /tmp/dash2` | Runs and writes the 7 JSON files |

## Closure of round 1 findings

| ID | Claimed | Verified | Evidence |
|---|---|---|---|
| PR-S2E-001 | Closed | **Closed** | DECISIONS.md §3 records the owner's "Install key + launcher" choice. DR-051 item 4 and RC-081 (N.2/N.3 OIDC applies to the OIDC mode only) are in place. Packet §3 and criterion 6 now name the credential (DPAPI install key, one-time link, HttpOnly SameSite=Strict cookie), the code `FORBIDDEN` (403 in error_codes.json; the catalogue has no unauthenticated code) and the tests for each path. OD-TEN-2 row updated. See PR-S2E-106 for one gap that remains. |
| PR-S2E-002 | Closed | **Closed in part** | §2a covers OD-12, OD-LIB-1, OI-041, DR-015 and DR-036. Registers and DR-036.md match DECISIONS.md. **DR-035** (PROPOSED, gate "S2 entry") is missing; see PR-S2E-103. |
| PR-S2E-003 | Closed | **Closed** | Criterion 11 covers `/api/v1`, ETag/If-Match → 409 REVISION_CONFLICT, Idempotency-Key → 422 IDEMPOTENCY_KEY_REUSED, RFC 9457 `code`/`correlation_id`/`field_errors`, cursor pagination and `{value, unit}`. Each has a positive and a negative test. All match N.2, N.7 and the catalogue. |
| PR-S2E-004 | Closed | **Closed** | Criterion 5 says "bind-address check" and keeps PT-09 as the owner's LAN scan. Criterion 8 uses the F.11 counts, and PT-03 is pending until S2-RUN. See PR-S2E-104 for the other compose ports. |
| PR-S2E-005 | Closed | **Closed** | DR-051 is in the register, `docs/adr/DR-051.md` and T.1. RC-080 covers R.2. Pinned by text. |
| PR-S2E-006 | Closed | **Closed for the two old sections; the defect recurs** | Sections 1 and 2 now use the commit time as the upper bound (50daff6 15:09:05, 77ac217 15:21:03). CL-04b and GD-01 now have DECISIONS.md on their branches. The new sections 3 and 4 repeat the defect; see PR-S2E-101. |
| PR-S2E-007 | Closed | **Closed in part** | HANDOFF.md was updated in 0417960 but is stale at HEAD; see PR-S2E-102. |
| PR-S2E-008 | Closed | **Closed** | The values are now CL-11d 617, S1-R "#13", CL-11e "#10 #11" and S1-CX "#15 #16", with gate GD at 1 of 2. All checked against `gh api …/pulls` and DCP-001 §6. |
| PR-S2E-009 | Closed | **Closed** | The `info` rule is stated in the docstring and applied: CL-11a r2, CL-11c r4, CL-11e r2 and r3 now show 1. CL-01-02 packet r1 (5 MAJOR, 2 MINOR) and r2 (P-004 still open, REWORK_REQUIRED) match REVIEW_PACKET_codex_r1/r2. The S2-entry pre-review row (0/2/7/3) is right. The decision rows are refreshed. |
| PR-S2E-010 | Closed | **Closed** | `test_register_rows_state_the_owner_choice` has 12 cases and catches changed option text (revert checks below). Remaining gaps are noted in PR-S2E-107. The optional "owner (all roles, V.4)" note for OD-TEN-2/OD-12 was not added. That is acceptable. |
| PR-S2E-011 | Closed | **Closed** | GE is cited from S1 Rev 0.2 §9.1. I checked it against the PDF: "Q-12 source of v_dc; Q-13 method package ID; Q-17 writes during IN_REVIEW; OD-06 runtime pins if a RELEASE freeze must succeed", with OD-06 before the first RELEASE freeze. Rev 0.2 was put to the owner and approved (DECISIONS.md §4). |
| PR-S2E-012 | Closed | **Closed in part** | The docstring is fixed. CL-04b and GD-01 show IN_REVIEW in TASKS and ACTIVE in GRAPH. CL-07b has the same mismatch, which is new; see PR-S2E-105. |

## New findings

| ID | Severity | Location | Finding | Evidence | Correction |
|---|---|---|---|---|---|
| PR-S2E-101 | MINOR | DECISIONS.md §3 and §4 headings; RESULT_r1.md PR-S2E-006 row | The defect that PR-S2E-006 corrected appears again in the new sections. §3 says "recorded about 18:45 IST", but its recording commit 0417960 is dated 18:40:25. §4 says the approval was "answered after 18:45 IST", but the commit that records it, 03bb8cc, is dated 18:43:42, so that is impossible. RESULT_r1 repeats "after 18:45". Across records: S2-entry DECISIONS says the CL-04b/GD-01 packet cards were answered before 15:21. The DECISIONS.md files on both of those branches say "about 15:30 IST", and GD-01's file was committed in 707779b at 15:23:38, which is earlier than the time it states. HANDOFF also says "~15:30". | `git log --format='%h %ci'`; `git show origin/task/GD-01:tasks/GD-01/DECISIONS.md`; same for CL-04b | Use the rule the file states. §3: "answered before 18:40 IST (recorded in 0417960, 18:40:25)". §4: "answered before 18:43 IST (recorded in 03bb8cc, 18:43:42)". Fix RESULT_r1 to match. Ask the CL-04b and GD-01 authors to correct "about 15:30" to "before 15:21 (77ac217)" for the approval card, or state the time of each question card separately. |
| PR-S2E-102 | MINOR | tasks/HANDOFF.md §4, §5 | The handoff was last changed in 0417960, before the owner approved rev 0.2. At HEAD it still says rev 0.2 is "PROPOSED" and that "re-review and owner approval of rev 0.2 next". The S2-entry row cites commit 77ac217. "Last updated 19:00 IST" is later than the commit that wrote it (18:40:25). PR #17 has since been merged (13:15:29Z = 18:45 IST), so "if the owner merged it" is out of date. | `git log -- tasks/HANDOFF.md`; `gh api …/pulls` | Update the handoff at the head of the branch: rev 0.2 APPROVED, current commit, PR #17 merged, this review r2. Give a time that is not later than the commit. |
| PR-S2E-103 | MINOR | S2_PLAN_AND_PACKET.md §2a; register DR-035 | One register item gated "S2 entry" is still not handled. DR-035 "Applicability criteria C1–C9 in K3" is PROPOSED with closure gate "S2 entry" in register_data.py, T.1 and docs/adr/DR-035.md. RESULT_r1's sweep says "All register rows gated 'S2 entry' handled". It does not block tasks 1–3, because it is part of the reuse library, like DR-036. | `grep "S2 entry" register_data.py` → DR-035, OD-12 and DR-051 remain; DR-035 status PROPOSED | Put DR-035 to the owner by card, probably with the same "defer to reuse library work (S5)" as DR-036. Record the answer in DECISIONS.md, the register, DR-035.md and §2a, and pin it. A §2a row added because of an owner answer needs only that answer, not a new approval of the whole packet. |
| PR-S2E-104 | MINOR | Packet §2 row 2 (DEP-01), criterion 5; docker-compose.yml | Criterion 5 covers only the API and UI. The existing compose file publishes PostgreSQL on all interfaces (`"5432:5432"`, password `peep-dev-only`) and MinIO on 9000/9001. V.5 says the database port is bound to 127.0.0.1 and that MinIO is not needed locally (filesystem adapter, DR-042/OI-050). V.6 PT-09 requires "No PEEP port reachable". As written, DEP-01 would pass criterion 5 and then fail the owner's PT-09. "Listen on 127.0.0.1 … check from the container network" is also imprecise: V.6 says *published* only on 127.0.0.1:8080. Inside its container the app must listen on 0.0.0.0, or the port publish does not work. | docker-compose.yml lines 9 and 17; V.5 "Database" and "Object store" rows; V.6 `app` line and PT-09 | Extend DEP-01 and criterion 5: every published port in the local compose is bound to 127.0.0.1, or the service is not published at all. Drop MinIO from the local stack or keep it unpublished. Add a config test that parses docker-compose.yml. State the bind check as "host publish address 127.0.0.1; a connection to the host's non-loopback address is refused". |
| PR-S2E-105 | OBSERVATION | tools/dashboard/status.py | (1) CL-07b shows IN_REVIEW in TASKS but PLANNED in GRAPH, the same class as PR-S2E-012. (2) CL-04b, GD-01 and CL-07b show IN_REVIEW while their waiting text says "Being built". (3) S1-CX's waiting text "Codex r2 review file: PR #17 (your merge)" is stale; #17 is merged. (4) DR-035 is absent (see 103). | Code lines 99–107, 164–189; PR list | Align the GRAPH state for CL-07b. Use a state that means "being built", or keep IN_REVIEW only for tasks under review. Refresh the #17 text. |
| PR-S2E-106 | OBSERVATION | Packet §3, criterion 6; DR-051 item 4 | The API compares the install key "in constant time", so the server side holds a copy of the key or a hash of it. The packet does not say where that copy lives or how it gets into the Linux container. The claim "other accounts can't read the key" depends on this. V.5 gives a pattern: a DPAPI-protected file mounted read-only, or Docker secrets. A DPAPI blob cannot be decrypted inside a Linux container. | V.5 "Secrets" row; DR-051 item 4 | In CL-07b/DEP-01, state the server-side storage: preferably only a hash of the key, delivered as a Docker secret or a mounted file that the launcher writes. Record it as a NEW item if it goes beyond V.5. |
| PR-S2E-107 | OBSERVATION | test_registers_in_sync.py | The new pins check the chosen text but not the new gates. I changed OD-LIB-1's gate back to "S2 entry" and DR-015's to "S9 start", regenerated, and both times 55 tests passed. DR-051 is pinned only for "TypeScript + React". Its items 2–4 (N.2 colon routes, passkey off by default, install key) are not pinned in DR-051 itself; the install key is pinned through the OD-TEN-2 row. OD-12 is not in OWNER_RECORD. | Revert checks below | Optionally add OWNER_RECORD rows for OD-12 (APPROVED), OD-LIB-1/OI-041 (OPEN with the new gate) and DR-015/DR-036 (PROPOSED with the new gate), in the same form as OD-05. Add text pins for DR-051 items 2–4. |

## Revert checks

Each edit was made in register_data.py and then regenerated, so the sync tests pass and only the pin is tested. Every change was restored with `git checkout`, and the working tree is clean afterwards.

| Change | Result |
|---|---|
| OD-TEN-1 "Docker Desktop" → "Podman Desktop" | 1 failed (`OD-TEN-1:Docker Desktop`). Without regenerating: 3 failed, matching RESULT_r1. |
| OD-12 "PE designer" → "System architect" | 1 failed (`OD-12:PE designer`) |
| OD-TEN-2 "…optional passkey" → "…password" | 1 failed |
| OD-TEN-2 "install key in the Windows profile" → "password in…" | Fails; the 3 failures seen without regenerating include the pin |
| DR-051 status APPROVED → PROPOSED | 1 failed (ADR file status check) |
| DR-051 "off by default" → "on by default" | **55 passed** (not pinned) |
| OD-LIB-1 gate "S5 entry…" → "S2 entry" | **55 passed** (not pinned) |
| DR-015 gate "S2-METH start" → "S9 start" | **55 passed** (no DR-015.md file, no pin) |

## Status check

| Item | Result |
|---|---|
| DECISIONS.md vs registers, word for word | Matches. OD-12 "PE designer, WF-05/06". OD-LIB-1 "DEFERRED to reuse library work", S5. DR-015 "S2-METH". DR-036 "S5". OI-041 "multi-user mode". OD-TEN-2 credential. DR-051 items 1–4. RC-080/081. DR-051 item 4 restates the card text in the third person rather than quoting it exactly; the meaning is the same. The "Rev 3.0/3.1 planned S2 entry" history labels are right: DR-015, OD-12 and OI-041 are in the Rev 3.0 register xlsx, and OD-LIB-1, DR-035 and DR-036 come from the Rev 3.1 delta. |
| Nothing APPROVED without the owner | True. OD-12, DR-051, RC-080 and the rev 0.2 packet status are each backed by a DECISIONS.md section. Deferred items keep PROPOSED/OPEN. The times are wrong (101). |
| RC numbering | RC-080/081 avoid CL-04b (RC-063+) and GD-01 (RC-070+). No clash now. |
| Plan rev 0.2 criteria | Testable and consistent with N.2, N.7 (FORBIDDEN 403, REVISION_CONFLICT 409, IDEMPOTENCY_KEY_REUSED 422 in the catalogue), V.4 (LOCAL_SINGLE_USER, 127.0.0.1), V.6 (PT-03, PT-09) and DR-051. Exceptions are 104 (other compose ports) and 106 (server-side key storage). GE matches S1 Rev 0.2 §9.1. |
| status.py facts | Corrected numbers verified against merge history, PR list, DCP-001 §6 and the review files. New rows (S2-PLAN-0.2, PACKETS, DR-051, OD-12, S2-DEFER, OD-LIB-1 deferred, CL-01-02 packet rounds, S2-entry pre-review) match the records. Small inconsistencies are listed in 105. |
| HANDOFF.md | Stale at HEAD (102). |
| CL-07b branch | Not on the remote, so I could not check RESULT_r1's claim that the API agent was told about DR-051 before it built the identity code. |
| Regression | None found. 764 tests pass locally and in CI, and ruff is clean. |
