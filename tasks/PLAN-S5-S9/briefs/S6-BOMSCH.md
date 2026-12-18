# S6-BOMSCH — BOM ⇄ schematic rules and XG-2

| Field | Value |
|---|---|
| Stage / stream | S6 / B |
| Branch | `task/S6-BOMSCH` from `dev/S6` after S6-BOM and S6-SCH merged |
| Risk / build / review | medium / `builder-light` (Sonnet) / `task-reviewer` (Opus) · 0.5 d |
| Reserved | ADR-108–109 · OI-256–260 · RC-227–229 · migration 0040 |
| Brief status | DRAFT — no own card question |

## Goal
Add the schematic source to the BOM: PER_REFDES lines from MOD-09 symbol instances (read through the I-15 port only),
the H.10 rule BOM_SCHEMATIC_MISMATCH, and the XG-2 gate (P: "BOM lines ⇄ schematic symbol instances (refdes, component
revision, footprint) agree", gate Freeze PROTOTYPE).

## Scope in (sources)
- H.8: the BOM references symbol instances, never free text; refdes unique per PCBA; quantity = count(refdes) for
  PER_REFDES; DNP excluded.
- H.10 rule 1 (T-BOM-01, T-BOM-02); XG-2 as a freeze check for PROTOTYPE (wired into the existing freeze evaluator as
  a new check row, like the PH-05 gates).

## Scope out
Changes to `sch.*` (ask stream C for a port operation if one is missing — a contract note, not an edit).

## Files
`src/peep/bom/schematic_source.py`, `src/peep/bom/xg2.py`, freeze-check registration, migration 0040 (only if a column
is needed), `tests/db/test_s6bomsch_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 BOM reads `sch.*` tables directly | LS-05 | `tests/contracts/test_s6bomsch_ports.py::test_bom_uses_schematic_port_only` | code sweep | no `sch.` SQL in `src/peep/bom` |
| KB-2 removed symbol not detected | LS-09 | `tests/db/test_s6bomsch_api.py::test_removed_symbol_gives_mismatch_until_regenerated` | API delete symbol, validate | `BOM_SCHEMATIC_MISMATCH`; clears after regenerate |
| KB-3 DNP counted | LS-21 | `...::test_dnp_symbol_not_in_quantity` | API | quantity excludes DNP |
| KB-4 XG-2 passes on stale BOM | LS-14 | `...::test_prototype_freeze_blocked_by_xg2` | `POST :freeze` PROTOTYPE | refused with XG-2 finding |
| KB-5 footprint mismatch ignored | LS-02 | `...::test_footprint_disagreement_fails_xg2` | API | XG-2 names refdes and both footprints |

## Probes
P3 (schematic edit after BOM), P8 (freeze evaluator + BOM + schematic).

## Done when
1. T-BOM-01 and T-BOM-02 pass through the API; XG-2 check listed in the freeze evaluation.
2. Five shared tests pass; planted defects KILLED.
