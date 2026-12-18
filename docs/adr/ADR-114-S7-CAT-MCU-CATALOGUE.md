# ADR-114 S7-CAT: MCU device catalogue as MCU_CATALOGUE packages and the toolchain registry

| Field | Value |
|---|---|
| Status | PROPOSED (S7-CAT builder; owner answer A-73 covers the families, A-77 approves the package-content storage of the J.2 entities, A-76 the read-only page) |
| Owner | Owner |
| Source / where specified | `tasks/S7-CAT/DECISIONS.md`, `tasks/S7-CAT/RESULT_r1.md`; `docs/architecture/src/J_firmware.md` J.2, J.11 |
| Closure gate | Merge of task/S7-CAT into dev/S7 |
| Register row | `ADR-114` in `register_data.ADR` |


## Context
Rev 3.0 J.2 says device capability is knowledge, stored as packages of type MCU_CATALOGUE (MM-04.09, content owner
MOD-10) and versioned by device and silicon revision, because errata change usable capability. J.11 lists the toolchain
registry (MM-10.09). M_data lists J.2's entities as tables of schema `fw`. Owner answer A-73 (card D-1): the families
are ST STM32G4 and TI C2000 F28003x; the datasheets and errata sheets come by 22 Dec; until then every row is FIXTURE.

## Decision
1. One package file per family, format `contracts/schemas/domain/mcu_catalogue.schema.json`, files in `packages/mcu/`.
   Devices carry silicon revisions with errata (peripheral, condition, workaround, severity), package pins with pin
   functions, peripherals with capabilities validated per type, a clock tree, memory regions and the interconnect.
2. Stored whole in `wp2.package_version` (`package_type` MCU_CATALOGUE; migration 0045 widens the CHECK without
   assuming which other types exist). Published as a TENANT package by `python -m peep.knowledge.mcu_catalogue` under
   `peep_wp2`; same content again is a no-op, other content under a published version is PACKAGE_IMMUTABLE; the hash is
   the sha256 of the canonical JSON (key order does not change it).
3. Reads: `peep.firmware.catalogue`, `GET /mcu-devices`, `GET /mcu-devices/{package}/{version}/{device}?revision=`.
   The revision is required; an unknown one is `DEVICE_REVISION_UNKNOWN` (404). Nothing is defaulted.
4. `fw.toolchain` (role `peep_wp10`, row-level security, insert-only): compiler name, version, target, ordered flags and
   their hash, linker, SDK version, analyzer versions, container image digest, licence status (UNKNOWN is a stated
   value), FIXTURE flag. `GET /toolchains`; with `revision_id` each row shows how its image digest compares with the
   revision's lockfile section E.
5. Departures from the sources: RC-236 (package content instead of tables), RC-237 (toolchain columns), RC-238 (the
   section A pin works but no design calls it, and it holds no silicon revision).

## Alternatives
A table per J.2 entity; one file for all families; a POST route for catalogues and toolchains; a default silicon revision.

## Consequences
S7-ALLOC reads the catalogue through `McuCatalogueImpl` and needs the section A pin (OI-273). Real rows arrive as new
package versions (OI-272). Builder choices N-01 to N-08 are in `tasks/S7-CAT/DECISIONS.md`.

## Evidence
`tests/contracts/test_s7cat_packages.py`, `tests/db/test_s7cat_api.py`, `tasks/S7-CAT/RESULT_r1.md`.
