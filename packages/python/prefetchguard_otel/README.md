# PrefetchGuard OpenTelemetry Exporter

Optional decision-lifecycle spans and metrics with bounded metric cardinality and a strict metadata allow-list.

## Install

The core package has no OpenTelemetry dependency:

```sh
python -m pip install .
``

Enable the OpenTelemetry API only when required:

```sh
python -m pip install ".[otel]"
``

An application configures an OpenTelemetry SDK/exporter and can inject its tracer and meter. The package does not select a vendor or collector.

## Usage

```python
from prefetchguard_otel import OtelExporter

exporter = OtelExporter(enabled=True)
result = exporter.export(
    decision_record,
    duration_ms=18.4,
    cost_estimates={"tokens": (240, "token")},
)
``

The exporter emits a decision span/event, decision counter, duration histogram and estimated-cost histogram. Trace IDs and reason codes are span metadata; metric dimensions are bounded by a configurable series budget. Sampling is deterministic by decision ID.

Only decision ID, policy ID/version, result, reason code, adapter name and validated cost estimates are exported. Candidate text, prompts, documents, embeddings, tool arguments, headers and outcome payloads are never copied. Export failures are returned as a typed result and optionally sent to an error callback; they never change a governance decision.

Disabled mode performs no OpenTelemetry imports. Trace-context injection is available through the optional API.
