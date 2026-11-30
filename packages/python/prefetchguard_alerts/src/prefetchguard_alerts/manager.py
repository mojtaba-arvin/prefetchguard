"""Bounded asynchronous alerting; delivery never runs on decision callers."""

from __future__ import annotations

import ipaddress
import json
import logging
import queue
import re
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit

_LOG = logging.getLogger(__name__)
_CODE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_SAFE_KEY = re.compile(r"^[a-z][a-zA-Z0-9_]{0,63}$")
_SENSITIVE = re.compile(
    r"(prompt|document|content|embedding|token|secret|password|authorization|cookie|api.?key|tool.?args|result)",
    re.IGNORECASE,
)
_ALLOWED_SEVERITIES = {"info", "warning", "error", "critical"}


class AlertError(ValueError):
    """Invalid alert configuration or event."""


@dataclass(frozen=True)
class AlertRule:
    code: str
    severity: str
    description: str
    cooldown_seconds: float = 0.0
    dedupe_window_seconds: float = 60.0

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not _CODE.fullmatch(self.code):
            raise AlertError("alert code must be a stable lowercase identifier")
        if self.severity not in _ALLOWED_SEVERITIES:
            raise AlertError("unsupported alert severity")
        if not isinstance(self.description, str) or not 1 <= len(self.description) <= 160:
            raise AlertError("description must contain 1..160 characters")
        for name, value in (
            ("cooldown_seconds", self.cooldown_seconds),
            ("dedupe_window_seconds", self.dedupe_window_seconds),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise AlertError(f"{name} must be a non-negative number")


@dataclass(frozen=True)
class Alert:
    alert_id: str
    code: str
    severity: str
    description: str
    occurred_at: str
    correlation_id: str
    attributes: Mapping[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "alertId": self.alert_id,
            "code": self.code,
            "severity": self.severity,
            "description": self.description,
            "occurredAt": self.occurred_at,
            "correlationId": self.correlation_id,
            "attributes": dict(self.attributes),
        }


def validate_webhook_url(url: str) -> str:
    """Accept only public HTTPS origins; reject credentials and local/private targets."""
    if not isinstance(url, str) or len(url) > 2048:
        raise AlertError("webhook URL must be a bounded HTTPS URL")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise AlertError("invalid webhook URL") from exc
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.fragment
        or parts.hostname.lower() in {"localhost", "localhost.localdomain"}
        or port not in {None, 443}
    ):
        raise AlertError("webhook must use public HTTPS without credentials or custom ports")
    host = parts.hostname.rstrip(".").lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or host.endswith(".local"):
            raise AlertError("webhook hostname must be a public DNS name")
    else:
        if not address.is_global:
            raise AlertError("webhook IP address must be globally routable")
    return url


def _safe_attributes(attributes: Mapping[str, Any] | None) -> dict[str, str]:
    if attributes is None:
        return {}
    if not isinstance(attributes, Mapping) or len(attributes) > 16:
        raise AlertError("attributes must be a mapping with at most 16 entries")
    result = {}
    for key, value in attributes.items():
        if not isinstance(key, str) or not _SAFE_KEY.fullmatch(key):
            raise AlertError("attribute keys must be bounded identifiers")
        if _SENSITIVE.search(key):
            continue
        if (
            not isinstance(value, (str, int, float, bool))
            or isinstance(value, float)
            and (value != value or abs(value) == float("inf"))
        ):
            raise AlertError("attribute values must be finite scalar metadata")
        rendered = str(value)
        if len(rendered) > 128:
            raise AlertError("attribute values must not exceed 128 characters")
        result[key] = rendered
    return result


def _timestamp(clock: Callable[[], datetime]) -> str:
    value = clock()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise AlertError("clock must return a timezone-aware datetime")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class AlertManager:
    """Bounded worker queue, cooldown/deduplication and measurable sink outcomes."""

    def __init__(
        self,
        rules: list[AlertRule] | tuple[AlertRule, ...],
        *,
        callback: Callable[[Alert], None] | None = None,
        webhook_url: str | None = None,
        webhook_sender: Callable[[str, bytes, float], None] | None = None,
        queue_size: int = 256,
        retries: int = 2,
        backoff_seconds: float = 0.1,
        timeout_seconds: float = 3.0,
        clock: Callable[[], datetime] | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        worker_count: int = 1,
    ) -> None:
        if isinstance(queue_size, bool) or not isinstance(queue_size, int) or queue_size < 1:
            raise AlertError("queue_size must be a positive integer")
        if isinstance(retries, bool) or not isinstance(retries, int) or not 0 <= retries <= 10:
            raise AlertError("retries must be between 0 and 10")
        for name, value in (
            ("backoff_seconds", backoff_seconds),
            ("timeout_seconds", timeout_seconds),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise AlertError(f"{name} must be non-negative")
        if timeout_seconds == 0:
            raise AlertError("timeout_seconds must be positive")
        if (
            isinstance(worker_count, bool)
            or not isinstance(worker_count, int)
            or not 1 <= worker_count <= 8
        ):
            raise AlertError("worker_count must be between 1 and 8")
        self.rules = {rule.code: rule for rule in rules}
        if len(self.rules) != len(rules):
            raise AlertError("alert rule codes must be unique")
        self.callback = callback
        self.webhook_url = validate_webhook_url(webhook_url) if webhook_url else None
        self.webhook_sender = webhook_sender or self._send_webhook
        self.retries = retries
        self.backoff_seconds = float(backoff_seconds)
        self.timeout_seconds = float(timeout_seconds)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.monotonic = monotonic
        self._queue: queue.Queue[Alert | None] = queue.Queue(maxsize=queue_size)
        self._lock = threading.Lock()
        self._last_emitted: dict[tuple[str, str], float] = {}
        self._last_delivered: dict[tuple[str, str], float] = {}
        self._counters: Counter[str] = Counter()
        self._closed = False
        self._workers = [
            threading.Thread(target=self._worker, name=f"prefetchguard-alert-{i}", daemon=True)
            for i in range(worker_count)
        ]
        for worker in self._workers:
            worker.start()

    @staticmethod
    def _send_webhook(url: str, payload: bytes, timeout: float) -> None:
        request = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "PrefetchGuard-Alerts/0.1"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError(f"webhook returned HTTP {response.status}")

    def emit(
        self,
        code: str,
        *,
        correlation_id: str,
        attributes: Mapping[str, Any] | None = None,
    ) -> bool:
        """Queue an alert without waiting for any sink; False means suppressed or dropped."""
        if not isinstance(correlation_id, str) or not _ID.fullmatch(correlation_id):
            raise AlertError("correlation_id must be a bounded opaque identifier")
        rule = self.rules.get(code)
        if rule is None:
            raise AlertError("unknown alert rule code")
        now = self.monotonic()
        key = (code, correlation_id)
        with self._lock:
            if self._closed:
                self._counters["rejected_closed"] += 1
                return False
            last = self._last_emitted.get(key)
            if last is not None and now - last < max(
                rule.cooldown_seconds, rule.dedupe_window_seconds
            ):
                self._counters["suppressed"] += 1
                return False
            self._last_emitted[key] = now
            alert = Alert(
                alert_id=f"{code}:{correlation_id}:{int(now * 1000000)}",
                code=code,
                severity=rule.severity,
                description=rule.description,
                occurred_at=_timestamp(self.clock),
                correlation_id=correlation_id,
                attributes=_safe_attributes(attributes),
            )
            try:
                self._queue.put_nowait(alert)
            except queue.Full:
                self._counters["dropped_queue_full"] += 1
                self._last_emitted.pop(key, None)
                return False
            self._counters["queued"] += 1
            return True

    def emit_decision(self, record: Mapping[str, Any]) -> bool:
        """Map a privacy-minimized decision record to a configured alert rule."""
        if not isinstance(record, Mapping):
            raise AlertError("decision record must be a mapping")
        decision = record.get("decision")
        policy = record.get("policyContext")
        candidate = record.get("candidate")
        if not all(isinstance(item, Mapping) for item in (decision, policy, candidate)):
            raise AlertError("decision record is missing decision metadata")
        decision_id = record.get("decisionId")
        trace_id = record.get("traceId", decision_id)
        if not isinstance(decision_id, str) or not _ID.fullmatch(decision_id):
            raise AlertError("decisionId must be a bounded opaque identifier")
        if not isinstance(trace_id, str) or not _ID.fullmatch(trace_id):
            trace_id = decision_id
        result = decision.get("result")
        reason = decision.get("reasonCode")
        code = None
        if result == "deny":
            code = "policy_denied"
        elif reason in {"budget_exceeded", "budget_exhausted", "resource_budget_exceeded"}:
            code = "budget_exhausted"
        elif reason in {"policy_invalid", "policy_malformed", "policy_configuration_invalid"}:
            code = "policy_misconfigured"
        if code not in self.rules:
            return False
        attributes = {
            "decision_id": decision_id,
            "policy_id": policy.get("policyId"),
            "policy_version": policy.get("version"),
            "reason_code": reason,
            "resource_category": candidate.get("resourceCategory"),
        }
        adapter = record.get("adapter")
        if isinstance(adapter, Mapping):
            attributes["adapter_name"] = adapter.get("name")
        safe = {
            key: value
            for key, value in attributes.items()
            if isinstance(value, (str, int, float, bool))
        }
        return self.emit(code, correlation_id=trace_id, attributes=safe)

    def emit_signal(
        self, code: str, *, correlation_id: str, attributes: Mapping[str, Any] | None = None
    ) -> bool:
        """Emit operational signals such as telemetry loss or adapter failure."""
        return self.emit(code, correlation_id=correlation_id, attributes=attributes)

    def _worker(self) -> None:
        while True:
            alert = self._queue.get()
            try:
                if alert is None:
                    return
                self._deliver(alert)
            finally:
                self._queue.task_done()

    def _deliver(self, alert: Alert) -> None:
        sinks = []
        if self.callback is not None:
            sinks.append(("callback", lambda: self.callback(alert)))
        if self.webhook_url is not None:
            payload = json.dumps(alert.to_dict(), sort_keys=True, separators=(",", ":")).encode()
            sinks.append(
                (
                    "webhook",
                    lambda: self.webhook_sender(self.webhook_url, payload, self.timeout_seconds),
                )
            )
        if not sinks:
            with self._lock:
                self._counters["no_sink"] += 1
            return
        delivered = 0
        for sink_name, sink in sinks:
            success = False
            for attempt in range(self.retries + 1):
                try:
                    sink()
                    success = True
                    break
                except Exception:
                    with self._lock:
                        self._counters[f"{sink_name}_errors"] += 1
                    if attempt < self.retries:
                        time.sleep(min(self.backoff_seconds * (2**attempt), 2.0))
            with self._lock:
                if success:
                    self._counters[f"{sink_name}_delivered"] += 1
                    delivered += 1
                else:
                    self._counters[f"{sink_name}_failed"] += 1
        with self._lock:
            if delivered:
                self._counters["alerts_with_delivery"] += 1
                self._last_delivered[(alert.code, alert.correlation_id)] = self.monotonic()
            else:
                self._counters["alerts_undelivered"] += 1

    def flush(self, timeout: float | None = None) -> bool:
        """Wait for queued work; timeout returns False and never marks pending alerts delivered."""
        if timeout is None:
            self._queue.join()
            return True
        if timeout < 0:
            raise AlertError("flush timeout must be non-negative")
        completed = threading.Event()
        waiter = threading.Thread(target=lambda: (self._queue.join(), completed.set()), daemon=True)
        waiter.start()
        return completed.wait(timeout)

    def stats(self) -> dict[str, int]:
        with self._lock:
            result = dict(self._counters)
        result["queue_depth"] = self._queue.qsize()
        return result

    def close(self, *, wait: bool = True, timeout: float | None = None) -> bool:
        with self._lock:
            if self._closed:
                return all(not worker.is_alive() for worker in self._workers)
            self._closed = True
        if wait:
            drained = self.flush(timeout)
            if not drained:
                return False
            for _ in self._workers:
                self._queue.put(None)
            for worker in self._workers:
                worker.join(timeout)
            return all(not worker.is_alive() for worker in self._workers)

        def stop_after_drain() -> None:
            self._queue.join()
            for _ in self._workers:
                self._queue.put(None)

        threading.Thread(
            target=stop_after_drain, name="prefetchguard-alert-shutdown", daemon=True
        ).start()
        return False

    def __enter__(self) -> "AlertManager":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
