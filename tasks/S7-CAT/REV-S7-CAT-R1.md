# Review — S7-CAT — MCU catalogue and toolchain registry — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Sonnet 5.5), no part in the authoring; DR-061; 18 Dec 2026 |
| Head / base | bf2739a / 3278c2f |
| Verdict | REWORK_REQUIRED (one MAJOR; an AI review never approves, the owner decides) |

## Inputs read
Diff and all added/changed files; brief; DECISIONS, RESULT_r1; LESSONS; callers/touched: `peep.knowledge.loader`, lockfile schema, migration-head test.

## Validation runs
- `tests/contracts/test_s7cat_packages.py` + `tests/db/test_s7cat_api.py`: all pass (74).
- `tests/contracts tests/golden`: one failure, the known `test_orchestrator` one. Full suite not run (CI).
- `ruff check` on the changed .py files: clean (0.17.8). Repo-wide ruff shows 49 errors, none in this change set.
- Migration 0045: `down_revision = "0031"` (the head of dev/S7), one head, test updated; the CHECK widening is idempotent and is tested on old rows and twice.

## Mutants (one line each, own copies of the code)
| # | Change | Result |
|---|---|---|
| M1 | unknown revision no longer refused | KILLED |
| M2 | flags hash over sorted flags | KILLED |
| M3 | runtime_link always MATCH | KILLED |
| M4 | changed content under same version accepted | KILLED |
| M5 | FIXTURE status check off | KILLED |
| M6 | toolchain `fixture` flag not checked | KILLED |
| M7 | missing section E digest reported as MATCH | KILLED |
| M8 | tenant-before-SYSTEM ordering removed in list_devices | SURVIVED (FND-004) |
| M9 | FORCE ROW LEVEL SECURITY removed on fw.toolchain | SURVIVED (FND-005) |
| M10 | peep_wp10 granted ALL on fw.toolchain | KILLED |
| M11 | erratum peripheral reference not checked | KILLED |

## Probes
- P6/LS-13 two callers at once (own test, two threads, same version): catalogue publish gives `['ALREADY_PUBLISHED','PUBLISHED']`; toolchain register gives `['REGISTERED','ALREADY_REGISTERED']`. Correct, but the author has no such test.
- P1/LS-12 flags `["a\u0000b"]` to `register`: raw `psycopg UntranslatableCharacter: unsupported Unicode escape sequence`, not a catalogued code (FND-002).

## Points asked
1. A-68 page not built: see FND-001 (MAJOR).
2. Tests written after the code: admitted in RESULT line 30. The mutants above show the tests do fail on the defects, so the cost is process only (FND-003).
3. Vendor-like values: every string is `FIXTURE-*` or `FIX_*`; numbers are round placeholders (3000, 2500, 5000, 1500, 768, 3072, 5120) that match no known part. Only vendor/family names (ST, TI, STM32G4, C2000 F28003x) are real, as the owner named them (A-73). The memory sizes 3072/5120 look like KB-style figures; they are FIXTURE-labelled, so OBS only (FND-006).
4. J.2 entities as package JSON, not fw tables (N-01, RC-236): acceptable. It is recorded as a departure with an alternative and impact, and as RC-236. It needs the owner's answer in the register (status PROPOSED is correct).
5. RLS: `fw.toolchain` has ENABLE+FORCE RLS, a tenant policy with WITH CHECK, and grants limited to SELECT/INSERT (peep_wp10) and SELECT (peep_integrity); a second-tenant write is refused and the same identity is free in tenant B. The catalogue test covers tenant isolation. Two-caller tests are missing (FND-003).
6. Migration 0045 on 0031 with the CHECK change: correct and idempotent; the rechain at merge is the lead's (FND-007).

## Findings
| ID | Sev | Where | Finding | Correction |
|---|---|---|---|---|
| FND-001 | MAJOR | whole task, DECISIONS N-08 | A-68 (owner answer, 18 Dec) says one read-only web page per module, built inside each task. The author did not build the MOD-10 page and relied on the brief's file list, which predates A-68. The owner answer overrides the DRAFT brief, so the Done-when set for this task is incomplete (LS-09, LS-05). The API is ready, so the page is small. | Add the MOD-10 read-only page (devices with revisions and errata, toolchains with runtime link) and a UI test; or, if the owner decides S7-CAT is exempt, record that answer. |
| FND-002 | MINOR | `firmware/toolchain.py::_problems` | A NUL character in a flag, linker or version passes validation and reaches PostgreSQL, which raises a raw `UntranslatableCharacter` (LS-12). Other text fields share the same risk. | Refuse `\x00` in every text field with PACKAGE_SCHEMA_INVALID; add a test. |
| FND-003 | MINOR | tests | (a) Shared tests were written after the code (LS-01); the planted-defect table and my mutants show they can fail. (b) No test with two callers at once for `register` and `publish_catalogue` (LS-13), although both are safe (my probe). | Add a two-thread test for each write path; no re-review needed. |
| FND-004 | MINOR | `firmware/catalogue.py::list_devices`, `get_device` | The tenant package hides a SYSTEM one of the same id and version (N-30) only by the `ORDER BY (tenant_id IS NULL)`. No test has both rows, so M8 survived (LS-01, LS-04). | Add a test with a SYSTEM and a tenant row of the same id and version. |
| FND-005 | OBS | migration 0045 | M9 survived: peep_wp10 is not the table owner, so FORCE does not change its access; it does for the owner. The statement is right, it is just untested. | Optionally test as owner with a wrong tenant. |
| FND-006 | OBS | packages/mcu | Some placeholder numbers (3072, 5120, 768) look like memory sizes. They are labelled FIXTURE and match no known part. | Use obviously fake values (for example 1111) when the real rows arrive on 22 Dec, and remove them then. |
| FND-007 | OBS | `migrations/versions/0045`, `test_migration_heads` | The head test now expects 0045 on top of 0031; other streams also add migrations, so the lead's rechain must change this test again. Already said in the docstring. | Lead action at merge. |
| FND-008 | OBS | N-06 | The link to lockfile E exists only through the image digest, because section E holds no compiler pin; OI-275 records this. | None; owner to decide whether section E grows a compiler field. |

## Counts
CRITICAL 0, MAJOR 1, MINOR 3, OBS 4.

## Decisions the reviewer believes need the owner
- A-68 for S7-CAT: build the MOD-10 page inside this task (recommended), or defer all module pages to one later UI task.
- N-01 (J.2 entities inside package JSON, RC-236): keep (recommended) or add per-entity fw tables.

## New lesson
An owner answer given after the brief was drafted (A-68) is not in the brief's file list; the builder must walk the owner-answer list against Done-when, not only the brief.
