"""Fake retriever tests for the optional LangChain governance adapter."""

import asyncio
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from prefetchguard_core.decision import (
    Candidate,
    Decision,
    DecisionResult,
    PolicyContext,
    OutcomeStatus,
)
from prefetchguard_langchain import (
    AdapterDependencyError,
    AdapterError,
    LangChainPrefetchAdapter,
    PolicyBlockedError,
    ResourceReference,
    UnsupportedLangChainVersion,
    supported_langchain_version,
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


class LangChainAdapterTests(unittest.TestCase):
    def make_adapter(self, *, result=None, decision="allow", **kwargs):
        retriever = FakeRetriever(result)
        records = []
        references = []
        sequence = iter(f"adapter-id-{index}" for index in range(10))
        adapter = LangChainPrefetchAdapter(
            retriever,
            lambda _candidate, _policy: Decision(
                decision,
                "safe_prefetch" if decision == "allow" else "policy_denied",
                ("rule-safe",),
            ),
            clock=lambda: datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc),
            id_provider=lambda: next(sequence),
            on_record=records.append,
            on_resource_references=lambda decision_id, entities: references.append(
                (decision_id, entities)
            ),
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
        self.assertEqual(records[0].adapter.name, "langchain_retriever")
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

    def test_langchain_import_is_lazy_and_version_matrix_is_explicit(self):
        self.assertTrue(supported_langchain_version("0.3.80"))
        self.assertTrue(supported_langchain_version("1.0.0"))
        self.assertFalse(supported_langchain_version("0.2.99"))
        self.assertFalse(supported_langchain_version("2.0.0"))
        adapter, _retriever, _records, _refs = self.make_adapter()
        with patch(
            "prefetchguard_langchain.adapter.importlib.metadata.version",
            return_value="2.0.0",
        ):
            with self.assertRaises(UnsupportedLangChainVersion):
                adapter.as_runnable(
                    candidate_factory=lambda _value: candidate(),
                    policy_context_factory=lambda _value: policy_context(),
                )

    def test_as_runnable_requires_optional_langchain_package(self):
        adapter, _retriever, _records, _refs = self.make_adapter()
        with patch(
            "prefetchguard_langchain.adapter.importlib.metadata.version",
            side_effect=__import__("importlib").metadata.PackageNotFoundError,
        ):
            with self.assertRaises(AdapterDependencyError):
                adapter.as_runnable(
                    candidate_factory=lambda _value: candidate(),
                    policy_context_factory=lambda _value: policy_context(),
                )


async def _async_value(value):
    return value


if __name__ == "__main__":
    unittest.main()
