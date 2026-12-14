"""Fake retriever and host tests for the optional LlamaIndex governance adapter."""

import asyncio
import threading
import time
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from prefetchguard_core.decision import (
    Candidate,
    Decision,
    DecisionResult,
    OutcomeStatus,
    PolicyContext,
)
from prefetchguard_llamaindex import (
    AdapterDependencyError,
    AdapterError,
    LlamaIndexPrefetchAdapter,
    PolicyBlockedError,
    ResourceReference,
    UnsupportedLlamaIndexVersion,
    supported_llamaindex_version,
)


class FakeRetriever:
    def __init__(self, result=None):
        self.result = result if result is not None else []
        self.calls = 0

    def invoke(self, _query):
        self.calls += 1
        return self.result

    async def ainvoke(self, _query):
        self.calls += 1
        return self.result


def candidate():
    return Candidate(
        candidate_id="rag-candidate-1",
        predictor_name="rag-ranker",
        predictor_version="1.0.0",
        resource_category="rag_document_reference",
        confidence=0.92,
    )


def policy_context():
    return PolicyContext("rag-policy-1", "3", "a" * 64)


class LlamaIndexAdapterTests(unittest.TestCase):
    def make_adapter(self, *, result=None, decision="allow", **kwargs):
        retriever = FakeRetriever(result)
        records = []
        references = []
        sequence = iter(f"adapter-id-{index}" for index in range(10))
        record_sink = kwargs.pop("on_record", records.append)
        reference_sink = kwargs.pop(
            "on_resource_references",
            lambda decision_id, entities: references.append((decision_id, entities)),
        )
        adapter = LlamaIndexPrefetchAdapter(
            retriever,
            lambda _candidate, _policy: Decision(
                decision,
                "safe_prefetch" if decision == "allow" else "policy_denied",
                ("rule-safe",),
            ),
            clock=lambda: datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc),
            id_provider=lambda: next(sequence),
            on_record=record_sink,
            on_resource_references=reference_sink,
            **kwargs,
        )
        return adapter, retriever, records, references

    def test_allow_invokes_fake_retriever_and_records_metadata_only_hit(self):
        raw_document = type(
            "Document",
            (),
            {"page_content": "private document text", "metadata": {"source": "secret"}},
        )()
        adapter, retriever, records, references = self.make_adapter(result=[raw_document])
        resource = ResourceReference("opaque-doc-1", "document")
        result = adapter.invoke(
            candidate(),
            policy_context(),
            lambda: retriever.invoke("private search query"),
            resource_references=[resource],
            trace_id="trace-rag-1",
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(records[0].decision.result, DecisionResult.ALLOW)
        self.assertEqual(records[0].outcome.status, OutcomeStatus.HIT)
        self.assertEqual(records[0].adapter.name, "llamaindex_retriever")
        serialized = str(records[0].to_dict())
        self.assertNotIn("private document text", serialized)
        self.assertNotIn("private search query", serialized)
        self.assertEqual(references[0][0], records[0].decision_id)
        self.assertEqual(
            references[0][1][0]["attributes"],
            {"redacted": True, "referenceKind": "document"},
        )

    def test_deny_prevents_retriever_callback(self):
        adapter, retriever, records, _references = self.make_adapter(decision="deny")
        with self.assertRaises(PolicyBlockedError):
            adapter.invoke(candidate(), policy_context(), lambda: retriever.invoke("query"))
        self.assertEqual(retriever.calls, 0)
        self.assertEqual(records[0].decision.result, DecisionResult.DENY)
        self.assertIsNone(records[0].adapter)
        self.assertIsNone(records[0].outcome)

    def test_empty_result_is_miss_and_none_is_unknown(self):
        adapter, _retriever, records, _refs = self.make_adapter(result=[])
        adapter.invoke(candidate(), policy_context(), lambda: [])
        self.assertEqual(records[0].outcome.status, OutcomeStatus.MISS)

        adapter, _retriever, records, _refs = self.make_adapter(result=None)
        adapter.invoke(candidate(), policy_context(), lambda: None)
        self.assertEqual(records[0].outcome.status, OutcomeStatus.UNKNOWN)

    def test_unused_outcome_can_be_reported_by_caller_classifier(self):
        adapter, _retriever, records, _refs = self.make_adapter(
            result=[{"id": "chunk-1"}],
            outcome_classifier=lambda _result: OutcomeStatus.UNUSED,
        )
        adapter.invoke(candidate(), policy_context(), lambda: [{"id": "chunk-1"}])
        self.assertEqual(records[0].outcome.status, OutcomeStatus.UNUSED)

    def test_callback_failure_is_recorded_and_propagated(self):
        adapter, _retriever, records, _refs = self.make_adapter()

        def fail():
            raise RuntimeError("vector store unavailable")

        with self.assertRaisesRegex(RuntimeError, "vector store unavailable"):
            adapter.invoke(candidate(), policy_context(), fail)
        self.assertEqual(records[0].outcome.status, OutcomeStatus.FAILED)
        self.assertEqual(records[0].outcome.error_code, "adapter_error")

    def test_sync_policy_evaluator_timeout_fails_closed_and_saturation_is_bounded(self):
        entered = threading.Event()
        release = threading.Event()

        def slow_evaluator(_candidate, _policy):
            entered.set()
            release.wait()
            return Decision("allow", "safe_prefetch", ("rule-safe",))

        adapter, retriever, _records, _refs = self.make_adapter(policy_timeout_seconds=0.01)
        adapter.policy_evaluator = slow_evaluator
        started = time.monotonic()
        with self.assertRaisesRegex(AdapterError, "timed out"):
            adapter.invoke(candidate(), policy_context(), lambda: retriever.invoke("query"))
        self.assertLess(time.monotonic() - started, 0.2)
        self.assertTrue(entered.is_set())
        self.assertEqual(retriever.calls, 0)
        self.assertEqual(adapter.policy_timed_out_count, 1)
        with self.assertRaisesRegex(AdapterError, "still running"):
            adapter.invoke(candidate(), policy_context(), lambda: retriever.invoke("query"))
        self.assertEqual(adapter.policy_saturated_count, 1)
        self.assertEqual(retriever.calls, 0)
        release.set()

    def test_async_policy_evaluator_timeout_fails_closed_and_saturation_is_bounded(self):
        async def run():
            entered = asyncio.Event()
            release = asyncio.Event()

            async def slow_evaluator(_candidate, _policy):
                entered.set()
                await release.wait()
                return Decision("allow", "safe_prefetch", ("rule-safe",))

            adapter, retriever, _records, _refs = self.make_adapter(policy_timeout_seconds=0.01)
            adapter.policy_evaluator = slow_evaluator
            with self.assertRaisesRegex(AdapterError, "timed out"):
                await adapter.ainvoke(
                    candidate(),
                    policy_context(),
                    lambda: _async_value(["must-not-run"]),
                )
            await entered.wait()
            self.assertEqual(retriever.calls, 0)
            self.assertEqual(adapter.policy_timed_out_count, 1)
            with self.assertRaisesRegex(AdapterError, "still running"):
                await adapter.ainvoke(
                    candidate(),
                    policy_context(),
                    lambda: _async_value(["must-not-run"]),
                )
            self.assertEqual(adapter.policy_saturated_count, 1)
            self.assertEqual(retriever.calls, 0)
            release.set()
            await asyncio.sleep(0)

        asyncio.run(run())

    def test_policy_timeout_must_be_positive_and_finite(self):
        with self.assertRaises(ValueError):
            self.make_adapter(policy_timeout_seconds=0)
        with self.assertRaises(ValueError):
            self.make_adapter(policy_timeout_seconds=float("inf"))

    def test_sync_telemetry_callback_is_bounded_and_saturation_is_counted(self):
        entered = threading.Event()
        release = threading.Event()

        def slow_sink(_record):
            entered.set()
            release.wait()

        adapter, _retriever, _records, _refs = self.make_adapter(
            on_record=slow_sink,
            telemetry_timeout_seconds=0.01,
        )
        started = time.monotonic()
        adapter.invoke(candidate(), policy_context(), lambda: ["primary-result"])
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 0.2)
        self.assertTrue(entered.wait(0.2))

        adapter.invoke(candidate(), policy_context(), lambda: ["second-result"])
        self.assertEqual(adapter.telemetry_timed_out_count, 1)
        self.assertEqual(adapter.telemetry_dropped_count, 1)
        release.set()

    def test_sync_telemetry_exception_is_counted_without_changing_result(self):
        def broken_sink(_record):
            raise RuntimeError("collector unavailable")

        adapter, _retriever, _records, _refs = self.make_adapter(
            on_record=broken_sink,
            telemetry_timeout_seconds=0.2,
        )
        self.assertEqual(
            adapter.invoke(candidate(), policy_context(), lambda: ["retrieved"]),
            ["retrieved"],
        )
        self.assertEqual(adapter.telemetry_failed_count, 1)

    def test_async_telemetry_callback_is_bounded_and_saturation_is_counted(self):
        async def run():
            entered = asyncio.Event()
            release = asyncio.Event()

            async def slow_sink(_record):
                entered.set()
                await release.wait()

            adapter, _retriever, _records, _refs = self.make_adapter(
                on_record=slow_sink,
                telemetry_timeout_seconds=0.01,
            )
            result = await adapter.ainvoke(
                candidate(), policy_context(), lambda: _async_value(["primary-result"])
            )
            self.assertEqual(result, ["primary-result"])
            await entered.wait()
            await adapter.ainvoke(
                candidate(), policy_context(), lambda: _async_value(["second-result"])
            )
            self.assertEqual(adapter.telemetry_timed_out_count, 1)
            self.assertEqual(adapter.telemetry_dropped_count, 1)
            release.set()
            await asyncio.sleep(0)

        asyncio.run(run())

    def test_async_telemetry_exception_is_counted_without_changing_result(self):
        async def run():
            async def broken_sink(_record):
                raise RuntimeError("collector unavailable")

            adapter, _retriever, _records, _refs = self.make_adapter(
                on_record=broken_sink,
                telemetry_timeout_seconds=0.2,
            )
            result = await adapter.ainvoke(
                candidate(), policy_context(), lambda: _async_value(["retrieved"])
            )
            self.assertEqual(result, ["retrieved"])
            self.assertEqual(adapter.telemetry_failed_count, 1)

        asyncio.run(run())

    def test_denied_async_call_remains_denied_when_telemetry_hangs(self):
        async def run():
            entered = asyncio.Event()
            release = asyncio.Event()

            async def slow_sink(_record):
                entered.set()
                await release.wait()

            adapter, retriever, _records, _refs = self.make_adapter(
                decision="deny",
                on_record=slow_sink,
                telemetry_timeout_seconds=0.01,
            )
            with self.assertRaises(PolicyBlockedError):
                await adapter.ainvoke(
                    candidate(), policy_context(), lambda: _async_value(["must-not-run"])
                )
            self.assertTrue(entered.is_set())
            self.assertEqual(retriever.calls, 0)
            self.assertEqual(adapter.telemetry_timed_out_count, 1)
            release.set()
            await asyncio.sleep(0)

        asyncio.run(run())

    def test_async_success_and_timeout_are_recorded(self):
        async def run_success():
            adapter, _retriever, records, _refs = self.make_adapter(result=[{"id": "chunk"}])
            result = await adapter.ainvoke(
                candidate(), policy_context(), lambda: _async_value([{"id": "chunk"}])
            )
            self.assertEqual(result, [{"id": "chunk"}])
            self.assertEqual(records[0].outcome.status, OutcomeStatus.HIT)

            adapter, _retriever, records, _refs = self.make_adapter(timeout_seconds=0.01)
            with self.assertRaises(asyncio.TimeoutError):
                await adapter.ainvoke(
                    candidate(), policy_context(), lambda: asyncio.sleep(0.1)
                )
            self.assertEqual(records[0].outcome.status, OutcomeStatus.FAILED)
            self.assertEqual(records[0].outcome.error_code, "adapter_timeout")

        asyncio.run(run_success())

    def test_async_cancellation_is_recorded_and_propagated(self):
        async def run():
            adapter, _retriever, records, _refs = self.make_adapter(timeout_seconds=5)
            task = asyncio.create_task(
                adapter.ainvoke(candidate(), policy_context(), lambda: asyncio.sleep(1))
            )
            await asyncio.sleep(0.01)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(records[0].outcome.status, OutcomeStatus.CANCELLED)
            self.assertEqual(records[0].outcome.error_code, "request_cancelled")

        asyncio.run(run())

    def test_sync_api_rejects_async_callback_and_records_failure(self):
        adapter, _retriever, records, _refs = self.make_adapter()
        with self.assertRaises(AdapterError):
            adapter.invoke(candidate(), policy_context(), lambda: asyncio.sleep(0))
        self.assertEqual(records[0].outcome.status, OutcomeStatus.FAILED)

    def test_resource_references_must_be_redacted_and_opaque(self):
        with self.assertRaises(ValueError):
            ResourceReference("doc-1", "document", redacted=False)
        with self.assertRaises(ValueError):
            ResourceReference("raw document text", "document")
        with self.assertRaises(ValueError):
            ResourceReference("doc-1", "vector")

    def test_llamaindex_import_is_lazy_and_exact_version_is_enforced(self):
        self.assertTrue(supported_llamaindex_version("0.14.26"))
        self.assertFalse(supported_llamaindex_version("0.14.25"))
        self.assertFalse(supported_llamaindex_version("0.15.0"))
        adapter, _retriever, _records, _refs = self.make_adapter()
        with patch(
            "prefetchguard_llamaindex.adapter.importlib.metadata.version",
            return_value="0.15.0",
        ):
            with self.assertRaises(UnsupportedLlamaIndexVersion):
                adapter.as_retriever(
                    candidate_factory=lambda _value: candidate(),
                    policy_context_factory=lambda _value: policy_context(),
                )

    def test_as_retriever_requires_optional_llamaindex_package(self):
        adapter, _retriever, _records, _refs = self.make_adapter()
        real_import = __import__

        def without_llamaindex(name, *args, **kwargs):
            if name.startswith("llama_index"):
                raise ImportError("optional LlamaIndex dependency unavailable")
            return real_import(name, *args, **kwargs)

        with patch(
            "prefetchguard_llamaindex.adapter.importlib.metadata.version",
            return_value="0.14.26",
        ):
            with patch("builtins.__import__", side_effect=without_llamaindex):
                with self.assertRaises(AdapterDependencyError):
                    adapter.as_retriever(
                        candidate_factory=lambda _value: candidate(),
                        policy_context_factory=lambda _value: policy_context(),
                    )

    def test_host_conformance_allowed_retriever_invokes_exactly_once(self):
        adapter, retriever, records, _refs = self.make_adapter(result=["synthetic"])
        result = adapter.invoke(
            candidate(),
            policy_context(),
            lambda: retriever.invoke("synthetic-query"),
        )
        self.assertEqual(result, ["synthetic"])
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(records[0].decision.result, DecisionResult.ALLOW)

    def test_host_conformance_deny_and_defer_never_invoke_retriever(self):
        for decision in ("deny", "defer"):
            with self.subTest(decision=decision):
                adapter, retriever, records, _refs = self.make_adapter(decision=decision)
                with self.assertRaises(PolicyBlockedError):
                    adapter.invoke(
                        candidate(),
                        policy_context(),
                        lambda: retriever.invoke("must-not-run"),
                    )
                self.assertEqual(retriever.calls, 0)
                self.assertNotEqual(records[0].decision.result, DecisionResult.ALLOW)

    def test_host_conformance_evaluator_error_and_invalid_result_fail_closed(self):
        adapter, retriever, _records, _refs = self.make_adapter()

        def broken_evaluator(_candidate, _policy):
            raise RuntimeError("synthetic evaluator failure")

        adapter.policy_evaluator = broken_evaluator
        with self.assertRaisesRegex(RuntimeError, "synthetic evaluator failure"):
            adapter.invoke(candidate(), policy_context(), lambda: retriever.invoke("must-not-run"))
        self.assertEqual(retriever.calls, 0)

        adapter, retriever, _records, _refs = self.make_adapter()
        adapter.policy_evaluator = lambda _candidate, _policy: "allow"
        with self.assertRaises(AdapterError):
            adapter.invoke(candidate(), policy_context(), lambda: retriever.invoke("must-not-run"))
        self.assertEqual(retriever.calls, 0)

    def test_guarded_llamaindex_retriever_blocks_without_invoking_inner_retriever(self):
        from llama_index.core.base.base_retriever import BaseRetriever
        from llama_index.core.schema import NodeWithScore, TextNode

        class InnerRetriever(BaseRetriever):
            def __init__(self):
                super().__init__()
                self.calls = 0

            def _retrieve(self, query_bundle):
                self.calls += 1
                return [NodeWithScore(node=TextNode(text="synthetic node"), score=1.0)]

        inner = InnerRetriever()
        records = []
        adapter = LlamaIndexPrefetchAdapter(
            inner,
            lambda _candidate, _policy: Decision("deny", "policy_denied", ("rule-deny",)),
            on_record=records.append,
        )
        guarded = adapter.as_retriever(
            candidate_factory=lambda _query: candidate(),
            policy_context_factory=lambda _query: policy_context(),
        )
        with self.assertRaises(PolicyBlockedError):
            guarded.retrieve("private query")
        self.assertEqual(inner.calls, 0)
        self.assertEqual(records[0].decision.result, DecisionResult.DENY)

    def test_guarded_llamaindex_retriever_allows_sync_and_async_calls(self):
        from llama_index.core.base.base_retriever import BaseRetriever
        from llama_index.core.schema import NodeWithScore, TextNode

        class InnerRetriever(BaseRetriever):
            def __init__(self):
                super().__init__()
                self.calls = 0

            def _retrieve(self, query_bundle):
                self.calls += 1
                return [NodeWithScore(node=TextNode(text="synthetic node"), score=1.0)]

            async def _aretrieve(self, query_bundle):
                self.calls += 1
                return [NodeWithScore(node=TextNode(text="synthetic async node"), score=1.0)]

        async def run():
            inner = InnerRetriever()
            records = []
            adapter = LlamaIndexPrefetchAdapter(
                inner,
                lambda _candidate, _policy: Decision("allow", "safe_prefetch", ("rule-safe",)),
                on_record=records.append,
            )
            guarded = adapter.as_retriever(
                candidate_factory=lambda _query: candidate(),
                policy_context_factory=lambda _query: policy_context(),
            )
            sync_result = guarded.retrieve("synthetic query")
            async_result = await guarded.aretrieve("synthetic async query")
            self.assertEqual(len(sync_result), 1)
            self.assertEqual(len(async_result), 1)
            self.assertEqual(inner.calls, 2)
            self.assertEqual(records[0].adapter.name, "llamaindex_retriever")
            self.assertEqual(records[1].adapter.name, "llamaindex_retriever")

        asyncio.run(run())


async def _async_value(value):
    return value


if __name__ == "__main__":
    unittest.main()
