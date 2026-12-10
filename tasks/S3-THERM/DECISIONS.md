# S3-THERM — decisions for the owner

**Status of every row: PROPOSED — built to the recommended option, pending owner answer.** Nothing here is approved.
Design record: `docs/adr/DR-069.md`. Register rows: DR-069, DR-014 (status note), RC-101, RC-120, OI-071 (built),
OI-088, OI-089, OI-110.

Plain names: a *solver group* is a set of calculations that need each other's results (losses need the junction
temperature, the junction temperature needs the losses) and are solved together by repeating them until the numbers
stop changing; an *iteration* is one round; the *residual* is how much the temperatures still changed in that round.

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| T-01 | **DR-014 solver groups (S3-Q4)** | (a) approve: groups found as cycles, solved by repeated rounds with damping, faster method as fallback, a result per operating point; (b) change | **(a) built** | (b): the runner changes; nothing else | |
| T-02 | **When is a cycle allowed?** (RC-121) | (a) only when every calculation in it says it belongs to the same group, one of them carries the solving rules, and those rules cover the whole loop (no inner loop between the others); otherwise the run is refused; (b) any cycle is solved; (c) several members may carry rules that are merged (D.11.2 "merge_policies"; the source gives no merge rule) | **(a) built** (review round 1 added the "whole loop" condition) | (b): accidental cycles would be "solved" silently; (c): you say which tolerance, budget and damping win | |
| T-03 | **What a run shows when the temperatures do not settle** | (a) no temperatures and no losses for that operating point, the reason, the full list of residuals; the verdict can never be "feasible"; (b) the last numbers, flagged | **(a) built** | (b): unconverged numbers could reach a rule | |
| T-04 | **When to switch to the faster method, and when to call it diverged** (RC-101; D.6 gives no numbers) | (a) after 5 rounds without improvement; diverged when the numbers become infinite or the residual grows 1000-fold after the switch; a solution found by the faster method is also "diverged" when the temperatures would run away from it (D.6 runaway test, review round 1); (b) other numbers | **(a) built**, written in the thermal method's rules and in every run record | (b): a new method version with other numbers | |
| T-05 | **Where the convergence record is kept** | (a) in the run's evidence and its fingerprint; no new table; (b) a new table | **(a) built** | (b): a database migration | |
| T-06 | **Junction-temperature limit** (RC-120, OI-110) | (a) checked at every switch and operating point for transistor and diode: T_j ≤ T_j,max − margin; the margin is entered (until a derating rule package exists); (b) wait for `rules.derating` | **(a) built** | (b): no limit check in S3 | |
| T-07 | **Ambient temperature** (OI-088) | (a) entered per operating point on the inverter stage; (b) taken from the operating point's variables (needs S3-ENV) | **(a) built** | (b): with S3-ENV | |
| T-08 | **Heatsink limit** (OI-089) | (a) not built: there is no heatsink model; the heatsink resistance is entered; (b) build a heatsink model now | **(a)** | (b): S3-SEL or later | |
| T-09 | **Starting temperature of the rounds** | (a) ambient + 40 K, as the worksheet does (reproduces the D.14.2 table: first round at 80 °C); (b) another rule | **(a) built** | (b): a new thermal method version | |
| T-10 | **Entered junction temperatures** | (a) used by the loss calculations when no thermal calculation is planned; when it is planned, the calculated value wins and the run says so; **the junction-temperature limit check never passes on a temperature you typed in: it says "unknown" until the temperature is calculated** (N-09; review round 1); (b) let the limit check pass on an entered temperature | **(a) built** | (b): drop `derived_inputs` from the two limit rules | |
| T-11 | **Switching to the faster method on a slowly settling oscillation** (review PR-S3THERM-008) | (a) as D.6 reads: switch only after 5 rounds without a new best residual — a slowly decaying oscillation keeps improving and may spend the budget (SOLVER_NOT_CONVERGED) although a solution exists; (b) also switch when the residual decreases more slowly than a set rate (D.6's table lists Broyden for "slow fixed-point convergence") | **(a) built**, no change this round | (b): a rate threshold (your number) in the thermal method's rules; a new method version | |
