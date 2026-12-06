# S2-entry — result round 2 (answer to `REVIEW_claude_r2.md`)

| Field | Value |
|---|---|
| Author | Claude (Opus 5.5), 2026-12-06 |
| Review r2 verdict | ACCEPT_WITH_OBSERVATIONS (4 MINOR, 3 OBSERVATION); per the reviewer, 101–104 are fixed before the PR without another round |
| Suite | Local `PEEP_REQUIRE_DB=1 pytest -q`: **777 passed**; ruff clean; CI run cited in the PR |

| Finding | Response | Fix |
|---|---|---|
| PR-S2E-101 MINOR (times) | ACCEPTED | DECISIONS.md §3 "answered before 18:40 IST (recorded in 0417960, 18:40:25)", §4 "answered before 18:43 IST (recorded in 03bb8cc, 18:43:42)"; correction note added; RESULT_r1 line corrected with a note. The CL-04b and GD-01 authors are asked to correct "about 15:30" to "before 15:21 (77ac217)" on their branches. |
| PR-S2E-102 MINOR (handoff) | ACCEPTED | HANDOFF.md updated: rev 0.2 APPROVED, PR #17 merged, reviews r1+r2, CL-04b built and in review, CL-07b scope incl. key storage and ports; the header no longer states a clock time later than its commit. |
| PR-S2E-103 MINOR (DR-035) | ACCEPTED; put to the owner | Owner: "Defer to reuse library work (Recommended)". Register row, `docs/adr/DR-035.md`, packet §2a, DECISIONS.md §5; pinned. |
| PR-S2E-104 MINOR (compose ports) | ACCEPTED | Criterion 5 rewritten: every published compose port on 127.0.0.1 or unpublished (API/UI, PostgreSQL, others); MinIO dropped or unpublished per V.5; app listens on 0.0.0.0 in its container; config test parsing `docker-compose.yml`; non-loopback connection refused. The CL-07b author was told before finishing DEP-01. |
| PR-S2E-105 OBS (status.py) | ACCEPTED | CL-07b ACTIVE in GRAPH; S1-CX shows "#15 #16 #17" with no stale waiting text; DR-035 in the deferral row; S2-entry review r2 row added. Tasks being built keep state IN_REVIEW at step 0 "Build", which the page shows as "Build". |
| PR-S2E-106 OBS (key storage) | ACCEPTED | Packet §3 states that the server keeps only a hash of the install key, delivered as a Docker secret or read-only mounted file; the DPAPI copy stays on the Windows side; a NEW item if beyond V.5. The CL-07b author was told. |
| PR-S2E-107 OBS (pins) | ACCEPTED | OWNER_RECORD gains OD-12, OD-LIB-1, OI-041, DR-015, DR-035, DR-036, DR-051 (status word + gate codes); text pins for DR-051 items 2–4, DR-035, OI-041 and DR-015 gates. Revert checks: OD-LIB-1 gate back to "S2 entry" plus DR-051 "on by default" → 2 failed; restored → 68 passed. |

## Author self-check

1. Requirements vs sources: each change traced to the r2 finding and to V.5/V.6/DR-051; DR-035 put to the owner first.
2. Claims vs code: register, ADR files, generated files and pins re-run (`test_registers_in_sync.py` 68 passed).
3. Real path: pins run against `register_data.py` and regenerated files; revert checks above.
4. Owner words: DR-035 card option and description copied into DECISIONS.md.
5. Sweep: `grep "S2 entry" register_data.py` now leaves only OD-12 (APPROVED), DR-051 (APPROVED) and the "planned S2 entry" history notes.
