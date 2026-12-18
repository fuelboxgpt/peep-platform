# ADR-106 — BOM module data model, kinds and quantity rules (S6-BOM)

| Field | Value |
|---|---|
| Status | PROPOSED (builder choices N-01 ... N-06, N-10 ... N-13); DR-023 APPROVED (owner, 2026-12-18, A-71, card B-3) |
| Owner | Owner |
| Source | `tasks/S6-BOM/DECISIONS.md`, `RESULT_r1.md`; architecture Rev 3.0 Part H (H.7 ... H.10), M.4 |
| Closure gate | Merge of task/S6-BOM into dev/S6 |
| Register row | `ADR-106` in `register_data.ADR`; `DR-023`, `RC-224` ... `RC-226` |

## 1. Decision
1. Module role `peep_bom` owns schema `bom` (migration 0038). Other modules reach BOM data only through the port
   `peep.bom.revision_port`.
2. A BOM belongs to one design revision and one kind. Kinds: ENGINEERING, PROTOTYPE, RELEASED; AS_BUILT is allowed by
   the database and generated later (A-71). RELEASED is generated at release (S9-REL); until then the API refuses it.
3. Tables are CONTENT: a frozen revision refuses changes (`REVISION_FROZEN`). The BOM is part of the revision content
   hash and of the child-draft copy (LS-03). A revision without a BOM keeps its old hash.
4. Quantity rules: FIXED, PER_PARALLEL_COUNT (assignment multiplicity times a factor), FORMULA_REF (a stored method
   output of the latest run). A quantity that is not known is refused with `BOM_QUANTITY_UNKNOWN`, never defaulted.
5. Effectivity is a three-valued predicate over `config.<option>` bound to a stage path. A missing option is UNKNOWN and
   gives the release-blocking finding `EFFECTIVITY_CONFLICT`.
6. Validation findings are computed on demand (N-03). Export is CSV only (A-71), cells that start with `= + - @` are
   prefixed against spreadsheet injection.
7. PROTOTYPE generation needs every part APPROVED_FOR_DESIGN; FIXTURE parts never are.

## 2. Consequences
`MODULE_ROLES` gains `peep_bom` (shared file). Migrations 0038 and 0039 revise 0031; the lead rechains at merge.
