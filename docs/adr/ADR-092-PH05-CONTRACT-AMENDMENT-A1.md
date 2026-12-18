# ADR-092 — PH-05 contract amendment A1: profile pin, derived review authors, role administration, Mode B gate, SEooC assumptions of use, requirement id

| Field | Value |
|---|---|
| Status | APPROVED (owner, in chat, 2026-12-16: OWNER-ANSWERS-R1 A-01 … A-06, A-17 … A-19 after review round 1, and A-21 … A-24 after review round 2; amended by the owner's answers A-25 … A-36 of 2026-12-17 after the WP-05-001-CORE round-2 review, and A-37 … A-40 of 2026-12-17 after its round-3 review). The owner approved the answers and the contract changes they need, and confirmed the proposals named in A-33 … A-35 (marked "owner-confirmed" below). Field names, error codes, table and trigger shapes and every other detail beyond the answers stay this amendment's **proposals** (marked "Proposal" below), not owner-approved |
| Owner | Owner |
| Source / where specified | `tasks/PH-05/OWNER-ANSWERS-R1.md` A-01 … A-06, A-17 … A-19 and A-21 … A-24 (owner, 2026-12-16); reviews `tasks/PH-05-CONTRACT-A1/REV-PH-05-CONTRACT-A1-R1.md`, `-R2.md` and responses `RESPONSE_r1.md`, `RESPONSE_r2.md`; `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md` (was `tasks/WT-1/REV-WT-1-R1.md`; branch `task/WT-1-CORE`) FND-001, -003, -004, -005, -006, -009 and §6 items 1–5, 7; ADR-089 §4; ADR-090 items 1, 2, 5, 7, 8 and Q-2 |
| Amends | ADR-090 (contract lock). ADR-090 stays APPROVED. Where the two differ, this record governs. |
| Closure gate | Merge of `task/PH-05-CONTRACT-A1` into `dev/PH-05`, then WT-1's fix round builds migration 0029 and the routes to §3 |
| Register row | `ADR-092` in `register_data.ADR` (ADR-091 is reserved for the owner's working rules) |

## 1. Context

The round-1 review of WT-1 (`REV-WT-1-R1`, REWORK_REQUIRED) found that the locked contract of ADR-090 cannot carry
four rules of ADR-089 §4:

- the compliance profile is not pinned at freeze (FND-001);
- the author of a reviewed work product is whatever the reviewer writes (FND-003);
- every user can change every role, their own included (FND-004);
- the Mode B RELEASE gate looks only at tagged items, and it defaults a missing ASIL (FND-005, FND-006).

Two items of ADR-090 are also not built yet: the SEooC assumptions of use (FND-009, ADR-090 Q-2) and a requirement's
entity id (review §6 item 7). The owner answered all six on 2026-12-16 (OWNER-ANSWERS-R1 A-01 … A-06) and approved the
contract changes. This record states those changes.

ADR-090 item 8 is kept: one migration writer. **WT-1 writes migration 0029** in its fix round, to §3 below. This
amendment adds no migration. It changes the machine contracts (OpenAPI bodies, error catalogue, lockfile schema) and
the 501 placeholder routes. The only code it changes is where a built route has to return a new required field
(A-06).

## 2. Decision

### 2.1 A-01 — compliance profile and ASIL level pinned at freeze (FND-001)

Owner: pin the profile and the ASIL level at freeze. Add a profile field and an ASIL field to lockfile section A, with
migration 0029. The gate reads the pinned value for frozen revisions, and the value at draft creation otherwise.

- **Where in the lockfile (owner-confirmed reading, A-19; discrepancy recorded).** Lockfile section A is an *array of package pins*
  (`lockfile.schema.json`, S1 §4.6). It has no single place for a field. ADR-089 §4 says "section A **header**,
  DR-009". The fields therefore go into the lockfile **header**, which `lockfile_hash` covers, under a new schema
  version `peep-lockfile/0.3`:
  - `header.compliance_profile` ∈ {`GENERAL_PE`, `AUTOMOTIVE_ISO26262_ASPICE`};
  - `header.asil_level` ∈ {`QM`, `ASIL_A` … `ASIL_D`, `SEooC`} in Mode B, and `null` in Mode A. The key is always
    present in 0.3; a missing Mode B level is invalid, never defaulted.
  - 0.3 carries section E like 0.2. 0.1 and 0.2 lockfiles carry no pin and stay valid.

  The owner accepted the pin in the header as the reading of "section A" (OWNER-ANSWERS-R1 A-19). The rejected
  alternative, A as an object with a `packages` array, would change the hash of every existing lockfile (§4).
- **Draft-creation value (Proposal).** Migration 0029 adds `compliance_profile` and `asil_level` to
  `wp2.design_revision`:
  - a BEFORE INSERT trigger copies them from the variant, whatever the caller gives;
  - they are immutable afterwards;
  - same CHECKs as `ws.product_variant`, including "ASIL level iff Mode B".

  A child draft takes the variant's values **at its own creation**, not the parent's. This follows ADR-089 §4: a
  profile change "affects only revisions created afterwards".
- **Revisions created before 0029: UNKNOWN (owner, A-17).** 0029 does **not** fill them from the variant's current
  values. Their two columns stay NULL, which means UNKNOWN; the columns are nullable for these rows only (Proposal:
  a row inserted after 0029 has a profile, enforced by the insert trigger, which refuses the insert when it finds no
  variant row; WP-05-001-CORE R2 FND-021).
  - A Mode B release of such a revision is blocked until a member holding APPROVER sets its profile and ASIL level
    explicitly. Blocker code `PROFILE_UNKNOWN` (§2.4).
  - Which RELEASE freezes this blocks (**owner-confirmed, A-34**): every RELEASE freeze of a revision whose profile is UNKNOWN, if its
    variant is Mode B now or has ever been. A variant that is `GENERAL_PE` with no `profile_decision_ref` has never
    been Mode B (a Mode B → Mode A change always records one, ADR-089 Q-4 a), so its old revisions cannot have been
    Mode B. They keep the Mode A rules and their stored value stays UNKNOWN; nothing is inferred into the column.
  - Setting it (Proposal): `PUT /revisions/{revision_id}/compliance-profile` (`RevisionComplianceIn`: profile, ASIL
    level, `rationale`, `decision_ref`) → `RevisionComplianceOut` (profile, ASIL level, `basis`, `set_by`, `set_at`,
    `rationale`, `decision_ref`). Caller holds APPROVER (403 `APPROVAL_POLICY_VIOLATION`). Only once and only while
    UNKNOWN (409 `COMPLIANCE_PROFILE_CHANGE_REFUSED`). Works on DRAFT, IN_REVIEW and FROZEN revisions: the frozen 0.1 /
    0.2 lockfile is not rewritten. **The value is stored as one append-only RECORD row of `wp2.revision_profile_set`**
    (revision id, profile, ASIL level, `set_by`, `set_at`, `rationale`, `decision_ref`), not in columns of
    `wp2.design_revision` (owner, A-28: keep the table; no exception in lifecycle trigger TR-4). The revision's own two
    columns stay NULL. In Mode B the APPROVER who sets it is an account recorded as a person (A-26).
  - **Mode A on a Mode B variant needs an owner decision (owner, A-23).** Setting `GENERAL_PE` on a revision whose
    variant is or has been Mode B (as defined above) needs `decision_ref`, a reference to an owner decision record, as
    ADR-089 Q-4 a requires for Mode B → Mode A on the variant. The APPROVER's `rationale` alone is refused with 409
    `COMPLIANCE_PROFILE_CHANGE_REFUSED`. The reference names a decision record, as ADR-089 Q-4 a requires for the
    variant (wording moved here from A-23 by A-36). `decision_ref` has the variant's form (`^(ADR|DR)-[0-9]{3,}$`) and
    is **checked for form only, for now (owner, A-35)**; in every other case it is optional and stored when given.
    The contract states where the reference and the rationale are stored and returned (from A-23, moved by A-36):
    `wp2.revision_profile_set.decision_ref` (A-28) and `RevisionComplianceOut.decision_ref`.
  - **Where `rationale` is stored and returned (R2 FND-002 a; storage owner-decided, A-28).**
    `wp2.revision_profile_set.rationale` and `RevisionComplianceOut.rationale`. Both are NULL unless `basis` is
    `SET_EXPLICITLY`.
  - `basis` ∈ {`DRAFT_CREATION`, `SET_EXPLICITLY`, `LOCKFILE_PIN`, `UNKNOWN`}.
- **The pin (Proposal; the UNKNOWN case decided by the owner, A-21).** 0029 adds the same two columns to
  `wp2.lockfile`, NULL for 0.1 and 0.2 rows. The lockfile writer (`write_header`) chooses the version each time it
  writes the header (at every submit):
  - the revision has both values (draft-creation value, or set by an APPROVER): `peep-lockfile/0.3` with them;
  - the revision's profile is UNKNOWN (created before 0029 and not set yet): **`peep-lockfile/0.2`, with section E and
    without a pin (owner, A-21).** Nothing is defaulted: no `GENERAL_PE` or other value is written into the hashed
    header. The helpers then return NULL for it (below). A value an APPROVER sets later, also on a revision frozen with
    a 0.2 lockfile, is read from `wp2.revision_profile_set` (A-28). The owner asked for A-21 to be stated here, in §3
    item 1 and in the lockfile 0.3 schema description (moved here from A-21 by A-36).

  At freeze: a 0.3 pin equals the revision's values (equal by construction; the freeze checks it). **A 0.2 lockfile is
  accepted only while the revision is still UNKNOWN (owner, A-29).** A revision created before 0029 whose profile an
  APPROVER set after its submit is returned and re-submitted, so it freezes with a 0.3 lockfile carrying the pin; until
  then P1 names it. WT-1 changes the freeze check `_p1` from "section E exactly in 0.2" to "section E in 0.2 and 0.3".
- **Gate input.** Migration 0029 redefines `platform.revision_profile(tenant, revision)`, and adds
  `platform.revision_asil_level(tenant, revision)`:
  - a FROZEN revision with a 0.3 lockfile returns the lockfile pin;
  - otherwise the revision's columns (draft-creation value, or the value an APPROVER set);
  - NULL when those are UNKNOWN. They never return the variant's current value.

  Every 0027 and 0028 trigger and the V-model gate read these helpers. Where a trigger asks "is this Mode B?" and the
  answer is NULL (Proposal): the rule is applied as in Mode B when the variant is or has been Mode B (as above), and as
  in Mode A otherwise. So UNKNOWN never relaxes a Mode B rule.
- **API.** `VModelBoardOut.compliance_profile` and `asil_level` are now the revision's values as above. A changed
  variant profile no longer changes the board of an existing revision (probe P8). `compliance_profile` becomes nullable:
  None = UNKNOWN.

### 2.2 A-02 — the author of a reviewed work product is derived (FND-003)

Owner: the system derives the author from who created or changed the item. A reviewer or approver among them is
refused. Drop or ignore a client-supplied `author_id`; add a refusal code; say whether a database trigger enforces it.

- **Body.** `ReviewRoundIn.author_id` is **dropped**. `ReviewRoundIn` forbids unknown fields, so a body that still
  sends `author_id` is refused with 422 `REQ_SCHEMA_INVALID`. It is never silently used. (Proposal: drop rather than
  ignore, so a stale client fails loudly.)
- **Out body (Proposal).** `ReviewRoundOut.author_id` is replaced by:
  - `author_ids: list[UUID]`: the derived authors when the round was recorded;
  - `author_basis`: `DERIVED`, or `DECLARED` for rounds stored before 0029, which keep their declared author as the
    only entry.

  `independent` = `author_basis` is `DERIVED`, `author_ids` is not empty, and `reviewer_id` is not in it. A round with
  no recorded author is never independent.
- **Rounds stored before 0029 (owner, A-18).** A round with `author_basis = DECLARED` is never independent. It does not
  count for the Mode B release gate, and an approval resting on it does not satisfy `NO_INDEPENDENT_APPROVAL` or
  `NO_SAFETY_APPROVAL`. Those items need a new review round on derived authors.
- **Recorded facts (Proposal).** 0029 adds `wp2.work_product_author` (RECORD: tenant, id, `design_revision_id`,
  `entity_kind`, `entity_id`, `user_id`, `basis` ∈ {`CREATED`, `CHANGED`, `INHERITED`}, `recorded_at`).
  - `CREATED` is written by the producer that creates a CONTENT entity that can be a review subject (requirement,
    assumption of use, and later kinds).
  - `CHANGED` is written by an AFTER INSERT trigger on `wp2.trace_item_change`, so every recorded change names its
    changer without a second producer call.
  - `INHERITED` rows are written by the child-draft copy for each copied entity, with the id remapped. The parent's
    authors stay authors of the copy.

  The derived authors of a subject = the distinct `user_id` of its rows in the revision.
- **Refusals and codes.**
  - Mode B, reviewer among the derived authors: 403 **`REVIEW_INDEPENDENCE_VIOLATION`** (new).
  - Mode B, approver among the review's `author_ids` ∪ the subject's current derived authors: 403
    `REVIEW_INDEPENDENCE_VIOLATION`.
  - Mode B, subject with no recorded author: 409 **`REVIEW_AUTHOR_UNKNOWN`** (new; UNKNOWN is never defaulted).
  - Mode B, a reviewer or approver whose account is not recorded as a person: 403 `APPROVAL_POLICY_VIOLATION` (A-26,
    §2.3).
  - Mode A (Proposal; the owner's answer names no mode): a reviewer among the authors is recorded as not independent,
    and an author's approval must be `SELF_APPROVED`, as 0028 does today (RK-17).
- **Database trigger: yes.** 0029 replaces `wp2.tr_review_check` and `wp2.tr_approval_check` (`CREATE OR REPLACE`).
  - Review trigger: sets `author_ids` from `wp2.work_product_author`, whatever the insert gives, and sets
    `author_id` to NULL. Then it applies the refusals above.
  - **AUTHOR role of derived authors (owner, A-24; review R1 FND-007 a).** In Mode B, a content write by a user
    without the AUTHOR role is refused with 403 `APPROVAL_POLICY_VIOLATION`. So every derived author held AUTHOR when
    writing, and a review is never blocked by a derived author without the role. The owner asked for A-24 to be stated
    in §5 and in the relevant contract descriptions (moved here from A-24 by A-36).
    - **A content write is every one of create, edit, tag, link and delete (owner, A-30), on every content write
      path of a Mode B revision (owner, A-38)**, including `POST /revisions/{id}/system-root`. Built (fix round 3): WP2
      — requirements and assumptions of use (create, change, delete), work-product tags, trace links (create, delete);
      the other modules through WP2's port `state_port.require_author` — structure (system root, stages, port
      bindings, not-connected declarations), parameters (contexts, envelopes, parameter values, envelope generation),
      component assignments (assign, unassign, applying a selection), rule instances (create, delete), the analysis
      plan (set, resolve), allocations (create, delete). Not content writes (Proposal, WP-05-001-CORE N-22): structure
      validation (derived findings), runs, what-if selections, milestones, lifecycle transitions, reviews, sign-offs,
      confirmations, profile settings, and the component library (not revision content).
    - Mode B is the revision's profile from `platform.revision_profile`; when it is NULL, the UNKNOWN rule of §2.1
      applies (Mode B rule when the variant is or has been Mode B).
    - The check is in the service. In the database (Proposal) it is checked on every row that names its writer (A-38:
      "in the database where A-30 can be checked from the writer"): the author row (create, change), the tag-change
      record (tag, §2.4a), the re-trace record (delete of an end of a suspect link, §2.4b), and, from fix round 3, a
      new trace link (`created_by`) and a new assumption of use (`created_by`); a child-draft copy repeats the
      parent's row and is not a new write. Rows that carry no writer in the database — an unsuspect link delete, a
      requirement or assumption delete or change, and every table of the other modules — are checked in the service
      only.
    - Consequence (**owner-confirmed, A-33**; follows from A-24 "so the case cannot arise"): the review trigger no longer checks the
      0028 rule "the author holds AUTHOR" against the derived authors at review time. A later loss of AUTHOR, or an
      `INHERITED` author, does not block reviews. The reviewer-role rule is unchanged.
  - Column changes (Proposal): `wp2.review.author_id` becomes nullable, and `author_ids uuid[]` is added (NULL on old
    rows) with `CHECK ((author_id IS NULL) = (author_ids IS NOT NULL))`. No RECORD row is updated.
  - The service may check first. The trigger is the authority.

### 2.3 A-03 — who may change roles (FND-004)

Owner: only a member holding APPROVER, or a new administrator role, may change roles, never their own. The first
holder is set at install. Amend the role enum or route rule if contract-bound. Owner, A-19: **both** APPROVER and
ADMINISTRATOR may change other members' roles (reading confirmed), and Mode B needs two or more people.

- **Role enum (contract-bound, amended).** `Role` gains **`ADMINISTRATOR`**. `MembershipRolesIn.roles` allows up to 5.
  0029 widens `membership_roles_check` to the five names. Until 0029 is merged, the `Literal` leads the CHECK by this
  one value. The 501 route cannot write it.
- **Route rule.** `PUT /memberships/{user_id}/roles` refuses 403 **`ROLE_CHANGE_REFUSED`** (new) when:
  - the caller holds neither APPROVER nor ADMINISTRATOR;
  - `user_id` is the caller;
  - the caller is an AI actor (Proposal);
  - the change would leave the tenant with no member holding APPROVER or ADMINISTRATOR (Proposal: otherwise nobody
    could change roles again).

  Path and body are unchanged.
- **Mode B needs two or more people (owner, A-19).** "Never their own roles" plus I3 independence mean a one-person
  install cannot work in Mode B. Mode B is refused with a clear message on a single-member install: 409
  **`MODE_B_NEEDS_TWO_MEMBERS`** (new). It is raised by `PUT /variants/{variant_id}/compliance-profile` and by variant
  creation with `AUTOMOTIVE_ISO26262_ASPICE` when the tenant has fewer than two members that are people.
  - **Who counts (owner, A-22).** Only members that are people count toward "two or more people". Members that are
    not people (service or AI accounts; wording moved here from A-22 by A-36) do not count.
  - How a member is known to be a person (**owner-confirmed, A-33**): 0029 records it per user account,
    `platform.user_account.account_kind` ∈ {`PERSON`, `SERVICE`, `AI`}, once, by the install command. An account whose
    kind is not recorded does not count: UNKNOWN is never defaulted to a person.
  - **Signing roles are held only by people in Mode B (owner, A-26).** In Mode B the roles REVIEWER, APPROVER and
    SAFETY_MANAGER are held only by accounts recorded as PERSON; service and unrecorded accounts cannot hold them or
    sign. Built (Proposal for the shape): a role change that gives one of them to a non-person in a tenant that has a
    Mode B variant is refused (403 `ROLE_CHANGE_REFUSED`, service and `platform.role_change` trigger); in a Mode B
    revision a review, sign-off, suspect-link confirmation, re-trace or revision-profile setting by a non-person is
    refused (403 `APPROVAL_POLICY_VIOLATION`, service and triggers), also when the role was given before the tenant
    used Mode B.
  - **Members of the own tenant only (owner, A-31).** An ADMINISTRATOR (or APPROVER) adds only accounts of their own
    tenant as members. Built (Proposal for the shape): 0029 records `platform.user_account.home_tenant_id`, written by
    the local bootstrap with the account and recorded once; an account whose home tenant is another tenant or not
    recorded is not added (403 `ROLE_CHANGE_REFUSED`, service and trigger). Existing members are not affected.
  - LOCAL_SINGLE_USER has no membership row and so has no person member (Proposal for the count).
    *Note 2026-12-18 (PH-05-STAGE-R1-FIX1, stage review R1 FND-009; the sentence above is kept as written): since
    0029 / 0030 the install commands `administrator` and `roles` give the single-user account a membership row; it
    counts as one person member once its kind is recorded as PERSON, so Mode B still needs a second person (A-22).*
  - The variant route and variant creation are built today, so WT-1 builds the refusal and adapts the tests that
    switch a variant to Mode B under LOCAL_SINGLE_USER (`tests/db/test_ph05_api.py`). The creation body `VariantIn`
    and `CompliancePolicyIn` both state the refusal.
  - If a Mode B tenant later drops below two people, nothing changes the variant: the independence rules then block
    reviews and approvals.
- **ADMINISTRATOR (Proposal).** It confers only role administration. It is not a reviewer, approver or safety role.
- **Install (owner-confirmed, A-33).** The first holder (ADMINISTRATOR) is granted by an install-time command, never
  through the route: `python -m peep.identity.install administrator` (and `account-kind` to record an account's kind).
  The command is allowed only while the tenant has no APPROVER or ADMINISTRATOR holder.
- **Database (Proposal).** The database does not know the caller today; only `peep.tenant_id` is set. 0029 adds
  `platform.role_change`: a RECORD of tenant, id, `user_id`, `changed_by` (NULL only for `basis = INSTALL`), `basis`
  ∈ {`INSTALL`, `MEMBER`}, `old_roles`, `new_roles`, `txid`, `changed_at`.
  - A BEFORE INSERT trigger enforces the rule above for `MEMBER`, and "no holder yet" for `INSTALL`.
  - A deferred constraint trigger on `platform.membership` INSERT or UPDATE OF `roles` requires a matching
    `role_change` row in the same transaction, and at least one APPROVER or ADMINISTRATOR afterwards.
  - Test fixtures that seed roles in SQL must write the `INSTALL` or `MEMBER` record.
  - Note (ADR-095, owner 2026-12-17): migration 0030 adds a third record type, `INSTALL_ROLES`, with no changer. It
    is written by `python -m peep.identity.install roles` and accepted only on a `LOCAL_SINGLE_USER` install with
    exactly one account. `INSTALL`, `MEMBER` and the route rule above are unchanged.
  - *Note 2026-12-18 (PH-05-STAGE-R1-FIX1, stage review R1 FND-009): so after 0030 `changed_by` is NULL for
    `basis` `INSTALL` **and** `INSTALL_ROLES` (constraint `role_change_changer_check`), not "only for `INSTALL`" as the
    first bullet of this item says; that bullet is kept as written. ADR-090 item 2 stays as history.*
  - *Note 2026-12-18 (PH-05-STAGE-R1-FIX1; owner answers A-53, A-56; migration 0031): the writer of a change of a work
    product's ASIL is recorded as one of its authors (`wp2.work_product_author` basis `ASIL_CHANGED`), so in Mode B
    that person is neither its reviewer nor its approver; an item whose only recorded author wrote its ASIL stays
    `REVIEW_AUTHOR_UNKNOWN`. A user account's `auth_mode` is recorded once (`RECORD_IMMUTABLE`).*
  - *Note 2026-12-18 (PH-05-STAGE-R2-FIX1; stage review R2 FND-018, owner answer A-60): "the tag writer counts as an
    author" (A-53) means the writer of a **change of the ASIL** (a `wp2.work_product_tag_change` record). Someone
    who rewrites only the tag's other fields (V-model stage, process group, base practice) with the same ASIL, or
    writes a first tag without an ASIL, is not made an author by that write: those fields do not decide which
    sign-offs a Mode B release needs and do not make a review stale. As built in migration 0031.*
  - *Note 2026-12-18 (PH-05-STAGE-R2-FIX1; stage review R2 FND-022 d): the head comment of migration 0031 says a
    child draft copies the ASIL writer's rows "as INHERITED like every other author row". As built (decision N-04,
    approved), `trace.copy_rows` keeps an ASIL-only writer as `ASIL_CHANGED` in the child, so the writer stays an
    author there without becoming an author of the content (`test_n04_a_child_draft_keeps_the_parents_asil_writer_as_an_author`).
    The merged migration file is not changed.*
  - *Note 2026-12-18 (PH-05-STAGE-R1-FIX1 fix round r1; owner answer (a) to task review r1 PR-002): `ReviewRoundOut`
    gains `independent_now` — `independent`, and the reviewer is not among the subject's derived authors now. The stored
    `independent` keeps its meaning; the Mode B gate counts the latest round only while `independent_now` is true, and
    the Reviews page and the V-model board show "Not independent now" (register RC-206; task decisions N-13, N-14).*
  - *Note 2026-12-18 (PH-05-STAGE-R1-FIX1 fix round r1; owner answer (a) to task decision N-15): `ApprovalOut` gains
    `counts_now` — the gate's own rule for that sign-off (newest record of its role on the latest round, `APPROVED`, not
    stale, the round independent now, the approver not among the subject's authors then or now). `decision` and
    `stale` keep their meaning; the sign-off list and the V-model board show "Sign-off does not count now" in Mode B
    (register RC-207).*
  - *Note 2026-12-18 (PH-05-STAGE-R1-FIX1 fix round r2; owner answer (a) to task review r2 PR-007): `ApprovalOut` gains
    `needed_for_release` — the gate needs this record: the gate applies to the revision (`platform.revision_mode_b`),
    the subject is a requirement or a tagged work product, the role is APPROVER (or SAFETY_MANAGER on an ASIL A–D
    subject), and it is the newest record of its role on the latest round; the same rule the gate's `_blockers` applies.
    "Sign-off does not count now" is shown only for a needed, `APPROVED`, not stale sign-off with `counts_now` false, so
    the screen marks a sign-off only where the release-blocker list has a line for it; the note above ("in Mode B") is
    kept as written (register RC-208; task decision N-16).*

### 2.4 A-04 — what the Mode B RELEASE gate covers (FND-005, FND-006)

Owner: every requirement of the revision is tagged, reviewed and independently approved. A missing ASIL blocks the
gate (UNKNOWN is never defaulted), and trace gaps are reported. Amend the gate-finding codes if contract-bound.

- **Were the codes contract-bound?** No. `release_blockers` was `list[str]` with free text, and the freeze P1 findings
  are free text. This amendment **binds them** (Proposal): every `VModelBoardOut.release_blockers` entry matches
  `^<CODE>: [^\r\n]+$` (one line per entry), with `<CODE>` from `ReleaseBlockerCode`; `RELEASE_BLOCKER_CODES` is
  derived from that `Literal`, and a contract test keeps both equal to this table:

  | Code | Blocks when (Mode B, for the revision's pinned profile) |
  |---|---|
  | `PROFILE_UNKNOWN` | the revision was created before 0029 and its profile or ASIL level is still UNKNOWN (A-17, §2.1) |
  | `SUSPECT_LINK` | a trace link of the revision is suspect (ADR-090 item 3) |
  | `UNTAGGED` | a requirement of the revision has no work-product tag; every requirement is covered, tagged or not |
  | `ASIL_MISSING` | a tagged work product (every requirement included) has no `asil`; `QM` must be stated to waive the safety sign-off |
  | `NOT_REVIEWED` | no review round on the item |
  | `REVIEW_NOT_ACCEPTED` | the latest round's verdict is `REWORK_REQUIRED` or `REJECT` |
  | `REVIEW_STALE` | the item changed after its latest round (P.2 ST-6), or its tag's ASIL changed (A-25, §2.4a) |
  | `NO_INDEPENDENT_APPROVAL` | no current `APPROVED` by an `APPROVER` who is not among the authors, on the latest accepting, independent round (a `DECLARED` round is never independent, A-18) |
  | `NO_SAFETY_APPROVAL` | `asil` ∈ ASIL_A … ASIL_D and no current `APPROVED` by a `SAFETY_MANAGER` (ADR-089 §4 "Author != Safety approver") |
  | `APPROVAL_REJECTED` | the newest record of an approval role is `REJECTED` (**owner-confirmed, A-34**; FND-008: the newest record per role counts) |
  | `CHANGE_TRACKING_MISSING` | the item's kind has no change producer, so suspect marks and staleness cannot be computed (**owner-confirmed, A-34**: the 14 CONTENT kinds without a producer block a Mode B release until producers are built; FND-007) |

  The freeze P1 findings carry the same entries with the prefix `MODE_B_GATE: ` (gate findings stay under P1,
  review §6 item 6).
- **Trace gaps (reported, not blocking).** `VModelBoardOut.trace_gaps: list[TraceGapOut]`. Each entry has `v_stage`
  (the gate), `entity_id`, `entity_kind`, `label` and `missing` ∈ {`SOURCE`, `DESIGN`, `TEST_CASE`, `EVIDENCE`}. These
  are the four traces of ADR-089 §4: requirement up to source, down to design, to at least one test case; test case
  to evidence. The list is empty in Mode A. Which link types count for each `missing` value is WT-1's proposal, to be
  recorded in its decisions (§5).

### 2.4a A-25 — who lowers an ASIL; an ASIL change reopens the review (WP-05-001-CORE R2 FND-015)

Owner: only an APPROVER may lower an ASIL; a tag change that changes the ASIL invalidates earlier review and sign-off,
so the item needs a new review.

- Built (Proposal for the shape): lowering means a known tag `asil` changed to a lower level (QM < ASIL_A < … < ASIL_D)
  or removed. In Mode B it needs APPROVER as well as AUTHOR (A-30): 403 `APPROVAL_POLICY_VIOLATION`. Every ASIL change
  writes a RECORD row of `wp2.work_product_tag_change` (old and new ASIL, writer, transaction); the database refuses a
  Mode B ASIL update without its record and a lowering record by a writer without APPROVER.
- Review R3 FND-025 (Proposal): the same guard covers the delete and the insert of a tag row, so a delete and a new
  insert is no way around the record. In Mode B, deleting a tag that carries an ASIL while its entity exists removes
  the ASIL and needs its record (`new_asil` NULL, so an APPROVER); the cascade of deleting the entity needs none. A tag
  inserted for an entity whose ASIL changes were recorded before needs a record of its own transaction naming its ASIL.
  No route deletes a tag; the guard is for writes around the service.
- A review round records the ASIL it judged (`wp2.review.subject_asil`, set by the review trigger). When the tag's
  ASIL differs from it, the round is STALE and every sign-off resting on it is stale (`REVIEW_STALE`). Mode A applies
  the staleness too; the APPROVER rule is a Mode B rule, like every role rule (WP-05-001-CORE N-15).

### 2.4b A-27 — the suspect-link re-trace rule in the database (R1 FND-002, R2 FND-014; §5 item 1)

Owner: enforced in the database too; a trigger stops any delete, including cascades from deleting a supported
requirement or other entity, that clears a suspect link without an independent reviewer (not the changer) and an audit
record; the service-level cascade path is closed too.

- Built (Proposal for the shape): RECORD table `wp2.trace_link_retrace` (link, change, `retraced_by`, `txid`). Its
  insert trigger requires, in Mode B, a REVIEWER or SAFETY_MANAGER who is not the changer, holds AUTHOR (A-30) and is a
  person (A-26). A BEFORE DELETE trigger on `wp2.trace_link` refuses, in Mode B, the delete of a suspect link without
  such a record of the same transaction (403 `APPROVAL_POLICY_VIOLATION`), whatever deletes it: the link route, a
  requirement or assumption delete, or the cascade of any entity delete of another module. The services write the
  record (and the audit event `RETRACE_SUSPECT_LINK`) before the delete; the requirement delete covers the suspect
  links of the assumptions of use that go with the requirement.
- **"The changer" (owner, A-37; review R3 FND-022).** The changer of a suspect link is everyone who changed the source
  since the link was last confirmed. Built (Proposal for the shape): `wp2.suspect_link_changers(link)` returns the
  writers of every change record of the source item in the link's revision since the link's last confirmation (or,
  never confirmed, its creation), and of the change it is suspect for; for a link copied into a child draft and not
  confirmed there, also the changers of the parent's link it repeats (`wp2.trace_link.copied_from_link`). None of them
  confirms or re-traces the link: service (`trace.check_retrace`, `trace.confirm`) and database
  (`wp2.tr_confirmation_check`, `wp2.tr_retrace_check`). A change made before the last confirmation does not count.

### 2.5 A-05 — SEooC assumed ASIL and assumptions of use (FND-009; ADR-090 Q-2)

Owner: built in WT-1's fix round, in migration 0029; define the contract shape here.

- **Assumed ASIL (Proposal).** When the revision's pinned `asil_level` is `SEooC`, the `asil` of a requirement's
  work-product tag **is** its assumed ASIL. `WorkProductTagOut.asil_basis` and `VModelItemOut.asil_basis` say
  `ASSUMED` there, and `ASSIGNED` otherwise (`null` when `asil` is null). The basis is computed, not stored. A missing
  assumed ASIL is `ASIL_MISSING` (§2.4).
- **Assumptions of use (Proposal).** 0029 adds the CONTENT entity kind `ASSUMPTION_OF_USE` and the table
  `wp2.assumption_of_use`:
  - columns: tenant, `id` = entity id, `design_revision_id`, `key` matching `^AOU-[A-Z0-9][A-Z0-9_.-]{0,62}$` (unique
    per revision), `requirement_id`, `statement` (1–4000), `created_by`, `created_at`;
  - `requirement_id` is a typed FK to a `REQUIREMENT_REVISION` entity of the same revision, ON DELETE CASCADE: "each
    traced to the requirement it supports" (ADR-089 §4);
  - an insert is refused with 409 **`SEOOC_ASSUMPTION_REFUSED`** (new) unless the pinned level is `SEooC`; the one
    exception is the child-draft copy below (A-32). A change of an assumption of use in a revision that is not SEooC is
    refused with the same code;
  - **child draft after the variant left SEooC (owner, A-32):** the child is created and copies the parent's
    assumptions of use as records flagged for review (`flagged_for_review`, returned in `AssumptionOfUseOut`); they are
    never changed there, only deleted. Whether a flagged assumption blocks the gate is a proposal (not now;
    WP-05-001-CORE N-19);
  - DRAFT-only writes as for other content; copied into a child draft with the requirement id remapped; a change
    records `wp2.trace_item_change`, and a creation records `wp2.work_product_author` `CREATED`.
- **Routes (contract-first, 501 until built, If-Match on writes):**
  - `GET /revisions/{revision_id}/assumptions-of-use?requirement_id=` → `AssumptionOfUsePage`;
  - `POST /revisions/{revision_id}/assumptions-of-use` (`AssumptionOfUseIn`) → 201 `AssumptionOfUseOut`;
  - `PUT /revisions/{revision_id}/assumptions-of-use/{aou_id}` → `AssumptionOfUseOut`;
  - `DELETE /revisions/{revision_id}/assumptions-of-use/{aou_id}` → 204.

### 2.6 A-06 — `RequirementOut` carries the entity id

`RequirementOut.id: UUID` is the requirement's entity id (kind `REQUIREMENT_REVISION`). A client can name it as a
trace end, review subject, work product or assumption-of-use target. The built requirement routes return it
(`routes/requirements.py`, one line). `RequirementIn` is unchanged; the key stays the path parameter.

## 3. Migration 0029 — what WT-1 builds (contract for the fix round)

One forward-only migration `0029` (revises 0028), written by WT-1 (ADR-090 item 8). It holds §2.1–§2.5:

1. Revision profile columns and the trigger, and the RECORD table `wp2.revision_profile_set` with `set_by`, `set_at`,
   `rationale` and `decision_ref` (owner, A-28; A-23, R2 FND-002); lockfile pin columns. **No backfill:** revisions created
   before 0029 keep NULL (UNKNOWN) profile and ASIL level (A-17), never the variant's current values. **Lockfile of an
   UNKNOWN revision (owner, A-21):** `write_header` writes `peep-lockfile/0.2` (section E, no pin) while the revision's
   profile is UNKNOWN, and `peep-lockfile/0.3` once it has both values; nothing is defaulted into the header. The freeze
   check `_p1` becomes "section E in 0.2 and 0.3", and accepts 0.2 only while the profile is UNKNOWN (A-29).
2. `platform.revision_profile` and `revision_asil_level` redefined (NULL for UNKNOWN). The UNKNOWN rule of §2.1:
   `PROFILE_UNKNOWN` blocks a RELEASE freeze, and `PUT /revisions/{revision_id}/compliance-profile` sets the values once
   (APPROVER); `GENERAL_PE` on a revision of a variant that is or has been Mode B needs `decision_ref` (A-23).
3. `wp2.work_product_author`, its trigger from `trace_item_change`, the `wp2.review` columns, and the replaced
   `tr_review_check` and `tr_approval_check`. A `DECLARED` round (author_id set, author_ids NULL) is never
   independent (A-18). Mode B content writes by a user without AUTHOR are refused (A-24, §2.2).
4. Membership CHECK with `ADMINISTRATOR`; `platform.role_change` and its triggers. The `MODE_B_NEEDS_TWO_MEMBERS`
   refusal (A-19) is in the service and, Proposal, in `ws.tr_profile_change` with a count of members that are
   people (A-22), and the record of which user accounts are people (Proposal, §2.3).
5. Entity kind `ASSUMPTION_OF_USE`, `wp2.assumption_of_use` and its guard.

The value sets in 0029 equal the `Literal`s of `peep.api.models_ph05`. Error codes are raised with
`platform.raise_code` using the five new catalogue codes. WT-1 then removes "501 until then" from the routes it builds
(`tests/api/test_api_contract.py` `ROUTE_MAP`).

## 4. Alternatives considered

- **A-01**
  - Section A turned into an object holding the package array and the pin: changes the hash of every stored lockfile.
  - The pin as a pseudo-package entry inside the A array: mixes two kinds of row.
  - The variant's current value until freeze: against ADR-089 §4.
  - Backfill pre-0029 revisions from the variant's current value: defaults UNKNOWN; rejected by the owner (A-17).
- **A-02**
  - Keep `author_id` and ignore it silently.
  - Derive authors from `trace_item_change` alone: creation is not recorded there.
  - Derive them from `platform.audit_event`: ordinary writes are not audited there.
- **A-03**
  - Service check only, with no database record.
  - ADMINISTRATOR also confers approval authority.
- **A-04**
  - Keep free-text blockers.
  - A separate structured `blockers` list beside the strings: two lists for one fact.
  - Trace gaps as blockers: the owner said "reported".
- **A-05**
  - A separate `assumed_asil` column beside the tag's `asil`.
  - Assumptions of use as trace links of a new link type: P.1 vocabulary change.
  - One assumption of use supporting several requirements.

## 5. Not decided by the owner's answers (recorded, not resolved)

1. ~~FND-002: a suspect link cleared by delete and re-create~~: **decided by the owner (A-27)**, a database rule with a
   re-trace record (§2.4b).
2. ~~FND-008 `APPROVAL_REJECTED` and FND-007 `CHANGE_TRACKING_MISSING`~~: **confirmed by the owner (A-34)**.
3. Whether a SEooC safety requirement must have at least one assumption of use to pass the gate. Not a blocker in this
   amendment.
4. The link types that close each trace-gap kind. Test-case (`TC-…`) and evidence (`EVD-…`) entities may not exist in
   PH-05, so those gaps would always show.
5. ~~Backfill of existing revisions~~: decided by the owner (A-17), UNKNOWN and blocked. The lockfile of such a
   revision is decided too (A-21: `peep-lockfile/0.2`, no pin), and so is Mode A on a Mode B variant (A-23:
   `decision_ref`). Which RELEASE freezes the block applies to (variant is or has been Mode B) is confirmed (A-34);
   the storage is the table `wp2.revision_profile_set` (A-28). Still a proposal: the shape of the set route.
6. Mode A behaviour of A-02 (recorded, not refused). ~~Owner question: the "author holds AUTHOR" rule for derived
   authors~~: **answered by the owner (A-24)**, Mode B content writes by a user without AUTHOR are refused (§2.2).
   What counts as a content write is decided (A-30: create, edit, tag, link, delete), and dropping the review-time
   AUTHOR check is confirmed (A-33).
7. ~~The install command's name and form~~: confirmed as built (A-33).
8. Work-package IDs (FND-013): set by OWNER-ANSWERS-R1 A-08 (`WP-05-001-CORE` …); no contract change, out of scope here.
9. Decided after review round 1: the header placement of the pin and "both APPROVER and ADMINISTRATOR" (A-19,
   owner-confirmed readings); a one-person install cannot run Mode B (A-19); `DECLARED` rounds are not independent
   (A-18).
10. Decided after review round 2: the lockfile of an UNKNOWN revision (A-21); only people count for Mode B (A-22);
    Mode A on a Mode B variant's revision needs an owner decision reference (A-23); Mode B content writes need AUTHOR
    (A-24). How a user account is recorded as a person: confirmed as built (A-33).
11. Decided after the WP-05-001-CORE round-2 review (2026-12-17): A-25 (§2.4a), A-26 and A-31 (§2.3), A-27 (§2.4b),
    A-28 (§2.1), A-29 (§2.1), A-30 (§2.2), A-32 (§2.5); A-33 … A-35 confirm proposals; A-36 moved the wording of A-21 …
    A-24 into this record.
12. Decided after the WP-05-001-CORE round-3 review (2026-12-17): A-37 (§2.4b, "the changer"), A-38 (§2.2, every
    content write path), A-39 (WP-05-001 closes after FND-022 … FND-025 are fixed on its branch). A-40 cut rows A-26,
    A-28, A-29, A-32 … A-34 and A-36 of OWNER-ANSWERS-R1 to the owner's answer; the wording moved here:
    - A-26: "recorded as a person" means `account_kind` PERSON; service and unrecorded accounts cannot hold the three
      roles or sign (§2.3).
    - A-28: the register row of this ADR is amended with the text; no exception in the TR-4 lifecycle trigger (§2.1).
    - A-29: the freeze check accepts a `peep-lockfile/0.2` lockfile only while the revision's profile is UNKNOWN (§2.1).
    - A-32: `SEOOC_ASSUMPTION_REFUSED` no longer blocks the child of a former SEooC; the code stays for a create or
      change of an assumption outside a SEooC revision (§2.5).
    - A-33: what was confirmed: `account_kind` (PERSON / SERVICE / AI; unrecorded does not count); the install command
      `python -m peep.identity.install administrator` / `account-kind`; the review-time AUTHOR check dropped (A-24
      checks at write time).
    - A-34: what was confirmed: `APPROVAL_REJECTED`, `CHANGE_TRACKING_MISSING`, and `PROFILE_UNKNOWN` for variants that
      are or were Mode B; the 14 content kinds without a change producer block a Mode B release until producers are
      built.
    - A-36: the wording it moved was the ADR section pointers, "(service or AI accounts)" and the storage notes.

Conflict with the architecture documents: ADR-089 §4 says "section A header". The lockfile schema has a header and an
array A, not a section-A header. The owner accepted the header (A-19). Recorded in §2.1; ADR-089's wording is not
changed here.

## 6. Changed contract files

- `src/peep/api/models_ph05.py`:
  - `Role` + `ADMINISTRATOR`; `MembershipRolesIn` max 5 roles and its rule;
  - `ReviewRoundIn` without `author_id`; `ReviewRoundOut.author_ids` and `author_basis`;
  - `ApprovalIn` rule text;
  - `ReleaseBlockerCode`, `ReleaseBlocker`, `TraceGapKind`, `TraceGapOut`; `VModelBoardOut.release_blockers` pattern
    and `trace_gaps`; revision-pinned `compliance_profile` and `asil_level`;
  - `AsilBasis` on `WorkProductTagOut` and `VModelItemOut`; `AuthorBasis`;
  - `AssumptionOfUseIn`, `AssumptionOfUseOut`, `AssumptionOfUsePage`, `AouKey`; after the WP-05-001-CORE round-2
    review: `AssumptionOfUseOut.flagged_for_review` (A-32) and the `AssumptionOfUseIn` text (A-30);
  - round 1: `ProfileBasis`, `RevisionComplianceIn`, `RevisionComplianceOut`; `PROFILE_UNKNOWN`; nullable
    `VModelBoardOut.compliance_profile`; `independent` / `author_basis` text (A-18); `CompliancePolicyIn` text (A-19);
  - round 2: `RevisionComplianceIn.decision_ref`, `RevisionComplianceOut.rationale` and `decision_ref` (A-23);
    `RELEASE_BLOCKER_CODES` derived from `ReleaseBlockerCode` and the one-line blocker pattern `^(…): [^\r\n]+$` (R2
    FND-004); `CompliancePolicyIn`, `ReviewRoundIn`, `AssumptionOfUseIn` text (A-22, A-24).
- `src/peep/api/models.py`: `RequirementOut.id`; round 2: `VariantIn` and `RequirementIn` text (A-22, A-24).
- `src/peep/api/routes/requirements.py`: returns `RequirementOut.id` (A-06).
- `src/peep/api/routes/compliance.py`: four assumption-of-use routes and `PUT /revisions/{revision_id}/compliance-profile`,
  501 until built.
- `contracts/openapi/peep-api.v1.json`: regenerated (`python -m peep.api.openapi`).
- `contracts/errors/error_codes.json`: `REVIEW_INDEPENDENCE_VIOLATION`, `REVIEW_AUTHOR_UNKNOWN`, `ROLE_CHANGE_REFUSED`,
  `SEOOC_ASSUMPTION_REFUSED`, `MODE_B_NEEDS_TWO_MEMBERS` (round 2: counts people, A-22); round 2: the meaning of
  `COMPLIANCE_PROFILE_CHANGE_REFUSED` names the revision route (A-23).
- `contracts/schemas/domain/lockfile.schema.json`: `peep-lockfile/0.3`, `header.compliance_profile`,
  `header.asil_level`; examples `contracts/fixtures/examples/lockfile/{valid,invalid}/a1_*`.
- `tests/api/test_api_contract.py` (`ROUTE_MAP`) and `tests/db/test_ph05_api.py` (501 list): the new routes;
  `tests/db/test_ph05_api.py::test_requirement_out_carries_its_entity_id` (A-06); round 2: the revision profile route
  in the 501 list, and `tests/api/test_ph05_a1_contract.py` (the five new codes by name and status, the blocker codes
  and pattern, the revision profile body, A-21 … A-24 in the contract text).

## 7. Evidence

This record; `tasks/PH-05/OWNER-ANSWERS-R1.md`; `tasks/WP-05-001-CORE/REV-WP-05-001-CORE-R1.md` and `-R2.md` (on
`task/WT-1-CORE`), `-R3.md`; the files of §6;
`tests/contracts/test_schemas.py` (lockfile examples). Migration 0029 and its tests: WP-05-001-CORE fix rounds 1 to 3
(`tests/db/test_wp05_001_wt1_core.py`, `tests/db/test_ph05_contract.py`).
