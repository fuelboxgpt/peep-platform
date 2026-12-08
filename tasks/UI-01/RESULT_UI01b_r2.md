# UI-01b — result report, round 2 (response to the independent pre-review, round 1)

| Field | Value |
|---|---|
| Review answered | `PREREVIEW_claude_UI01b_r1.md` (REWORK_REQUIRED: 1 MAJOR, 6 MINOR, 5 OBSERVATION) |
| Owner answers | `DECISIONS.md`, card of 2026-12-08 ~03:00 IST: N-122 approved; inferred root types accepted; DESIGN_WIDE-only accepted for UI-01b. Packet rev 0.3.1 |
| Tests | `PEEP_REQUIRE_DB=1 pytest -q`: **1,589 passed**, 267 skipped (GD-01 spike). UI: lint, `tsc`, **23** unit tests, build. Playwright **3 passed** locally (installed Chrome) against the API built from this branch |

## Finding by finding

| ID | Disposition | What changed |
|---|---|---|
| PR-UI01B-001 (MAJOR) | Fixed with owner approval N-122 | `GET /revisions/{id}/stages` (`StructureServiceImpl.list_stages`, from the instantiation records, which are copied with the revision); the structure page shows a "Stage counts" table (objects, terminals, power nets, gate nets, net connections, terminals in no net, ports); Playwright asserts 10/56/5/12/50/6/8 for `sys/inverter[1]`; API test compares with the oracle `counts` and checks a child revision carries them; unit test. Criterion 2 is now met as written |
| PR-UI01B-002 | Fixed | Topologies, system-root types and parameter definitions are listed once per package version: the tenant copy before a SYSTEM copy, the same rule instantiation uses (N-30). Pagination keys are now unique. Test publishes SYSTEM copies of the shipped packages and pages with `limit=1` |
| PR-UI01B-003 | Fixed | The entry form offers only definitions whose `contexts` include the selected context's type; an override reason is asked whenever the definition is NOT_SETTABLE and a value is given (service rule N-13), replacing the DERIVED-only rule. Unit test |
| PR-UI01B-004 | Fixed | (a) interval ends are trimmed and refused when blank; (b) an existing value keeps its lock stage, and the form shows "Recorded as entered by you (provenance USER_ENTRY), lock stage …" before saving — USER_ENTRY is the true provenance of a value typed on the page; (c) the ASSUMED field is labelled "Basis of the assumption (optional; saved as the value's source reference)" |
| PR-UI01B-005 | Fixed | Index-domain fields are required (cannot be left empty), so what the user saw is what is sent; comment corrected |
| PR-UI01B-006 | Fixed | A structure-check result is shown only while the design is at the version the check produced (from its ETag); any later edit hides it |
| PR-UI01B-007 | Fixed | Handoff and dashboard no longer list the passkey in UI-01b; `api/identity.py` docstring updated; register: OD-TEN-2 row notes the deferral and a new open item **OI-061** tracks the passkey for the named-address step (registers regenerated) |
| PR-UI01B-008 | Accepted by the owner | Rule documented in `design_model/catalogue.py` as PEEP's inference, accepted until packages declare root types |
| PR-UI01B-009 | Recorded | Known limit: only `enum` literals are named; options compared with numbers or booleans get no hint and the page sends text. No shipped package is affected |
| PR-UI01B-010 | Recorded (statement) | N-119 also changed two behaviours, both deliberate: an unknown or other-tenant revision now answers 404 REVISION_NOT_FOUND (before: 200 with an empty list), and the list reads the WP4A tables instead of the entity registry. Items and order are unchanged for the revision's own elements |
| PR-UI01B-011 | Recorded | WP3/WP4A join `wp2.package_version` (package metadata) as existing code does; for the S2 stage review to confirm |
| PR-UI01B-012 | Fixed / accepted | All topology pages are read (`next_cursor` followed); DESIGN_WIDE-only context creation accepted by the owner for UI-01b (operating points with UI-02) |
| Not verified: refused-freeze replay as 2xx | Hardened | The freeze result box checks `passed` and says "Freeze not passed." if a 2xx ever carried `passed: false` |

## Author self-check (5 points), round 2

1. Requirements vs sources: criterion 2 now met as written; owner answers applied word for word; packet rev 0.3.1.
2. Claims vs code: each row checked against the diff and a test.
3. Real public path: new API tests through HTTP; Playwright against the API built from this branch.
4. Owner decisions word for word: third UI-01b table in `DECISIONS.md`.
5. Defect classes swept: duplicate-package listing checked in all three catalogue reads; every UI field that is sent was
   re-read for a value or attribute the user did not see (index domains, lock stage, provenance, interval ends).
