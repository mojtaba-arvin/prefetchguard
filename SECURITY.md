# Security Policy

## Supported versions

Security fixes are applied to the latest version on the default branch. Until a stable release is published, there is no separate long-term-support branch or guaranteed backport policy.

## Reporting a vulnerability

Do not open a public issue or pull request for an exploitable vulnerability. Use GitHub's private vulnerability reporting for this repository when available. If private reporting is unavailable, contact the repository maintainer through the private contact channel listed on the maintainer's GitHub profile and include:
- affected component, version and commit;
- impact and realistic attack preconditions;
- minimal reproduction or proof of concept that does not access real user data;
- suggested mitigation, if known.

Please allow reasonable time for triage and a coordinated fix before public disclosure. Do not include credentials, customer records, private prompts, documents or other sensitive production data in a report. The project does not operate a paid bug-bounty program or promise a contractual response SLA.

## Scope and limitations

The project welcomes reports covering the Python/TypeScript SDKs, policy evaluator, provenance/privacy packages, adapters, collector, dashboard, build workflows and published artifacts. The collector and dashboard are optional OSS components; deployment security depends on operator configuration.

A successful CI scan is not a penetration test, security certification or proof of regulatory compliance. Security findings are triaged by severity, reachability and affected deployment. Any accepted temporary exception must identify an owner, rationale, mitigation and expiry date in a tracked issue.
