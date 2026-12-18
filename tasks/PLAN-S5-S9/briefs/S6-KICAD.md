# S6-KICAD — KiCad adapter and 3-way synchronisation (XG-1 on the reference design)

| Field | Value |
|---|---|
| Stage / stream | S6 / C |
| Branch | `task/S6-KICAD` from `dev/S6` after S6-SCH and S6-INTEG merged |
| Risk / build / review | high / `builder` (Opus) / `task-reviewer` (Opus) · 2.2 d |
| Reserved | ADR-112–113 · OI-266–270 · RC-233–235 · migrations 0043–0044 |
| Brief status | DRAFT — needs card C-1 (DR-024, DR-025) and C-2 (how KiCad files are read) |

## Goal
"A schematic edit in KiCad shows up as a reviewed change in PEEP" (S6 acceptance). MM-09.07: map the native model to
the canonical model, diff base→PEEP and base→EDA, classify (non-conflicting, conflicting, lossy), accept/reject per
change, no partial commit, every lossy field of the adapter manifest reported.

## Scope in (sources)
- KiCad 8+ adapter on the S6-INTEG SDK (DR-025): read `.kicad_sch` / `.kicad_pro` from an uploaded archive in the
  sandbox worker; write back (export) the fields PEEP owns (DR-022: PEEP owns identity/net semantics, EDA geometry).
- Stable IDs: UUID in a KiCad user field, fallback refdes + sheet path (MM-09.07 field 16); `sch.eda_mapping`.
- Sessions: `sch.sync_snapshot` (base, native and canonical hash), `sch.sync_report`, `sch.sync_change`; errors
  SYNC_CONFLICT_UNRESOLVED, ADAPTER_CAPABILITY_MISSING, SYNC_BASE_MISSING, LOSSY_MAPPING.
- T-SCH-01 (import FIXTURE gate-drive design, ERC ingested), -02 (net rename theirs-only, accepted), -03 (net class
  changed both sides → SYNC_CONFLICT, no auto-resolution), -04 (ANALOG_IN export → LOSSY_MAPPING listed).
- Round-trip fidelity test with the declared lossy-field list (roadmap S6 tests). Performance 5k symbols ≤ 30 s noted.
- Reference design: the owner's KiCad project when it arrives; until then a FIXTURE KiCad project made for the tests.

## Scope out
Altium; PCB files; running KiCad in CI unless card C-2 b.

## Files
`src/peep/integration/adapters/kicad/**`, `src/peep/schematic/sync*.py`, routes in `src/peep/api/routes/schematic.py`
(sync block only), migrations 0043–0044, `tests/fixtures/kicad/*` (FIXTURE), `tests/db/test_s6kicad_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 partial commit on a rejected change | LS-13 | `tests/db/test_s6kicad_api.py::test_rejecting_one_change_commits_nothing_else_unasked` | accept subset, fail mid-way | all-or-nothing |
| KB-2 lossy field dropped silently | LS-05 | `...::test_every_manifest_lossy_field_is_reported` | export with each lossy field set | report lists each |
| KB-3 conflict auto-resolved | LS-14 | `...::test_both_sides_changed_is_conflict` | T-SCH-03 | SYNC_CONFLICT_UNRESOLVED until a decision |
| KB-4 identity by name, not UUID | LS-03 | `...::test_rename_keeps_identity` | T-SCH-02 | one change, same entity id |
| KB-5 malicious file escapes sandbox | LS-19 | `...::test_kicad_file_with_huge_sexpr_is_refused` | upload | refused within limits |
| KB-6 two sync sessions on one base | LS-13 | `...::test_second_open_session_refused` | two POSTs | one session |
| KB-7 sync after freeze | LS-14 | `...::test_sync_into_frozen_revision_refused` | POST | REVISION_FROZEN |

## Probes
P1 (no base → SYNC_BASE_MISSING), P2 (malformed files), P3, P4 (snapshot hash tamper), P6, P8 (sync → BOM diff).

## Done when
1. T-SCH-01…04 and T-SCH-12 pass; round-trip test passes with the lossy list; S6 acceptance sentence demonstrated in a
   test (KiCad edit → reviewed change → BOM diff correct).
2. Seven shared tests pass; planted defects KILLED. DR-024, DR-025 rows from the owner answer.
