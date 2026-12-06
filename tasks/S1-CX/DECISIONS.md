# S1-CX (fixes for the Codex S1 stage review) — Owner decisions

## 2026-12-06 — question card in the Claude session, answered about 14:20 IST

**Context.** While sweeping the Codex finding class "decision record does not match the owner's record"
(`tasks/S1/REVIEW_codex_r1.md`, CX-S1-D-001/002), the author found that OD-05 (legacy WP3 key mapping, CP §4) is
still PROPOSED. S_roadmap S0 scope lists it among the decisions to close, and S0 acceptance requires every S1-blocking
decision to be APPROVED or explicitly deferred with a mitigation. DCP-001 never put it to the owner. S1 imports no v2.3
data, so nothing in S1 depends on it.

| Item | Question as asked | Decision (option chosen) |
|---|---|---|
| OD-05 legacy WP3 key mapping | "Defer to S5", "Approve now as proposed", or "Explain more first" | **Defer to S5 (Recommended)**: recorded as deferred to S5 (data migration), with the reason that S1–S4 import no v2.3 data. It stays PROPOSED; the owner decides it before S5 starts. |

Recorded in `docs/architecture/registers/register_data.py` (OD-05 row: closure gate "S5 entry", status
"PROPOSED; DEFERRED to S5") and the generated registers.
