"""CL-07b API contract tests without a database: OpenAPI file, route map to N.2 / NEW items, no SQL in peep.api,
N.7 mapping of every emitted code, settings and identity units (packet criteria 1, 4, 5, 6)."""

import hashlib
import hmac
import json
import re
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from peep.api import errors
from peep.api.app import create_app
from peep.api.identity import LocalIdentity, hash_install_key, is_loopback_host, verify_install_key
from peep.api.openapi import PATH as OPENAPI_PATH
from peep.api.openapi import render
from peep.api.settings import Settings, SettingsError, check_bind_host
from peep.identity.local import LocalIdentityConfig
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[2]
CFG = LocalIdentityConfig("PC01\\fixture", uuid.uuid4(), uuid.uuid4(), uuid.uuid4())   # FIXTURE

#: Every route of the app and its source: an N.2 catalogue row, or a NEW item of RESULT CL-07b (criterion 1).
ROUTE_MAP = {
    ("GET", "/api/v1/methods"): "NEW S2M-N-08 (S2-METH; API only per DR-055 item 4)",
    ("GET", "/api/v1/revisions/{revision_id}/analyses"): "NEW S2M-N-08 (S2-METH; DR-055)",
    ("PUT", "/api/v1/revisions/{revision_id}/analyses"): "NEW S2M-N-08 (S2-METH; DR-055 item 3)",
    ("POST", "/api/v1/revisions/{revision_id}/analyses:resolve"): "NEW S2M-N-08 (S2-METH; D.11.1)",
    ("GET", "/api/v1/revisions/{revision_id}/requirements"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-002)",
    ("POST", "/api/v1/revisions/{revision_id}/requirements"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-002)",
    ("GET", "/api/v1/revisions/{revision_id}/requirements/{key}"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-002)",
    ("PUT", "/api/v1/revisions/{revision_id}/requirements/{key}"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-002)",
    ("DELETE", "/api/v1/revisions/{revision_id}/requirements/{key}"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-002)",
    ("GET", "/api/v1/revisions/{revision_id}/allocations"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-003)",
    ("POST", "/api/v1/revisions/{revision_id}/allocations"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-003, I-11)",
    ("DELETE", "/api/v1/revisions/{revision_id}/allocations/{allocation_id}"): "NEW S2R-N-08 (S2-RUN-a; FR-REQ-003)",
    ("POST", "/api/v1/revisions/{revision_id}/runs"): "packet S2-RUN PR b (DR-057; Idempotency-Key)",
    ("GET", "/api/v1/runs/{run_id}"): "packet S2-RUN PR b (DR-057)",
    ("GET", "/api/v1/runs/{run_id}/results"): "packet S2-RUN PR b (DR-057)",
    ("GET", "/api/v1/runs/{run_id}/evidence"): "packet S2-RUN PR b (DR-057)",
    ("GET", "/api/v1/revisions/{revision_id}/release-check"): "NEW S2REL-N-10 (S2-REL; AIB §6.3 P1–P9 without freezing)",
    ("POST", "/api/v1/revisions/{revision_id}:replay"): "packet S2-REL (DR-062; S1 I-9 replay)",
    ("GET", "/api/v1/revisions/{revision_id}/replays"): "packet S2-REL (DR-062)",
    ("POST", "/api/v1/revisions/{revision_id}/milestones"): "NEW S2-ST (PROPOSED; S1 §7.2 I-1 record_milestone, N-14)",
    ("GET", "/api/v1/revisions/{revision_id}/milestones"): "NEW S2-ST (PROPOSED; S1 §7.2 I-1 record_milestone, N-14)",
    ("GET", "/api/v1/replays/{report_id}"): "packet S2-REL (DR-062)",
    ("POST", "/api/v1/revisions/{revision_id}/not-connected"): "NEW UI-02 (PROPOSED; S2ST-N-04 option a; S1 §7.2 I-8 declare_not_connected)",
    ("GET", "/api/v1/revisions/{revision_id}/not-connected"): "NEW UI-02 (PROPOSED; S2ST-N-04 option a)",
    ("GET", "/api/v1/revisions/{revision_id}/switching"): "packet S2-REL (S1 T2-23 interlock and transition checks)",
    ("GET", "/api/v1/revisions/{revision_id}/impact-preview"): "N.2 Read-only impact (MOD-06; P.4 preview_impact; S3-IMP)",
    ("GET", "/api/v1/revisions/{revision_id}/impact"): "NEW S3-IMP RC-096 (the report the N.2 save example's preview links to)",
    ("POST", "/api/v1/projects"): "N.2 Workspace",
    ("POST", "/api/v1/products"): "N.2 Workspace",
    ("POST", "/api/v1/products/{product_id}/variants"): "N.2 Workspace",
    ("GET", "/api/v1/projects"): "NEW N-97",
    ("GET", "/api/v1/projects/{project_id}"): "NEW N-97",
    ("GET", "/api/v1/products"): "NEW N-97",
    ("GET", "/api/v1/products/{product_id}"): "NEW N-97",
    ("GET", "/api/v1/products/{product_id}/variants"): "NEW N-97",
    ("GET", "/api/v1/variants/{variant_id}"): "NEW N-97",
    ("GET", "/api/v1/packages"): "NEW N-110 (PKG-01), APPROVED owner 2026-12-07",
    ("GET", "/api/v1/variants/{variant_id}/revisions"): "NEW N-111 (UI-01a), APPROVED owner 2026-12-08",
    ("GET", "/api/v1/revisions/{revision_id}"): "NEW N-112 / N-116 (UI-01a), APPROVED owner 2026-12-08",
    ("GET", "/"): "NEW N-117 web UI (UI-01a), APPROVED owner 2026-12-08",
    ("GET", "/assets/{name}"): "NEW N-117 web UI files (UI-01a), APPROVED owner 2026-12-08",
    ("GET", "/api/v1/revisions/{revision_id}/contexts"): "NEW N-113 (UI-01b), APPROVED owner 2026-12-08",
    ("GET", "/api/v1/revisions/{revision_id}/parameters"): "NEW N-114 (UI-01b), APPROVED owner 2026-12-08",
    ("GET", "/api/v1/topologies"): "NEW N-120 (UI-01b), APPROVED owner 2026-12-08",
    ("GET", "/api/v1/parameter-definitions"): "NEW N-121 (UI-01b), APPROVED owner 2026-12-08",
    ("GET", "/api/v1/revisions/{revision_id}/stages"): "NEW N-122 (UI-01b), APPROVED owner 2026-12-08",
    ("POST", "/api/v1/variants/{variant_id}/revisions"): "N.2 Create draft",
    ("POST", "/api/v1/revisions/{revision_id}:submit"): "N.2 Lifecycle",
    ("POST", "/api/v1/revisions/{revision_id}:return"): "N.2 Lifecycle",
    ("POST", "/api/v1/revisions/{revision_id}:reject"): "N.2 Lifecycle",
    ("POST", "/api/v1/revisions/{revision_id}:freeze"): "N.2 Lifecycle",
    ("GET", "/api/v1/revisions/{revision_id}/lockfile"): "N.2 Lockfile",
    ("POST", "/api/v1/revisions/{revision_id}/lockfile:verify"): "N.2 Lockfile",
    ("POST", "/api/v1/revisions/{revision_id}/stages"): "N.2 Structure",
    ("POST", "/api/v1/revisions/{revision_id}/port-bindings"): "N.2 Structure",
    ("GET", "/api/v1/revisions/{revision_id}/elements"): "N.2 Path resolution, bindables",
    ("PUT", "/api/v1/revisions/{revision_id}/parameters"): "N.2 Parameters",
    ("POST", "/api/v1/revisions/{revision_id}/envelopes"): "N.2 Contexts",
    ("POST", "/api/v1/envelopes/{envelope_id}:generate"): "N.2 Contexts (S3-ENV, DR-071)",
    ("GET", "/api/v1/envelopes/{envelope_id}"): "NEW S3-ENV DR-071 (read the generation specification and points)",
    ("GET", "/api/v1/revisions/{revision_id}/envelopes"): "NEW S3-ENV DR-071 (envelopes of a revision, with their ids)",
    ("POST", "/api/v1/revisions/{revision_id}/selections"): "NEW S3-SEL DR-072 (H.5 selection; I-13 screen, evaluate_candidates)",
    ("GET", "/api/v1/revisions/{revision_id}/selections"): "NEW S3-SEL DR-072 (selection reports of a revision)",
    ("GET", "/api/v1/selections/{selection_id}"): "NEW S3-SEL DR-072 (selection report with its artefact)",
    ("POST", "/api/v1/selections/{selection_id}:apply"): "NEW S3-SEL DR-072 (H.5 'a command that creates a component assignment')",
    ("POST", "/api/v1/revisions/{revision_id}/system-root"): "NEW N-98",
    ("POST", "/api/v1/revisions/{revision_id}/structure:validate"): "NEW N-99",
    ("POST", "/api/v1/revisions/{revision_id}/contexts"): "NEW N-100",
    ("GET", "/api/v1/health"): "NEW N-101",
    ("GET", "/api/v1/openapi.json"): "FastAPI built-in schema route, now behind Host + session (PR-CL07B-001)",
    ("POST", "/api/v1/session:ticket"): "NEW N-102",
    ("GET", "/api/v1/session:login"): "NEW N-102",
    ("GET", "/api/v1/session"): "NEW N-102",
    ("POST", "/api/v1/session:logout"): "NEW N-102",
    ("POST", "/api/v1/component-manufacturers"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("GET", "/api/v1/component-manufacturers"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/components"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("GET", "/api/v1/components"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("GET", "/api/v1/components:find"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("GET", "/api/v1/components/{component_id}"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/components/{component_id}/ordering-codes"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/components/{component_id}/datasheets"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/components/{component_id}/revisions"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("GET", "/api/v1/component-revisions/{revision_id}"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/component-revisions/{revision_id}/facts"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("DELETE", "/api/v1/component-revisions/{revision_id}/facts/{fact_id}"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/component-revisions/{revision_id}/curves"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("DELETE", "/api/v1/component-revisions/{revision_id}/curves/{curve_id}"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/component-revisions/{revision_id}:lock"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/component-revisions/{revision_id}/reviews"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/component-revisions/{revision_id}:approve"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/component-revisions/{revision_id}/curves/{curve_id}:evaluate"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("GET", "/api/v1/revisions/{revision_id}/component-assignments"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("PUT", "/api/v1/revisions/{revision_id}/component-assignments"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("DELETE", "/api/v1/revisions/{revision_id}/component-assignments"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("GET", "/api/v1/revisions/{revision_id}/rule-instances"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/revisions/{revision_id}/rule-instances"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("POST", "/api/v1/revisions/{revision_id}/dependency-edges"): "NEW S3-ST (S1 T2-20 / AIB N-15, OI-068), PROPOSED (DR-073)",
    ("DELETE", "/api/v1/revisions/{revision_id}/rule-instances"): "NEW S3COMP-N-01 (S3-COMP; MOD-07 / MM-05.09 / P-16), PROPOSED (DR-066)",
    ("PUT", "/api/v1/variants/{variant_id}/compliance-profile"): "NEW PH-05-CONTRACT (ADR-089 section 4, ADR-090 item 1; built)",
    ("GET", "/api/v1/memberships"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("PUT", "/api/v1/memberships/{user_id}/roles"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("GET", "/api/v1/revisions/{revision_id}/trace-links"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("POST", "/api/v1/revisions/{revision_id}/trace-links"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("DELETE", "/api/v1/revisions/{revision_id}/trace-links/{link_id}"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("POST", "/api/v1/revisions/{revision_id}/trace-links/{link_id}/confirmations"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("PUT", "/api/v1/revisions/{revision_id}/work-products/{entity_id}/tag"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("GET", "/api/v1/revisions/{revision_id}/vmodel"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("GET", "/api/v1/bom-diff"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/components/{component_id}/lifecycle-events"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/components/{component_id}/lifecycle-events"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/revisions/{revision_id}/alternate-proposals"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("DELETE", "/api/v1/revisions/{revision_id}/bom-alternates/{alternate_id}"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/revisions/{revision_id}/bom-alternates/{alternate_id}:approve"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("DELETE", "/api/v1/revisions/{revision_id}/bom-lines/{line_id}"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("PATCH", "/api/v1/revisions/{revision_id}/bom-lines/{line_id}"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/revisions/{revision_id}/bom-lines/{line_id}/alternate-proposals"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/revisions/{revision_id}/bom-lines/{line_id}/alternates"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("DELETE", "/api/v1/revisions/{revision_id}/bom-lines/{line_id}/effectivity"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("PUT", "/api/v1/revisions/{revision_id}/bom-lines/{line_id}/effectivity"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/revisions/{revision_id}/boms"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/revisions/{revision_id}/boms"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/revisions/{revision_id}/boms/{kind}"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/revisions/{revision_id}/boms/{kind}/export"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/revisions/{revision_id}/boms/{kind}/lines"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/revisions/{revision_id}/boms/{kind}/validation"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/revisions/{revision_id}/lifecycle-waivers"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/revisions/{revision_id}/lifecycle-waivers"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/sourcing-snapshots"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("POST", "/api/v1/sourcing-snapshots"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/sourcing-snapshots/{snapshot_id}"): "NEW S6-BOM (MOD-08 / H.7-H.10; DR-023 approved A-71), PROPOSED (ADR-106, ADR-107)",
    ("GET", "/api/v1/revisions/{revision_id}/reviews"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("POST", "/api/v1/revisions/{revision_id}/reviews"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("GET", "/api/v1/revisions/{revision_id}/approvals"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("POST", "/api/v1/revisions/{revision_id}/approvals"): "NEW PH-05-CONTRACT (ADR-090 item 7; WT-1 built)",
    ("GET", "/api/v1/revisions/{revision_id}/assumptions-of-use"): "NEW PH-05-CONTRACT amendment A1 (ADR-092 section 2.5; WT-1 built, WP-05-001-CORE)",
    ("POST", "/api/v1/revisions/{revision_id}/assumptions-of-use"): "NEW PH-05-CONTRACT amendment A1 (ADR-092 section 2.5; WT-1 built, WP-05-001-CORE)",
    ("PUT", "/api/v1/revisions/{revision_id}/assumptions-of-use/{aou_id}"): "NEW PH-05-CONTRACT amendment A1 (ADR-092 section 2.5; WT-1 built, WP-05-001-CORE)",
    ("DELETE", "/api/v1/revisions/{revision_id}/assumptions-of-use/{aou_id}"): "NEW PH-05-CONTRACT amendment A1 (ADR-092 section 2.5; WT-1 built, WP-05-001-CORE)",
    ("PUT", "/api/v1/revisions/{revision_id}/compliance-profile"): "NEW PH-05-CONTRACT amendment A1 (ADR-092 section 2.1, A-17; WT-1 built, WP-05-001-CORE)",
    ("GET", "/api/v1/standards"): "NEW PH-05-CONTRACT (ADR-090 item 7; built by WT-2, WP-05-002-STANDARDS)",
    ("GET", "/api/v1/standards/{package_id}/{version}"): "NEW PH-05-CONTRACT (ADR-090 item 7; built by WT-2, WP-05-002-STANDARDS)",
    # S6-SCH: electrical design (MOD-09, I-15), symbol libraries, pin maps and footprints (OI-150)
    ("GET", "/api/v1/component-revisions/{revision_id}/footprints"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/component-revisions/{revision_id}/footprints"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/component-revisions/{revision_id}/pin-maps"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/component-revisions/{revision_id}/pin-maps"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("DELETE", "/api/v1/electrical-designs/{design_id}"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/electrical-designs/{design_id}"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/block-instances"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/blocks"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/electrical-designs/{design_id}/erc-results"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/erc-results"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/isolation-boundaries"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/net-classes"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/nets"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("DELETE", "/api/v1/electrical-designs/{design_id}/nets/{name}"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("PATCH", "/api/v1/electrical-designs/{design_id}/nets/{name}"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("DELETE", "/api/v1/electrical-designs/{design_id}/nets/{name}/members"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/nets/{name}/members"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/no-connects"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/power-domains"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("PUT", "/api/v1/electrical-designs/{design_id}/power-domains/{name}/nets"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/electrical-designs/{design_id}/scaffolds"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}/symbols"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("DELETE", "/api/v1/electrical-designs/{design_id}/symbols/{refdes}"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("PUT", "/api/v1/electrical-designs/{design_id}/symbols/{refdes}/component"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}:check"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/electrical-designs/{design_id}:scaffold"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/revisions/{revision_id}/cross-probe"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/revisions/{revision_id}/electrical-designs"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/revisions/{revision_id}/electrical-designs"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("POST", "/api/v1/revisions/{revision_id}:xg1"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/symbol-libraries"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    ("GET", "/api/v1/symbols/{symbol_ref}"): "NEW S6-SCH (MOD-09 I-15 / MOD-07 I-13; S6SCH-N-11)",
    # S6-INTEG (MOD-16 integration gateway, Q.5 file pipeline; ADR-096, NEW, PROPOSED)
    ("POST", "/api/v1/uploads"): "NEW S6-INTEG (brief route; Q.5 steps 1-6, N.2 Idempotency-Key)",
    ("GET", "/api/v1/uploads"): "NEW S6-INTEG N-09 (list for the read-only page, A-68)",
    ("GET", "/api/v1/uploads/{upload_id}"): "NEW S6-INTEG (brief route; Q.5 outcome, scan status)",
    ("GET", "/api/v1/tools"): "NEW S6-INTEG (brief route; MM-16.01 registry, OD-006 licence status)",
    ("POST", "/api/v1/tools:discover"): "NEW S6-INTEG N-09 (MM-16.01 discovery of the adapters on this PC, A-70)",
    ("GET", "/api/v1/tool-executions/{execution_id}"): "NEW S6-INTEG N-09 (MM-15.01 job record read, N.6 states)",
}


KEY = "FIXTURE-" + "k" * 40


def app():
    return create_app(Settings(database_dsn="unused", identity=CFG, install_key_hash=hash_install_key(KEY)))


# ------------------------------------------------------------------ criterion 1 and 4
def served_routes(application) -> set[tuple[str, str]]:
    """Every (method, path) the app answers, walked from ``app.routes`` (not only the schema; PR-CL07B-001)."""
    out: set[tuple[str, str]] = set()

    def walk(routes, prefix=""):
        for r in routes:
            if hasattr(r, "original_router"):                 # FastAPI's included-router wrapper
                walk(r.original_router.routes, prefix + r.include_context.prefix)
            elif hasattr(r, "routes") and not hasattr(r, "methods"):
                walk(r.routes, prefix + getattr(r, "path", ""))
            else:
                for m in getattr(r, "methods", None) or {"ANY"}:
                    if m not in ("HEAD", "OPTIONS"):
                        # a converter ("{x:path}") is written "{x}" in the schema; kept so such a route cannot slip past
                        out.add((m, re.sub(r":\w+}", "}", prefix + r.path)))
    walk(application.routes)
    return out


def test_every_route_maps_to_n2_or_a_new_item():
    a = app()
    served = served_routes(a)
    assert served == set(ROUTE_MAP), {"unmapped": served - set(ROUTE_MAP), "missing": set(ROUTE_MAP) - served}
    doc = a.openapi()
    assert {(m.upper(), path) for path, ops in doc["paths"].items() for m in ops} == set(ROUTE_MAP)


#: Routes that need no session (the sign-in steps and the health probe); every other route must refuse without one.
OPEN_ROUTES = {("GET", "/api/v1/health"), ("POST", "/api/v1/session:ticket"), ("GET", "/api/v1/session:login"),
               ("GET", "/"), ("GET", "/assets/{name}")}   # the UI files hold no data (N-117); every value comes from /api/v1


@pytest.mark.parametrize("cookie", [None, "forged-session-id"])
@pytest.mark.parametrize("method,path", sorted(set(ROUTE_MAP) - OPEN_ROUTES))
def test_every_guarded_route_is_unauthenticated_without_a_session(method, path, cookie):
    c = TestClient(app(), base_url="http://127.0.0.1:8080")
    if cookie:
        c.cookies.set("peep_session", cookie)
    url = re.sub(r"\{[a-z_]+\}", str(uuid.uuid4()), path)
    r = c.request(method, url, json={})                       # body would be invalid: identity is checked first
    assert r.status_code == 401 and r.json()["code"] == "UNAUTHENTICATED", (method, path, r.text)


def test_builtin_docs_routes_are_off():
    c = TestClient(app(), base_url="http://127.0.0.1:8080")
    for path in ("/api/v1/docs", "/docs", "/redoc", "/docs/oauth2-redirect", "/openapi.json"):
        assert c.get(path).status_code == 404, path
    assert c.get("/api/v1/openapi.json", headers={"host": "evil.example"}).json()["code"] == "FORBIDDEN"


def test_colon_action_routes_resolve_exactly_as_n2():
    c = TestClient(app(), base_url="http://127.0.0.1:8080")
    rid = uuid.uuid4()
    for action in ("submit", "return", "reject", "freeze"):
        r = c.post(f"/api/v1/revisions/{rid}:{action}")
        assert r.json()["code"] == "UNAUTHENTICATED"     # the route matched (identity refuses before any service)
    assert c.post(f"/api/v1/revisions/{rid}/submit").json()["code"] == "RESOURCE_NOT_FOUND"


def signed_in_client() -> TestClient:
    c = TestClient(app(), base_url="http://127.0.0.1:8080")
    t = c.post("/api/v1/session:ticket", json={"install_key": KEY})
    assert t.status_code == 201, t.text
    assert c.get(t.json()["login_url"], follow_redirects=False).status_code == 303
    return c


def test_openapi_file_equals_the_served_schema():
    c = signed_in_client()
    served = c.get("/api/v1/openapi.json").json()
    assert served["openapi"].startswith("3.1")
    assert json.loads(OPENAPI_PATH.read_text(encoding="utf-8")) == served
    assert OPENAPI_PATH.read_text(encoding="utf-8") == render(), "run python -m peep.api.openapi"


# ------------------------------------------------------------------ criterion 1: no SQL in peep.api
SQL_PATTERNS = [re.compile(p) for p in (
    r"\.execute\(", r"\bcursor\(", r"\b(SELECT|INSERT|UPDATE|DELETE)\s+[\w*(]", r"\b(FROM|INTO|JOIN)\s+(ws|wp2|wp3|wp4a|wp5|platform)\.",
    r"\b(ws|wp2|wp3|wp4a|wp5|platform)\.[a-z_]+\b(?=[^\n]*['\"])", r"unit_of_work", r"as_module", r"SET\s+(LOCAL\s+)?ROLE")]


def sql_findings(text: str) -> list[str]:
    return [p.pattern for p in SQL_PATTERNS if p.search(text)]


def test_api_package_contains_no_sql():
    hits = {str(f.relative_to(ROOT)): sql_findings(f.read_text(encoding="utf-8"))
            for f in (ROOT / "src/peep/api").rglob("*.py")}
    assert not {k: v for k, v in hits.items() if v}, hits


@pytest.mark.parametrize("planted", [
    'c.execute("SELECT 1")', '"INSERT INTO ws.project VALUES (1)"', '"SELECT id FROM wp2.design_revision"',
    "with unit_of_work(conn, 'peep_ws', t) as c: pass", "SET LOCAL ROLE peep_wp2"])
def test_sql_sweep_catches_planted_sql(planted):
    assert sql_findings(planted)


# ------------------------------------------------------------------ N.7: every emitted port error code is mapped
def _emitted_codes() -> set[str]:
    import importlib.util

    spec = importlib.util.spec_from_file_location("code_sweep", ROOT / "tests/contracts/test_code_sweep.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return set(mod.emitted())


def test_every_emitted_code_maps_to_its_catalogue_status():
    cat = errors.catalogue()
    for code in sorted(_emitted_codes()):
        r = errors.problem(code, "x", uuid.uuid4())
        body = json.loads(r.body)
        if cat[code]["surface"] == "REQUEST":
            assert r.status_code == cat[code]["http_status"] and body["code"] == code, code
        else:                                              # never a client error; no internal detail leaks
            assert r.status_code == 500 and body["code"] == "INTERNAL_ERROR" and body["detail"] == "internal error", code


def test_uncatalogued_code_is_internal_error_and_user_message_rendered():
    body = json.loads(errors.problem("NOT_A_CODE", "secret detail", uuid.uuid4()).body)
    assert body["code"] == "INTERNAL_ERROR" and "secret" not in json.dumps(body)
    msg = json.loads(errors.problem("PATH_NOT_FOUND", "x", uuid.uuid4(), element_path="sys/a[1]").body)["user_message"]
    assert "sys/a[1]" in msg


def test_unexpected_exception_is_internal_error_without_trace():
    a = app()

    @a.get("/api/v1/boom")
    def boom():
        raise RuntimeError("password=hunter2 at line 7")

    r = TestClient(a, base_url="http://127.0.0.1:8080", raise_server_exceptions=False).get("/api/v1/boom")
    assert r.status_code == 500 and r.json()["code"] == "INTERNAL_ERROR" and "hunter2" not in r.text


# ------------------------------------------------------------------ criterion 5: bind address
def test_bind_host_is_loopback_only_outside_the_container():
    for ok in ("127.0.0.1", "::1", "localhost"):
        assert check_bind_host(ok, False) == ok
    for bad in ("0.0.0.0", "192.168.1.10", "::", ""):
        with pytest.raises(SettingsError):
            check_bind_host(bad, False)
    assert check_bind_host("0.0.0.0", True) == "0.0.0.0"     # container namespace, behind a 127.0.0.1 publication
    with pytest.raises(SettingsError):
        check_bind_host("192.168.1.10", True)
    with pytest.raises(SettingsError):
        Settings(database_dsn="x", identity=CFG, bind_host="0.0.0.0")


ENV = {"PEEP_DATABASE_DSN": "host=db", "PEEP_AUTH_MODE": "LOCAL_SINGLE_USER", "PEEP_LOCAL_USER": "PC01\\fixture",
       "PEEP_LOCAL_USER_ID": str(uuid.uuid4()), "PEEP_TENANT_ID": str(uuid.uuid4()), "PEEP_ORGANISATION_ID": str(uuid.uuid4())}


def test_settings_from_env_default_loopback_and_required_values(tmp_path):
    s = Settings.from_env(ENV)
    assert (s.bind_host, s.bind_port, s.in_container, s.install_key_hash) == ("127.0.0.1", 8080, False, "")
    for k in ENV:
        with pytest.raises(SettingsError):
            Settings.from_env({**ENV, k: ""})
    with pytest.raises(SettingsError):
        Settings.from_env({**ENV, "PEEP_AUTH_MODE": "OIDC"})
    with pytest.raises(SettingsError):
        Settings.from_env({**ENV, "PEEP_BIND_HOST": "0.0.0.0"})
    f = tmp_path / "install_key_hash"
    stored = hash_install_key("s" * 43)
    f.write_text(stored + "\n")
    s = Settings.from_env({**ENV, "PEEP_INSTALL_KEY_HASH_FILE": str(f), "PEEP_BIND_HOST": "0.0.0.0", "PEEP_CONTAINER": "1"})
    assert s.install_key_hash == stored and s.bind_host == "0.0.0.0"
    assert stored not in repr(s)
    assert "PEEP_INSTALL_KEY_FILE" not in (ROOT / "docker-compose.yml").read_text()     # never the plain key


def publish_violations(doc: dict) -> list[str]:
    """Every published port must name host address 127.0.0.1 (short or long syntax); host networking is refused."""
    bad = []
    for name, svc in (doc.get("services") or {}).items():
        if svc.get("network_mode") == "host":
            bad.append(f"{name}: network_mode host")
        for p in svc.get("ports", []):
            if isinstance(p, dict):
                ok = p.get("host_ip") == "127.0.0.1" and p.get("published") is not None
            else:
                ok = isinstance(p, str) and p.startswith("127.0.0.1:") and p.count(":") == 2
            if not ok:
                bad.append(f"{name}: {p}")
    return bad


COMPOSE_FILES = sorted({*ROOT.glob("docker-compose*.yml"), *ROOT.glob("docker-compose*.yaml"),
                        *ROOT.glob("compose*.yml"), *ROOT.glob("compose*.yaml")})


def test_compose_publishes_every_port_on_127_0_0_1_only():
    import yaml

    assert ROOT / "docker-compose.yml" in COMPOSE_FILES
    for f in COMPOSE_FILES:                                 # incl. any override file compose would load (PR-CL07B-012)
        assert publish_violations(yaml.safe_load(f.read_text(encoding="utf-8"))) == [], f.name
    doc = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    assert doc["services"]["app"]["ports"] == ["127.0.0.1:8080:8080"]           # V.6
    assert doc["services"]["app"]["environment"]["PEEP_CONTAINER"] == "1" and "healthcheck" in doc["services"]["app"]
    assert "objectstore" not in doc["services"]                                   # V.5 filesystem adapter, no MinIO
    assert doc["secrets"] == {"install_key_hash": {"file": "./secrets/install_key_hash"}}


@pytest.mark.parametrize("ports", [["5432:5432"], ["0.0.0.0:8080:8080"], ["8080"], [{"target": 8080, "published": 8080}],
                                   [{"target": 8080, "published": 8080, "host_ip": "0.0.0.0"}], ["[::]:8080:8080"]])
def test_compose_check_rejects_exposed_publications(ports):
    assert publish_violations({"services": {"x": {"ports": ports}}})
    assert publish_violations({"services": {"x": {"network_mode": "host"}}})
    assert not publish_violations({"services": {"x": {"ports": [{"target": 1, "published": 1, "host_ip": "127.0.0.1"}]}}})


# ------------------------------------------------------------------ criterion 6: identity units
def test_install_key_hash_formula_is_pinned_across_python_and_powershell():
    key, salt = "FIXTURE-install-key-0123456789abcdef", "00112233445566778899aabbccddeeff"
    want = hmac.new(bytes.fromhex(salt), key.encode(), hashlib.sha256).hexdigest()
    stored = hash_install_key(key, salt)
    assert stored == f"peep-key-v1${salt}${want}"
    assert verify_install_key(stored, key) and not verify_install_key(stored, key + "x")
    assert not verify_install_key("plain-key-not-a-hash", "plain-key-not-a-hash")
    assert hash_install_key(key) != hash_install_key(key)                 # per-install salt
    ps1 = (ROOT / "tools/install/windows/install.ps1").read_text(encoding="utf-8")
    assert "HMACSHA256" in ps1 and "peep-key-v1$" in ps1 and "CurrentUser" in ps1
    launch = (ROOT / "tools/install/windows/peep-launch.ps1").read_text(encoding="utf-8")
    assert "session:ticket" in launch and "CurrentUser" in launch and "login_url" in launch


def test_bad_or_missing_hash_refuses_and_tickets_are_one_time():
    for stored in ("", "short", "peep-key-v1$00$" + "0" * 64):
        with pytest.raises(PortError) as e:
            LocalIdentity(CFG, stored).issue_ticket("k" * 43)
        assert e.value.code == "UNAUTHENTICATED"
    ident = LocalIdentity(CFG, hash_install_key("k" * 43))
    t = ident.issue_ticket("k" * 43)
    ident.login(t)
    with pytest.raises(PortError):
        ident.login(t)
    assert "k" * 43 not in repr(ident) and ident.install_key_hash not in repr(ident)


@pytest.mark.parametrize("header,ok", [
    ("127.0.0.1:8080", True), ("127.0.0.1", True), ("localhost", True), ("LOCALHOST:80", True), ("[::1]:8080", True),
    ("[::1]", True), ("127.0.0.1:65535", True),
    ("127.0.0.1:8080@evil", False), ("[::1]evil", False), ("127.0.0.1:99999", False), ("127.0.0.1:0", False),
    ("127.0.0.1.evil.com", False), ("localhost.evil:80", False), ("evil.example", False), ("", False), (None, False),
    ("127.0.0.1:", False), ("127.0.0.1:8080:1", False), ("::1", False), (" 127.0.0.1:abc", False)])
def test_loopback_host_is_parsed_strictly(header, ok):
    assert is_loopback_host(header) is ok


# ------------------------------------------------------------------ PR-CL07B-005: unsafe methods only from this origin
@pytest.mark.parametrize("headers,refused", [
    ({"origin": "http://127.0.0.1:3000"}, True), ({"origin": "http://evil.example"}, True), ({"origin": "null"}, True),
    ({"origin": "http://localhost:8080"}, True),            # another origin than the Host the request names
    ({"sec-fetch-site": "same-site"}, True), ({"sec-fetch-site": "cross-site"}, True),
    ({"origin": "http://127.0.0.1:8080"}, False), ({"sec-fetch-site": "same-origin"}, False),
    ({"sec-fetch-site": "none"}, False), ({}, False)])
def test_unsafe_methods_need_this_origin(headers, refused):
    c = TestClient(app(), base_url="http://127.0.0.1:8080")
    r = c.post(f"/api/v1/revisions/{uuid.uuid4()}:submit", headers=headers)
    if refused:
        assert r.status_code == 403 and r.json()["code"] == "FORBIDDEN" and "cross-origin" in r.json()["detail"]
    else:
        assert r.json()["code"] == "UNAUTHENTICATED"          # passed the origin check, then no session
    assert c.get("/api/v1/health", headers=headers).status_code in (200, 503)   # safe methods are not checked
