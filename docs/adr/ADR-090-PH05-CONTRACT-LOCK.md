# ADR-090 — PH-05 contract lock: shared schema and API contract for the three parallel worktrees

| Field | Value |
|---|---|
| Status | APPROVED (owner, 2026-12-16: Q-1...Q-4 all yes; direct 1-hop suspect marking, no transitive cascade) |
| Owner | Owner |
| Source / where specified | Owner request of 2026-12-16 (PH-05 stage planning and contract lock); ADR-089 §2, §2a, §4, §8; Rev 3.0 P.1, P.2, M_data M.1, C MOD-14 / MOD-15 |
| Closure gate | Merge of task/PH-05-CONTRACT into main (owner) |
| Register row | `ADR-090` in `register_data.ADR` |

## 1. Context

PH-05 is split into three worktrees that build at the same time (`tasks/PH-05/STAGE_PLAN.md`). If each worktree added
its own migrations, tables and routes, the merges would collide: several Alembic heads, overlapping OpenAPI paths and
incompatible value sets. The owner asked for the shared schema and API contract to be built and locked on `main`
first. ADR-089 §4 states the rules but not the tables; several choices below go beyond it.

## 2. Decision

1. **Profile and ASIL level on the product variant.** `ws.product_variant` gains `asil_level` (`QM`, `ASIL_A` …
   `ASIL_D`, `SEooC`) next to `compliance_profile` (ADR-089). `asil_level` is NULL in `GENERAL_PE` and required in
   `AUTOMOTIVE_ISO26262_ASPICE` (never defaulted). Every Mode B → Mode A change needs a new `profile_decision_ref`
   (`ADR-nnn` / `DR-nnn`), checked by a trigger (ADR-089 Q-4 a). The request said "workspace/project"; the variant is
   used because ADR-089 §4 (APPROVED) places the profile there and rejected a per-project profile.
2. **RBAC roles.** `platform.membership.roles` ⊆ {`AUTHOR`, `REVIEWER`, `SAFETY_MANAGER`, `APPROVER`}.
   LOCAL_SINGLE_USER has no membership row and works in Mode A.
3. **Suspect links.** `wp2.trace_link` (CONTENT; both ends entities of the same revision; Rev 3.0 P.1 link types).
   A producer records `wp2.trace_item_change` (RECORD: item, new content fingerprint, changer); a trigger marks every
   **direct** downstream link of that item whose `source_fingerprint` differs as `is_suspect`. A
   `wp2.trace_link_confirmation` (RECORD) for the link's latest change clears the mark; in Mode B only a `REVIEWER` or
   `SAFETY_MANAGER` who is not the changer may confirm. No module role can UPDATE a link. The stored mark is ADR-089's
   suspect mark on CONTENT rows; P.2 ST-1 (run staleness is computed, never stored on RECORD rows) is unchanged.
4. **V-model tags.** `wp2.work_product_tag`: V-model stage (ADR-089 §2a), ASPICE process group and base practice
   (identifiers from the `aspice` package), ASIL of the work product.
5. **Universal review and I3.** `wp2.review` (one round; rounds 1, 2, 3 … without gaps), `wp2.review_item`
   (`FND-nnn`, Blocker / Major / Minor; an accepting verdict has no Blocker or Major, checked at commit) and
   `wp2.approval_record`. An approval rests on the **latest** round with an accepting verdict (ADR-089 §8). Mode B
   refuses author = reviewer, author = approver, `SELF_APPROVED` and a missing role, in the database. Mode A records an
   author's own approval as `SELF_APPROVED`, and an approval without a review round can only be `SELF_APPROVED` or
   `REJECTED` (RK-17).
6. **Standard packages.** Package type `STANDARD` in `wp2.package_version` and the lockfile schema; file format
   `contracts/schemas/domain/standard_package.schema.json`. Every clause, work product, tailoring row and FMEDA target
   carries `source_ref`; tailoring rows and targets carry `verification` = `CHECKED_AGAINST_TEXT` or `OWNER_STATED`.
7. **Contract-first routes.** The WT-1 and WT-2 routes (`routes/compliance.py`, `routes/standards.py`) are in the
   OpenAPI document now and answer `501 NOT_IMPLEMENTED` until built. Paths, parameters and bodies
   (`peep.api.models_ph05`) change only by an amendment on `main`.
8. **One migration writer.** During the parallel phase only WT-1 adds migrations (0029 onward); WT-2 and WT-3 add
   none.

## 3. Alternatives considered

Profile on `ws.project` or a workspace (rejected by ADR-089 §4); ASIL per requirement only; SEooC as a boolean beside
the ASIL; suspect state computed only; transitive suspect marking; migrations and routes added by each worktree.

## 4. Owner decisions (2026-12-16: approved, all four yes)

- Q-1 → **yes**: the product variant is the home of `compliance_profile` and `asil_level` (matches ADR-089).
- Q-2 → **yes**: `SEooC` is a value of the variant's `asil_level` for PH-05 (the SEooC's assumed ASIL and assumptions of use are
  recorded per safety requirement by WT-1).
- Q-3 → **yes**: direct 1-hop suspect marking (only links starting from the changed item), no transitive cascade.
- Q-4 → **yes**: the 501 placeholder routes may sit on `main` until WT-1 and WT-2 merge.

## 5. Evidence

`migrations/sql/0026_ph05_profile_rbac.sql`, `0027_ph05_trace_suspect.sql`, `0028_ph05_review_i3.sql`;
`tests/db/test_ph05_contract.py`, `tests/db/test_ph05_api.py`; `src/peep/api/models_ph05.py`;
`contracts/openapi/peep-api.v1.json`; `tasks/PH-05-CONTRACT/RESULT.md`.
