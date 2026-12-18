# S7-CAT decisions

## Owner answers recorded before code (lead chat, 18 Dec 2026)

| Ref | Answer | Built as |
|---|---|---|
| A-73 (card D-1) | The two MCU families are ST STM32G4 and TI C2000 F28003x. The owner sends datasheets and errata by 22 Dec. Until then every catalogue row is FIXTURE and labelled FIXTURE; nothing is typed from memory; anything not in a FIXTURE row or a cited source is UNKNOWN | `packages/mcu/mcu.st_stm32g4@1.0.0.json`, `packages/mcu/mcu.ti_c2000_f28003x@1.0.0.json`: one device per family, two silicon revisions, errata, every value a placeholder with the label FIXTURE; OD-009 row updated; OI-272 keeps the real rows open |
| A-66 | S3/S4 carry-overs go to the backlog after S9 | not touched |
| A-67 | The briefs stand in for the 20-field task specs (departure recorded) | `TASK_BRIEF.md` is the copy of `tasks/PLAN-S5-S9/briefs/S7-CAT.md` |
| A-68 | One read-only web page per module, built inside each task | built in fix round 1 (A-76): `ui/src/pages/McuCatalogue.tsx`, see N-08 |
| A-69 | Reference product = 2-level three-phase inverter on FIXTURE data; stages close CONDITIONAL until real data | all rows FIXTURE |
| A-76 (S7-CAT FND-001, 18 Dec 2026 ~21:40 IST) | Build the MOD-10 read-only MCU catalogue web page now in this task (A-68 applies), with a UI test | route `#/mcu-catalogue` (`ui/src/route.ts`), nav link and route in `ui/src/App.tsx`, types and `s7cat` calls in `ui/src/api.ts`, page `ui/src/pages/McuCatalogue.tsx` (devices per family, device at one silicon revision with its errata, peripherals, memory, toolchains; FIXTURE badges; UNKNOWN shown as UNKNOWN), test `ui/src/mcucatalogue.test.tsx` |
| A-77 (N-01, 18 Dec 2026 ~21:40 IST) | Keep the J.2 entities inside the catalogue package JSON (no per-entity fw tables) | N-01 is APPROVED; RC-236 status text updated in `register_data.py` |
| A-74 (G-5) | Keep the plan task names (S7-CAT), record them as aliases in the legacy name map, no renaming | task, branch and folder are `S7-CAT`; the alias row is the lead's (see N-08) |

## Builder choices (S7-CAT-N-xx), PROPOSED, recommended answer first

- **N-01 (APPROVED, owner A-77) The catalogue is package content, not a set of tables.** The J.2 entities are sections of one MCU_CATALOGUE
  file per family, stored whole in `wp2.package_version` (as STANDARD packages are) and read from there. Migration 0045
  therefore adds one package type and one table (`fw.toolchain`), not eight tables. (a) keep; (b) a table per entity
  under schema `fw` as M_data lists them. Impact of (b): duplicated content, a projection step in the loader, a
  second place the lockfile hash would have to cover. RC-236.
- **N-02 Provenance form.** A fact is `{value, prov}` or `{unknown: true}`; a row carries `prov`; `prov` is the label
  `FIXTURE` or a source `{document, revision, section}`, each with a status of the Part H lifecycle. A FIXTURE row
  cannot be VERIFIED_FROM_DATASHEET, CHARACTERIZED or APPROVED_FOR_DESIGN (the loader refuses it). (a) keep; (b) no
  status in the file. Impact of (b): the review lifecycle the brief asks for is not visible. ADR-115, OI-271.
- **N-03 A capability that is not stated is UNKNOWN, never a number.** The per-type capability shapes list the keys a
  datasheet may give; all are optional; a key that is absent is UNKNOWN to the allocator. (a) keep; (b) require every
  key (forces FIXTURE numbers for all of them, which the owner said not to type).
- **N-04 The silicon revision is required on every device read.** `GET /mcu-devices/{package}/{version}/{device}`
  without `revision` is a validation error (422), an unknown one is `DEVICE_REVISION_UNKNOWN` (404, new code). There is
  no "latest". (a) keep; (b) default to the newest revision. Impact of (b): errata of the wrong revision could be
  used silently (LS-10).
- **N-05 Catalogue files are published as TENANT packages by `python -m peep.knowledge.mcu_catalogue`, not through
  the API** (as standards and every knowledge package, N-110). SYSTEM scope (release role) is not built. (a) keep;
  (b) a POST route. Impact of (b): a write route for knowledge that no other package type has.
- **N-06 Toolchain identity and link to lockfile E.** A toolchain is `(name, version, target, hash of the ordered flag
  list)`; flags keep their order because compiler flags are order-sensitive; rows are insert-only; registering the same
  identity with other attributes is `PACKAGE_IMMUTABLE`. The link to lockfile section E is the container image digest:
  `GET /toolchains?revision_id=` shows MATCH, MISMATCH, NOT_APPLICABLE or UNKNOWN, never a match it cannot show.
  Section E has no compiler pin, so there is nothing else to link. (a) keep; (b) add a compiler field to section E
  (a lockfile contract change, not in this brief). OI-275.
- **N-07 Toolchains are registered by service call or `python -m peep.firmware.toolchain --file`, not by an API
  route** (read-only routes only, as the brief lists). (a) keep until S7-BUILD; (b) a POST route now.
- **N-08 (page part SUPERSEDED by owner answer A-76: the page is built; the legacy-map row stays with the lead) No web page and no legacy-map row in this task.** The brief's file list has no UI file; the one read-only
  page per module (A-68) for MOD-10 is not built here (the API is complete: `GET /mcu-devices`, the device read,
  `GET /toolchains`). The A-74 alias rows in `LEGACY_MAP` are shared with the other streams and have patterns that
  do not yet accept plan names (`tests/contracts/test_legacy_map.py`), so they are left to the lead. (a) keep, lead adds
  both; (b) the S7-CAT builder adds a page and a row now.
