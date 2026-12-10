# S4-QC — decisions

> **Owner answers 2026-12-10 (question card, before build):** Q1 = (a), Q2 = (a).
> **Owner answers 2026-12-10 (question card, after review round 1):** S4QC-N-01, S4QC-N-02 and DR-075 APPROVED; Q3 = accept; Q4 = keep the approved note text.

| Q | Question | Options | Recommended | Owner answer |
|---|---|---|---|---|
| Q1 | What a draft run says when it checks a newer permitted range the design has not recorded yet | (a) a note per range: checked here, recorded at submit or allocation; (b) nothing | (a) | **(a)** APPROVED 2026-12-10 |
| Q2 | In draft, the range follows the newest published package until submit or an allocation records it | (a) accept; (b) draft runs read recorded packages only | (a) | **(a)** APPROVED 2026-12-10 |
| Q3 | PR-S4QC-003: in draft, does the range also follow a still newer published package that removes or loosens a range (so submit records the package without it)? | (a) accept, it is what "follows the newest published package" means; (b) keep the tightest range seen so far (new rule and code) | (a) | **accept** 2026-12-10 — one sentence added to DR-075 item 4; no code change |
| Q4 | PR-S4QC-004: the note and blocking text name submit and allocation; entering a value of that package also records it | (a) keep the approved Q1 text; (b) add "or enter a value of that package" | (a) | **keep the approved text** 2026-12-10 — no change |

## Builder proposals (N-xx)

| N | Choice the brief did not settle | Options | Built | Impact | Status |
|---|---|---|---|---|---|
| S4QC-N-01 | Exact words of the IN_REVIEW blocking finding after "return the design to draft and submit it again" (the brief asks only for "corrected wording") | (a) "(submitting or saving an allocation records the package)"; (b) drop the bracket | (a) — names the two writes that record the package, in the same words as the Q1 note | Text only; no effect on P1, the verdict or any hash | APPROVED (owner, 2026-12-10) |
| S4QC-N-02 | Which unrecorded ranges get the Q1 note | (a) only where the design pins a version without a range and a newer visible version declares one (the case Q1 describes; the same condition as the old NOTE and the IN_REVIEW blocking finding); (b) also a definition whose package the design has not pinned at all | (a) — a package not pinned at all arises only for a rule instance read before any value or allocation of that package; submit pins it like every referenced package | One NOTE line more or less; no effect on verdict, hashes or freeze | APPROVED (owner, 2026-12-10) |
