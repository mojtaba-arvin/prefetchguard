# External pilot operator authorization

**Status:** Blank template — not an authorization, contract, or record of consent.  
**Work item:** [#130](https://github.com/mojtaba-arvin/prefetchguard/issues/130)  
**Parent:** [#109](https://github.com/mojtaba-arvin/prefetchguard/issues/109)

Complete this document with the independent instance operator. Do not pre-fill, infer, or sign on behalf of the operator. Store the completed record only in an access-controlled location agreed by the parties; publish a sanitized reference or approval timestamp in this repository, never personal contact details or signatures.

## 1. Parties and authority

- Application/product and exact instance identifier (non-sensitive): **TBD**
- Independent operating organization/team: **TBD**
- Operator name and role (retain privately if required): **TBD**
- Evidence that the operator controls the instance and can authorize changes: **TBD**
- PrefetchGuard project representative: **TBD**
- Authorization date, expiry, and timezone: **TBD**

The operator confirms that they have authority to approve the scope, instrumentation, test workload, and rollback described below.

## 2. Authorized scope

- Environment: **TBD** (must be isolated and non-production)
- Application revision and deployment identifier: **TBD**
- Permitted integration point and access level: **TBD**
- Permitted deployment/instrumentation changes: **TBD**
- Explicitly prohibited systems, data, and actions: **TBD**
- Approved test window and concurrency/resource limits: **TBD**
- Approved workload/corpus reference and checksum: **TBD** (synthetic or explicitly approved non-sensitive only)

No production customer data, credentials, secrets, prompts, documents, embeddings, MCP arguments/results, or personal data may enter repository evidence or telemetry.

## 3. Data handling and evidence

- Data owner and approved data classification: **TBD**
- Data minimization/redaction controls: **TBD**
- Telemetry fields permitted: **TBD**
- Storage location, access control, and retention/deletion date: **TBD**
- Sanitized evidence publication method: **TBD**
- Incident/contact path for suspected disclosure: **TBD**

Raw sensitive application payloads must remain outside PrefetchGuard logs, telemetry, audit exports, issues, pull requests, and artifacts.

## 4. Safety, stop conditions, and rollback

- Named operational safety owner: **TBD**
- Stop conditions (availability, latency, errors, resource limits, privacy): **TBD**
- Kill-switch mechanism and exact command/configuration reference: **TBD**
- Rollback owner and restoration procedure: **TBD**
- Primary-request continuity verification: **TBD**
- Maximum permitted impact and escalation path: **TBD**

The operator may stop the pilot at any time. No run begins until rollback is rehearsed or its safe procedure is independently verified.

## 5. Comparison and reporting

The proposed comparison is prefetch-off / ungoverned-prefetch / governed-prefetch under the frozen workload protocol. Any mode not explicitly authorized must not be executed. Results may be negative or inconclusive and will be reported as observed; no SLA, certification, causal, or general production-readiness claim will be made.

## 6. Explicit authorization

The operator's affirmative statement must be recorded verbatim in the access-controlled agreement, with the approved scope and expiry attached:

> **Operator statement:** [To be completed and signed/approved by the authorized operator.]

- Approval reference (non-sensitive): **TBD**
- Approval timestamp (UTC): **TBD**
- Scope/protocol version and checksum: **TBD**
- Expiry/revocation method: **TBD**

**Until this section is completed and independently verified, authorization is NOT granted.** Creating or merging this template does not authorize outreach, access, provisioning, instrumentation, or execution.
