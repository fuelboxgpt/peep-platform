# UI-01b — result report, round 1

| Field | Value |
|---|---|
| Task | UI-01b: engineering pages of the first web UI (`TASK_PACKET.md` rev 0.3 §2 row 2) |
| Branch | `task/UI-01b`, from `main` @ `aa52b91` (PR #25 merged) |
| Owner decisions | `DECISIONS.md` 2026-12-08: N-119, N-120, N-121 approved (~02:20 IST); passkey deferred, DR-052 (~02:35 IST) |
| Tests | `PEEP_REQUIRE_DB=1 pytest -q`: **1,584 passed**, 267 skipped (optional GD-01 spike; CI runs them). UI: lint, `tsc --noEmit`, **21** unit tests, build. Playwright: **3 passed** locally against a real API with the built UI (installed Chrome): workspace flow, full design flow, two-tab conflict. CI result recorded after the push. |

## 1. What was built

| Item | Where | Notes |
|---|---|---|
| N-113 `GET /revisions/{id}/contexts` | `parameters/service.py` `ParameterReadsImpl.list_contexts`; `api/routes/parameters.py` | DESIGN_WIDE first, then by key; envelope key; variables as stored (undefined = "UNKNOWN") |
| N-114 `GET /revisions/{id}/parameters[?context=]` | `list_parameters` | Element path read through the WP4A port (`element_port.element_paths`, as `peep_wp4a`); UNKNOWN values have `value: null` (never 0); unknown context → `CONTEXT_UNDEFINED` |
| N-119 element list with path and type | `design_model/structure.py` `list_elements`; `api/routes/structure.py` | Same items and order (kind, id) as before; added `path`, `type_key` (object type / port type / net domain), `topology` (stage roots), `merged_into` (nets merged by a binding). The `?path=` resolve form is unchanged |
| N-120 `GET /topologies` | `design_model/catalogue.py`; `api/routes/catalogue.py` | Package content only: reference, root type, index domains with the package's default values (or null), `config.*` options read by the applicability expressions with the literals they compare against (`values_named`, explicitly not a complete value list), FIXTURE flag; plus `system_root_types` (COMPOSITE types that are neither a topology root nor a slot child; GC-02). The root types are part of this answer because the "add the system root" form needs them; stated here for the owner and the reviewer |
| N-121 `GET /parameter-definitions` | `ParameterReadsImpl.list_definitions` | As published: applies to, unit, value forms, enum values, contexts, behaviour, configurability, source |
| Design workspace page | `ui/src/design/*`, `ui/src/pages/Revision.tsx` | **Structure**: add system root (from N-120), add stage (topology from N-120; index-domain values pre-filled with the package default and editable; options left empty are not sent — nothing invented), connect two stage ports, run the structure check (findings shown), tree with counts (merged nets counted apart). **Parameters**: create DESIGN_WIDE, choose context, grid (UNKNOWN shown as UNKNOWN), entry form that offers only definitions whose bindable kind and `applies_to` match the chosen element, only the statuses a person can enter today (E.8 minus the run/evidence ones the API refuses), the definition's unit pre-filled, source required for SPECIFIED, reason required for UNKNOWN and for an assumed DERIVED value. **Review and freeze**: submit; return / reject with comments; WORKING freeze with the P1–P6 result, a refusal shown as a result with the failed checks. **Lockfile**: show and verify (from submit on) |
| UI conflict handling (moved here by the owner, PR-UI01A-003) | `ui/src/design/writer.ts` | Every edit sends `If-Match`; a 409 `REVISION_CONFLICT` shows "This design was changed in another tab or window…" and reloads the latest version |
| Passkey | — | **Not built**: owner decision DR-052 (browsers refuse WebAuthn on 127.0.0.1). N-118 withdrawn; packet rev 0.3; install guide updated |
| Carry-overs from UI-01a | | PR-UI01A-014 fixed (lint also blocks `d["innerHTML"]` and `document.writeln`; probe test extended). PR-UI01A-007 (state re-check inside `claim_edit`), -009 (dev-tool upgrades, npm 10.9.9 bug), -011 (`revision_token` body field, S2 stage review) and -013 (degraded health hint) stay recorded |
| Docs | install guide | Stack line; section 4 describes the design page; passkey note (DR-052) |

## 2. Route map

`ROUTE_MAP` gains N-113, N-114, N-120, N-121; N-119 changes no route (fields added to `GET /revisions/{id}/elements`).
OpenAPI file regenerated (`--check` passes).

## 3. Tests added

* `tests/db/test_ui01b_api.py` (7): element list paths/types/topology/merged nets and the F.11 counts (10 objects, 8
  stage ports) against `contracts/fixtures/s1_inv_vsi2l_3w_oracle.json`; cross-tenant 404s; contexts and parameter values
  incl. an UNKNOWN value; topology list content from the FIXTURE packages (PHASE default A/B/C, option
  `reverse_path_impl` with the literal `DISCRETE`); a topology from the list instantiates as listed; definitions equal to
  `params.core`; reads leave the version unchanged. Assertions use "contains" for the catalogue lists because other tests
  publish SYSTEM packages that every tenant sees.
* UI unit tests (`ui/src/design.test.tsx`, 5): conflict message + reload + `If-Match` sent; tree and counts; add-stage
  sends package defaults and leaves an undecided option out; grid shows UNKNOWN; a refused freeze is shown as a result.
* Playwright `ui/e2e/design.spec.ts` (2): the full criterion-2 flow through the page (system root, inverter + DC link,
  binding, DESIGN_WIDE, 415 V SPECIFIED, 20 kHz ASSUMED, structure check, submit, WORKING freeze passed, lockfile verified
  and shown); a second tab holding an old version gets the conflict message and the reloaded page.

## 4. Author self-check (5 points)

1. **Requirements vs sources.** Packet rev 0.3 §2 row 2 and §4 criteria 1, 2, 3 (UI part), 7 built; criterion 6 passkey
   part deferred by DR-052; N-119…N-121 as approved.
2. **Claims vs code.** Each row of §1 checked against the code and the tests listed in §3.
3. **Real public path.** API tests through HTTP against PostgreSQL as `peep_app`; Playwright drives the built page served
   by the real API.
4. **Owner decisions word for word.** Two new tables in `DECISIONS.md`; DR-052 and the register row (`register_data.py`,
   regenerated registers); packet rev 0.3 names both changes.
5. **Defect classes swept.** Module boundaries: WP3 reads revision state through `state_port` and element paths through
   `element_port`; the catalogue runs as `peep_wp4a` (like `create_system_root`, it joins `wp2.package_version` for the
   package reference and label). UI statements without data behind them: none found (the stage form says "package
   default shown" or "the package gives no default"; option literals are labelled "the package's rules name").
