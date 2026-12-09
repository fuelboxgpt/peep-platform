"""Apply the 9 Dec stage-review state to tools/dashboard/status.py. Usage: patch_status.py <status.py> <phase: interim|final>"""
import sys, re
p, phase = sys.argv[1], sys.argv[2]
s = open(p, encoding="utf-8").read()
def once(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)
final = phase == "final"
st = ("IN_REVIEW", 4) if final else ("IN_REVIEW", 2)
ui = ("IN_REVIEW", 4) if final else ("IN_REVIEW", 0)
# tasks
once('    ("CL-08", "Product cybersecurity and standards placeholders"',
     f'''    ("S2-ST", "Fixes for the whole-stage review of S2 (12 findings)", "S2", "S2 build", "{st[0]}", {st[1]}, "", None, "S2-REL", "Your answers D-1…D-7",
     "Independent stage review r1: 4 major, 7 minor, 1 note (no critical). Fixes: stored results checked on replay, out-of-range inputs refused, verdict INCOMPLETE per AIB §6.2, lock stages, evidence links, database guards; four test items moved to S3 in writing (proposed)", 23),
    ("UI-02", "Web UI part 3: requirements, allocations, plan, operating points, run, results, evidence, release check", "S2", "S2 build", "{ui[0]}", {ui[1]}, "", None, "S2-ST", "Your answer D-6",
     "Screens for the S2 chain so it can be done by clicking, not only through the API (stage review PR-S2ST-011)", 24),
    ("S3-entry", "S3 plan, your S3 decisions, first S3 packet", "S3", "S3 build", "IN_REVIEW", {4 if final else 0}, "", None, "S2-ST", "Your answers S3-Q1…Q6",
     "Ten S3 tasks in order; real-world inputs named (calibration product, device datasheets, Gate 2 tolerance)", 25),
    ("CL-08", "Product cybersecurity and standards placeholders"''')
# graph
once('("S2REV", "S2-REVIEW stage review of all S2 by an independent Claude agent (DR-061)", "task", "PLANNED", "S2-REL", "S2"),',
     '("S2REV", "S2-REVIEW stage review of all S2 by an independent Claude agent (DR-061)", "task", "IN_PROGRESS", "S2-REL", "S2"),\n'
     '    ("S2-ST", "S2-ST Fixes for the stage review", "task", "IN_PROGRESS", "S2REV", "S2"),\n'
     '    ("UI-02", "UI-02 Screens for the S2 chain", "task", "IN_PROGRESS", "S2-ST", "S2"),\n'
     '    ("D-S2ST", "Your answers D-1…D-7 (stage review)", "decision", "PLANNED", "S2REV", "S2"),')
once('"S2-REL, S2REV, GE, UI-01", "S2"),', '"S2-REL, S2REV, S2-ST, D-S2ST, GE, UI-01", "S2"),')
# reviews
once('    ("S2-RUN-a", "Claude review r1"',
     '    ("S2 stage", "Stage review r1", "Independent Claude", 0, 4, 7, 1, "REWORK_REQUIRED", 62),\n'
     + (open("/tmp/dash/final_reviews.txt").read() if final else "") +
     '    ("S2-RUN-a", "Claude review r1"')
# decisions
once('DECISIONS = [\n', '''DECISIONS = [
    ("D-1", "Stage review: seven planned S2 tests were not built. Build the cheap three now, move four to S3 in writing (recommended and built)", "S2 stage review", "OPEN", "S2 exit", "NOW", 1),
    ("D-2", "Stage review: when is a design FEASIBLE? Follow the source: INCOMPLETE with an unresolved analysis or open structure findings (recommended and built)", "S2 stage review", "OPEN", "S2 exit", "NOW", 1),
    ("D-3", "Stage review: check stored results and the evidence file on every replay; mismatch = tampering (recommended and built)", "S2 stage review", "OPEN", "S2 exit", "NOW", 1),
    ("D-4", "Stage review: out-of-range inputs refused at entry and the rule becomes ERROR (recommended and built); OI-064, OI-066 to S3", "S2 stage review", "OPEN", "S2 exit", "NOW", 1),
    ("D-5", "Stage review: keep the API (token in the header); impact summary comes with S3 (recommended)", "S2 stage review", "OPEN", "S2 exit", "NOW", 1),
    ("D-6", "Stage review: screens for the S2 chain (UI-02) before or after the S2 exit", "S2 stage review", "OPEN", "S2 exit", "NOW", 1),
    ("D-7", "Stage review: rewrite the workflow file and review template without Codex (recommended and built)", "S2 stage review", "OPEN", "S2 exit", "NOW", 1),
    ("S3-Q", "S3 start: calibration product (OD-13), real devices, parallel devices (OD-08), solver groups (DR-014), stale results (DR-033), datasheet entry, task order", "S3-entry", "OPEN", "S3 start", "NOW", 6),
''')
open(p, "w", encoding="utf-8").write(s)
