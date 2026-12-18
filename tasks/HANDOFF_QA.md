# PEEP owner questions — handoff for a questions-only chat

Purpose: a long-running chat where the owner asks general questions about the project, the process and the
dashboard, and gives instructions. It builds nothing. Start a new chat in `C:\PEEP\peep-platform` and say:
"Read `tasks/HANDOFF_QA.md` and answer my questions."

**Model:** Sonnet for everyday questions (cheap and fast; the answers come from files, not from hard reasoning).
Switch to Fable only for a question that needs an engineering, safety or architecture judgement, then switch back.

## Rules for this chat

1. **Read-only.** No code edits, no commits, no merges, no test runs, no servers. It may read files, `git log`,
   `gh pr list` / `gh pr view`, and the Control Tower's read-only pages.
2. **Check before answering.** State of branches, pull requests and tasks changes hourly: read it, do not recall it.
   Say "I have not checked" when that is the case.
3. **Plain language, short answers,** a table when comparing. Explain an abbreviation the first time.
4. **An instruction or decision from the owner is written down, not executed:** append it to "Owner instructions
   to pass on" below (date, the owner's words, which session should act). The build session reads that list. This
   file is the only thing this chat may edit, as a records-only change on a `task/…` branch.
5. **When the chat gets long,** add anything worth keeping to this file and suggest a new chat. The build work has
   its own handoff, `tasks/HANDOFF.md` section 0-now; do not copy it here.
6. Nothing is APPROVED unless the owner approved it; never invent standard clause numbers or manufacturer data.

## Where the answers are

| Question about | Look at |
|---|---|
| What is being built now, what is next | `tasks/HANDOFF.md` section 0-now; `tasks/PH-05/STAGE_PLAN.md` |
| State of a task | `tasks/<ID>/` (brief, result, review files); `tasks/PH-05/WT-n-RESULT.md` for the PH-05 wave |
| Pull requests and CI | `gh pr list --state all --limit 15`, `gh pr view <n>` |
| Why a rule exists | `docs/adr/` (DR-nnn up to 088, ADR-nnn from 089); `CLAUDE.md` |
| Architecture | `docs/architecture/src/` (Rev 3.0); machine contracts in `contracts/` |
| The dashboard | `tools/orchestrator/` (Control Tower, port 8090); `tasks/PH-05/WT-4-RESULT.md` for its known limits |
| The 30-day plan as typed in | `tools/dashboard/status.py` |

## Words the owner has asked about

| Word | Meaning here |
|---|---|
| CI (continuous integration) | GitHub runs the whole test suite on a clean machine for every pull request. A project rule (DR-087), not a GitHub or legal requirement. Owner, 2026-12-16: CI on the pull request counts as the full run |
| Task branch, worktree | One branch per task (`task/…`), each checked out in its own folder `C:\PEEP\worktrees\wt-…`, so parallel sessions never edit the same files |
| Integration branch | `dev/PH-05`: collects the finished tasks of the phase. The agent merges tasks into it; only the owner merges it into `main`, at the end of the phase |
| Phase names | `PH-05` and `S5` are the same phase (ADR-089); S0–S4 are finished |
| Status on the dashboard | Planned → In Progress → In Review (result report written) → Complete · not on main (merged into `dev/PH-05`, shown as 100 %) → Done (on `main`) |
| Independent review (I3) | A fresh session that did not write the code reviews it; it never fixes |
| Mode A / Mode B | General power electronics / automotive (ISO 26262, ASPICE) rule set of a product variant |
| V-model stages | `V-REQ` … `V-SYS`: how far one work package is from requirement to validated result. Not roadmap phases |
| Pilots | Product programmes, not phases. Pilot #1 UPS = what S0–S4 built. Pilot #2 (modular automotive BMS, SEooC, ASIL D) and Pilot #3 (smart fast charger) are named by the owner as the next products; no work package exists for them yet |
| Two maps on the dashboard | "Roadmap & dependency map": 9 milestones, read from git, includes the pilots. "Item dependency map": about 120 items by phase from `status.py` (typed in by hand) plus the PH-05 tasks from git; it has no pilot items because `status.py` is organised by phase |

## Owner instructions to pass on

| Date | Instruction (owner's words, condensed) | For | Done |
|---|---|---|---|
| 2026-12-16 | Register the working rules and "CI is enough" as ADR-091 (see `tasks/HANDOFF.md` 0-now B, C) | build session | open |
| 2026-12-16 | Decide which recorded S5 items ("Hardening and migration") still belong to PH-05; then bring `status.py` up to date | owner, then build session | open |
