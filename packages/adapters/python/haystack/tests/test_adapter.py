"""Contract tests for the optional Haystack speculative retrieval adapter."""

import asyncio
import subprocess
import sys
import threading
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from haystack import Document, Pipeline, component
from prefetchguard_core.decision import (
    Candidate,
    Decision,
    DecisionResult,
    OutcomeStatus,
    PolicyContext,
)
from prefetchguard_haystack import (
    HaystackPrefetchAdapter,
    UnsupportedHaystackVersion,
    supported_haystack_version,
)


def candidate() -> Candidate:
    return Candidate(
        candidate_id="haystack-candidate-1",
        predictor_name="application-prefetcher",
        predictor_version="1.0.0",
        resource_category="rag_document_reference",
        confidence=0.91,
    )


def policy_context() -> PolicyContext:
    return PolicyContext("haystack-policy-1", "1", "a" * 64)


class FakeRetriever:
    def __init__(self, output=None, error: Exception | None = None) -> None:
        self.output = output if output is not None else {
            "documents": [Document(content="private document text")]
        }
        self.error = error
        self.calls = 0

    def run(self, query: str):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.output


class FakeAsyncRetriever(FakeRetriever):
    def __init__(self, output=None) -> None:
        super().__init__(output)
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def run_async(self, query: str):
        self.calls += 1
        self.started.set()
        if self.release.is_set() is False and self.output == "block":
            await self.release.wait()
            return {"documents": []}
        return self.output


@component
class MandatoryBranch:
    def __init__(self) -> None:
        self.calls = 0

    @component.output_types(executed=bool)
    def run(self, token: str):
        self.calls += 1
        return {"executed": True}


class HaystackAdapterTests(unittest.TestCase):
    def make_adapter(
        self,
        *,
        output=None,
        decision: str = "allow",
        evaluator=None,
        retriever=None,
        **kwargs,
    ):
        delegate = retriever or FakeRetriever(output)
        records = []
        selected_evaluator = evaluator or (
            lambda _candidate, _policy: Decision(
                decision,
                "policy_allowed" if decision == "allow" else "policy_blocked",
                ("rule-safe",),
            )
        )
        adapter = HaystackPrefetchAdapter(
            delegate,
            selected_evaluator,
            clock=lambda: datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc),
            on_record=records.append,
            **kwargs,
        )
        return adapter, delegate, records

    def test_exact_version_pin(self):
        self.assertTrue(supported_haystack_version("3.6.0"))
        self.assertFalse(supported_haystack_version("3.5.0"))
        self.assertFalse(supported_haystack_version("3.7.0.dev20261213002529"))

    def test_component_rejects_unverified_haystack_version(self):
        adapter, _retriever, _records = self.make_adapter()
        with patch(
            "prefetchguard_haystack.adapter.importlib.metadata.version",
            return_value="3.5.0",
        ):
            with self.assertRaises(UnsupportedHaystackVersion):
                adapter.as_component()

    def test_allow_invokes_delegate_once_and_records_metadata_only_hit(self):
        raw_document = Document(
            content="private document text",
            meta={"source": "private source"},
        )
        adapter, retriever, records = self.make_adapter(
            output={"documents": [raw_document]}
        )
        component_instance = adapter.as_component()
        result = component_instance.run(
            candidate(),
            policy_context(),
            {"query": "private search query"},
        )

        self.assertTrue(result["allowed"])
        self.assertEqual(result["documents"], [raw_document])
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(result["outcome_status"], "hit")
        self.assertEqual(records[0].decision.result, DecisionResult.ALLOW)
        self.assertEqual(records[0].outcome.status, OutcomeStatus.HIT)
        self.assertEqual(records[0].adapter.name, "haystack_retriever")
        serialized = str(records[0].to_dict())
        self.assertNotIn("private document text", serialized)
        self.assertNotIn("private source", serialized)
        self.assertNotIn("private search query", serialized)

    def test_deny_and_defer_never_invoke_delegate(self):
        for selected in ("deny", "defer"):
            with self.subTest(decision=selected):
                adapter, retriever, records = self.make_adapter(decision=selected)
                result = adapter.as_component().run(
                    candidate(), policy_context(), {"query": "query"}
                )
                self.assertFalse(result["allowed"])
                self.assertEqual(result["documents"], [])
                self.assertEqual(result["outcome_status"], "not_executed")
                self.assertEqual(retriever.calls, 0)
                self.assertIsNone(records[0].adapter)
                self.assertIsNone(records[0].outcome)

    def test_policy_exception_and_malformed_decision_fail_closed(self):
        def fail(_candidate, _policy):
            raise RuntimeError("policy service unavailable")

        for evaluator in (
            fail,
            lambda _candidate, _policy: {"result": "allow"},
        ):
            adapter, retriever, records = self.make_adapter(evaluator=evaluator)
            result = adapter.as_component().run(
                candidate(), policy_context(), {"query": "query"}
            )
            self.assertFalse(result["allowed"])
            self.assertEqual(retriever.calls, 0)
            self.assertEqual(records[0].decision.result, DecisionResult.DEFER)
            self.assertEqual(
                records[0].decision.reason_code, "policy_evaluation_failed"
            )

    def test_concurrent_policy_evaluation_fails_closed_while_busy(self):
        entered = threading.Event()
        release = threading.Event()
        retriever = FakeRetriever()

        def slow_policy(_candidate, _policy):
            entered.set()
            release.wait()
            return Decision("allow", "policy_allowed")

        adapter = HaystackPrefetchAdapter(
            retriever,
            slow_policy,
            policy_timeout_seconds=1,
        )
        component_instance = adapter.as_component()
        first_result = {}

        def first_call():
            first_result.update(
                component_instance.run(
                    candidate(), policy_context(), {"query": "first"}
                )
            )

        worker = threading.Thread(target=first_call)
        worker.start()
        self.assertTrue(entered.wait(1))
        second = component_instance.run(
            candidate(), policy_context(), {"query": "second"}
        )
        release.set()
        worker.join(timeout=1)

        self.assertFalse(worker.is_alive())
        self.assertTrue(first_result["allowed"])
        self.assertFalse(second["allowed"])
        self.assertEqual(retriever.calls, 1)

    def test_policy_timeout_fails_closed_and_delegate_is_not_called(self):
        entered = threading.Event()
        release = threading.Event()

        def slow_policy(_candidate, _policy):
            entered.set()
            release.wait()
            return Decision("allow", "policy_allowed")

        adapter, retriever, records = self.make_adapter(
            evaluator=slow_policy,
            policy_timeout_seconds=0.01,
        )
        try:
            result = adapter.as_component().run(
                candidate(), policy_context(), {"query": "query"}
            )
            self.assertTrue(entered.is_set())
            self.assertFalse(result["allowed"])
            self.assertEqual(retriever.calls, 0)
            self.assertEqual(
                records[0].decision.reason_code, "policy_evaluation_failed"
            )
        finally:
            release.set()

    def test_missing_candidate_facts_fail_closed(self):
        adapter, retriever, _records = self.make_adapter()
        result = adapter.as_component().run(
            None, policy_context(), {"query": "query"}
        )
        self.assertFalse(result["allowed"])
        self.assertEqual(retriever.calls, 0)
        self.assertEqual(result["decision_record"], {})

    def test_empty_and_unknown_results_are_distinguished(self):
        adapter, _retriever, records = self.make_adapter(output={"documents": []})
        result = adapter.as_component().run(
            candidate(), policy_context(), {"query": "query"}
        )
        self.assertEqual(result["outcome_status"], "miss")
        self.assertEqual(records[-1].outcome.status, OutcomeStatus.MISS)

        adapter, _retriever, records = self.make_adapter(
            output={"documents": None}
        )
        result = adapter.as_component().run(
            candidate(), policy_context(), {"query": "query"}
        )
        self.assertEqual(result["outcome_status"], "unknown")
        self.assertEqual(records[-1].outcome.status, OutcomeStatus.UNKNOWN)

    def test_retriever_failure_is_recorded_and_propagated(self):
        adapter, retriever, records = self.make_adapter(
            retriever=FakeRetriever(error=RuntimeError("document store unavailable"))
        )
        with self.assertRaisesRegex(RuntimeError, "document store unavailable"):
            adapter.as_component().run(
                candidate(), policy_context(), {"query": "query"}
            )
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(records[-1].outcome.status, OutcomeStatus.FAILED)
        self.assertEqual(records[-1].outcome.error_code, "adapter_error")

    def test_denied_speculative_branch_does_not_block_mandatory_pipeline_branch(self):
        adapter, retriever, _records = self.make_adapter(decision="deny")
        mandatory = MandatoryBranch()
        pipeline = Pipeline()
        pipeline.add_component("speculative", adapter.as_component())
        pipeline.add_component("mandatory", mandatory)

        result = pipeline.run(
            {
                "speculative": {
                    "candidate": candidate(),
                    "policy_context": policy_context(),
                    "retriever_inputs": {"query": "speculative query"},
                },
                "mandatory": {"token": "required"},
            }
        )

        self.assertFalse(result["speculative"]["allowed"])
        self.assertEqual(retriever.calls, 0)
        self.assertEqual(mandatory.calls, 1)
        self.assertTrue(result["mandatory"]["executed"])


class HaystackAsyncAdapterTests(unittest.IsolatedAsyncioTestCase):
    def make_async_adapter(self, retriever, evaluator=None, records=None, **kwargs):
        sink = records if records is not None else []
        selected = evaluator or (
            lambda _candidate, _policy: Decision("allow", "policy_allowed")
        )
        adapter = HaystackPrefetchAdapter(
            retriever,
            selected,
            clock=lambda: datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc),
            on_record=sink.append,
            **kwargs,
        )
        return adapter, sink

    async def test_async_policy_timeout_fails_closed(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def slow_policy(_candidate, _policy):
            started.set()
            await release.wait()
            return Decision("allow", "policy_allowed")

        retriever = FakeAsyncRetriever({"documents": []})
        adapter, records = self.make_async_adapter(
            retriever,
            slow_policy,
            policy_timeout_seconds=0.01,
        )
        result = await adapter.as_component().run_async(
            candidate(), policy_context(), {"query": "query"}
        )
        release.set()
        await asyncio.sleep(0)
        self.assertTrue(started.is_set())
        self.assertFalse(result["allowed"])
        self.assertEqual(retriever.calls, 0)
        self.assertEqual(records[-1].decision.result, DecisionResult.DEFER)

    async def test_async_retriever_failure_is_recorded_and_propagated(self):
        class FailingAsyncRetriever(FakeAsyncRetriever):
            async def run_async(self, query: str):
                self.calls += 1
                raise RuntimeError("async document store unavailable")

        retriever = FailingAsyncRetriever({"documents": []})
        adapter, records = self.make_async_adapter(retriever)

        with self.assertRaisesRegex(RuntimeError, "async document store unavailable"):
            await adapter.as_component().run_async(
                candidate(), policy_context(), {"query": "query"}
            )

        self.assertEqual(retriever.calls, 1)
        self.assertEqual(records[-1].outcome.status, OutcomeStatus.FAILED)

    async def test_async_delegate_is_called_once(self):
        retriever = FakeAsyncRetriever(
            {"documents": [Document(content="async document")]}
        )
        adapter, records = self.make_async_adapter(retriever)
        result = await adapter.as_component().run_async(
            candidate(), policy_context(), {"query": "private async query"}
        )
        self.assertTrue(result["allowed"])
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(result["outcome_status"], "hit")
        self.assertEqual(records[0].outcome.status, OutcomeStatus.HIT)
        self.assertNotIn("private async query", str(records[0].to_dict()))

    async def test_async_pipeline_sync_only_delegate_uses_thread_fallback(self):
        retriever = FakeRetriever({"documents": [Document(content="sync fallback")]})
        adapter, _records = self.make_async_adapter(retriever)
        pipeline = Pipeline()
        pipeline.add_component("speculative", adapter.as_component())
        result = await pipeline.run_async(
            {
                "speculative": {
                    "candidate": candidate(),
                    "policy_context": policy_context(),
                    "retriever_inputs": {"query": "query"},
                }
            },
            concurrency_limit=2,
        )
        self.assertTrue(result["speculative"]["allowed"])
        self.assertEqual(retriever.calls, 1)

    async def test_cancellation_during_async_policy_prevents_delegate_call(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def slow_policy(_candidate, _policy):
            started.set()
            await release.wait()
            return Decision("allow", "policy_allowed")

        retriever = FakeAsyncRetriever({"documents": []})
        adapter, records = self.make_async_adapter(retriever, slow_policy)
        component_instance = adapter.as_component()
        task = asyncio.create_task(
            component_instance.run_async(
                candidate(), policy_context(), {"query": "query"}
            )
        )
        await started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        release.set()
        await asyncio.sleep(0)
        self.assertEqual(retriever.calls, 0)
        self.assertEqual(records[-1].outcome.status, OutcomeStatus.CANCELLED)

    async def test_cancellation_during_async_delegate_is_recorded(self):
        retriever = FakeAsyncRetriever("block")
        adapter, records = self.make_async_adapter(retriever)
        task = asyncio.create_task(
            adapter.as_component().run_async(
                candidate(), policy_context(), {"query": "query"}
            )
        )
        await retriever.started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(records[-1].outcome.status, OutcomeStatus.CANCELLED)

    async def test_cancelled_thread_fallback_does_not_stop_sync_delegate(self):
        started = threading.Event()
        release = threading.Event()
        finished = threading.Event()

        class BlockingSyncRetriever:
            def __init__(self):
                self.calls = 0

            def run(self, query: str):
                self.calls += 1
                started.set()
                release.wait()
                finished.set()
                return {"documents": []}

        retriever = BlockingSyncRetriever()
        adapter, records = self.make_async_adapter(retriever)
        task = asyncio.create_task(
            adapter.as_component().run_async(
                candidate(), policy_context(), {"query": "query"}
            )
        )
        self.assertTrue(await asyncio.to_thread(started.wait, 1))
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        release.set()
        self.assertTrue(await asyncio.to_thread(finished.wait, 1))
        self.assertEqual(retriever.calls, 1)
        self.assertEqual(records[-1].outcome.status, OutcomeStatus.CANCELLED)

    async def test_async_pipeline_runs_two_speculative_components_concurrently(self):
        retriever = FakeAsyncRetriever(
            {"documents": [Document(content="concurrent result")]}
        )
        first, _records_one = self.make_async_adapter(retriever)
        second, _records_two = self.make_async_adapter(retriever)
        pipeline = Pipeline()
        pipeline.add_component("first", first.as_component())
        pipeline.add_component("second", second.as_component())

        result = await pipeline.run_async(
            {
                "first": {
                    "candidate": candidate(),
                    "policy_context": policy_context(),
                    "retriever_inputs": {"query": "first"},
                },
                "second": {
                    "candidate": candidate(),
                    "policy_context": policy_context(),
                    "retriever_inputs": {"query": "second"},
                },
            },
            concurrency_limit=2,
        )
        self.assertTrue(result["first"]["allowed"])
        self.assertTrue(result["second"]["allowed"])
        self.assertEqual(retriever.calls, 2)


class OptionalDependencyTests(unittest.TestCase):
    def test_package_import_does_not_import_haystack(self):
        script = """
import importlib.abc
import sys

class BlockHaystack(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "haystack" or fullname.startswith("haystack."):
            raise ModuleNotFoundError("Haystack deliberately blocked")
        return None

sys.meta_path.insert(0, BlockHaystack())
import prefetchguard_core
import prefetchguard_haystack
assert "haystack" not in sys.modules

from prefetchguard_haystack import HaystackDependencyError, HaystackPrefetchAdapter

class DummyRetriever:
    def run(self, **kwargs):
        return {"documents": []}

adapter = HaystackPrefetchAdapter(
    DummyRetriever(),
    lambda _candidate, _policy: None,
)
try:
    adapter.as_component()
except HaystackDependencyError:
    pass
else:
    raise AssertionError("as_component() must require the optional Haystack extra")
"""
        completed = subprocess.run(
            [sys.executable, "-c", script],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
