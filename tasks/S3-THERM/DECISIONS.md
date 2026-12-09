# S3-THERM — decisions for the owner

**Status of every row: PROPOSED — built to the recommended option, pending owner answer.** Nothing here is approved.
Design record: `docs/adr/DR-069.md`. Register rows: DR-069, DR-014 (status note), RC-101, RC-102, OI-071 (built),
OI-088, OI-089, OI-090.

Plain names: a *solver group* is a set of calculations that need each other's results (losses need the junction
temperature, the junction temperature needs the losses) and are solved together by repeating them until the numbers
stop changing; an *iteration* is one round; the *residual* is how much the temperatures still changed in that round.

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| T-01 | **DR-014 solver groups (S3-Q4)** | (a) approve: groups found as cycles, solved by repeated rounds with damping, faster method as fallback, a result per operating point; (b) change | **(a) built** | (b): the runner changes; nothing else | |
| T-02 | **When is a cycle allowed?** | (a) only when every calculation in it says it belongs to the same group and one of them carries the solving rules; otherwise the run is refused; (b) any cycle is solved | **(a) built** (D.11.2) | (b): accidental cycles would be "solved" silently | |
| T-03 | **What a run shows when the temperatures do not settle** | (a) no temperatures and no losses for that operating point, the reason, the full list of residuals; the verdict can never be "feasible"; (b) the last numbers, flagged | **(a) built** | (b): unconverged numbers could reach a rule | |
| T-04 | **When to switch to the faster method, and when to call it diverged** (RC-101; D.6 gives no numbers) | (a) after 5 rounds without improvement; diverged when the numbers become infinite or the residual grows 1000-fold after the switch; (b) other numbers | **(a) built**, written in the thermal method's rules and in every run record | (b): a new method version with other numbers | |
| T-05 | **Where the convergence record is kept** | (a) in the run's evidence and its fingerprint; no new table; (b) a new table | **(a) built** | (b): a database migration | |
| T-06 | **Junction-temperature limit** (RC-102, OI-090) | (a) checked at every switch and operating point for transistor and diode: T_j ≤ T_j,max − margin; the margin is entered (until a derating rule package exists); (b) wait for `rules.derating` | **(a) built** | (b): no limit check in S3 | |
| T-07 | **Ambient temperature** (OI-088) | (a) entered per operating point on the inverter stage; (b) taken from the operating point's variables (needs S3-ENV) | **(a) built** | (b): with S3-ENV | |
| T-08 | **Heatsink limit** (OI-089) | (a) not built: there is no heatsink model; the heatsink resistance is entered; (b) build a heatsink model now | **(a)** | (b): S3-SEL or later | |
| T-09 | **Starting temperature of the rounds** | (a) ambient + 40 K, as the worksheet does (reproduces the D.14.2 table: first round at 80 °C); (b) another rule | **(a) built** | (b): a new thermal method version | |
| T-10 | **Entered junction temperatures** | (a) used when no thermal calculation is planned; when it is planned, the calculated value wins and the run says so; (b) refuse entered values when a thermal calculation exists | **(a) built** | (b): entry rule change | |
