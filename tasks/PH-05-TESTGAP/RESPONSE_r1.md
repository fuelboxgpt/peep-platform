# PH-05-TESTGAP — response to the late task review r1 (ACCEPT_WITH_OBSERVATIONS)

Written by `PH-05-STAGE-R2-FIX1` (coordinator, 2026-12-18), on its branch.

| Finding | Response | Evidence |
|---|---|---|
| PR-PH-05-TESTGAP-001 MINOR (type, time, writer conditions of the copy check not pinned) | FIXED after the owner's answer A-63 ("Add now", 2026-12-18): `tests/db/test_wp05_001_wt1_core.py::test_tc_plt_579_a_copied_link_repeats_the_parent_links_type_writer_and_time` — three copies naming the parent's link, each differing in one condition (type, time +1 s, writer = a REVIEWER-only member), all refused `TRACE_LINK_IMMUTABLE`. | Plants T1 (type), T2 (time), T4 (writer) of the review, each alone in `0029`: all KILLED. |
| PR-PH-05-TESTGAP-002 OBSERVATION | No change (as A-38 records). | — |
| PR-PH-05-TESTGAP-003 OBSERVATION | This review and response close stage review FND-013 a / FND-022 a. | — |
