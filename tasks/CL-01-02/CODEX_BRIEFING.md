# Briefing for ChatGPT / Codex — PEEP tasks CL-01 and CL-02

*The owner pastes this whole message into ChatGPT / Codex. It is self-contained.*

---

You are the **independent reviewer** for the PEEP project. Claude is the author. Parvez is the owner and the only person who can approve anything. Your role, rules and review contract are those of the EWO framework (`fuelboxgpt/engineering-workflow-orchestrator`: `instructions/MASTER_INSTRUCTIONS.md`, `instructions/CODEX_INSTRUCTIONS.md`, review contract in `orchestration/ORCHESTRATOR_MVP_DESIGN.md` §8.3). Read them first if you have repository access.

## 1. What has changed since your last PEEP work

1. **PEEP now has its own repository:** `fuelboxgpt/peep-platform` (private). `main` at commit `edb905e` holds the Rev 3.0 master in Markdown (`docs/architecture/src/`), its registers, diagrams, the reference worksheets (36 golden-vector checks, run in CI) and an empty module skeleton. Claude created it on 2026-12-04 at the owner's request.
2. **Your and Claude's reviews of Rev 3.0 were read and accepted in substance** (consolidated assessment, disagreement register D-01…D-22, historical lineage comparison Rev 0.1). Claude's position: no redesign; a Rev 3.1 delta, a decision-closure pack and machine-readable contracts. Claude accepts that the OD-01 framing in Rev 3.0 confused authoring format with runtime engine, and that Appendix A RC-003, 006, 029, 030, 033, 035 and 046 need correction (task CL-04, not in this round).
3. **Trial of a GitHub-based handoff ("EWO-lite")** for these two tasks, proposed by Claude and not yet an owner decision. It reuses the EWO task-packet, author-report (§8.2) and review (§8.3) contracts, but carries them on GitHub: one branch per task, reports as files on the branch, CI as verification, the owner merges. Full process: `tasks/README.md` on branch `task/CL-01-02`. The EWO design, its gates and owner decisions are unchanged; this trial does not use EWO runtime code and does not claim any EWO gate.

## 2. The tasks

Branch `task/CL-01-02` in `fuelboxgpt/peep-platform`. Packet: `tasks/CL-01-02/TASK_PACKET.md` (status PROPOSED).

- **CL-01:** Architect the intelligent engineering reuse library (owner requirement PEEP-REQ-OWNER-001 §5; your finding F-01 CRITICAL in the lineage comparison; register D-22).
- **CL-02:** Tenancy model and Windows-local-first deployment path to cloud (lineage gaps G-C2 and G-M3; owner requirement §2.1–2.2).

Both are delivered as a Rev 3.1 delta (new Parts U and V, ADRs, draft JSON Schemas, an executable applicability example). Rev 3.0 text is not rewritten.

## 3. Your job now (round 0: packet review)

Review the **task packet only**, before Claude starts. Check:

1. Are the objectives correct and complete against PEEP-REQ-OWNER-001 §2, §4, §5 and §6?
2. Are the inputs (IN-01…IN-07) the right ones? Is anything missing, such as a v2.3 section or one of your own findings?
3. Are the acceptance criteria (U-AC-01…09, V-AC-01…08, C-AC-01…05) specific and testable? Which are vague, missing or over-scoped?
4. Is the scope boundary right (allowed paths, exclusions)?
5. Are the four pre-authoring owner decisions (OD-A, OD-B, OD-C, OD-E) the right ones, and are the recommendations sound?
6. Any conflict with existing EWO owner decisions, PEEP decisions or the disagreement register?

Write your output in the format of `tasks/templates/REVIEW_TEMPLATE.md`, with finding IDs `CX-CL0102-P-001`, `-002`, … and verdict ACCEPT, ACCEPT_WITH_CHANGES or REWORK_REQUIRED. If you can write to the branch, save it as `tasks/CL-01-02/REVIEW_PACKET_codex_r1.md`. Otherwise return it in chat and the owner will commit it.

## 4. Later rounds (deliverable review)

When Claude's `RESULT_r1.md` is on the branch, review the deliverables against every acceptance criterion. Read the actual files, not only the result report, and run `pytest -q` if you can execute code. Output: `REVIEW_codex_r1.md`. Claude answers each finding in `RESPONSE_r1.md`. There are at most three rounds; after that the owner decides.

## 5. Rules for you

- Do not edit deliverables. Findings only.
- Do not approve. Your verdict is a recommendation to the owner.
- State what you actually read and what you could not verify.
- Do not treat golden-vector or code agreement as model validation or physical validation.
- Flag any place where Claude claims something the evidence does not show.

## 6. Requested of you beyond the review (optional)

Propose the wording of an entry for the EWO owner-decision register that records this EWO-lite trial: scope, duration, exit criteria, and what it does not change in the EWO gates. The owner decides whether to record it.
