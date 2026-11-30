"""In-memory tests for telemetry attributes, sampling and failure isolation."""

import unittest

from prefetchguard_otel import OtelExporter, TelemetryConfigurationError


class Span:
    def __init__(self):
        self.attributes = {}
        self.events = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def set_attributes(self, attributes):
        self.attributes.update(attributes)

    def add_event(self, name, attributes):
        self.events.append((name, attributes))


class Tracer:
    def __init__(self, fail=False):
        self.spans = []
        self.fail = fail

    def start_as_current_span(self, _name):
        if self.fail:
            raise RuntimeError("collector unavailable")
        span = Span()
        self.spans.append(span)
        return span


class Instrument:
    def __init__(self):
        self.values = []

    def add(self, value, attributes=None):
        self.values.append((value, attributes or {}))

    def record(self, value, attributes=None):
        self.values.append((value, attributes or {}))


class Meter:
    def __init__(self):
        self.instruments = {}

    def create_counter(self, name, **_kwargs):
        self.instruments[name] = Instrument()
        return self.instruments[name]

    def create_histogram(self, name, **_kwargs):
        self.instruments[name] = Instrument()
        return self.instruments[name]


def sample_record():
    return {
        "decisionId": "decision-001",
        "candidate": {
            "candidateId": "candidate-001",
            "documentText": "must never be exported",
            "prompt": "must never be exported",
        },
        "policyContext": {"policyId": "policy-1", "version": "2"},
        "decision": {"result": "allow", "reasonCode": "confidence_ok"},
        "adapter": {"name": "cache_lookup", "actionId": "action-1"},
        "outcome": {"status": "hit"},
    }


class OtelExporterTests(unittest.TestCase):
    def make_exporter(self, **kwargs):
        tracer = Tracer()
        meter = Meter()
        exporter = OtelExporter(enabled=True, tracer=tracer, meter=meter, **kwargs)
        return exporter, tracer, meter

    def test_disabled_mode_has_no_otel_dependency(self):
        exporter = OtelExporter()
        result = exporter.export(sample_record(), duration_ms=12)
        self.assertFalse(result.exported)
        self.assertFalse(result.sampled)

    def test_enabled_export_emits_spans_events_metrics_and_cost(self):
        exporter, tracer, meter = self.make_exporter()
        result = exporter.export(
            sample_record(),
            duration_ms=12.5,
            cost_estimates={"tokens": (120, "token"), "memory": (4096, "byte")},
        )
        self.assertTrue(result.exported)
        self.assertEqual(len(tracer.spans), 1)
        span = tracer.spans[0]
        self.assertEqual(span.attributes["prefetchguard.decision.result"], "allow")
        self.assertEqual(span.attributes["prefetchguard.adapter.operation"], "cache_lookup")
        self.assertEqual(span.attributes["prefetchguard.cost.tokens.amount"], 120)
        self.assertEqual(span.events[0][0], "prefetchguard.decision.evaluated")
        self.assertEqual(len(meter.instruments["prefetchguard.decisions"].values), 1)
        self.assertEqual(meter.instruments["prefetchguard.decision.duration"].values[0][0], 12.5)
        self.assertEqual(len(meter.instruments["prefetchguard.estimated_cost"].values), 2)

    def test_raw_payloads_are_never_copied_to_telemetry(self):
        exporter, tracer, _meter = self.make_exporter()
        exporter.export(sample_record())
        attributes = tracer.spans[0].attributes
        rendered = repr(attributes)
        for forbidden in ("documentText", "must never be exported", "prompt", "candidate-001"):
            self.assertNotIn(forbidden, rendered)

    def test_deterministic_sampling_can_disable_all_exports(self):
        exporter, tracer, meter = self.make_exporter(sampling_rate=0)
        result = exporter.export(sample_record())
        self.assertFalse(result.exported)
        self.assertFalse(result.sampled)
        self.assertEqual(tracer.spans, [])
        self.assertEqual(meter.instruments["prefetchguard.decisions"].values, [])

    def test_metric_series_cardinality_is_bounded(self):
        exporter, _tracer, meter = self.make_exporter(max_metric_series=1)
        exporter.export(sample_record())
        second = sample_record()
        second["decisionId"] = "decision-002"
        second["decision"] = {"result": "deny", "reasonCode": "category_denied"}
        exporter.export(second)
        self.assertEqual(len(meter.instruments["prefetchguard.decisions"].values), 1)

    def test_export_failure_is_reported_but_not_raised(self):
        errors = []
        exporter = OtelExporter(
            enabled=True,
            tracer=Tracer(fail=True),
            meter=Meter(),
            error_handler=errors.append,
        )
        result = exporter.export(sample_record())
        self.assertFalse(result.exported)
        self.assertEqual(result.error_code, "telemetry_export_failed")
        self.assertEqual(errors, ["telemetry_export_failed"])

    def test_invalid_costs_are_isolated_as_export_failures(self):
        errors = []
        exporter, tracer, _meter = self.make_exporter(error_handler=errors.append)
        result = exporter.export(sample_record(), cost_estimates={"tokens": (5, "byte")})
        self.assertFalse(result.exported)
        self.assertEqual(result.error_code, "telemetry_export_failed")
        self.assertEqual(tracer.spans, [])
        self.assertEqual(errors, ["telemetry_export_failed"])

    def test_sampling_and_cardinality_configuration_is_validated(self):
        with self.assertRaises(TelemetryConfigurationError):
            OtelExporter(sampling_rate=2)
        with self.assertRaises(TelemetryConfigurationError):
            OtelExporter(max_metric_series=0)


if __name__ == "__main__":
    unittest.main()
