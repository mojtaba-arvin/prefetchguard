# Security Policy

## Supported versions

PrefetchGuard is currently pre-1.0 software. There are no release branches or contractual security-support windows. Security fixes are developed against the default branch; consumers should pin an exact commit or package version and review the corresponding advisories and release notes before upgrading. Do not assume an old pre-1.0 version receives backported fixes.

## Reporting a vulnerability

Please do not publish exploit details, credentials, customer data or a weaponized proof of concept in a public issue or pull request.

If GitHub's private vulnerability reporting is available for this repository, use the repository's **Security → Advisories → Report a vulnerability** flow. If that option is unavailable, contact the repository maintainer through the maintainer's GitHub profile and request a private reporting channel before sending technical details.

Include, where safe:

- affected package, version or commit SHA;
- impact and realistic preconditions;
- a minimal synthetic reproduction;
- relevant logs with tokens, prompts, documents, customer identifiers and other secrets removed;
- any known mitigation or workaround.

Do not include real customer payloads, production secrets, private keys or personal data. Avoid public disclosure until a fix or coordinated disclosure plan is agreed. There is no guaranteed response or remediation SLA for this OSS project.


## Scope and limitations

The project welcomes reports covering the Python/TypeScript SDKs, policy evaluator, provenance/privacy packages, adapters, collector, dashboard, build workflows and published artifacts. The collector and dashboard are optional OSS components; deployment security depends on operator configuration.

A successful CI scan is not a penetration test, security certification or proof of regulatory compliance. Security findings are triaged by severity, reachability and affected deployment. Any accepted temporary exception must identify an owner, rationale, mitigation and expiry date in a tracked issue.

## Security boundaries

A passing CI workflow or dependency scan is not a penetration test, security certification or guarantee that a deployment is secure. Operators remain responsible for TLS, authentication configuration, secret storage and rotation, network controls, backups, host hardening, monitoring and retention. See the [threat model](docs/security/threat-model.md), [security checklist](docs/security/security-checklist.md) and [operations guide](docs/operations.md).
