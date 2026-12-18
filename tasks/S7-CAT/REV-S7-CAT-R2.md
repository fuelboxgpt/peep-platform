# Review — S7-CAT — MCU catalogue and toolchain registry — round 2

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (Sonnet 5.5), no part in the authoring; DR-061; 18 Dec 2026 |
| Head / base | 4130d27 / 6d7e4a8 (round-1 review) |
| Verdict | ACCEPT_WITH_OBSERVATIONS (no MAJOR or CRITICAL; an AI review never approves, the owner decides) |

## Inputs read
`git diff 6d7e4a8..HEAD` (src, ui, tests, records); in full: `ui/src/pages/McuCatalogue.tsx`, `ui/src/mcucatalogue.test.tsx`, the changed parts of `ui/src/{App.tsx,api.ts,route.ts}`; touched: `src/peep/api/routes/firmware.py` (route for the page, probe), `tests/db/api_support.py` (harness), `migrations/sql/0045` (FORCE RLS); `tasks/S7-CAT/RESULT_r2.md` read after my own runs. Author claims checked: FND-001..005.

## Validation runs
- `tests/db/test_s7cat_api.py` + `tests/contracts/test_s7cat_packages.py`: 79 passed.
- `vitest src/mcucatalogue.test.tsx`: 3 passed. `tsc --noEmit`: clean. `eslint` on the 5 changed UI files: clean. `ruff check` on firmware, knowledge and the test file: clean.
- Full suite not run (CI on the PR).

## Disposition of round 1
| R1 | Disposition | Verified |
|---|---|---|
| FND-001 MAJOR page | FIXED: route `#/mcu-catalogue`, nav link, devices by family with revisions, one revision's errata, peripherals, memory, toolchains; FIXTURE badges; UNKNOWN shown as UNKNOWN. UI test pins exact text. Wiring in App.tsx is untested (FND-011, OBS). |
| FND-002 NUL | FIXED for `register` and `publish_catalogue` (NUL and unpaired surrogate, nested keys and values, paths reported). New gap on the read route: FND-009. |
| FND-003 two callers, tests first | FIXED: two-thread tests for both writes; race fix `ON CONFLICT DO NOTHING RETURNING` is correct. The publish test is probabilistic: FND-010. |
| FND-004 SYSTEM vs tenant | FIXED: my mutant flipping the ORDER BY is KILLED. |
| FND-005 FORCE RLS | FIXED: my mutant `NO FORCE` in migration SQL is KILLED. |
| N-01 / A-77 | register, ADR-114 and DECISIONS now say APPROVED. |

## Probes (own inputs, real HTTP path)
- P1/LS-12 write side: `untranslatable({"a":[{"k\ud83d":1},"ok","\udfff"]})` reports `$.a[0].<key>` and `$.a[2]`; a valid pair from `json.loads('"\\ud83d\\ude00"')` is accepted; a lone one is refused; a NUL in `errata[0].condition` of the ST package gives `$.devices[0].silicon_revisions[0].errata[0].condition`. Correct.
- P1 read side, GET `/api/v1/mcu-devices/mcu.st_stm32g4/1%000/FIXTURE-STG4-DEVICE-1?revision=A` and `/mcu-devices/mcu.st%00/1.0.0/X?revision=A`: raw `psycopg.DataError: PostgreSQL text fields cannot contain NUL (0x00) bytes` (500 in production). `FIX%00X` as device key and `revision=a%00b` give a clean 404. See FND-009.
- P2 bounds: `/toolchains?limit=0`, `/mcu-devices?limit=201`, `/toolchains?cursor=%00`: 422 REQ_SCHEMA_INVALID. Correct.

## Mutants in the round-2 changes (each alone, fresh `git archive` copy)
| # | Change | Result |
|---|---|---|
| M1 | surrogate check removed from `untranslatable` | KILLED |
| M2 | `problems()` no longer calls `untranslatable` | KILLED |
| M3 | `ON CONFLICT ... DO NOTHING` removed from publish insert | KILLED alone 3 of 3; SURVIVED once inside the combined run (FND-010) |
| M4 | `_problems` returns `out` without `untranslatable(spec)` | KILLED |
| M5 | dict keys no longer checked in `untranslatable` | KILLED |
| M6 | UI `fact()` ignores `unknown` | KILLED |
| M7 | UI FIXTURE badge on facts disabled | KILLED |
| M8 | `case "mcu"` removed from App.tsx Routes | SURVIVED (FND-011) |
| M9 | nav link removed from App.tsx | SURVIVED (FND-011) |
| M10 | revision not URL-encoded in api.ts | SURVIVED (FND-012) |
| M11 | toolchain FIXTURE badge removed | KILLED |
| M12 | flags shown sorted (page says "in order") | SURVIVED (FND-012) |
| M13 | ORDER BY of SYSTEM-vs-tenant flipped (R1 FND-004) | KILLED |
| M14 | `NO FORCE ROW LEVEL SECURITY` in 0045 (R1 FND-005) | KILLED |

Author table re-run, three entries: NUL/surrogate refusal (M1/M4), SYSTEM-vs-tenant (M13), FORCE RLS (M14) all reproduce as claimed.

## Findings
| ID | Sev | Where | Finding | Correction |
|---|---|---|---|---|
| FND-009 | MINOR | `firmware/catalogue.py::get_device`, `resolve`; route `GET /mcu-devices/{package_id}/{version}/...` | A NUL in `package_id` or `version` of the path reaches PostgreSQL and raises a raw DataError (LS-12 on the read path; the round-1 fix covered writes only). | Return RESOURCE_NOT_FOUND (or 422) for a path value that `untranslatable` flags; add a test. |
| FND-010 | MINOR | `test_two_callers_publishing_the_same_catalogue_at_once...` | The race is hit by chance: with the ON CONFLICT removed the test passed once in the combined run and failed 3 of 3 alone. | More rounds, or force the overlap (second caller starts after the first has inserted but not committed). |
| FND-011 | OBS | `ui/src/App.tsx` | The route case and the nav link have no test (M8, M9); only the page and `parse` are tested. A removed link leaves the page unreachable. | Add one render test of the shell, or an e2e step. |
| FND-012 | OBS | `McuCatalogue.tsx`, `api.ts` | The test data has sorted flags and a plain revision, so "Flags (in order)" and URL-encoding are unpinned (M10, M12). | Use `["-Wall","-O1"]` and a revision with a space. |
| FND-013 | OBS | git history | Commit 78a6805 is titled "wip" and bundles code; history is not rewritten (owner rule), noted only. | None. |

## Counts
CRITICAL 0, MAJOR 0, MINOR 2, OBS 3. MINOR findings are fixed by the builder and listed in the PR, without re-review.

## Decisions the reviewer believes need the owner
None. A-76 and A-77 are applied as answered.

## New lesson
A fix for LS-12 must cover every path that carries user text into SQL (URL path and query values on read routes too), not only the write the finding named.
