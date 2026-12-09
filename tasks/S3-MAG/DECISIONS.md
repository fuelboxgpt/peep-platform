# S3-MAG — decisions for the owner

**Status of every row: PROPOSED — built to the recommended option, pending owner answer.** Nothing here is approved.
Design record: `docs/adr/DR-070.md`. Register rows: DR-070, RC-106…RC-108, OI-097…OI-101.

Plain names: the *output inductor* is the coil between each inverter leg and the output; a *core* is the magnetic part
it is wound on; the *core search* tries candidate cores in order and takes the first that meets every limit; *iGSE* is
a formula for core loss when the magnetic flux is not a sine wave; the *LC filter* is the inductor plus a capacitor that
smooths the output voltage.

| ID | Question in plain language | Options | Recommended / built | If the answer is different | Owner answer |
|---|---|---|---|---|---|
| M-01 | **Where do the magnetics and filter calculations sit?** | (a) at the inverter stage, as Rev 3.0 F.12 says for the output filter ("shared via port AC_OUT"), reading the inverter's own currents and voltages; (b) in a separate filter stage | **(a) built**: a new version of the inverter topology (`topo.inverters` 2.10.0, topology 1.10.0) adds the inductor and candidate-core positions and four analyses; older versions are untouched | (b): a new stage type; until values can pass between stages (OI-080) its currents would have to be typed in by hand | |
| M-02 | **How does the core search see its catalogue?** The source says "core catalogue" but a calculation can only read parts placed in the design | (a) three "candidate core" positions in the inverter (l_core_1, 2, 3), each holding one catalogue core, checked in that order; marked as design-procedure positions, not product parts; (b) the selection service of S3-SEL (scratch evaluation of many candidates) | **(a) built** (FIXTURE cores A, B, C placed there) | (b): the core search waits for S3-SEL; the positions are removed in a later topology version | |
| M-03 | **Catalogue size** | (a) exactly three candidates, all must be placed (a missing one means "unknown", never skipped); (b) any number | **(a) built** (the worksheet catalogue has three cores) | (b): needs a list-type method input, not in the framework yet | |
| M-04 | **The output inductor's own data** | (a) the core assigned at position `l_out` (normally the chosen core); turns and conductor area typed in as design values; (b) take them from the core search automatically | **(a) built** | (b): one method's choice would have to steer another method's inputs (not possible with fixed bindings) | |
| M-05 | **When is the air gap "too large" (fringing)?** G-10 says a large gap must be flagged but gives no number | (a) a limit on gap length / √(core area) that you type in; above it the design is flagged "out of model range" with the numbers kept; (b) a fixed number in the method | **(a) built**; tests use 0.1 (FIXTURE: the worksheet's CORE-C has 0.158 and the text says it needs fringing correction) | (b): you name the number and its source | |
| M-06 | **Design limits without a source** (current density 3.5 A/mm², fill factor 0.4, flux limit 1.2 T, temperature rise 60 K, winding temperature 100 °C) | (a) typed-in values; the example values are FIXTURE; (b) defaults in the method | **(a) built**: nothing is defaulted; the 0.85 window limit is G-10's own (PROPOSED) rule, also typed in | (b): not recommended (never defaulted) | |
| M-07 | **Which datasheet value is read** for the cores (C-15 rule) | (a) geometry NOM, Steinmetz coefficients TYP, thermal resistance surface-to-ambient TYP (the only value the data give); (b) MAX for the thermal resistance (more conservative) | **(a) built** | (b): a core without a MAX R_th,sa gives "missing component data" | |
| M-08 | **Core-loss validity range** (G-09: Steinmetz coefficients are valid only in their frequency/flux/temperature range) | (a) not checked now, stated in every method's assumptions, FIXTURE only; (b) refuse to compute without range data | **(a) built** (OI-098) | (b): no core loss for any core until range facts exist in the vocabulary and the data | |
| M-09 | **Copper loss at high frequency** (G-09: AC resistance by Dowell's method) | (a) DC resistance for the whole RMS current, as the G-10 example; (b) build Dowell now | **(a) built** (OI-099) | (b): needs winding geometry (layers, conductor size) as new inputs | |
| M-10 | **Output frequency input** (G-11 names a variant setting `config.output_frequency`, not built) | (a) a typed-in value at the AC output port (`port.ac_3ph.f_out`); (b) wait for variant configuration | **(a) built** (RC-107) | (b): the filter method waits for variant configuration | |

## Not decided here

S3-Q1 (calibration product), S3-Q2 (real devices: the cores are FIXTURE), S3-Q4 (DR-014, DR-033) are unchanged by this
task. The version numbers (OI-097) are for the lead at merge time.
