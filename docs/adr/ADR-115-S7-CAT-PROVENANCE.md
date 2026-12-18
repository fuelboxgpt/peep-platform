# ADR-115 S7-CAT: provenance, status and UNKNOWN of catalogue facts

| Field | Value |
|---|---|
| Status | PROPOSED (S7-CAT builder; owner answer A-73 covers the families only) |
| Owner | Owner |
| Source / where specified | `tasks/S7-CAT/DECISIONS.md` N-02, N-03; `docs/architecture/src/J_firmware.md` J.2, J.11 |
| Closure gate | Merge of task/S7-CAT into dev/S7 |
| Register row | `ADR-115` in `register_data.ADR` |


## Context
J.2: "Device data comes from vendor reference manuals and datasheets with provenance (document, revision, section),
following the spec-fact review lifecycle of Part H." CLAUDE.md: never invent manufacturer data; UNKNOWN is never
defaulted. Owner answer A-73: until the datasheets arrive, every row is FIXTURE.

## Decision
A fact is `{value, prov}` or `{unknown: true}`; every row (device, revision, erratum, pin, function, peripheral, clock
node, memory region, route) carries `prov`: the label `FIXTURE`, or a source `{document, revision, section}`; each with a
status from the Part H lifecycle (RC-095). A FIXTURE row never carries VERIFIED_FROM_DATASHEET, CHARACTERIZED or
APPROVED_FOR_DESIGN. A capability that is not stated is UNKNOWN. The status of a sourced row is a claim of the file (OI-271).

## Consequences
The loader refuses a fact without provenance, a wrong shape per peripheral type and a verified FIXTURE row; reviewers
check sourced rows against the datasheet in the pull request.
