# Part Q — Security, engineering safety and AI governance

## Q.1 Threat model (STRIDE over the context diagram D02)

| Asset | Threat | STRIDE | Control |
|---|---|---|---|
| Design data and IP (topologies, BOMs, firmware) | Exfiltration by an external attacker or an over-privileged user | I | OIDC + MFA; project-scoped RBAC/ABAC; object-level checks; encryption at rest; download audit |
| Frozen revisions and evidence | Tampering to hide a failed result | T, R | CONTENT immutability triggers (TR-1…TR-5); content hashes; signed freeze records; append-only audit with hash chaining |
| Agents and tool hosts | A rogue agent submits fabricated results; a stolen agent credential | S, T | mTLS agent identity; signed, scoped, expiring jobs; result hash bound to job ID; agent attestation of tool version |
| Uploaded files (EDA, simulation, ReqIF, CSV) | Malicious payload (XXE, zip bombs, path traversal, macros) | E, D | Q.5 sandbox pipeline |
| Formula and method code | Code execution through expressions | E | No eval: neutral JSON AST evaluator (OD-01); method kernels are reviewed packages, not user code (D.10) |
| Firmware binaries | Substituted binary at release | T | Hash chain build → verification → release; signing outside PEEP (Q.6) |
| AI assistant | Prompt injection through uploaded documents; unapproved writes | T, E | Q.8: proposal-only identity, tool allow-list, provenance |
| Availability | Job floods, expensive analyses | D | Per-project quotas; plan-size limits; job priority classes |

## Q.2 Identity and access

| Control | Specification |
|---|---|
| Human identity | OIDC (IdP TBD, OD13-03); MFA mandatory for approver, admin and release roles |
| Service identity | Workload identity per service; no shared credentials |
| Agent identity | Certificate per agent (mTLS) issued at enrolment by an admin; revocable; rotation ≤ 90 days |
| Authorisation | RBAC roles per project + ABAC rules: separation of duties (approver ≠ author for the same object revision), AI identity proposal-only, export restrictions per project classification |
| Break-glass | Two-person rule; time-boxed; every action audited and reviewed |
| Session | Short-lived access tokens (≤ 15 min), refresh with rotation |

## Q.3 Data protection

* TLS 1.2+ everywhere, including in-cluster for agent traffic.
* Encryption at rest for PostgreSQL volumes and the object store, with KMS-managed keys.
* Project classification levels (INTERNAL, CONFIDENTIAL, EXPORT_CONTROLLED, PROPOSED) gate exports, AI use and agent location.
* Secrets in a vault, never in the database, logs, job envelopes or lockfiles. Tool licence *servers* are referenced by name only.
* Backups are encrypted and restores are tested (R.6).

## Q.4 Audit

* `platform.audit_event` is append-only. Each row carries its predecessor's hash (hash chain per partition). The chain head is anchored daily in the signed record store.
* The log captures actor, action, object (kind, ID, revision), before/after hash, correlation ID and source IP.
* Reads of CONFIDENTIAL and EXPORT_CONTROLLED objects are audited.
* Tamper check: a scheduled job verifies the chain and alerts on a break.

## Q.5 File handling and sandboxing

Every uploaded or agent-returned file follows the same pipeline:

1. **Quarantine bucket.** The upload goes to a write-only prefix. The SHA-256 is computed on receipt.
2. **Type identification** by content (magic bytes plus a parser probe), not by extension. The type must be in the allow-list for the import operation.
3. **Malware scan** (engine TBD, R.3).
4. **Archive limits.** Maximum expanded size, maximum entries and maximum depth. Path-traversal entries are rejected. Symlinks are rejected.
5. **Parsing in a sandbox worker.** The worker runs without network access, as a read-only root filesystem, with CPU, memory and time limits, under seccomp. XML parsers run with external entities disabled. Spreadsheet macros are never executed. Formulas in uploaded spreadsheets are read as values only.
6. **Schema validation** of the parsed result, then promotion to the artefact store with status ACCEPTED.

Rejected files stay quarantined for the forensic retention period and are then purged. The engineer sees the rejection reason code.

## Q.6 Signing and integrity

| Item | Mechanism |
|---|---|
| Freeze record | Ed25519 signature over (revision ID, content hash, lockfile hash, approvals digest) by the platform signing key in the KMS/HSM; the public key is published for offline verification |
| Job envelopes | Gateway signing key (rotated per quarter); agents verify the signature and the expiry |
| Agent results | Agent signs the result manifest (output hashes) with its key |
| Firmware | **Signing is outside PEEP.** PEEP sends a signing request (binary hash, release record ID) to the organisation's signing service/HSM. It records the returned signature and the certificate chain. Private keys never enter PEEP (J.9, REV §12) |
| Released packages | Manufacturing package manifest signed; a verification tool is offered to recipients |

## Q.7 Engineering safety

PEEP is an engineering support tool. It does not certify products (A.6). Its safety obligations are about not misleading the engineer.

| ID | Principle | Mechanism |
|---|---|---|
| ES-1 | Never default an unknown | UNKNOWN propagates; the K3 result is UNKNOWN, not PASS (D.6) |
| ES-2 | Never extrapolate silently | Validity ranges on every method and curve; OUT_OF_MODEL_RANGE status |
| ES-3 | Never claim universal safety distances | Creepage and clearance are computed per standard edition, from inputs: working voltage, pollution degree, material group, altitude, insulation type, OVC (K.4) |
| ES-4 | Show fidelity | Every result shows fidelity L0–L6 and the validation status of the method |
| ES-5 | Hazardous test readiness | G-RDY with safety-officer approval for HV and high-energy tests (WF-12) |
| ES-6 | Safety-relevant change flag | Changes touching safety-classified nets, functions or parameters (EPO, protection thresholds, insulation) are flagged and need a safety reviewer |
| ES-7 | Generated artefacts are proposals | Scaffolds (DR-021), BSP configuration and AI proposals all need human acceptance |

## Q.8 AI governance

**Scope.** AI is an *assistant* (MOD-17) and never an authority (REV §11; v2.3 §11).

| Rule | Specification |
|---|---|
| AI-1 Identity | The AI runs as a restricted service identity. It can create only `ai.proposal` records (I-22) and read data within the requesting user's permissions, never more |
| AI-2 No approvals | The AI cannot submit, approve, freeze, release or sign. Policy is enforced in authorisation, not in prompts |
| AI-3 Proposal acceptance | A human accepts a proposal. On acceptance the domain module performs the normal command with the human as actor and the proposal ID as provenance |
| AI-4 Provenance | Each proposal stores the model identity and version, the prompt template version, the retrieved context references (IDs and hashes) and the output |
| AI-5 Grounding | Numeric engineering claims must come from PEEP runs or cited documents. The AI may not invent component data or standard values. Proposals with unreferenced numbers are flagged UNGROUNDED |
| AI-6 Injection resistance | Retrieved documents are data. The tool allow-list is fixed per use case. The AI cannot follow instructions found in uploaded content to call tools outside the use case |
| AI-7 Data boundary | Project classification decides whether AI can be used at all and which provider/region is allowed (EXPORT_CONTROLLED → off by default) |
| AI-8 Evaluation | Each AI use case has an evaluation set and acceptance thresholds before enablement (table below) |

**Initial AI use cases (PROPOSED, phase P4+).**

| Use case | Output | Evaluation metric (threshold TBD by OD-AI-1) |
|---|---|---|
| UC-AI-1 Requirement extraction from specifications | Proposed requirement rows with source spans | Precision/recall against a labelled set; source-span correctness |
| UC-AI-2 Datasheet parameter extraction | Proposed component parameter values with page references | Per-field accuracy; unit correctness; 100 % human review before APPROVED_FOR_DESIGN |
| UC-AI-3 Impact report explanation | Natural-language summary of an impact report | Faithfulness (no claims absent from the report) |
| UC-AI-4 Design review checklist assistant | Findings referencing objects | Reviewer-rated usefulness; false-positive rate |

**Evaluation harness.** Versioned datasets (`ai.eval_set`), runs (`ai.eval_run`) and metrics are stored. A change of model or prompt template re-runs the evaluation before production use. Results are evidence attached to the enablement decision.
