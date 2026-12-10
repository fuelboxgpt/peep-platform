# S3-ENV — decisions for the owner (all PROPOSED)

Design record: `docs/adr/DR-071.md`. Register rows: DR-071, RC-130, RC-131, OI-130…OI-134. Migration 0023.

Plain names: an *envelope* is the set of operating conditions the product must handle; an *operating point* is one of
those conditions (for example 80 kW, PF 0.95, 40 °C); a *generator* makes operating points from ranges instead of you
typing each one; a *key* is the name a point keeps so that results at that point can be compared between calculations.

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| E-01 | **How generated points are named.** The name must stay the same when you regenerate, so results stay comparable | (a) a short code computed from the generator and the point's values, e.g. `ENV-INV-001/C-3F9A2C1B0D4E` (same values → same name, in any order or unit; a point whose values change is a new point); (b) numbered names `C-1`, `C-2`… (readable, but after a range change `C-2` can mean a different point) | **(a) built**; a readable label is in each point's record (its values) | (b): renumbering rules and a warning when a number changes meaning | |
| E-02 | **How many points one envelope may generate** | (a) at most 1,000 (you may set a lower limit per envelope); larger sets are refused with the count; (b) another number | **(a) built** (OI-133: no source gives a number; to be measured with the S3-SEL benchmark) | (b): one constant | |
| E-03 | **A range whose end is not known yet** (e.g. ambient temperature "up to ?") | (a) corners at the unknown end are kept as points whose value is UNKNOWN, so every result there is UNKNOWN; a grid over such a range is refused (its points cannot be placed); (b) refuse every generator over such a range | **(a) built** (follows B.5: an UNKNOWN variable makes the results at that point UNKNOWN) | (b): one check | |
| E-04 | **How a point's value reaches the calculation.** The architecture text makes each operating variable a parameter of its own; the built model keeps the S1 operating variables (power_factor, p_out, …) and lets a range say which design parameter it sets (e.g. power_factor sets the AC output power factor of inverter 1) | (a) as built (RC-130); (b) change the parameter model to the text's form | **(a) built** | (b): a parameter-model change in a later stage | |
| E-05 | **Which parameters a generated point may set** | (a) only operating conditions (INPUT parameters that allow per-point values); calculated quantities such as the DC-link voltage come from methods; (b) also calculated quantities, as assumed values | **(a) built** | (b): allow DERIVED with an assumed status | |
| E-06 | **A value typed in by hand at a generated point** for something its generator sets | (a) refused (change the range instead); (b) the typed value wins | **(a) built**; other values at a generated point may be entered | (b): a precedence rule | |
| E-07 | **Regenerating when a point that will disappear holds hand-entered values** | (a) refused, listing the points; you delete or move the values first; (b) delete the values with the point | **(a) built** | (b): data loss must be confirmed | |
| E-08 | **Points you made by hand earlier** (OP-001…) keep working exactly as before; their variables stay labels that the calculation does not read (OI-132) | (a) keep; use a NAMED generator for points whose values should be set; (b) bind them too (would change what earlier designs compute) | **(a) built** | (b): a version rule for earlier designs | |
| E-09 | **Generator kinds not built**: the weighted mission profile (PROFILE, OI-130) and mode-dependent rules such as "in battery mode the input voltage does not matter" (OI-131) | (a) later (with the efficiency and battery work); (b) now | **(a)** — PROFILE is refused with a clear message | (b): more S3 work | |
| E-10 | **What "regenerated correctly" means on replay** of a frozen design | (a) the points must come out the same from the stored ranges; a different generator software version alone is not a failure; any difference quarantines the design, as other integrity failures do; (b) also fail on a different generator version | **(a) built** | (b): one line | |

**Added in review round 1** (`RESPONSE_r1.md`; all PROPOSED)

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| E-11 | **A range that sets a value on a net** (a connection), named by one of its other names or merged with another net later | (a) the platform stores and uses the net's current name, so the value always reaches the calculation (review PR-S3ENV-001, reviewer's main fix); (b) do not allow nets in S3 | **(a) built** | (b): one refusal and an open item | |
| E-12 | **Regenerating after a milestone** when a locked value is involved | (a) refused only when a generated value of the locked quantity is added or changed; regenerating unchanged values or adding unrelated generators is allowed; (b) refuse any regeneration that touches a locked quantity | **(a) built** (PR-S3ENV-002) | (b): the earlier behaviour | |
| E-13 | **A range naming a specific parameter version** (`port.ac_3ph.pf@1.9.2`) | (a) that version is used and recorded in the design's lockfile, as for typed values (narrowest change: same rule as elsewhere); (b) versions refused | **(a) built** (PR-S3ENV-003) | (b): one refusal | |
| E-14 | **An empty request** `{}` to the generate action | (a) refused; to remove every generated point send `"generators": []`; to regenerate send no body; (b) `{}` clears the envelope | **(a) built** (PR-S3ENV-004) | (b): the earlier behaviour (easy to lose all points by mistake) | |

**Added in review round 2** (`RESPONSE_r2.md`; all PROPOSED)

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| E-15 | **Two ranges that set the same thing** (e.g. two variables both setting the minimum DC voltage of inverter 1) | (a) refused when generating; if stored data ever hold such a pair, the calculation reports it and treats the value as unknown; (b) one of them wins | **(a) built** (PR-S3ENV-010) | (b): a precedence rule | |
| E-16 | **Connecting two stages whose connections both receive generated values of the same quantity**, or one generated and one typed in at the same point | (a) the connection is refused (same rule as for typed values, DR-019 / GC-03); change the envelope or the values first; (b) allow and let one side win | **(a) built** (PR-S3ENV-011) | (b): data loss without a word | |
| E-17 | **A generated value whose element no longer exists** | (a) the calculation treats that quantity as unknown at the affected points and says so; regenerate to repair; (b) refuse the whole calculation | **(a) built** (PR-S3ENV-012, narrowest: only the affected points). Every element's value of that quantity at an affected point is read as UNKNOWN (which element the dead binding meant cannot be known; PR-S3ENV-019), and a value entered there is refused until the envelope is regenerated (PR-S3ENV-018, S3 stage review) | (b): one refusal | |
| E-18 | **A version written as `key@` or `key@01.4.0`** (for typed and generated values) | (a) refused as malformed; (b) `key@` means "no version" | **(a) built** (PR-S3ENV-016, one shared check) | (b): the earlier behaviour | |
