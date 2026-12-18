# S7-ALLOC — Allocation solver with minimal conflict set, BSP generator, XG-3, XG-4

| Field | Value |
|---|---|
| Stage / stream | S7 / C |
| Branch | `task/S7-ALLOC` from `dev/S7` after S7-CAT merged and `dev/S6` (with S6-KICAD) merged forward |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 2.0 d |
| Reserved | ADR-116–117 · OI-276–280 · RC-239–241 · migrations 0046–0047 |
| Brief status | DRAFT — needs card C-3 (DR-026) and D-1 (families) |

## Goal
S7 acceptance: "A pin change in the allocation propagates to a schematic sync proposal and a BSP rebuild with full
trace". Allocations for 2L (6 PWM) and NPC (12 PWM) (roadmap S7 outputs).

## Scope in (sources)
- J.3 demand derivation from the design (PWM pairs with dead time, break inputs, synchronised ADC triggers, channels);
  T-FW-13 (NPC → fault-shutdown sequence requirement, outer before inner).
- MM-10.03 (S.4 spec): CSP, backtracking + forward checking (DR-026), MUS minimal by deletion filtering, pin locks,
  timeout (default 10 s) → `ALLOCATION_TIMEOUT`; `RESOURCE_CONFLICT` with the conflict set (T-FW-02); erratum without
  workaround blocks (T-FW-03); T-FW-01 (all PWM pairs on one advanced timer, ADC trigger from that timer).
- MM-10.02 candidate evaluation (`TARGET_CAPABILITY_MISMATCH`), ranked feasible devices.
- MM-10.08 BSP config generator: `hal_*` header artefact GENERATED with the hash of the design parameters it came from;
  drift check = XG-4 (PWM frequency, dead time, ADC trigger, protection thresholds).
- SC-07 / XG-3: allocation ⇄ schematic MCU symbol pin nets; T-FW-04 (pin moved in schematic →
  `PIN_ALLOCATION_MISMATCH`, re-solve proposed); allocation change → S6-KICAD sync proposal.
- T-FW-10 (gate driver change → impact lists dead-time parameter, rebuild, PWM tests).

## Scope out
Firmware architecture model (MM-10.05), control parameter sets (MM-10.07) beyond what XG-4 needs — listed as OI.

## Files
`src/peep/firmware/{demand,allocation,mus,bsp}.py`, `src/peep/schematic/` SC-07 hook only, routes
(allocation block), migrations 0046–0047, `tests/db/test_s7alloc_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 MUS not minimal | LS-21 | `tests/db/test_s7alloc_api.py::test_mus_is_minimal_by_deletion` | allocate on known-infeasible case | removing any member makes it feasible |
| KB-2 result depends on demand order | LS-03 | `...::test_allocation_hash_order_independent` | allocate with permuted demands | same allocation hash |
| KB-3 timeout treated as infeasible | LS-20 | `...::test_timeout_is_allocation_timeout` | tiny time limit | `ALLOCATION_TIMEOUT`, no MUS claim |
| KB-4 lock ignored | LS-14 | `...::test_locked_pin_never_moves` | allocate with lock | pin unchanged or conflict |
| KB-5 BSP drift not detected | LS-03 | `...::test_dead_time_change_breaks_xg4` | change dead time, XG-4 check | FAIL with both hashes |
| KB-6 two allocations at once | LS-13 | `...::test_concurrent_allocate_one_result` | parallel POSTs | one current allocation |
| KB-7 unknown silicon revision | LS-10 | `...::test_allocate_on_unknown_revision_refused` | POST | `DEVICE_REVISION_UNKNOWN` |

## Probes
P1, P2, P3 (pin move), P7 (hand-check one 2L allocation), P8 (allocation → schematic sync → BSP).

## Done when
1. T-FW-01…04, 10, 13 pass; 2L and NPC allocations recorded; NPC demand on a 100-pin FIXTURE device ≤ 2 s noted.
2. XG-3 and XG-4 checks exist and are listed in the freeze/release checks.
3. Seven shared tests pass; planted defects KILLED; DR-026 row from the owner answer.
