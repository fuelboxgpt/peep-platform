# S4-BAT decisions

## Pre-build card (owner, 2026-12-14 17:01 IST: "Approved: all (a) (1a 2a 3a 4a 5a 6a 7a 8a)")

| Q | Answer | Built as |
|---|---|---|
| Q1 Split | (a) S4-BAT for G-05 (DR-082), S4-DCDC for G-06 (DR-083) | no G-06 work here |
| Q2 Attachment | (a) FIXTURE `bat.string` in `topo.storage` 1.0.0, one DC_BUS_2W port | `pos.battery` + `bat.string.stage`; `sys.roots` and `vocab.porttypes` unchanged |
| Q3 Methods | (a) all three; autonomy is the G-05 equation solved for t | `bat.energy_nominal`, `bat.autonomy` (L1), `bat.cp_discharge_ecm` (L2), three new kernels |
| Q4 Rule | (a) one HARD rule, backup from a MIN requirement | `bat.autonomy_vs_backup`, STAGE scope, DIRECT allocation; OI-009 open; current and voltage checks OI-185 |
| Q5 k-factors | (a) required inputs, FIXTURE 1.0 "not applied" | every method input `required: true`; UNKNOWN stays UNKNOWN |
| Q6 OCV | (a) linear OCV from V_oc0 and k_oc | `bat.string.v_oc0`, `bat.string.k_oc`; table waits for OI-184 |
| Q7 Checks | (a) FIXTURE design through the API | `tests/db/test_s4bat_api.py` (7 tests); ECM figure see N-03 |
| Q8 Process | (a) build and review in the chat | review r1 not independent; the PR's full CI is the proof |

## End-of-task notes for the owner (S4BAT-N-xx), recommended answer first

**Owner answer 2026-12-14 20:01 IST: "S4BAT-N-01 to N-05: Approved — keep (a) / as built for all five."** OI-182…185 stay open
for later tasks as written below. S4-BAT merged in PR #62 (merge commit, 3-way sharded CI; see `CI_SHARD.md`).

- **S4BAT-N-01 The topology is filed as DC_LINK, family BATTERY.** The topology schema and the database CHECK allow
  only AC_DC, DC_DC, DC_AC, AC_AC and DC_LINK as conversion function. `bat/string` uses DC_LINK (both store energy on
  the DC side) with family BATTERY, so no schema or migration changes. (a) keep, OI-182 adds a STORAGE value in a
  later core task; (b) add STORAGE now (contract and migration change).
- **S4BAT-N-02 POWER_NOT_DELIVERABLE is returned as MODEL_NOT_APPLICABLE with a note.** The run accepts a fixed list
  of statuses and the error catalogue has no POWER_NOT_DELIVERABLE. `bat.cp_discharge_ecm` returns
  MODEL_NOT_APPLICABLE with the note `NOT_DELIVERABLE` (no real current root at the start) or `COLLAPSE` (the
  voltage collapses before the cut-off). (a) keep, OI-183 adds the code to the catalogue and the run statuses; (b)
  add it now (contract and core change).
- **S4BAT-N-03 The ECM time is the step-free figure: 67.45 min, not the worksheet's 67.5 min.** The kernel integrates
  dt = Q·V(SOC)/P dSOC over SOC (composite Simpson, 2000 intervals) instead of the worksheet's 5 s Euler step. The
  worksheet gives 67.5 min at 5 s, 67.467 at 1 s and 67.448 at 0.1 s; the kernel gives 67.448 min (4046.87 s). The
  vector expects 4046.874 s ± 0.01 s and its source names the worksheet figure. (a) keep; (b) copy the worksheet's
  time-step method.
- **S4BAT-N-04 The battery position has role BATTERY with no component type assignable.** `pos.battery` is a LEAF
  with terminals POS and NEG; no component class takes role BATTERY yet, so a design cannot assign a real battery.
  The string's values (capacity, R, OCV) are stage inputs. (a) keep, OI-184 (battery component class with an OCV
  table and the k tables); (b) build the class now.
- **S4BAT-N-05 The backup time lives on the stage, not on the system.** E.13 compares `sys/battery[1]` autonomy with
  `system.backup_duration`. No system-level definition exists and values do not pass across ports (OI-174), so the
  rule compares with `bat.string.t_backup`, which a MIN requirement allocated to the stage replaces. (a) keep until
  OI-009 says what backup time means; (b) add a system definition now.
