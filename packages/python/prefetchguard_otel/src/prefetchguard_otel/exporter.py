"""Optional OpenTelemetry export for PrefetchGuard decision metadata.

No OpenTelemetry package is imported when the exporter is disabled. Export
failures are isolated from the decision path and reported through a callback.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from threading import Lock
from typing import Any, Callable, Mapping


class TelemetryConfigurationError(ValueError):
    """Raised when an enabled exporter cannot be configured."""


@dataclass(frozen=True)
class ExportResult:
    exported: bool
    sampled: bool
    error_code: str | None = None


class OtelExporter:
    """Export allow-listed decision metadata to OpenTelemetry spans and metrics."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        tracer: Any = None,
        meter: Any = None,
        error_handler: Callable[[str], None] | None = None,
        sampling_rate: float = 1.0,
        max_metric_series: int = 128,
    ) -> None:
        if isinstance(sampling_rate, bool) or not isinstance(sampling_rate, (int, float)):
            raise TelemetryConfigurationError("sampling_rate must be numeric")
        if not math.isfinite(sampling_rate) or not 0 <= sampling_rate <= 1:
            raise TelemetryConfigurationError("sampling_rate must be between 0 and 1")
        if (
            isinstance(max_metric_series, bool)
            or not isinstance(max_metric_series, int)
            or max_metric_series < 1
        ):
            raise TelemetryConfigurationError("max_metric_series must be a positive integer")
        self.enabled = enabled
        self.sampling_rate = float(sampling_rate)
        self.max_metric_series = max_metric_series
        self.error_handler = error_handler
        self._series: set[tuple[str, ...]] = set()
        self._lock = Lock()
        self._tracer = tracer
        self._meter = meter
        self._decision_counter = None
        self._duration_histogram = None
        self._cost_histogram = None
        if enabled:
            if self._tracer is None or self._meter is None:
                try:
                    from opentelemetry import metrics, trace
                except ImportError as exc:
                    raise TelemetryConfigurationError(
                        "install prefetchguard-otel[otel] to enable OpenTelemetry"
                    ) from exc
                self._tracer = self._tracer or trace.get_tracer("prefetchguard")
                self._meter = self._meter or metrics.get_meter("prefetchguard")
            self._decision_counter = self._meter.create_counter(
                "prefetchguard.decisions", description="Governance decisions exported"
            )
            self._duration_histogram = self._meter.create_histogram(
                "prefetchguard.decision.duration",
                unit="ms",
                description="Decision lifecycle duration",
            )
            self._cost_histogram = self._meter.create_histogram(
                "prefetchguard.estimated_cost", description="Estimated resource cost"
            )

    @staticmethod
    def _bounded(value: Any, field: str, pattern: str | None = None) -> str:
        if not isinstance(value, str) or not value or len(value) > 128:
            raise ValueError(f"{field} must be a bounded string")
        if pattern and not re.fullmatch(pattern, value):
            raise ValueError(f"{field} has an invalid format")
        return value

    def _sampled(self, decision_id: str) -> bool:
        if self.sampling_rate >= 1:
            return True
        if self.sampling_rate <= 0:
            return False
        bucket = int.from_bytes(hashlib.sha256(decision_id.encode()).digest()[:8], "big")
        return bucket / (2**64) < self.sampling_rate

    def _allow_series(self, key: tuple[str, ...]) -> bool:
        with self._lock:
            if key in self._series:
                return True
            if len(self._series) >= self.max_metric_series:
                return False
            self._series.add(key)
            return True

    @staticmethod
    def _record_fields(record: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        if not isinstance(record, Mapping):
            raise ValueError("record must be a mapping")
        decision = record.get("decision")
        policy = record.get("policyContext")
        if not isinstance(decision, Mapping) or not isinstance(policy, Mapping):
            raise ValueError("record must contain decision and policyContext objects")
        decision_id = OtelExporter._bounded(record.get("decisionId"), "decisionId")
        policy_id = OtelExporter._bounded(policy.get("policyId"), "policyId")
        result = decision.get("result")
        if result not in {"allow", "deny", "defer"}:
            raise ValueError("decision result must be allow, deny or defer")
        reason = OtelExporter._bounded(
            decision.get("reasonCode"), "reasonCode", r"[a-z][a-z0-9_]{0,63}"
        )
        version = OtelExporter._bounded(policy.get("version"), "policy version")
        attributes = {
            "prefetchguard.decision.id": decision_id,
            "prefetchguard.policy.id": policy_id,
            "prefetchguard.policy.version": version,
            "prefetchguard.decision.result": result,
            "prefetchguard.decision.reason_code": reason,
        }
        adapter = record.get("adapter")
        if isinstance(adapter, Mapping) and isinstance(adapter.get("name"), str):
            attributes["prefetchguard.adapter.operation"] = OtelExporter._bounded(
                adapter["name"], "adapter name"
            )
        return attributes, {
            "decision_id": decision_id,
            "policy_id": policy_id,
            "result": result,
            "reason": reason,
            "adapter": attributes.get("prefetchguard.adapter.operation", "none"),
        }

    def export(
        self,
        record: Mapping[str, Any],
        *,
        duration_ms: float | None = None,
        cost_estimates: Mapping[str, tuple[float, str]] | None = None,
    ) -> ExportResult:
        """Export a decision without raising telemetry errors into the caller's path."""
        if not self.enabled:
            return ExportResult(exported=False, sampled=False)
        try:
            attributes, fields = self._record_fields(record)
            if duration_ms is not None and (
                isinstance(duration_ms, bool)
                or not isinstance(duration_ms, (int, float))
                or not math.isfinite(duration_ms)
                or duration_ms < 0
            ):
                raise ValueError("duration_ms must be finite and non-negative")
            if not self._sampled(fields["decision_id"]):
                return ExportResult(exported=False, sampled=False)
            costs: list[tuple[str, float, str]] = []
            for resource, estimate in (cost_estimates or {}).items():
                if resource not in {"tokens", "cpu", "memory", "network", "money"}:
                    raise ValueError("unsupported cost resource")
                if not isinstance(estimate, tuple) or len(estimate) != 2:
                    raise ValueError("cost estimate must be an (amount, unit) tuple")
                amount, unit = estimate
                expected = {
                    "tokens": "token",
                    "cpu": "cpu_millisecond",
                    "memory": "byte",
                    "network": "byte",
                    "money": "microdollar",
                }[resource]
                if (
                    isinstance(amount, bool)
                    or not isinstance(amount, (int, float))
                    or not math.isfinite(amount)
                    or amount < 0
                    or unit != expected
                ):
                    raise ValueError("cost estimate amount or unit is invalid")
                costs.append((resource, amount, unit))
                attributes[f"prefetchguard.cost.{resource}.amount"] = amount
                attributes[f"prefetchguard.cost.{resource}.unit"] = unit

            with self._tracer.start_as_current_span("prefetchguard.decision") as span:
                span.set_attributes(attributes)
                span.add_event("prefetchguard.decision.evaluated", attributes)
            metric_attrs = {
                "decision.result": fields["result"],
                "decision.reason_code": fields["reason"],
            }
            if self._allow_series(("decision", fields["result"], fields["reason"])):
                self._decision_counter.add(1, metric_attrs)
            if duration_ms is not None and self._allow_series(("duration", fields["result"])):
                self._duration_histogram.record(duration_ms, {"decision.result": fields["result"]})
            for resource, amount, unit in costs:
                if self._allow_series(("cost", resource, unit)):
                    self._cost_histogram.record(
                        amount, {"cost.resource": resource, "cost.unit": unit}
                    )
            return ExportResult(exported=True, sampled=True)
        except Exception:
            if self.error_handler is not None:
                try:
                    self.error_handler("telemetry_export_failed")
                except Exception:
                    pass
            return ExportResult(exported=False, sampled=True, error_code="telemetry_export_failed")

    @staticmethod
    def inject_trace_context(carrier: dict[str, str]) -> bool:
        """Inject the current W3C trace context when the optional API is installed."""
        if not isinstance(carrier, dict):
            return False
        try:
            from opentelemetry.propagate import inject

            inject(carrier)
            return True
        except ImportError:
            return False
        except Exception:
            return False
