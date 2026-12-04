# Part U — Intelligent engineering reuse library (Rev 3.1 delta)

## U.1 Purpose, status and sources

**Purpose.** This Part architects the intelligent, evidence-aware engineering reuse library that the owner requires as "a core PEEP product requirement, not a future convenience feature" (OWN §5). Engineers publish, discover, review, version and reuse engineering blocks across projects. For a target need, PEEP evaluates whether a candidate block is **applicable**, using structured data, engineering rules and calculations, not text similarity. It then recommends one of four outcomes: reuse, adapt, compose or create (OWN §5).

**Status.**

- The owner accepted the direction on 2026-12-05: architect the library now (OD-A), and start with personal and organisation scopes, with the public scope designed but not built (OD-C).
- Everything else in this Part is **PROPOSED**.
- The block manifest schema is a **DRAFT**. The owner requirement says not to freeze it before it has been prototyped (OWN §5.1).

**What this Part closes or dispositions:**

- disagreement item D-22;
- lineage gap G-C1 and agreed finding AG-05;
- the Codex lineage finding F-01 (CRITICAL) and F-02 (library scopes and trust).

**Sources:**

- OWN §4.2, §4.3, §5, §5.1–5.3 and §6 (PEEP-REQ-OWNER-001 Rev 0.1);
- lineage comparison Rev 0.1, §10 OD-A and OD-C;
- task packet CL-01-02 rev 0.3.

**Design principle: one registry, not two.** A block is a **composition of existing Rev 3.0 knowledge packages plus a manifest**. Its versions are stored as packages of a new kind, `BLOCK`, in the MOD-04 package registry. It therefore inherits immutability, publication, change classes (D.9), signing and lockfile pinning (DR-009), instead of duplicating them. What is genuinely new lives in a new module, MOD-19:

- the applicability evaluation;
- the recommendation;
- the maturity state and its promotions;
- the library scopes;
- discovery.

## U.2 Concepts

| Concept | Definition | Rev 3.0 basis |
|---|---|---|
| Engineering block | A reusable unit of engineering with a function, interfaces, limits, content, evidence and maturity: a power stage, passive network, magnetic, control loop, firmware module, sensing chain, protection scheme, test setup, calculation or workflow stage | New (OWN §4.2, §5) |
| Block version | An immutable, published package of kind `BLOCK`: manifest plus pinned member packages | MOD-04 package version (D.9) |
| Block content | The member packages: topology, method, parameter, component, simulation template, firmware module, HAL profile, test procedure, schematic scaffold, document, or another block | B.2–B.4 package types; Parts F, G, H, I, J, L |
| Library | The set of block versions visible in one scope | New |
| Scope | PERSONAL (one user), ORGANISATION (one organisation within a tenant), PUBLIC (cross-tenant; designed, not built) | Part V tenancy |
| Maturity | Trust state of a block version, changed only by recorded transitions with evidence and an authorised approver | New (OWN §5.2) |
| Target context | What the engineer needs: required function, ports, operating points, standards, required maturity, scope and lockfile | Part E contexts and envelopes |
| Applicability result | Per (block version, target context): criteria C1–C9 in K3 with reasons and evidence references | D.5 three-valued logic |
| Recommendation | REUSE / ADAPT / COMPOSE / CREATE, with a status (RESOLVED or UNRESOLVED), reasons, unknowns, required re-verification and an optional human override | New (OWN §5) |
| Adoption | Instantiating a block version into a design revision and pinning it in the lockfile | WF-04 instantiation; lockfile section A |

**Mapping of block content to existing package kinds (U-AC-01).**

| Block member kind | Existing Rev 3.0 package / owner | What the block adds |
|---|---|---|
| TOPOLOGY | Object-type and topology store, MM-04.04 (WP4A) | Fixes the subset of a template the block covers, e.g. `inv.vsi2l#leg` |
| METHOD | Method and constraint-definition store, MM-04.06 (WP5) | Declares which methods characterise the block and their validity ranges |
| PARAMETER | Parameter-definition store, MM-04.05 (WP3); parameter packages | Binds fixed design values (e.g. thermal path) |
| COMPONENT | Component revisions, MOD-07 (lockfile section D) | Pins the parts that make up the block |
| SIMULATION_TEMPLATE | MM-04.08 (MOD-12) | Supplies a verification model |
| FIRMWARE_MODULE, HAL_PROFILE | MOD-10 artefacts and MM-04.09 | Reusable firmware functions with their peripheral needs |
| TEST_PROCEDURE | MOD-13 test definitions | Reusable verification procedures and expected results |
| SCHEMATIC_SCAFFOLD | MOD-09 scaffolds (DR-021) | Reusable circuit fragments, still scaffolds |
| DOCUMENT | MOD-14 artefacts | Design notes and rationale |
| BLOCK | MOD-04, kind `BLOCK` | Composition of blocks (U.6 rule 3) |

No block content is copied into MOD-19 tables. A block version references member package versions by (ref, version, sha256).

## U.3 Block manifest

The manifest is JSON validated against `contracts/schemas/domain/block_manifest.schema.json` (DRAFT 0.1.0). The table traces each OWN §5.1 element to a manifest field (U-AC-02).

| OWN §5.1 element | Manifest field(s) | Notes |
|---|---|---|
| Stable unique identifier and semantic version | `block_id`, `version` | Identity unique within a scope; SemVer with D.9 change classes |
| Category, purpose, function, applicability | `category`, `function.provides`, `function.description`, `function.assumptions`, `function.exclusions` | `provides` uses a controlled function vocabulary (OD-LIB-1) |
| Inputs, outputs, interfaces, terminals, units, signal/power definitions | `interfaces[]` (`port`, `port_type`, `direction`, `terminals`, `units`) | Port types reuse the topology vocabulary (Part F) |
| Operating limits, constraints, assumptions, exclusions | `envelope`, `ratings`, `function.assumptions`, `function.exclusions` | Limits inclusive unless `exclusive: true` |
| Dependencies and compatibility | `dependencies[]`, `content.packages[]` | Resolved against the target lockfile (criterion C5) |
| Design content, models, calculations, source files, documentation | `content.packages[]`, `thermal_model` and other model bindings | Pins member package versions with hashes |
| V&V plans, test cases, results, evidence | `verification.plan`, `verification.evidence[]`, `verification.physical_validation` | `physical_validation` is NONE, PARTIAL or COMPLETE, never inferred |
| Applicable standards and compliance status | `standards.evidence[]` (`standard`, `edition`, `status`, `evidence_ref`) | Status values separate self-assessment from third-party certification (OWN §6) |
| Provenance, creator/owner, IP and licence, reuse permissions | `provenance` (`owner`, `created_by`, `origin`, `derived_from`), `licence` (`id`, `ip_owner`, `reuse_scopes`) | `created_by` = HUMAN, AI_PROPOSED or IMPORTED |
| Maturity/trust status, review history | `maturity`, `review_history[]` | `maturity` in the manifest is a snapshot at publication; the authoritative current state is `lib.block_maturity` (U.7) |
| Change history, known issues | `history[]`, `known_issues[]` | |
| Machine-readable manifest; import/export package format | the manifest itself; `package_format` | Export archive format in U.13 |
| (Added) adaptation points | `adaptation_points[]` (`quantity`, `means`, `reverification`) | Defines which limit failures can be cured by controlled change (U.6 rule 4) |
| (Added) method validity | `methods[].validity` | Input and output ranges inside which the block's methods are trusted (criterion C6) |

## U.4 Module MOD-19 Engineering Reuse Library

| Field | Specification |
|---|---|
| Purpose | Publish, discover, evaluate, recommend and govern reusable engineering blocks |
| Responsibilities | Block catalogue and discovery index; applicability evaluation orchestration (C1–C9); recommendation; maturity state and transitions; scope and access rules; adoption records; block import/export validation |
| Not responsible for | Storing block content (MOD-04 packages); computing engineering quantities (MOD-06 methods); evaluating expressions (MM-06.05 single evaluator); evidence storage (MOD-14); file sandboxing (MOD-16, Q.5) |
| Internal components | MM-19.01 Catalogue and discovery index · MM-19.02 Applicability orchestrator · MM-19.03 Recommendation engine · MM-19.04 Maturity and promotion service · MM-19.05 Scope and permission rules · MM-19.06 Adoption and adaptation service · MM-19.07 Import/export validator |
| Inputs / outputs | Block manifests and target contexts → applicability results, recommendations, maturity transitions, adoption records |
| Data owned | Schema `lib` (U.9) |
| Dependencies | MOD-04 (packages), MOD-05 (contexts, instantiation), MOD-06 (methods, evaluator), MOD-07 (components), MOD-14 (evidence, approvals, lockfile), MOD-15 (approval workflow), MOD-16 (import sandbox), MOD-01 (identity) |
| Interfaces | Provides I-23, I-24; consumes I-1, I-3, I-6, I-12, I-13, I-21 (U.10) |
| Error handling | `MANIFEST_INVALID`, `BLOCK_NOT_VISIBLE`, `MATURITY_TRANSITION_NOT_ALLOWED`, `PROMOTION_EVIDENCE_MISSING`, `SELF_PROMOTION_FORBIDDEN`, `LICENCE_NOT_PERMITTED`, `IMPORT_REJECTED` |
| Lifecycle | Block version: as package (DRAFT → PUBLISHED → DEPRECATED → RETIRED). Maturity: U.7 state machine, independent of package lifecycle |
| Performance | Discovery prefilter in SQL; full evaluation of ≤ 50 candidates × 10 operating points ≤ 30 s (PROPOSED target) |
| Security | Scope-based row-level security; promotion needs an authorised human approver ≠ author; imported content sandboxed |
| Layer | L3, beside MOD-06 |
| Owner | Library owner (role to be named, OD-LIB-3) |

![D30 — Reuse evaluation flow: discovery prefilter, per-criterion K3 evaluation with derived engineering quantities, and the recommendation rules.](../img/D30_reuse_flow.png){width=11.1cm}

## U.5 Applicability evaluation

**Criteria.** Every candidate is evaluated against every target context on nine criteria. Each criterion returns TRUE, FALSE or UNKNOWN (D.5) with a reason code, the quantities that failed, the values used and an evidence reference. ERROR is separate and absorbs (D.5, D.7).

| ID | Criterion | Rule | Reason codes |
|---|---|---|---|
| C1 | Function | Target function ∈ `function.provides` (or provided by the composition) | OK, FUNCTION_NOT_PROVIDED |
| C2 | Interfaces / terminals | Each required port is matched to a distinct block port with the same port type; direction compatible (a required INPUT accepts INPUT or BIDIRECTIONAL, OUTPUT accepts OUTPUT or BIDIRECTIONAL, BIDIRECTIONAL accepts only BIDIRECTIONAL); every unit the target states equal to the block's unit for that dimension; polarity equal when the target states it. A dimension the target states but the block does not is UNKNOWN (`BLOCK_UNSPECIFIED`). Internal bindings of a composition are checked the same way | OK, PORT_MISSING, DIRECTION_INCOMPATIBLE, UNITS_INCOMPATIBLE, POLARITY_INCOMPATIBLE, PORT_INCOMPATIBLE, BLOCK_UNSPECIFIED |
| C3 | Ratings, including thermal | Target-side derived quantities (current, junction temperature, capacitor ripple current, required capacitance …) within block ratings; K3 AND over all rated quantities | OK, EXCEEDS_RATING |
| C4 | Operating envelope | Every target operating-point value inside the declared envelope; limits inclusive unless declared exclusive | OK, OUTSIDE_ENVELOPE |
| C5 | Dependencies | Every dependency resolvable in the target lockfile | OK, DEPENDENCY_UNRESOLVED |
| C6 | Method validity | Target inputs, and computed values that the methods produce, inside each method's validity ranges | OK, OUTSIDE_VALIDITY |
| C7 | Standards | Block evidence covers each standard the target requires (status other than NOT_ASSESSED) | OK, NO_REQUIREMENT, STANDARD_NOT_COVERED |
| C8 | Evidence maturity | Current block maturity ≥ maturity the target requires | OK, MATURITY_INSUFFICIENT |
| C9 | Licence / permissions | Licence permits reuse in the target scope | OK, LICENCE_NOT_PERMITTED |

**Missing data and non-applicability (no defaults).**

- If the target explicitly declares no requirement (for example an empty set of required standards), the result is TRUE with `NO_REQUIREMENT`.
- If the target is silent, the result is UNKNOWN with `TARGET_UNSPECIFIED`.
- If the block lacks the data, the result is UNKNOWN with `BLOCK_UNSPECIFIED`. The block side is checked first.
- All nine criteria are evaluated in every case, so the record shows every gap and not only the first failure.

**Evidence references (mandatory).** Every criterion result carries an `evidence_ref` naming the record it rests on (schema `applicability_result.schema.json`, field required):

| Scheme | Meaning | Used by |
|---|---|---|
| `manifest:<block>@<version>#<field>` | A declared block property | C1, C2, C7, C8 (production: the current `lib.block_maturity` row), C9 |
| `context:<context>#<field>` | A target-context value; suffix `:absent` records that it was missing | C7 `NO_REQUIREMENT`, every `TARGET_UNSPECIFIED` |
| `lockfile:<context>` | The target lockfile | C5 |
| `calc:<methods>:<input fingerprint>` | The calculation that produced the derived quantities. In production this is the `wp5.calculation_run` id; the reference evaluator uses the methods plus a SHA-256 fingerprint of every input, so a changed input gives a new reference | C3 and C6 when a derived quantity was used |
| `recipe:<recipe>` | The composition recipe | Composition-level criteria |

A result without an evidence reference is invalid. This answers review finding CX-CL0102-D-004.

**Derived quantities come from methods, never from the language model.** C3 and C6 need engineering quantities on the target side, such as line current (G-01), junction temperature from the electrothermal solver group (G-07/G-08) or DC-link ripple and hold-up (G-03). MM-19.02 obtains them by requesting an analysis from MOD-06 (I-12) with the block's pinned methods, components and parameters, run against the target context. The run is a normal calculation run (RECORD), so the applicability result references its evidence. If an input is missing, the quantity is absent and the criterion is UNKNOWN. If the solver does not converge, the criterion is UNKNOWN with the solver status attached; it is never silently treated as a pass.

**Envelopes with several operating points.** Applicability is evaluated per operating point of the target envelope (Part E). The criterion result over the envelope is the K3 AND of its per-point results, and the per-point results are kept, so a single failing point (for example OP-008, battery mode) is visible.

**Expression and evaluator.** In production, criteria are constraint definitions in the neutral AST, evaluated by the single evaluator MM-06.05. There is no second evaluator: the reference worksheet `worksheets/reuse_applicability.py` is an oracle for tests, not a runtime component. The authoring and runtime-engine choice for that AST remains open (OD-01, as reframed by disagreement item D-12).

**What a language model may do here (OWN §5).** It may draft manifests and summarise a recommendation record in words (UC-AI-3 style, Q.8). It never produces a criterion result, never certifies compatibility and never changes maturity.

## U.6 Recommendation

**Rules (normative, PROPOSED).**

| # | Rule | Outcome |
|---|---|---|
| 1 | Manifest fails schema validation | Error `MANIFEST_INVALID`; nothing evaluated |
| 2 | C1 or C2 FALSE for every candidate and every candidate composition | CREATE |
| 3 | No single candidate gives REUSE or ADAPT, and a composition recipe whose declared function equals the target function validates: every slot count is a positive integer, every role has a candidate, the instance count equals the recipe, every binding names existing roles, slots and ports and is compatible (C2 rules), every member instance and every composition-level criterion is TRUE or UNKNOWN, and stage-level requirements that only the whole composition can meet (e.g. DC-link hold-up capacitance) are met | COMPOSE |
| 4 | All FALSE results are on rated or envelope quantities (C3, C4) that are covered by declared adaptation points | ADAPT (lists mismatches and methods to re-run) |
| 5 | Any FALSE not covered by an adaptation point | CREATE |
| 6 | All TRUE | REUSE |
| 7 | Any UNKNOWN that could change a REUSE, ADAPT or COMPOSE outcome | Status UNRESOLVED; never auto-accepted |

**Composition recipes.** A composition is defined by a recipe, not invented by the evaluator. A recipe declares the function it provides, its slots (role, count, function, member context) and its bindings. Recipes come from topology templates (for example `inv.vsi2l`: three legs on a two-wire DC link, Part F) or from published composite blocks. An invalid recipe gives `COMPOSITION_INVALID` with the reason, and is recorded in the recommendation's `composition_attempts`. This answers review finding CX-CL0102-D-003.

The order of preference among candidates is REUSE, then ADAPT, then COMPOSE, then CREATE. Ties are broken by maturity, then by the smallest normalised margin violation, then by the amount of evidence. **Never by popularity or AI confidence** (OWN §5.2).

**Recommendation record** (`contracts/schemas/domain/reuse_recommendation.schema.json`):

- outcome, status and rule;
- the selected blocks;
- all candidate applicability results;
- unknown checks, failed checks and mismatches;
- required re-verification;
- alternatives considered and assumptions;
- a human override (who, decision, reason, when).

The record is RECORD class (M.6). An override is a new decision record that references the recommendation; it never edits it. A recommendation is advice to an engineer, never an approval.

## U.7 Maturity ladder

The owner's labels (OWN §5.2) become a PROPOSED state machine. Maturity belongs to a **block version**. A new version starts at EXPERIMENTAL unless it is a PATCH with identical golden vectors (D.9), in which case it inherits the predecessor's state and the inheritance is recorded.

![D31 — Block maturity state machine (PROPOSED). Promotion needs evidence and an authorised human approver other than the author; AI output never promotes itself.](../img/D31_maturity.png){width=14cm}

| Transition | Required evidence | Authorised approver (PROPOSED; roles per OD-LIB-3) |
|---|---|---|
| (publish) → EXPERIMENTAL | Valid manifest; content packages published; licence declared | Author (any member of the scope) |
| EXPERIMENTAL → PROJECT_VERIFIED | Golden vectors and unit tests of member methods pass; at least one recorded use in a design revision with assessed constraints; no open CRITICAL/MAJOR known issue | Block owner, ≠ author if the author is an AI identity |
| PROJECT_VERIFIED → INDEPENDENTLY_REVIEWED | Independent review record (reviewer ≠ author, human; an AI review may support but not satisfy this); model-validation status of member methods declared (T.8) | Independent reviewer role |
| INDEPENDENTLY_REVIEWED → ORGANISATION_APPROVED | Correlation or physical-validation evidence appropriate to the block's claims (OWN §6 categories kept distinct); standards evidence status stated; licence/IP check | Organisation approver role (gate G-LIB) |
| ORGANISATION_APPROVED → PUBLISHED (public scope; not built) | Public-release review; licence permits public reuse; third-party threat-model check; removal of tenant-confidential data | Organisation approver plus public-library curator (future) |
| any → DEPRECATED | Reason (superseded, obsolete part, method retired) | Block owner |
| any → REVOKED | Defect, invalidated evidence, licence problem or security finding | Block owner or organisation approver; triggers U.12 ST-10 |

**Invariants.**

- An AI identity can neither request nor approve a promotion (Q.8 AI-1/AI-2).
- The approver is never the author of the same block version.
- Maturity is never derived from use counts, ratings or model confidence.
- Promotion never alters content; content changes create a new version.
- A promotion record references the evidence it rests on. If that evidence becomes stale (P.2 ST-6), the maturity is flagged MATURITY_EVIDENCE_STALE until re-established or demoted.

## U.8 Scopes and governance

| Scope | Visibility | Who can publish | Who can promote | Status |
|---|---|---|---|---|
| PERSONAL | Owning user only | That user | Only to PROJECT_VERIFIED (self-verification is not independent review) | Build now (OD-C) |
| ORGANISATION | All members of the organisation in the tenant, subject to project classification (Q.3) | Members with `library:publish` | Per U.7 roles | Build now (OD-C) |
| PUBLIC | Any PEEP tenant | Organisation approvers, via public-release review | Public-library curator | **Designed, not built** (OD-C); needs a separate decision (OD-LIB-4) |

**Moving between scopes.**

- PERSONAL → ORGANISATION is a re-publication that keeps provenance (`derived_from`). It starts at the maturity the evidence supports, never higher than the source.
- ORGANISATION → PUBLIC strips project data, as Rev 3.0 M.12 already requires for promoted knowledge.

**Governance controls:**

- **Ownership.** Every block has an owner (user or organisation role). Ownership transfer is recorded.
- **Versioning and pinning.** Block versions are packages: immutable, change-classed (D.9), and pinned by design revisions in lockfile section A (kind `BLOCK`) together with their members' pins (sections B–D). A design never floats to a newer block version without an impact report (D.9 auto-adoption rules).
- **Licence and IP.** `licence.reuse_scopes` must include the target scope (C9). An imported block without a declared licence is rejected. Vendor datasheet content stays under Rev 3.0 H.3 rules: references and engineer-digitised data with provenance, not redistributed PDFs.
- **Audit.** Every publication, evaluation, recommendation, override, adoption and maturity transition is an audit event (Q.4).
- **Secure import/export.** See U.13.

## U.9 Data model (logical model and DDL sketch, PROPOSED)

Schema `lib`, owned by MOD-19. Every table carries `tenant_id` (Part V).

```sql
CREATE TABLE lib.block (
  tenant_id      uuid NOT NULL REFERENCES platform.tenant(tenant_id),
  block_id       uuid PRIMARY KEY,
  block_key      text NOT NULL,                 -- human key, e.g. 'pwr.leg.2l.igbt-a'
  scope          text NOT NULL CHECK (scope IN ('PERSONAL','ORGANISATION','PUBLIC')),
  scope_owner_id uuid NOT NULL,                 -- user id (PERSONAL) or organisation id
  owner_role     text NOT NULL,
  created_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, block_id),                 -- tenant-scoped key (Part V.3 rule 3)
  UNIQUE (tenant_id, scope, scope_owner_id, block_key)
);

CREATE TABLE lib.block_version (                -- 1:1 with a wp2.package_version of kind BLOCK
  tenant_id          uuid NOT NULL,
  block_version_id   uuid PRIMARY KEY,
  block_id           uuid NOT NULL,
  package_version_id uuid NOT NULL UNIQUE,      -- FK to wp2.package_version (content, hash, signature)
  semver             text NOT NULL,
  manifest_sha256    char(64) NOT NULL,
  created_by_kind    text NOT NULL CHECK (created_by_kind IN ('HUMAN','AI_PROPOSED','IMPORTED')),
  UNIQUE (tenant_id, block_version_id),
  UNIQUE (block_id, semver),
  FOREIGN KEY (tenant_id, block_id) REFERENCES lib.block(tenant_id, block_id)   -- composite (V.3 rule 4)
);

CREATE TABLE lib.block_maturity (               -- current state; changed only via lib.maturity_transition
  tenant_id        uuid NOT NULL,
  block_version_id uuid PRIMARY KEY REFERENCES lib.block_version(block_version_id),
  state            text NOT NULL CHECK (state IN ('EXPERIMENTAL','PROJECT_VERIFIED','INDEPENDENTLY_REVIEWED',
                                                  'ORGANISATION_APPROVED','PUBLISHED','DEPRECATED','REVOKED')),
  evidence_stale   boolean NOT NULL DEFAULT false,
  last_transition_id uuid NOT NULL
);

CREATE TABLE lib.maturity_transition (          -- RECORD class, append-only
  tenant_id        uuid NOT NULL,
  transition_id    uuid PRIMARY KEY,
  block_version_id uuid NOT NULL REFERENCES lib.block_version(block_version_id),
  from_state       text, to_state text NOT NULL,
  requested_by     uuid NOT NULL, approved_by uuid,
  approval_record_id uuid,                      -- wp2.approval_record
  evidence_ids     uuid[] NOT NULL,             -- wp2.evidence
  reason           text NOT NULL,
  at               timestamptz NOT NULL DEFAULT now(),
  CHECK (approved_by IS NULL OR approved_by <> requested_by)
);

CREATE TABLE lib.applicability_result (         -- RECORD class
  tenant_id        uuid NOT NULL,
  result_id        uuid PRIMARY KEY,
  block_version_id uuid NOT NULL REFERENCES lib.block_version(block_version_id),
  context_ref      jsonb NOT NULL,              -- design revision + context/envelope ids, or an ad-hoc target spec hash
  evaluator_version text NOT NULL,
  calculation_run_id uuid,                      -- wp5.calculation_run for derived quantities
  criteria         jsonb NOT NULL,              -- C1..C9: result, reason, failed_quantities, values, evidence_ref
  input_fingerprint char(64) NOT NULL,          -- P.2 staleness
  at               timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE lib.reuse_recommendation (         -- RECORD class
  tenant_id     uuid NOT NULL,
  recommendation_id uuid PRIMARY KEY,
  target_ref    jsonb NOT NULL,
  outcome       text NOT NULL CHECK (outcome IN ('REUSE','ADAPT','COMPOSE','CREATE')),
  status        text NOT NULL CHECK (status IN ('RESOLVED','UNRESOLVED')),
  rule_no       smallint NOT NULL,
  record        jsonb NOT NULL,                 -- reuse_recommendation.schema.json
  result_ids    uuid[] NOT NULL,
  at            timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE lib.adoption (                     -- block version instantiated into a design revision
  tenant_id          uuid NOT NULL,
  adoption_id        uuid PRIMARY KEY,
  design_revision_id uuid NOT NULL,
  block_version_id   uuid NOT NULL REFERENCES lib.block_version(block_version_id),
  recommendation_id  uuid REFERENCES lib.reuse_recommendation(recommendation_id),
  mode               text NOT NULL CHECK (mode IN ('REUSE','ADAPT','COMPOSE')),
  root_object_path   text NOT NULL,             -- where it was instantiated (Part F paths)
  at                 timestamptz NOT NULL DEFAULT now()
);
```

All other `lib` tables reference `lib.block_version` through the composite key `(tenant_id, block_version_id)` in the same way; the single-column references in the sketch above are shorthand for that rule. The composite-FK rule was executed against PostgreSQL 16 for `lib.block_version` (test T-TEN-09, `tasks/CL-01-02/evidence/tenancy_ddl_check.sql`). Block versions in the PUBLIC scope, when built, follow the SYSTEM pattern of Part V.3 rule 2.

`lib.block_maturity` is the only mutable table. It is written only in the same transaction as a `lib.maturity_transition` row (trigger-enforced, like TR-1…TR-5). JSONB use follows M.7: the criteria and the record are validated documents, and the queryable columns are extracted.

## U.10 Interfaces and events

| ID | Provider → consumer | Operations | Invariants |
|---|---|---|---|
| I-23 | MOD-19 → MOD-05/06/18, MOD-17 (read) | `discover(target, scope)`, `evaluate(block_version, target)`, `recommend(target, candidates?)`, `override(recommendation, decision, reason)` | Deterministic for a given input fingerprint; no default for missing data |
| I-24 | MOD-19 ↔ MOD-04/14/15 | `publish_block(manifest, members)`, `request_promotion(block_version, to, evidence)`, `approve_promotion`, `deprecate`, `revoke`, `adopt(block_version, design_revision, path)`, `derive(block_version, changes)` (ADAPT) | Publication via the MOD-04 pipeline; promotions via MOD-15 approvals; approver ≠ author |
| I-25 | MOD-19 → MOD-16 | `validate_import(archive)`, `export(block_versions)` | Signed archives; sandboxed validation (Q.5) |

Consumed: I-1 (package publish/resolve), I-3 (context snapshot), I-6 (evaluate), I-12 (analysis for derived quantities), I-13 (component data), I-21 (approval workflow).

| Event | Producer | Consumers |
|---|---|---|
| EV-BlockPublished.v1 | MOD-19 | MOD-18 (notify), adopters' impact preview |
| EV-BlockMaturityChanged.v1 | MOD-19 | MOD-14 (evidence/approval staleness), adopters |
| EV-BlockRevoked.v1 | MOD-19 | MOD-06 impact engine, MOD-14, adopters |
| EV-ReuseRecommended.v1 | MOD-19 | MOD-18, audit |
| EV-BlockAdopted.v1 | MOD-19 | MOD-05, MOD-14 (lockfile), MOD-06 |

The events use the N.5 envelope, the outbox and at-least-once delivery.

## U.11 Workflows (PROPOSED)

| ID | Workflow | Steps (owning module) | Gate |
|---|---|---|---|
| WF-16 | Publish block | Author assembles members and manifest (MOD-19) → schema validation → MOD-04 publication pipeline (hash, signature, change class) → maturity EXPERIMENTAL | — |
| WF-17 | Discover and evaluate | Engineer states target (function, ports, envelope, required maturity) → SQL prefilter on function, port types, scope, licence → per-candidate analysis runs (MOD-06) → C1–C9 → applicability results | — |
| WF-18 | Recommend and adopt | Rules 1–7 → recommendation record → engineer accepts or overrides (reason required) → `adopt` instantiates content into the DRAFT revision (WF-04 mechanics) → lockfile pins → trace links ADOPTED_FROM | Normal design gates (G-DES …) |
| WF-19 | Adapt | Recommendation ADAPT → `derive` creates a new block version (or new block) with `derived_from`, changed members at declared adaptation points → listed methods re-run → new version starts EXPERIMENTAL | — |
| WF-20 | Compose | Recommendation COMPOSE → composite instantiated with internal bindings checked (C2) → optionally published as a block of kind BLOCK | — |
| WF-21 | Promote | Request with evidence → MOD-15 approval by the authorised role (≠ author, human) → transition record → EV-BlockMaturityChanged | G-LIB for ORGANISATION_APPROVED |
| WF-22 | Deprecate / revoke | Owner or approver records reason → state change → for REVOKED: impact on adopters (U.12) | — |
| WF-23 | Import / export | Signed archive → MOD-16 quarantine and sandbox → schema, signature, licence, dependency checks → import as EXPERIMENTAL in the target scope (provenance IMPORTED) | — |

## U.12 Change impact and staleness

These rules extend P.2:

| Rule | Statement |
|---|---|
| ST-9 | A design revision pins a block version. Publishing a newer version never changes a pinned design. Adopters are notified, and moving to the new version is a lockfile change (ST-5) with an impact report. |
| ST-10 | Revoking a block version marks stale, in every DRAFT revision that adopted it, the evidence and approvals that rest on that version (ST-6). Frozen and released revisions are not edited; they are listed in a revocation impact report for owner action. |
| ST-11 | An applicability result is stale when its input fingerprint changes: the target context, the block version, the member pins, the method versions or the evaluator version. A stale result cannot support an adoption or a promotion. |
| ST-12 | A maturity promotion rests on evidence. If that evidence becomes stale, the block version is flagged `MATURITY_EVIDENCE_STALE`. Its maturity is not silently kept as current trust. |

## U.13 Security of shared blocks

**Threats** (extending Q.1):

- a malicious or tampered block, for example method code in an imported package;
- licence or IP violations;
- confidential data leaking through a published block;
- forged maturity;
- prompt injection through block documentation read by the AI assistant.

**Controls:**

- Export archives (`peep-block-archive/0.1`, PROPOSED) contain the manifest, member packages and evidence references, plus SHA-256 for every file and a signature by the exporting tenant's key (Q.6).
- Import goes through the Q.5 pipeline: quarantine, type check, malware scan, size limits, sandboxed parsing, then schema, signature, licence and dependency validation.
- Imported method code never runs before a human code review; until then the block is evaluated only with methods already published in the target tenant.
- Imported blocks start at EXPERIMENTAL regardless of their source maturity. The source maturity is kept as a claim in `review_history`, not as a state.
- Public-scope import additionally requires the third-party threat model (OD-LIB-4).
- Confidentiality: publication to ORGANISATION or PUBLIC runs a project-data stripping check (M.12) and respects the project classification (Q.3).

## U.14 Worked examples (executable)

The packet's FIXTURE cases (task packet CL-01-02 §5.1) are implemented in `worksheets/reuse_applicability.py`, with data in `worksheets/fixtures/reuse_blocks.json`. `tests/golden/test_reuse_applicability.py` asserts every cell of the expected-results matrix in CI.

Summary of results (all FIXTURE data; code-verified only, no model or physical validation):

| Case | Key numbers | Outcome |
|---|---|---|
| Leg block FX-B1 in the 100 kW reference context | 146.44 A ≤ 160 A; Tj 118.28 °C ≤ 150 °C | REUSE, resolved |
| FX-B1 at 150 kW | 219.66 A > 160 A; Tj 182.15 °C > 150 °C; both at declared adaptation points | ADAPT: re-run G-07, G-08 |
| FX-B1, ambient not given | Tj cannot be computed (no default); C3, C4, C6 UNKNOWN | REUSE, **unresolved** |
| Isolated bidirectional DC-DC need | FX-B1 and FX-B3 fail on function; FX-B3's input-only and output-only ports also fail the bidirectional port requirement | CREATE |
| FX-B1 at V_dc = 800.0 V / 800.1 V | Inclusive limit: Tj 123.41 °C, TRUE / 800.1 V > 800 V, FALSE and not adaptable | REUSE / CREATE |
| Three-phase stage = 3 × FX-B1 + DC link FX-B2 (recipe RCP-INV2L-3PH) | Each single block fails the stage function first; capacitor ripple 82.75 A ≤ 90 A; stage hold-up 3.0 mF ≥ 2.857 mF; DC_IN ↔ DC_OUT type, polarity and units compatible | COMPOSE |
| Invalid recipes (count 0, missing role, unknown port or role, binding beyond slot count, wrong function, incompatible binding) | Recipe rejected or composition criterion FALSE | not COMPOSE |
| Manifest with required fields missing | Rejected by schema | error `MANIFEST_INVALID` |

## U.15 Traceability to the owner requirements (U-AC-09)

| OWN clause | Requirement (summary) | Where addressed | Status |
|---|---|---|---|
| §4.2 | Small, verifiable units with stable contracts and import/export formats | U.2, U.3 (manifest), U.13 (archive), D.3 packages | Covered |
| §4.3 | Proposed / generated / verified / validated / reviewed / approved kept distinct; AI work not trusted automatically | U.7 ladder and invariants; `verification.physical_validation`; `created_by` | Covered |
| §5 | Publish, discover, review, version, reuse across projects with permissions, provenance, licence, validation status | U.4, U.8, U.11 WF-16…23 | Covered |
| §5 | Evaluate applicability, not similarity: requirements, envelopes, interfaces, dependencies, methods, standards, evidence, permissions | U.5 criteria C1–C9 | Covered |
| §5 | Recommend reuse / adapt / compose / create with evidence, assumptions, mismatches, unresolved checks | U.6 rules and record | Covered |
| §5 | A language model must not certify compatibility | U.5 last paragraph; Q.8 | Covered |
| §5.1 | Block package contents (13 elements) | U.3 table | Covered (schema DRAFT) |
| §5.1 | Do not freeze the schema prematurely | Schema marked DRAFT 0.1.0; DR-034 | Covered |
| §5.2 | Distinct maturity levels with promotion evidence and approvers; no popularity or AI-confidence status | U.7 | Covered (PROPOSED; approver roles OD-LIB-3) |
| §5.3 | Personal, organisation, public libraries; access, ownership, versioning, pinning, impact, audit, licensing, secure import/export, malicious packages | U.8, U.12, U.13 | Covered (public designed, not built) |
| §6 | Keep software verification, model verification, correlation, physical validation, review and certification distinct | U.7 transition evidence; `standards.evidence.status`; `verification.physical_validation` | Covered |

## U.16 Open decisions and deferred items

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| OD-LIB-1 | Function and port-type vocabulary governance | (a) controlled vocabulary package in MOD-04, versioned; (b) free text with synonyms | (a): C1 and C2 depend on exact keys |
| OD-LIB-2 | Minimum block maturity per freeze class | (a) DESIGN ≥ PROJECT_VERIFIED, PROTOTYPE ≥ INDEPENDENTLY_REVIEWED, PRODUCTION ≥ ORGANISATION_APPROVED; (b) advisory only | (a), enforced by the freeze policy (WF-14) |
| OD-LIB-3 | Roles for block owner, independent reviewer, organisation approver | Map to existing roles (A.3) or new roles | Map to A.3 roles; name a library owner |
| OD-LIB-4 | Public library operation | Hosted curator service; federated exchange of signed archives; not at all | Defer until after first organisation use; keep the archive format |

**Deferred, with reason:**

- Ranking by cost and supply risk: needs component sourcing data (MOD-07 later phases).
- Similarity search as a discovery aid: allowed only as a prefilter, never as an applicability criterion.
- The lineage items C-09 (product-family default tier) and C-06 (BOM phasing) affect reuse but are outside this task. They are listed for the decision-closure pack (CL-06).

**Roadmap placement** (OD-A, accepted):

- block contract (manifest schema, criteria, rules) in S0;
- prototype on topology and method blocks in S2–S3, after the evaluator and the G-07/G-08 packages exist;
- organisation-scope governance with S5;
- public scope not before S9 and only after OD-LIB-4.
