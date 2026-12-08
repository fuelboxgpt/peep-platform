# S2-METH — result report r1

| Field | Value |
|---|---|
| Task | S2-METH first method package (`TASK_PACKET.md` rev 0.2.1, APPROVED; DR-055, DR-015) |
| Branch | `task/S2-METH` |
| Tests | `pytest -q` with DB: 2098 passed, 267 skipped (engine-B spike); ruff clean |
| Status | Ready for independent review |

## 1. What was built

| Part | Where |
|---|---|
| Fidelity enum L0–L6 (DR-015) | `contracts/schemas/common/ids.schema.json#/$defs/fidelity` |
| Method package format (D.3.1 subset) with examples | `contracts/schemas/domain/method_package.schema.json`; `contracts/fixtures/examples/method_package/` |
| Kernel `dc.min_voltage_2l` (G-04) | `src/peep/analysis/methods/modulation.py` (+ `base.py`) |
| WP5 load-time checks and projection of METHOD packages | `src/peep/analysis/methods/catalogue.py`; loader dispatch in `src/peep/knowledge/loader.py` |
| Shipped packages | `packages/fixtures/methods.modulation@1.0.0.json`, `topo.inverters@2.4.0.json` (binding DC_LINK_MIN_VOLTAGE, TC-05), `params.core@1.1.0.json` (4 definitions) |
| Migration 0010 | `wp5` schema: `method_version` (knowledge), `analysis_request`, `method_resolution` (content); `wp2.lockfile_method_pin` (section C); entity kinds ANALYSIS_REQUEST, METHOD_RESOLUTION |
| Analysis plan and D.11.1 resolution | `src/peep/analysis/plan.py` (service), `src/peep/analysis/revision_port.py` (WP5 port for WP2) |
| WP2 integration | `revision/lockfile.py` (section C pins and document), `revision/service.py` (copy, P1 plan check), `revision/content.py` (plan in the content hash) |
| API | `src/peep/api/routes/methods.py`: `GET /methods`, `GET/PUT /revisions/{id}/analyses`, `POST /revisions/{id}/analyses:resolve`; OpenAPI regenerated |
| Catalogue codes | `INVALID_INPUT`, `UNKNOWN_INPUT` (named in Part G item 10 / D.11.3, missing from the catalogue) |
| Tests | `tests/analysis/methods/test_dc_min_voltage.py` (103), `tests/db/test_s2meth_api.py` (10), updated shipped-set tests |

## 2. Acceptance

| # | Criterion | Result |
|---|---|---|
| 1 | TV-G04-001/-002/-N1 through package and kernel within 0.01 V; worksheets green | Met: 677.69 / 586.89 V, MODEL_NOT_APPLICABLE; equal to `worksheets/peep_methods.vdc_min_2l` to 1e-9; four DERIVED vectors added (SPWM_3H, headroom 0.05, UNKNOWN, V_LL = 0) |
| 2 | Manifest schema with examples; shipped package validates; dimensions checked at load | Met: units vs definition dimension, bind vs bindable kind, enum subset, DERIVED outputs, catalogued errors, kernel source hash, every vector run at load; each check has a negative test |
| 3 | Resolution modes; DRAFT only; section C valid and in the hash; empty plan unchanged | Met: FIXED_BY_TOPOLOGY (shipped), AUTO_SINGLE_CANDIDATE and ENGINEER_SELECTED (FIXTURE tenant topology 1.9.0 + second FIXTURE method), METHOD_BINDING_UNRESOLVED (no selection among two; capability only; wrong name); refused outside DRAFT and on a stale If-Match; section C schema-valid, in the lockfile hash, copied to a child draft; empty plan → empty C, freeze unchanged |
| 4 | TC-05 five states; method/rule cross-check | Met: PASS/FAIL with margin and governing point, UNKNOWN (missing input), ERROR (upstream status; DPWM60), NOT_APPLICABLE (corpus copy, S2M-N-03); 81-case grid: TC-05 PASS ⇔ min V_dc,lo ≥ V_dc,min and margin = k_mod·(min V_dc,lo − V_dc,min) |
| 5 | WP5 owns its tables; others use ports | Met by grants (migration 0010); WP2 reads WP5 only through `analysis.revision_port`, WP5 reads WP2 only through `state_port` / `lockfile` functions |
| 6 | Suite, ruff, CI, stack test; independent review | Local green; CI and review follow |

## 3. Discrepancies found (recorded)

- **Lockfile section C resolution modes.** The S1-era contract said `AUTOMATIC | ENGINEER_SELECTED`; D.11.1 and M_data say
  `FIXED_BY_TOPOLOGY | AUTO_SINGLE_CANDIDATE | ENGINEER_SELECTED`. The contract field set was marked NEW ("S2 fills it");
  aligned to the architecture (S2M-N-01).
- **TC-05 in WP4A form vs shipped topology.** The 2.3.0 label says TC-05 was omitted because the S1 rule language lacked
  envelope operators; 2.4.0 adds it in the S2 AST.
- **OI-063** (k_v range check) stays open: no derating-factor definition ships yet, because TC-03/TC-04 are not shipped
  (they need device ratings).
- Packet rev 0.1 wording errors corrected in rev 0.2.1 (cross-check double headroom; route list).

## 4. NEW items needing an owner answer

| ID | What | Proposal |
|---|---|---|
| S2M-N-01 | Section C resolution modes | The three D.11.1 modes (contract aligned to the architecture) |
| S2M-N-02 | Section C entry | `binding_key` = `<stage path>::<ANALYSIS>`; entry also carries `method` (key@version) and `method_hash` (SHA-256 of the manifest), as M_data's pin table does |
| S2M-N-03 | TC-05 in the shipped inverter topology has no applicability | WP4A's "stage kind = INVERTER" always holds inside an inverter topology; NOT_APPLICABLE is exercised with the corpus copy |
| S2M-N-04 | FIXED_BY_TOPOLOGY when the range matches several versions; range syntax | Highest version in range that applies to the stage's root type; `^x.y` = same major, ≥ x.y.0; exact `x.y.z` |
| S2M-N-05 | DRAFT methods | Resolvable for WORKING freezes; RELEASE (S2-REL) requires PUBLISHED |
| S2M-N-06 | Revision content hash | Includes WP5's plan and section C only when the plan is not empty, so hashes of existing revisions stay valid |
| S2M-N-07 | Freeze check | P1 fails when an analysis of the plan is unresolved (METHOD_BINDING_UNRESOLVED) or section C differs from the resolutions |
| S2M-N-08 | API routes | The four routes above; the resolve action is on the collection with stage and analysis in the body |
| S2M-N-09 | Engineer selection | `selected_by` records the signed-in user; naming the only candidate keeps the automatic mode (no selection record) |
| S2M-N-10 | Knowledge details (FIXTURE) | Definitions `port.ac_3ph.v_ll_rms_required`, `port.dc_bus.v_dc_lo`, `inv.vsi2l.stage.headroom`, `inv.vsi2l.stage.v_dc_min` (units, contexts, ENTERED/DERIVED); method input binds `port:AC_OUT`/`self`; headroom inside the kernel (G-04 item 5; the worksheet has none) |
| S2M-N-11 | Codes `INVALID_INPUT`, `UNKNOWN_INPUT` | Added to the catalogue with the Part G sources (severity ERROR / WARNING) |
| S2M-N-12 | Who may change the plan; applicability | AI actors may not (N-01); a method's applicability expression is evaluated by the run planner (D.11.2, S2-RUN), not at resolution; capability candidates match nothing until manifests declare capabilities |
