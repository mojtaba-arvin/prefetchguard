# PrefetchGuard Policy Alerts

Bounded asynchronous operational alerts for policy denials, budget exhaustion, policy misconfiguration, telemetry loss and adapter failures.

## Install

```sh
python -m pip install -e packages/python/prefetchguard_alerts
```

## Use

```python
from prefetchguard_alerts import AlertManager, DEFAULT_RULES

def notify_operator(alert):
    # Forward a metadata-only Alert to your own in-process sink.
    print(alert.to_dict())

with AlertManager(DEFAULT_RULES, callback=notify_operator) as alerts:
    alerts.emit_decision(decision_record)
    alerts.emit_signal(
        "telemetry_loss",
        correlation_id="collector-session-42",
        attributes={"component": "otel_exporter", "retry_count": 3},
    )
```

The synchronous `emit*` calls only validate and enqueue. Sink callbacks and webhook delivery run on daemon workers. A bounded queue prevents unbounded memory growth; `False` means the alert was suppressed, dropped because the queue was full, or rejected after shutdown. It never means delivery succeeded. Inspect `stats()` for queued, suppressed, dropped, retry, delivered and failed counters. Use `flush(timeout)` to wait for work and `close()` for graceful shutdown.

## Rules and signals

`DEFAULT_RULES` includes stable codes for policy denials, budget exhaustion, policy misconfiguration, telemetry loss, adapter failure and adapter timeout. `emit_decision` maps deny decisions and known budget/configuration reason codes. Integrations should call `emit_signal` for telemetry loss and adapter lifecycle failures; the package does not guess whether a signal occurred.

Applications may supply their own `AlertRule` list, severity, description, cooldown and dedupe window. Repeated events with the same code and correlation ID are suppressed during the configured window. Different correlation IDs remain independently actionable.

## Optional webhook

```python
with AlertManager(
    DEFAULT_RULES,
    webhook_url="https://alerts.example.com/prefetchguard",
) as alerts:
    alerts.emit_signal("adapter_failure", correlation_id="adapter-run-12")
```

Only HTTPS URLs with public DNS names or globally routable IP literals, no embedded credentials, no fragments and the default HTTPS port are accepted. The standard sender uses a bounded network timeout. For custom senders, honor the timeout argument. Webhook delivery retries with capped exponential backoff; failed deliveries increment error/failure counters and are never reported as delivered. Do not put webhook credentials in alert attributes or URLs. The package does not store secrets or provide a secret manager.

## Privacy and operational boundaries

- Alert payloads contain stable codes, severity, description, timestamp, opaque correlation IDs and bounded metadata only.
- Attribute keys associated with prompts, documents, embeddings, tokens, secrets, credentials, tool arguments or results are discarded.
- Raw request content, prompt text, document text, embeddings, tool arguments and tool results are not accepted as alert fields.
- Webhook destinations must be operator-controlled. DNS names can change after validation; deploy behind an egress policy or trusted proxy when strict network-level SSRF controls are required.
- Callback and webhook failures are isolated from the decision path. Sink code itself must be bounded and must not perform blocking work in the caller.
- The queue is in-memory and best-effort. It is not a durable message broker or guaranteed delivery system.
- Alerting observes governance decisions; it cannot change, delay or override allow/deny/defer decisions.

## Tests

```sh
python -m pip install -e packages/python/prefetchguard_alerts
python -m unittest discover -s packages/python/prefetchguard_alerts/tests -v
```
