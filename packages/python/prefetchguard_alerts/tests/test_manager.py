"""Operational alert rules, privacy, bounded delivery and sink failure tests."""

# ruff: noqa: I001

import datetime
import threading
import time
import unittest

from prefetchguard_alerts import (
    AlertError,
    AlertManager,
    AlertRule,
    DEFAULT_RULES,
    validate_webhook_url,
)


def fixed_clock():
    return datetime.datetime(2026, 11, 30, 12, 0, tzinfo=datetime.timezone.utc)


def denied_record():
    return {
        "schemaVersion": "1.0.0",
        "decisionId": "decision-123",
        "traceId": "trace-456",
        "occurredAt": "2026-11-30T12:00:00Z",
        "candidate": {
            "candidateId": "candidate-1",
            "predictor": {"name": "external", "version": "1.0"},
            "resourceCategory": "document",
        },
        "policyContext": {
            "policyId": "default",
            "version": "3",
            "sha256": "a" * 64,
        },
        "decision": {
            "result": "deny",
            "reasonCode": "deny_category",
            "matchedRuleIds": ["deny-sensitive"],
        },
    }


class AlertManagerTests(unittest.TestCase):
    def test_denied_decision_triggers_actionable_metadata_only_alert(self):
        received = []
        manager = AlertManager(DEFAULT_RULES, callback=received.append, clock=fixed_clock)
        self.assertTrue(manager.emit_decision(denied_record()))
        self.assertTrue(manager.flush(2))
        self.assertEqual(len(received), 1)
        alert = received[0]
        self.assertEqual(alert.code, "policy_denied")
        self.assertEqual(alert.severity, "warning")
        self.assertEqual(alert.correlation_id, "trace-456")
        self.assertEqual(alert.attributes["policy_id"], "default")
        self.assertEqual(alert.attributes["reason_code"], "deny_category")
        self.assertTrue(manager.close())

    def test_budget_and_configuration_signals_are_mapped(self):
        manager = AlertManager(DEFAULT_RULES, callback=lambda alert: None, clock=fixed_clock)
        record = denied_record()
        record["decision"] = {
            "result": "defer",
            "reasonCode": "budget_exhausted",
            "matchedRuleIds": [],
        }
        self.assertTrue(manager.emit_decision(record))
        self.assertTrue(manager.emit_signal("telemetry_loss", correlation_id="collector-1"))
        self.assertTrue(manager.emit_signal("adapter_failure", correlation_id="adapter-1"))
        self.assertTrue(manager.flush(2))
        stats = manager.stats()
        self.assertEqual(stats["callback_delivered"], 3)
        self.assertTrue(manager.close())

    def test_deduplication_suppresses_repeated_alerts_during_window(self):
        delivered = []
        clock_values = iter([100.0, 101.0, 200.0])
        manager = AlertManager(
            [AlertRule("adapter_failure", "error", "Adapter failed", dedupe_window_seconds=10)],
            callback=delivered.append,
            monotonic=lambda: next(clock_values),
            clock=fixed_clock,
        )
        self.assertTrue(manager.emit_signal("adapter_failure", correlation_id="adapter-1"))
        self.assertFalse(manager.emit_signal("adapter_failure", correlation_id="adapter-1"))
        self.assertTrue(manager.flush(2))
        self.assertEqual(len(delivered), 1)
        self.assertEqual(manager.stats()["suppressed"], 1)
        self.assertTrue(manager.close())

    def test_sensitive_attributes_are_dropped(self):
        delivered = []
        manager = AlertManager(DEFAULT_RULES, callback=delivered.append, clock=fixed_clock)
        self.assertTrue(
            manager.emit_signal(
                "telemetry_loss",
                correlation_id="collector-2",
                attributes={
                    "region": "eu-central",
                    "prompt_text": "private prompt",
                    "document_content": "private document",
                    "api_key": "secret",
                    "retry_count": 3,
                },
            )
        )
        self.assertTrue(manager.flush(2))
        self.assertEqual(
            delivered[0].attributes,
            {"region": "eu-central", "retry_count": "3"},
        )
        self.assertTrue(manager.close())

    def test_callback_retries_then_reports_delivery(self):
        attempts = []
        delivered = []

        def flaky(alert):
            attempts.append(alert)
            if len(attempts) == 1:
                raise RuntimeError("transient sink error")
            delivered.append(alert)

        manager = AlertManager(
            DEFAULT_RULES,
            callback=flaky,
            retries=1,
            backoff_seconds=0,
            clock=fixed_clock,
        )
        self.assertTrue(manager.emit_signal("adapter_failure", correlation_id="adapter-2"))
        self.assertTrue(manager.flush(2))
        stats = manager.stats()
        self.assertEqual(len(attempts), 2)
        self.assertEqual(len(delivered), 1)
        self.assertEqual(stats["callback_errors"], 1)
        self.assertEqual(stats["callback_delivered"], 1)
        self.assertEqual(stats["alerts_with_delivery"], 1)
        self.assertTrue(manager.close())

    def test_failed_delivery_is_never_counted_as_delivered(self):
        def fail(alert):
            raise TimeoutError("sink timed out")

        manager = AlertManager(
            DEFAULT_RULES, callback=fail, retries=1, backoff_seconds=0, clock=fixed_clock
        )
        self.assertTrue(manager.emit_signal("adapter_timeout", correlation_id="adapter-3"))
        self.assertTrue(manager.flush(2))
        stats = manager.stats()
        self.assertEqual(stats["callback_failed"], 1)
        self.assertEqual(stats["alerts_undelivered"], 1)
        self.assertNotIn("callback_delivered", stats)
        self.assertTrue(manager.close())

    def test_webhook_uses_injected_sender_and_timeout(self):
        calls = []
        manager = AlertManager(
            DEFAULT_RULES,
            webhook_url="https://alerts.example.com/prefetchguard",
            webhook_sender=lambda url, payload, timeout: calls.append(
                (url, payload, timeout)
            ),
            timeout_seconds=1.5,
            clock=fixed_clock,
        )
        self.assertTrue(manager.emit_signal("telemetry_loss", correlation_id="collector-3"))
        self.assertTrue(manager.flush(2))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "https://alerts.example.com/prefetchguard")
        self.assertEqual(calls[0][2], 1.5)
        self.assertIn(b'"correlationId":"collector-3"', calls[0][1])
        self.assertEqual(manager.stats()["webhook_delivered"], 1)
        self.assertTrue(manager.close())

    def test_webhook_url_rejects_local_private_and_credentialed_destinations(self):
        for url in [
            "http://alerts.example.com/hook",
            "https://localhost/hook",
            "https://127.0.0.1/hook",
            "https://10.0.0.4/hook",
            "https://user:pass@alerts.example.com/hook",
            "https://alerts.example.com:8443/hook",
            "https://alerts.example.com.local/hook",
        ]:
            with self.subTest(url=url), self.assertRaises(AlertError):
                validate_webhook_url(url)
        self.assertEqual(
            validate_webhook_url("https://alerts.example.com/hook"),
            "https://alerts.example.com/hook",
        )

    def test_queue_is_bounded_and_emit_does_not_wait_for_slow_sink(self):
        entered = threading.Event()
        release = threading.Event()

        def slow(alert):
            entered.set()
            release.wait(2)

        manager = AlertManager(
            [AlertRule("adapter_failure", "error", "Adapter failed")],
            callback=slow,
            queue_size=1,
            clock=fixed_clock,
        )
        started = time.monotonic()
        self.assertTrue(manager.emit_signal("adapter_failure", correlation_id="a1"))
        self.assertTrue(entered.wait(1))
        self.assertTrue(manager.emit_signal("adapter_failure", correlation_id="a2"))
        self.assertLess(time.monotonic() - started, 0.5)
        self.assertFalse(manager.emit_signal("adapter_failure", correlation_id="a3"))
        self.assertEqual(manager.stats()["dropped_queue_full"], 1)
        release.set()
        self.assertTrue(manager.flush(2))
        self.assertTrue(manager.close())

    def test_invalid_inputs_and_unknown_rules_fail_closed(self):
        manager = AlertManager(DEFAULT_RULES, callback=lambda alert: None, clock=fixed_clock)
        with self.assertRaises(AlertError):
            manager.emit_signal("unknown_rule", correlation_id="trace")
        with self.assertRaises(AlertError):
            manager.emit_signal("policy_denied", correlation_id="../secret")
        with self.assertRaises(AlertError):
            AlertRule("Not A Code", "warning", "invalid")
        self.assertTrue(manager.close())


if __name__ == "__main__":
    unittest.main()
